#!/usr/bin/env python3
"""Descoberta automática de planos de contingência/enfrentamento, via API WordPress dos
sítios oficiais — fonte 1 de 6 especificadas em INSTRUCOES_diarios_defeso_LAI_06-09-2026.md
§11 ("achar o plano de SC e todos os demais, sem verificação humana"), a primeira a
implementar. Estendido desde o início a saúde (handover "ponto cego saúde", 18/09/2026,
§3.4) — o mesmo documento que motivou este script (§11 é de 07/09/2026) só cobria defesa
civil; o caso Bahia (18/09) mostrou que saúde tem exatamente o mesmo ponto cego.

O QUE ESTE SCRIPT FAZ (100% máquina, por decisão editorial de 07/09/2026): descobrir a
URL de um PDF candidato, baixar, hashear, preservar como evidência. NUNCA decide sozinho
que um documento é um novo instrumento pontuável — isso é promoção (regra R7), sempre
humana, sempre pela fila. Ver TRAVA ABSOLUTA abaixo.

MECANISMO: API WordPress padrão (`/wp-json/wp/v2/posts?search=...` para notícias/atos, e
`/wp-json/wp/v2/media?search=...&mime_type=application/pdf` para PDFs anexados) — devolve
JSON com título, data e URL, sem raspagem de HTML. Muitos sítios estaduais são WordPress
(SC, SE, ES, PA, RJ, entre outros — §11); onde não é, a API simplesmente não responde como
esperado, e o alvo vira `documento_nao_lido` — perda de recall, nunca invenção.

===========================================================================
TRAVA ABSOLUTA (mesma trava de monitorar_imprensa_regional.py e monitorar_imprensa_saude.py)
— três camadas independentes, cada uma suficiente sozinha:
  1. ESTRUTURAL: nunca escreve em estados.json, saude_uf.json, municipios.json ou
     indice.json/monitor_saude.json (garantia verificada por self-test).
  2. DE CAMPO: todo achado nasce com "documento_oficial_confirmado": null e
     "promovivel": false — só um humano muda isso.
  3. DE PROCESSO: achados vão para data/pistas_descobertas.json (fila própria) e para
     data/evidencias.json (origem="descobrir_planos", via coletores_base.preservar_evidencia,
     que já é o índice único de evidência do projeto) — nunca direto no banco.
===========================================================================

DOMÍNIOS-ALVO: lista curada por UF/setor abaixo (DOMINIOS_CONHECIDOS) — alguns confirmados
nesta sessão (ex.: saude.ba.gov.br), a maioria ainda não verificada individualmente.
Declarado, não escondido: esta lista precisa de curadoria contínua; um domínio ausente ou
errado só reduz recall (o alvo não é buscado), nunca produz um resultado inventado.

REGRAS (§11): cliente identificado (coletores_base.UA); nunca mais de 1 requisição por
domínio a cada 2s (backoff simples — o universo por rodada é pequeno, um por domínio já
respeita "nunca mais de N/min"); toda URL descoberta vira item em data/evidencias.json;
sítio que recusa ou não responde = acesso_recusado (nunca 'nada localizado'); período
eleitoral detectado pelo cliente comum (coletores_base.buscar) = fonte suspensa (defeso).

Uso: python3 descobrir_planos.py [--limite N] [--setor saude|defesa_civil]
     python3 descobrir_planos.py --municipios <cadastro.json> [--refazer-parados] [--fatia k/n]
     python3 descobrir_planos.py --autoteste    (offline)
"""
import contextlib
import json
import re
import sys
import threading
import time
import urllib.parse
from concurrent.futures import ThreadPoolExecutor, as_completed, wait as _esperar

import funil
from buscador2 import sem_acento, slug as _so_letras   # uma normalização só (código menor, 03/12/2026)
from coletores_base import (RAIZ, buscar, buscar_uma_vez, pela_ponte,
                            preservar_evidencia, ler, gravar,
                             log_busca, registrar_lacuna, registrar_acesso_contra_robots, robots_permite,
                             rodar_autoteste, hoje_editorial, referencia_ibge, MuroDeRobo,
                             decodificar_pagina, copia_arquivada, PONTE)
from scripts.pistas import sincronizar as sincronizar_pistas  # 05/10/2026: a fila tem UMA porta

FILA = RAIZ / "data" / "pistas_descobertas.json"

# 18/09/2026: alguns domínios confirmados nesta sessão ou em rodadas anteriores; os demais
# são o padrão mais comum observado (saude.<uf>.gov.br / defesacivil.<uf>.gov.br) como
# primeira tentativa — precisa de curadoria contínua (ver docstring acima).
DOMINIOS_CONHECIDOS = {
    "saude": {
        "BA": "saude.ba.gov.br",
        "SC": "saude.sc.gov.br",
        "PR": "saude.pr.gov.br",
        # 15/11/2026, sonda wp-json do runner (run 43730491803): sesau.ro.gov.br não resolve no DNS e o
        # plano de saúde do RO para o El Niño está no portal do estado; o de GO, no subsite /saude.
        "RO": "rondonia.ro.gov.br",
        "GO": "goias.gov.br/saude",
    },
    "defesa_civil": {
        "SC": "defesacivil.sc.gov.br",   # §11: robô recusado nas rodadas de 07/09/2026 — mantido para nova tentativa
        "SE": "defesacivil.se.gov.br",   # §11: idem
        # 23/09/2026 (§179; o commit dizia "§164", número que já era de outra entrada): na primeira
        # rodada real da sonda de camada, 13 das 27
        # UFs não responderam a NADA — o palpite `defesacivil.<uf>.gov.br` estava errado para
        # elas, que é a lacuna de curadoria declarada acima. Sondados seis padrões por UF;
        # estes sete responderam HTTP 200 e passam a ser conhecidos. Conferidos um a um.
        "AL": "defesacivil.al.gov.br",
        "CE": "www.defesacivil.ce.gov.br",
        "MS": "www.defesacivil.ms.gov.br",
        "PB": "bombeiros.pb.gov.br",     # a Defesa Civil da PB fica sob o Corpo de Bombeiros
        "PE": "www.pe.gov.br",           # sem domínio próprio: portal do estado
        "PI": "www.pi.gov.br",           # idem
        "SP": "defesacivil.sp.gov.br",
        # Seguem sem domínio localizado (nenhum dos seis padrões respondeu), e por isso
        # seguem como lacuna declarada, nunca como ausência de plano:
        # AP, DF, RN, RO, TO — e SE, acima, que responde mas recusa o robô.
    },
}

UFS = ["AC", "AL", "AP", "AM", "BA", "CE", "DF", "ES", "GO", "MA", "MT", "MS", "MG",
       "PA", "PB", "PR", "PE", "PI", "RJ", "RN", "RS", "RO", "RR", "SC", "SP", "SE", "TO"]

TERMOS_BUSCA = {
    # 15/11/2026: a API do WordPress exige TODAS as palavras no título; "plano estadual de enfrentamento"
    # não achava "planosdepreparacaoelnino2026-2027" (RR) nem "Plano_Adaptacao_Saude_RO_ElNino" (RO), e
    # "El Niño" e "contingência" acharam os dois (mesma sonda).
    "saude": ["El Niño", "contingência", "plano estadual de enfrentamento"],
    "defesa_civil": ["plano de contingência", "PLANCON", "plano de enfrentamento"],
}


def dominio_por_busca_ativa(uf: str, setor: str):
    """(dominio, confianca) achados por `descobrir_dominios.py` (§184), ou (None, None).

    Lê `data/dominios_oficiais.json`, que guarda a trilha das tentativas e só registra endereço que
    se identificou como a instituição procurada. Nunca levanta: arquivo ausente é o caso normal em
    cópia parcial do repositório."""
    alvo = (ler("dominios_oficiais.json", {"alvos": {}}) or {}).get("alvos", {}).get(f"{uf}/{setor}") or {}
    return alvo.get("dominio"), alvo.get("confianca")


def dominio_para(uf: str, setor: str) -> str:
    """Endereço do órgão, na ordem de quem prova mais (§184, 23/09/2026).

    1. busca ativa com identidade no TÍTULO da página (confiança alta) — é a prova mais forte;
    2. curadoria humana (DOMINIOS_CONHECIDOS, §179), que conferiu caso a caso;
    3. busca ativa com identidade só no corpo (confiança média);
    4. o padrão mais comum como último recurso, declarado como palpite.

    O palpite fica por último porque erra de três maneiras conhecidas — subdomínio inexistente (a
    Defesa Civil da PB fica sob o Corpo de Bombeiros), endereço que só responde com `www.` (o caso
    do PR) e endereço que responde sendo outra coisa —, e cada erro vira lacuna falsa: ausência de
    busca publicada como ausência de plano."""
    ativo, confianca = dominio_por_busca_ativa(uf, setor)
    if ativo and confianca == "alta":
        return ativo
    conhecido = DOMINIOS_CONHECIDOS.get(setor, {}).get(uf)
    if conhecido:
        return conhecido
    if ativo:
        return ativo
    prefixo = "saude" if setor == "saude" else "defesacivil"
    return f"{prefixo}.{uf.lower()}.gov.br"


def consultar_wp_json(dominio: str, termo: str) -> list:
    """Consulta /wp-json/wp/v2/media (PDFs) do domínio. Devolve (achados, respondeu): `respondeu`
    só quando a API devolveu a lista dela — muro, 403, timeout ou "não é WordPress" é ([], False),
    alvo NÃO verificado (HANDOVER_FONTES 16/10, item 3). Nunca levanta exceção.

    14/10/2026: UMA tentativa, 15 s. Não ser WordPress é o caso comum, e a repetição de `buscar`
    (30 s + 5 s + 30 s por host mudo) levava 47–58 s por alvo: 20 alvos comiam o elo e o
    `seguir_pistas`/`verificar_pista_imprensa` eram pulados pelo prazo."""
    q = urllib.parse.quote(termo)
    url = f"https://{dominio}/wp-json/wp/v2/media?search={q}&mime_type=application/pdf&per_page=10"
    try:
        corpo = buscar_uma_vez(url, timeout=15)
        dados = json.loads(corpo)
        if not isinstance(dados, list):
            return [], False
        achados = []
        for item in dados:
            src = (item.get("source_url") or "").strip()
            titulo = ((item.get("title") or {}).get("rendered") or "").strip()
            data_pub = (item.get("date") or "").strip()
            if src.lower().endswith(".pdf"):
                achados.append({"url": src, "titulo": titulo, "data_publicacao": data_pub})
        return achados, True
    except Exception as e:  # noqa: BLE001 — tolerante por design (ver docstring)
        print(f"[aviso] {dominio}: {type(e).__name__} ({e})")
        return [], False


def _hash_pista(p: dict) -> str:
    import hashlib
    return hashlib.sha256(f"{p['uf']}|{p['setor']}|{p['url']}".encode()).hexdigest()[:16]


def carregar_fila():
    return ler("pistas_descobertas.json", {"_governanca": (
        "Fila de DESCOBERTA automática (via API WordPress, §11) para o juiz automático. "
        "TRAVA ABSOLUTA: nenhum item entra no banco (estados.json/saude_uf.json/"
        "municipios.json/indice.json/monitor_saude.json) sem o juiz automático ler o "
        "documento primário (promoção = regra R7, §106; na dúvida, abstenção). Criado "
        "18/09/2026 (handover ponto cego saúde, §3.4; especificado em "
        "INSTRUCOES_diarios_defeso_LAI_06-09-2026.md §11)."),
        "itens": []})


def registrar(fila: dict, achados: list) -> list:
    vistos = {i["hash"] for i in fila["itens"]}
    ineditos = []
    for a in achados:
        a["hash"] = _hash_pista(a)
        if a["hash"] in vistos:
            continue
        a["documento_oficial_confirmado"] = None
        a["promovivel"] = False
        a["status"] = "pendente_confirmacao_documento"
        a["descoberto_em"] = time.strftime("%Y-%m-%d")
        fila["itens"].append(a)
        vistos.add(a["hash"])
        ineditos.append(a)
    return ineditos


def descobrir(uf: str, setor: str, fila: dict) -> tuple:
    """Consulta um alvo (UF + setor), preserva PDFs achados como evidência, registra na fila.
    Nunca levanta — falha vira `[]` (documento_nao_lido / acesso_recusado, sem distinção
    fina nesta primeira versão; o hash_evidencia ausente já sinaliza 'não lido' a jusante).
    Devolve (novos, respondeu): o alvo conta como verificado só se a API respondeu a um termo."""
    dominio = dominio_para(uf, setor)
    achados_brutos, respondeu = [], False
    for termo in TERMOS_BUSCA[setor][:2]:   # 2 termos por alvo, mesma disciplina de custo dos monitores de imprensa
        achados, ok = consultar_wp_json(dominio, termo)
        achados_brutos.extend(achados)
        respondeu = respondeu or ok
        time.sleep(2.0)   # backoff: nunca mais de 1 req/2s por domínio (§11)
    achados = []
    for a in achados_brutos:
        item = {"uf": uf, "setor": setor, "url": a["url"], "titulo": a["titulo"],
                "data_publicacao": a["data_publicacao"], "dominio": dominio, "hash_evidencia": None}
        try:
            pdf = buscar(a["url"], timeout=40)
            item["hash_evidencia"] = preservar_evidencia(pdf, a["url"], "pdf", "descobrir_planos")
        except Exception as e:  # noqa: BLE001
            item["status_leitura"] = f"acesso_recusado ({type(e).__name__})"
        achados.append(item)
    novos = registrar(fila, achados)
    if setor == "saude" and novos:
        # 15/11/2026: o juiz de saúde (`julgar_saude.py`) lê só a fila de saúde; os PDFs que este canal
        # achava ficavam aqui, "pendente_confirmacao_documento", sem juiz nenhum (19 desde setembro).
        from scripts.pistas import gravar_lote
        gravar_lote(pistas_de_saude(novos), origem="descoberta", nome_da_fila="pistas_imprensa_saude.json")
    return novos, respondeu


def pistas_de_saude(novos: list) -> list:
    """Os achados de saúde como pistas da fila do juiz de saúde, com a trava de nascença. Função pura."""
    return [{"uf": a["uf"], "alvo": a["uf"], "url": a["url"], "titulo": a.get("titulo"), "oficial": True,
             "tipo": "plano", "nivel": "A", "data": (a.get("data_publicacao") or time.strftime("%Y-%m-%d"))[:10],
             "consulta": f"wp-json/{a.get('dominio')}", "registrado_em": time.strftime("%d/%m/%Y"),
             "documento_oficial_confirmado": None, "promovivel": False, "status": "pendente_confirmacao_documento"}
            for a in novos]


def fatia_da_noite(alvos: list, limite: int, dia: int) -> list:
    """Os `limite` alvos desta noite. A fatia anda `limite` a cada dia: os 54 alvos (27 UFs × 2
    setores) passam todos em três noites, e o verificado há mais tempo vem primeiro.

    16/10/2026: a fatia girava por HORA desde o #731. O elo roda numa hora quase fixa, 24 h × 20
    ≡ 48 (mód 54): a janela recuava 6 alvos por noite e cobria os 54 em 9 noites, revendo os
    mesmos 14 por noite."""
    if not alvos:
        return []
    inicio = (dia * limite) % len(alvos)
    return (alvos[inicio:] + alvos[:inicio])[:min(limite, len(alvos))]


def autoteste() -> int:
    # A ponte é rede e escrita em `data/ponte_pedidos.json`: no autoteste, sem cópia e sem pedido (o caso da cópia troca-a).
    global pela_ponte
    da_producao, pela_ponte = pela_ponte, (lambda url, e, origem=None, pedir=True: None)
    try:
        return _autoteste()
    finally:
        pela_ponte = da_producao


def _autoteste() -> int:
    def t_dominio_conhecido():
        return dominio_para("BA", "saude") == "saude.ba.gov.br"

    def t_dominio_padrao():
        return dominio_para("XX", "saude") == "saude.xx.gov.br" and dominio_para("XX", "defesa_civil") == "defesacivil.xx.gov.br"

    def t_wp_json_parse():
        # fixture: resposta típica da API WordPress /wp-json/wp/v2/media
        fx = json.dumps([
            {"source_url": "https://saude.xx.gov.br/wp-content/uploads/2026/plano.pdf",
             "title": {"rendered": "Plano de Ações de Saúde 2026"}, "date": "2026-08-15T10:00:00"},
            {"source_url": "https://saude.xx.gov.br/imagem.png",
             "title": {"rendered": "não é PDF"}, "date": "2026-08-15T10:00:00"},
        ])
        import unittest.mock as mock
        with mock.patch(f"{__name__}.buscar_uma_vez", return_value=fx.encode()):
            achados, respondeu = consultar_wp_json("saude.xx.gov.br", "plano")
        return respondeu and len(achados) == 1 and achados[0]["url"].endswith(".pdf")

    def t_wp_json_tolerante_a_falha():
        import unittest.mock as mock
        with mock.patch(f"{__name__}.buscar_uma_vez", side_effect=RuntimeError("timeout")):
            achados = consultar_wp_json("naoexiste.xx.gov.br", "plano")
        with mock.patch(f"{__name__}.buscar_uma_vez", return_value=b"<html>muro</html>"):
            nao_wp = consultar_wp_json("naoexiste.xx.gov.br", "plano")
        return achados == ([], False) and nao_wp == ([], False)

    def t_dedup_e_trava():
        fila = {"_governanca": "x", "itens": []}
        item = {"uf": "XX", "setor": "saude", "url": "https://x.pdf", "titulo": "t", "data_publicacao": "", "dominio": "x", "hash_evidencia": None}
        a = registrar(fila, [dict(item)])
        b = registrar(fila, [dict(item)])
        if not (len(a) == 1 and len(b) == 0):
            return False
        i = fila["itens"][0]
        return i["documento_oficial_confirmado"] is None and i["promovivel"] is False and i["status"] == "pendente_confirmacao_documento"

    def t_trava_estrutural():
        fonte = (RAIZ / "descobrir_planos.py").read_text(encoding="utf-8")
        for proibido in ["estados.json", "saude_uf.json", "municipios.json", "indice.json", "monitor_saude.json"]:
            for _ in re.finditer(r'open\([^)]*' + re.escape(proibido) + r'[^)]*,\s*["\']([wa])', fonte):
                return False
            for _ in re.finditer(r'json\.dump\([^,]*,\s*open\([^)]*' + re.escape(proibido), fonte):
                return False
        return True

    def t_filtro_de_link_aceita_documento_e_recusa_navegacao():
        """Os casos reais da rodada de 23/09, nos dois sentidos."""
        aceita = [
            ("https://x.gov.br/uploads/PES-SE-2024-2027.pdf", "Plano Estadual de Saúde vigência 2024-2027"),
            ("https://x.gov.br/doc/nota_tecnica05.pdf", "EL NIÑO - NOTA TÉCNICA 005/2026"),
            ("https://x.gov.br/Pagina/NOTAS-TECNICA-CONJUNTA-EL-NINO-ENOS-2026", ""),
            ("https://x.gov.br/plancon-municipal", "PLANCON"),
        ]
        aceita += [
            # §186: o ato que APROVA o plano é achado relevante (é ele que decide `documentado`, §180)
            ("https://cides.se.gov.br/uploads/RESOLUCAO-No-08_2024-APROVAR-O-PES-2024-2027.pdf",
             "Resolução de Aprovação do PES 2024-2027"),
        ]
        recusa = [
            ("https://x.gov.br/servicos/Emergencia/Acionar-Corpo-de-Bombeiros", "Acionar Corpo de Bombeiros"),
            # ato que não tem nada com plano: nomeação e portaria de sistema de relatório
            ("https://x.gov.br/uploads/PORTARIA_No_575-SARGSUS.pdf", "PORTARIA_No_575 – SARGSUS"),
            ("https://x.gov.br/Pagina/Plano-Estadual#addtoany", "Mais…"),
            ("https://x.gov.br/Pagina/Portaria-de-Nomeacao-COMPEDC-Modelo", ""),
            ("https://x.gov.br/Pagina/O-que-e-a-rede-de-radioamadores", "Rede Estadual de Emergência de Radioamadores"),
            ("javascript:void(0)", "Plano"),
            ("https://www.facebook.com/sharer?u=plano", "Plano"),
        ]
        return (all(link_e_candidato(u, t) for u, t in aceita)
                and not any(link_e_candidato(u, t) for u, t in recusa))

    def t_purga_tira_ruido_e_preserva_pagina_e_canal_1():
        fila = {"itens": [
            {"uf": "PR", "setor": "defesa_civil", "canal": "renderizado", "url": "https://x/pagina", "titulo": "p"},
            {"uf": "PR", "setor": "defesa_civil", "canal": "renderizado/link", "titulo": "Mais…",
             "url": "https://x/Pagina/Plano#addtoany"},
            {"uf": "PR", "setor": "defesa_civil", "canal": "renderizado/link", "titulo": "NOTA TÉCNICA 005/2026",
             "url": "https://x/doc/nota_tecnica05.pdf"},
            {"uf": "SE", "setor": "saude", "url": "https://y/plano.pdf", "titulo": "wp-json"},
        ]}
        fora = purgar_ruido_renderizado(fila)
        urls = [i["url"] for i in fila["itens"]]
        return (len(fora) == 1 and "addtoany" in fora[0]["url"]
                and "https://x/pagina" in urls and "https://y/plano.pdf" in urls
                and "https://x/doc/nota_tecnica05.pdf" in urls)

    def t_pistas_de_saude():
        p = pistas_de_saude([{"uf": "RR", "url": "https://saude.rr.gov.br/x.pdf", "titulo": "t",
                              "data_publicacao": "2026-09-25T10:00:00", "dominio": "saude.rr.gov.br"}])[0]
        return (p["oficial"] and p["alvo"] == "RR" and p["data"] == "2026-09-25" and p["promovivel"] is False
                and p["documento_oficial_confirmado"] is None)

    def t_fatia_da_noite():
        alvos = list(range(54))
        tres = [x for d in (100, 101, 102) for x in fatia_da_noite(alvos, 20, d)]
        return set(tres) == set(alvos) and fatia_da_noite([], 20, 1) == [] and len(fatia_da_noite(alvos, 99, 3)) == 54

    def t_dominios_e_identidade_do_portal():
        d = dominios_do_municipio("São João d'Aliança", "GO")
        pref = "<title>Prefeitura Municipal de Santana do Ipanema</title><body>Gabinete</body>"
        return (d[:3] == ["saojoaodalianca.go.gov.br", "www.saojoaodalianca.go.gov.br",
                          "prefeiturade" + "saojoaodalianca.go.gov.br"] and len(d) == 5
                and all(dominios_do_municipio(n, u) == dominios_do_municipio(n, u, o) for n, u, o in
                        (("Campo Grande", "MS", "campogrande.rn.gov.br"), ("Rio de Janeiro", "RJ", "riotur.rio")))
                and host_admissivel("campogrande.ms.gov.br", "MS") and host_admissivel("prefeitura.rio", "RJ")
                and host_admissivel("x.com.br", "MS") and not host_admissivel("altoparaiso.go.gov.br", "PR")
                and _lista_de_endereco_mudou({"situacao": "portal_nao_verificado", "candidatos": 1})
                and _lista_de_endereco_mudou({"situacao": "nao_verificado", "candidatos": 2})
                and not _lista_de_endereco_mudou({"situacao": "portal_nao_verificado", "candidatos": CANDIDATOS_V})
                and _lista_de_endereco_mudou({"situacao": "nao_verificado", "candidatos": CANDIDATOS_V}, True)
                and fatia(list("abcdefg"), 2, 3) == ["b", "e"] and fatia(list("abc"), 1, 1) == ["a", "b", "c"]
                and sorted(x for k in (1, 2, 3) for x in fatia(list("abcdefg"), k, 3)) == list("abcdefg")
                and not _lista_de_endereco_mudou({"situacao": "lido"}) and not _lista_de_endereco_mudou({"situacao": "recusa_de_fonte", "candidatos": CANDIDATOS_V}, True)
                and _lista_de_endereco_mudou({"situacao": "recusa_de_fonte", "candidatos": CANDIDATOS_V - 1})
                and _lista_de_endereco_mudou({"situacao": "recusa_de_fonte", "candidatos": CANDIDATOS_V, "motivo": "HTTP 403",
                                              "dominio": "www.x.mg.gov.br"}, hosts_da_ponte={"x.mg.gov.br"})
                and not _lista_de_endereco_mudou({"situacao": "recusa_de_fonte", "candidatos": CANDIDATOS_V, "motivo": "HTTP 403",
                                                  "dominio": "x.mg.gov.br", "ponte_vista": True}, hosts_da_ponte={"x.mg.gov.br"})
                and not _lista_de_endereco_mudou({"situacao": "recusa_de_fonte", "candidatos": CANDIDATOS_V, "motivo": "HTTP 403",
                                                  "dominio": "y.mg.gov.br"}, hosts_da_ponte={"x.mg.gov.br"})
                and not _lista_de_endereco_mudou({"situacao": "recusa_de_fonte", "candidatos": CANDIDATOS_V, "motivo": "muro de robô",
                                                  "dominio": "x.mg.gov.br"}, hosts_da_ponte={"x.mg.gov.br"})
                and identifica_prefeitura(pref, "Santana do Ipanema")
                and not identifica_prefeitura(pref, "Palmeira dos Índios")
                and not identifica_prefeitura("<title>Santana do Ipanema, turismo</title>", "Santana do Ipanema")
                and not identifica_prefeitura("Prefeitura de Careirodoce", "Careiro")
                and identifica_prefeitura("<title>Prefeitura de S&atilde;o Martinho</title>", "São Martinho")
                and identifica_prefeitura(decodificar_pagina("Prefeitura de Tenório".encode("latin-1"))[0], "Tenório")
                and dominios_do_municipio("Brasília", "DF")[:2] == ["df.gov.br", "brasilia.df.gov.br"]
                and dominios_do_municipio("Brasília", "DF", "df.gov.br").count("df.gov.br") == 1
                and identifica_prefeitura("<title>GDF - Governo do Distrito Federal</title>", "Brasília")
                and not identifica_prefeitura("<title>Prefeitura de Brasília de Minas</title>", "Brasília")
                and "df.gov.br" not in dominios_do_municipio("Goiânia", "GO"))

    def t_links_da_home_so_candidatos_e_absolutos():
        html = ('<a href="/uploads/plano-de-contingencia.pdf">Plano de Contingência 2024</a>'
                '<a href="/fale-conosco">Fale conosco</a><a href="/uploads/plano-de-contingencia.pdf">de novo</a>')
        return links_da_pagina(html, "https://x.al.gov.br/") == [
            ("https://x.al.gov.br/uploads/plano-de-contingencia.pdf", "Plano de Contingência 2024")]

    def t_pista_do_portal_passa_pela_porta():
        from scripts.pistas import motivo_de_recusa, normalizar
        pl = pistas_do_portal("Bonito", "MS", "5002209", "bonito.ms.gov.br",
                              [("https://bonito.ms.gov.br/plano.pdf", "Plano Municipal de Contingência", "2023-05-02", "h1")],
                              "2026-10-22")[0]
        return (pl["origem"] == "descoberta" and pl["ibge"] == "5002209"
                and pl["documento_oficial_confirmado"] is None and pl["promovivel"] is False
                and motivo_de_recusa(normalizar(pl)) == "")

    def t_403_de_fora_le_a_copia_do_brasil():
        import unittest.mock as mock
        import urllib.error
        e403 = urllib.error.HTTPError("https://x", 403, "Forbidden", {}, None)
        pagina = "<html><title>Prefeitura Municipal de Bonito</title><body>Prefeitura de Bonito</body></html>".encode()
        with mock.patch(f"{__name__}.buscar_uma_vez", side_effect=e403), mock.patch(f"{__name__}.registrar_lacuna"), \
             mock.patch(f"{__name__}.pela_ponte", side_effect=lambda url, e, origem=None, pedir=True: pagina):
            r = descobrir_no_portal("Bonito", "MS", "5002209", "2026-10-22")
        return r["situacao"] != "recusa_de_fonte" and r["dominio"]

    def t_portal_recusa_e_ausencia_nao_viram_plano():
        import unittest.mock as mock
        import urllib.error
        e403 = urllib.error.HTTPError("https://x", 403, "Forbidden", {}, None)
        with mock.patch(f"{__name__}.buscar_uma_vez", side_effect=e403), \
             mock.patch(f"{__name__}.registrar_lacuna"):
            recusa = descobrir_no_portal("Bonito", "MS", "5002209", "2026-10-22")
        with mock.patch(f"{__name__}.buscar_uma_vez", side_effect=OSError("dns")):
            mudo = descobrir_no_portal("Bonito", "MS", "5002209", "2026-10-22")
        RECUSAS_DO_BRASIL.add("bonito.ms.gov.br")   # 03/12/2026: a ponte viu o 403 também do Brasil
        with mock.patch(f"{__name__}.buscar_uma_vez", side_effect=e403), mock.patch(f"{__name__}.registrar_lacuna"):
            brasil = descobrir_no_portal("Bonito", "MS", "5002209", "2026-12-03")["motivo"]
        RECUSAS_DO_BRASIL.discard("bonito.ms.gov.br")
        # 09/11/2026: o 403 do host do cadastro (www.ibge.gov.br) é dele; o padrão segue, e o host recusado e o seu
        # `www.` nunca são pedidos de novo
        pedidos = []

        def ibge_recusa(url, timeout=0):
            pedidos.append(url)
            if "ibge.gov.br" in url:
                raise e403
            return b"<title>Prefeitura Municipal de Bonito</title><a href='/plano-de-contingencia.pdf'>Plano de contingencia</a>"
        with mock.patch(f"{__name__}.buscar_uma_vez", side_effect=ibge_recusa), mock.patch(f"{__name__}.registrar_lacuna"), \
             mock.patch(f"{__name__}.consultar_wp_json", return_value=([], False)), mock.patch(f"{__name__}.time.sleep"):
            segue = descobrir_no_portal("Bonito", "MS", "5002209", "2026-11-09", oficial="www.ibge.gov.br")
        n_ibge, pedidos[:] = sum("ibge.gov.br" in u for u in pedidos), []
        with mock.patch(f"{__name__}.buscar_uma_vez", side_effect=lambda u, timeout=0: pedidos.append(u) or (_ for _ in ()).throw(e403)), \
             mock.patch(f"{__name__}.registrar_lacuna"), mock.patch(f"{__name__}.time.sleep"):
            so_recusa = descobrir_no_portal("Bonito", "MS", "5002209", "2026-11-09", oficial="www.ibge.gov.br",
                                            busca=lambda q: {"results": [{"url": "https://ibge.gov.br.ms.gov.br/"}]})
        # 12/11/2026: o site recusa, a cópia arquivada do ciclo é lida e o site não é pedido de novo; cópia antiga não é consulta
        def com_arquivo(ts):
            vistos = []

            def f(url, timeout=0):
                vistos.append(url)
                if "wayback/available" in url:
                    return json.dumps({"archived_snapshots": {"closest": {"available": True, "status": "200", "timestamp": ts}}}).encode()
                if "web.archive.org/web/" in url:
                    return b"<title>Prefeitura de Bonito</title><a href='/plancon.pdf'>Plano de contingencia</a>"
                raise e403
            with mock.patch(f"{__name__}.buscar_uma_vez", side_effect=f), mock.patch(f"{__name__}.registrar_lacuna"), mock.patch(f"{__name__}.time.sleep"):
                return descobrir_no_portal("Bonito", "MS", "5002209", "2026-11-12"), vistos
        (arq, vistos), (velha, _) = com_arquivo("20260901120000"), com_arquivo("20240101000000")
        if not (arq["situacao"] == "lido" and arq["motivo"] == "cópia arquivada de 2026-09-01" and len(arq["pistas"]) == 1
                and sum(u.startswith("https://bonito.ms.gov.br") for u in vistos) == 1
                and velha["situacao"] == "recusa_de_fonte" and velha["motivo"].startswith("HTTP 403, de fora; aguarda a ponte; cópia arquivada de 2024-01-01") and len(velha["pistas"]) == 1):
            return False
        return (recusa["situacao"] == "recusa_de_fonte" and recusa["pistas"] == [] and brasil.startswith("HTTP 403, também do Brasil (ponte)")
                and mudo["situacao"] == "portal_nao_verificado" and mudo["pistas"] == []
                and segue["situacao"] == "lido" and segue["dominio"] == "bonito.ms.gov.br" and n_ibge == 1
                and so_recusa == {"dominio": "www.ibge.gov.br", "situacao": "recusa_de_fonte", "motivo": "HTTP 403, de fora; aguarda a ponte", "pistas": []}
                and "https://www.bonito.ms.gov.br/" not in pedidos)

    def t_ordem_da_bateria():
        """09/11/2026: fora de `municipal_completo` primeiro; em cada grupo, capital e depois população."""
        por_cod = {"3106200": {"nome": "Belo Horizonte", "uf": "MG"}, "3170206": {"nome": "Uberlândia", "uf": "MG"},
                   "3118601": {"nome": "Contagem", "uf": "MG"}, "3550308": {"nome": "São Paulo", "uf": "SP"}}
        pop = {"3106200": 2315560, "3170206": 713224, "3118601": 621863, "3550308": 11451999}
        ordem = ordem_da_bateria(list(por_cod), por_cod, {"3550308": "municipal_completo", "3170206": "municipal_completo"}, pop)
        return ordem == ["3106200", "3118601", "3550308", "3170206"]

    def t_portal_le_wp_json_e_links_sem_escrever():
        import unittest.mock as mock
        home = ('<title>Prefeitura de Bonito</title>'
                '<a href="/doc/plancon-2024.pdf">PLANCON 2024</a>').encode()
        wp = ([{"url": "https://bonito.ms.gov.br/wp/plano.pdf", "titulo": "Plano de contingência",
                "data_publicacao": "2024-03-01T10:00:00"}], True)
        with mock.patch(f"{__name__}.buscar_uma_vez", return_value=home), \
             mock.patch(f"{__name__}.consultar_wp_json", return_value=wp), \
             mock.patch(f"{__name__}.time.sleep"), \
             mock.patch(f"{__name__}.preservar_evidencia", return_value="h-falso"):
            r = descobrir_no_portal("Bonito", "MS", "5002209", "2026-10-22")
        urls = [p["url"] for p in r["pistas"]]
        return (r["situacao"] == "lido" and "https://bonito.ms.gov.br/wp/plano.pdf" in urls
                and "https://bonito.ms.gov.br/doc/plancon-2024.pdf" in urls
                and r["pistas"][0]["hash_evidencia"] == "h-falso" and r["pistas"][0]["data_publicacao"] == "2024-03-01")

    def t_endereco_oficial_e_home_renderizada():
        import unittest.mock as mock
        wd = json.dumps({"results": {"bindings": [
            {"c": {"value": "5002209"}, "u": {"value": "https://www.bonito.ms.gov.br/inicio"}},
            {"c": {"value": "1200013"}, "u": {"value": "https://facebook.com/acrelandia"}},
            {"c": {"value": "123"}, "u": {"value": "https://prefeitura.exemplo.com.br/"}}]}}).encode()
        of = enderecos_oficiais(lambda url, timeout=0: wd)
        with mock.patch(f"{__name__}.registrar_lacuna"):
            falha = enderecos_oficiais(lambda url, timeout=0: (_ for _ in ()).throw(OSError("rede")))
        d = dominios_do_municipio("Bonito", "MS", "prefeitura.exemplo.com.br")
        home = b"<title>Prefeitura de Bonito</title><div id=app></div>"
        render = {"ok": True, "links": [{"href": "https://bonito.ms.gov.br/plancon.pdf", "texto": "PLANCON"},
                                         {"href": "https://bonito.ms.gov.br/contato", "texto": "Contato"}]}
        with mock.patch(f"{__name__}.buscar_uma_vez", return_value=home), \
             mock.patch(f"{__name__}.consultar_wp_json", return_value=([], False)), \
             mock.patch(f"{__name__}._renderizar", return_value=render) as rz, \
             mock.patch(f"{__name__}.time.sleep"):
            r = descobrir_no_portal("Bonito", "MS", "5002209", "2026-11-05")
        return (of == {"5002209": "www.bonito.ms.gov.br", "0000123": "prefeitura.exemplo.com.br"} and falha == {}
                and d[0] == "prefeitura.exemplo.com.br" and len(d) == 6
                and r["situacao"] == "lido" and [p["url"] for p in r["pistas"]] == ["https://bonito.ms.gov.br/plancon.pdf"]
                and rz.call_count == 1 and r["pistas"][0]["promovivel"] is False)

    def t_pausa_por_host_em_paralelo():
        # 22/10/2026 (§6.2): dois hosts, 8 pedidos (4 por host), 8 fios. Nenhum host recebe dois
        # pedidos com menos de PAUSA entre eles, e os dois hosts andam em paralelo (serial seria ~0,8 s).
        import unittest.mock as mock
        import concurrent.futures as cf
        marcas = {"a.gov": [], "b.gov": []}
        trava = threading.Lock()

        def pedido(host):
            with _pedido_ao_host(host):
                with trava:
                    marcas[host].append(time.monotonic())
                time.sleep(0.01)

        with mock.patch(f"{__name__}.PAUSA_POR_DOMINIO", 0.1):
            t0 = time.monotonic()
            with cf.ThreadPoolExecutor(max_workers=8) as p:
                list(p.map(pedido, ["a.gov", "b.gov"] * 4))
            total = time.monotonic() - t0
        espacos = [y - x for v in marcas.values() for x, y in zip(v, v[1:])]
        return (all(e >= 0.1 - 0.005 for e in espacos) and len(marcas["a.gov"]) == 4
                and len(marcas["b.gov"]) == 4 and total < 0.7)

    def t_rodada_de_municipios_retoma_e_grava_no_prazo():
        import unittest.mock as mock
        import tempfile
        gravados, lotes = {}, []
        livro = {"municipios": {"2": {"consultado_em": "2026-10-22"}}}   # o 2 já foi lido hoje

        def lido(nome, uf, cod, hoje, oficial=None, busca=None):
            if cod == "3":
                raise KeyboardInterrupt()
            return {"dominio": "x", "situacao": "lido", "pistas": []}
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as f:
            json.dump({"fila": ["1", "2", "3", "4"]}, f)
        ref = {c: {"nome": f"M{c}", "uf": "XX"} for c in "1234"}
        with mock.patch(f"{__name__}.referencia_ibge", return_value=(ref, None)), \
             mock.patch(f"{__name__}.hoje_editorial", return_value=__import__("datetime").date(2026, 10, 22)), \
             mock.patch(f"{__name__}.ler", return_value=livro), \
             mock.patch(f"{__name__}.gravar", side_effect=lambda n, o, compacto=False: gravados.update({n: o})), \
             mock.patch(f"{__name__}.log_busca"), \
             mock.patch(f"{__name__}.enderecos_oficiais", return_value={}), \
             mock.patch(f"{__name__}.descobrir_no_portal", side_effect=lido), \
             mock.patch("scripts.pistas.gravar_lote", side_effect=lambda p, origem="": lotes.append(p) or {"gravadas": 0, "recusadas": 0}):
            rodar_municipios(f.name)
        import os
        os.unlink(f.name)
        feitos = gravados.get(RESULTADO_DA_RODADA, {}).get("municipios", {})
        # 22/10/2026: com fios, o 4 pode já ter sido lido antes do prazo; o que vale é: o 3 interrompeu
        # e não foi gravado, o 1 foi gravado, e a gravação aconteceu uma vez.
        return "1" in feitos and "3" not in feitos and set(feitos) <= {"1", "2", "4"} and len(lotes) == 1

    def t_prazo_nao_espera_o_portal_lento():
        """26/11/2026: o portal em curso no prazo não segura a gravação além de ESPERA_NO_PRAZO."""
        import unittest.mock as mock
        import tempfile
        import threading
        import time as _t
        gravados, solta = {}, threading.Event()

        def lido(nome, uf, cod, hoje, oficial=None, busca=None):
            if cod == "2":
                _t.sleep(0.05)
                raise KeyboardInterrupt()
            if cod == "3":
                solta.wait(5)   # o portal lento
            return {"dominio": "x", "situacao": "lido", "pistas": []}
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as f:
            json.dump({"fila": ["1", "2", "3"]}, f)
        ref = {c: {"nome": f"M{c}", "uf": "XX"} for c in "123"}
        inicio = _t.monotonic()
        with mock.patch(f"{__name__}.referencia_ibge", return_value=(ref, None)), \
             mock.patch(f"{__name__}.hoje_editorial", return_value=__import__("datetime").date(2026, 10, 22)), \
             mock.patch(f"{__name__}.ler", return_value={"municipios": {}}), \
             mock.patch(f"{__name__}.gravar", side_effect=lambda n, o, compacto=False: gravados.update({n: o})), \
             mock.patch(f"{__name__}.log_busca"), \
             mock.patch(f"{__name__}.ESPERA_NO_PRAZO", 0.2), \
             mock.patch(f"{__name__}.enderecos_oficiais", return_value={}), \
             mock.patch(f"{__name__}.descobrir_no_portal", side_effect=lido), \
             mock.patch("scripts.pistas.gravar_lote", side_effect=lambda p, origem="": {"gravadas": 0, "recusadas": 0}):
            rodar_municipios(f.name)
        gastou = _t.monotonic() - inicio
        solta.set()
        import os
        os.unlink(f.name)
        feitos = gravados.get(RESULTADO_DA_RODADA, {}).get("municipios", {})
        return gastou < 3 and "3" not in feitos and RESULTADO_DA_RODADA in gravados

    def t_rota_1b_busca_no_dominio():
        """Sem portal pelo endereço padrão, a busca aponta o `.gov.br`; só vale se a home se identifica. Busca fora
        do ar é tentativa (`portal_nao_verificado`), nunca ausência; link só do próprio domínio."""
        import unittest.mock as mock
        achou = {"results": [{"url": "https://portal.bonito.ms.gov.br/x", "title": "Prefeitura"},
                             {"url": "https://facebook.com/b", "title": "x"}, {"url": "https://gov.br/y", "title": "z"}]}
        pl = {"results": [{"url": "https://portal.bonito.ms.gov.br/plancon.pdf", "title": "Plano de contingência"},
                          {"url": "https://outro.com/plancon.pdf", "title": "Plano de contingência"}]}
        busca = lambda q: pl if q.startswith("site:") else achou   # noqa: E731
        fora = lambda q: (_ for _ in ()).throw(OSError("fora"))     # noqa: E731

        def home(url, timeout=0):
            if "portal.bonito.ms.gov.br" in url:
                return b"<title>Prefeitura de Bonito</title>"
            raise OSError("dns")
        with mock.patch(f"{__name__}.buscar_uma_vez", side_effect=home), \
             mock.patch(f"{__name__}.consultar_wp_json", return_value=([], False)), \
             mock.patch(f"{__name__}._renderizar", return_value={"ok": False}), \
             mock.patch(f"{__name__}.time.sleep"):
            r = descobrir_no_portal("Bonito", "MS", "5002209", "2026-11-05", busca=busca)
            sem = descobrir_no_portal("Bonito", "MS", "5002209", "2026-11-05")
            cai = descobrir_no_portal("Bonito", "MS", "5002209", "2026-11-05", busca=fora)
        hosts, ok = hosts_por_busca("Bonito", "MS", busca)
        return (r["dominio"] == "portal.bonito.ms.gov.br" and r["situacao"] == "lido"
                and [p["url"] for p in r["pistas"]] == ["https://portal.bonito.ms.gov.br/plancon.pdf"]
                and sem["situacao"] == "portal_nao_verificado" and cai["situacao"] == "portal_nao_verificado"
                and cai["motivo"] == "a busca não respondeu" and hosts == ["portal.bonito.ms.gov.br"] and ok
                and hosts_por_busca("Boa Vista", "RR", lambda _q: {"results": [{"url": "https://cidades.ibge.gov.br/brasil/rr/boa-vista"}]})[0] == []
                and hosts_por_busca("Mato Queimado", "RS", lambda _q: {"results": [{"url": f"https://{h}/"} for h in ("www.matoqueimado-rs.com.br", "outro.com.br")]})[0] == ["www.matoqueimado-rs.com.br"]
                and not host_admissivel("daminternet.rio.rj.gov.br", "RJ") and host_admissivel("prefeitura.rio.rj.gov.br", "RJ"))

    def t_portal_http_render_e_motivo():
        """07/11/2026: prefeitura só em http abre; home SPA se identifica pelo render; sem portal, a lacuna
        diz cada endereço e a falha (DNS, timeout, TLS, não se identifica)."""
        import unittest.mock as mock

        def so_http(url, timeout=0):
            if url == "http://itapema.sc.gov.br/":
                return b"<title>Prefeitura Municipal de Itapema</title><a href='/defesa-civil/plano-de-contingencia'>Plano de contingencia</a>"
            if url.startswith("https://itapema"):
                raise OSError("[SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed")
            raise OSError("[Errno -2] Name or service not known")

        def spa(url, timeout=0):
            if url == "https://garuva.sc.gov.br/":
                return b"<html><head><script src=app.js></script></head><body><div id=app></div></body></html>"
            raise TimeoutError("timed out")
        with mock.patch(f"{__name__}.consultar_wp_json", return_value=([], False)), mock.patch(f"{__name__}.time.sleep"):
            with mock.patch(f"{__name__}.buscar_uma_vez", side_effect=so_http), \
                 mock.patch(f"{__name__}._renderizar", return_value={"ok": False}):
                http = descobrir_no_portal("Itapema", "SC", "4208302", "2026-11-07")
            rz = mock.patch(f"{__name__}._renderizar", return_value={"ok": True, "texto": "Prefeitura de Garuva", "links": [
                {"href": "https://garuva.sc.gov.br/plano-de-contingencia.pdf", "texto": "Plano de contingência"}]})
            with mock.patch(f"{__name__}.buscar_uma_vez", side_effect=spa), rz as r_:
                sp = descobrir_no_portal("Garuva", "SC", "4205902", "2026-11-07")
            with mock.patch(f"{__name__}.buscar_uma_vez", side_effect=lambda u, timeout=0: (_ for _ in ()).throw(OSError("[Errno -2] Name or service not known"))), \
                 mock.patch(f"{__name__}._renderizar", return_value={"ok": False}):
                nada = descobrir_no_portal("Zeta", "ZZ", "0", "2026-11-07")
            # a prefeitura respondeu e nada serviu: a lacuna diz cada porta (API, HTML, render, busca)
            with mock.patch(f"{__name__}.buscar_uma_vez", side_effect=lambda u, timeout=0: b"<title>Prefeitura Municipal de Xis</title><p>" + b"texto " * 200), \
                 mock.patch(f"{__name__}._renderizar", return_value={"ok": False, "erro": "saída do renderizador não é JSON"}):
                xis = descobrir_no_portal("Xis", "ZZ", "1", "2026-11-07", busca=lambda q: {"results": []})
        return (http["dominio"] == "itapema.sc.gov.br" and http["situacao"] == "lido"
                and xis["situacao"] == "nao_verificado"
                and xis["motivo"] == "sem API; 0 link(s) candidato(s) no HTML; render: saída do renderizador não é JSON; busca no domínio: 0 link(s)"
                and sp["dominio"] == "garuva.sc.gov.br" and sp["situacao"] == "lido" and r_.call_count == 1
                and [p["url"] for p in sp["pistas"]] == ["https://garuva.sc.gov.br/plano-de-contingencia.pdf"]
                and nada["situacao"] == "portal_nao_verificado" and "https://zeta.zz.gov.br: DNS" in nada["motivo"]
                and nome_da_falha(TimeoutError("timed out")) == "timeout")

    def t_href_de_molde_nao_derruba():
        """07/11/2026: `urljoin` levanta ValueError em href de molde (`//[facebook_entidade]/x`); o link é pulado."""
        html = '<a href="//[facebook_entidade]/x">Facebook</a><a href="/plano-de-contingencia.pdf">Plano de contingência</a>'
        return [h for h, _ in links_da_pagina(html, "https://x.gov.br/")] == ["https://x.gov.br/plano-de-contingencia.pdf"]

    def t_sitio_uma_linha_por_municipio():
        """Cada município lido vira uma linha `site_municipal` com município e UF; o que não foi lido é `erro`;
        a fila aceita `municipios` do cadastro (codigo_ibge numérico)."""
        import unittest.mock as mock
        import tempfile
        linhas = []
        res = {"1200013": {"dominio": "acrelandia.ac.gov.br", "situacao": "lido", "pistas": []},
               "1200054": {"dominio": None, "situacao": "portal_nao_verificado", "pistas": []},
               "1200104": {"dominio": "x.ac.gov.br", "situacao": "lido", "pistas": [{"url": "u"}]},
               "1200138": ValueError("href de molde")}   # defeito num município: registro dele, não queda do lote
        ref = {c: {"nome": f"M{c}", "uf": "AC"} for c in res}
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as f:
            json.dump([{"codigo_ibge": int(c)} for c in res], f)   # a lista inteira do IBGE, sem invólucro
        with mock.patch(f"{__name__}.referencia_ibge", return_value=(ref, None)), \
             mock.patch(f"{__name__}.hoje_editorial", return_value=__import__("datetime").date(2026, 11, 5)), \
             mock.patch(f"{__name__}.ler", return_value={"municipios": {}}), \
             mock.patch(f"{__name__}.gravar"), \
             mock.patch(f"{__name__}.log_busca", side_effect=lambda *a, **k: linhas.append((a, k))), \
             mock.patch(f"{__name__}.enderecos_oficiais", return_value={}), \
             mock.patch(f"{__name__}.descobrir_no_portal",
                        side_effect=lambda n, u, c, h, o=None, b=None: res[c] if isinstance(res[c], dict) else (_ for _ in ()).throw(res[c])), \
             mock.patch("scripts.pistas.gravar_lote", return_value={"gravadas": 0, "recusadas": 0}):
            rodar_municipios(f.name, fatia_k_n=(1, 2))   # fatia 1/2: 1200013 e 1200104
            rodar_municipios(f.name, fatia_k_n=(2, 2))   # fatia 2/2: 1200054
        import os
        os.unlink(f.name)
        por = {k["ibge"]: (a[0], a[3], k["municipio"], k["uf"]) for a, k in linhas if a[0] == "site_municipal"}
        return (len(por) == 4 and por["1200013"] == ("site_municipal", "consultado sem achado", "M1200013", "AC")
                and por["1200054"][1] == "erro" and por["1200104"][1] == "pista" and por["1200138"][1] == "erro")

    def t_lido_nao_regride_por_falha():
        """11/11/2026: a releitura que falha (timeout, DNS) não troca o `lido` de antes; registra a tentativa à parte."""
        import unittest.mock as mock
        import tempfile
        import os
        gravado = {}
        antes = {"municipios": {"1200013": {"consultado_em": "2026-11-10", "dominio": "a.ac.gov.br", "situacao": "lido", "pistas": 3}}}
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as f:
            json.dump([{"codigo_ibge": 1200013}], f)
        with mock.patch(f"{__name__}.referencia_ibge", return_value=({"1200013": {"nome": "M", "uf": "AC"}}, None)), \
             mock.patch(f"{__name__}.hoje_editorial", return_value=__import__("datetime").date(2026, 11, 11)), \
             mock.patch(f"{__name__}.ler", return_value=antes), \
             mock.patch(f"{__name__}.gravar", side_effect=lambda _, d: gravado.update(d)), \
             mock.patch(f"{__name__}.log_busca"), mock.patch(f"{__name__}.enderecos_oficiais", return_value={}), \
             mock.patch(f"{__name__}.descobrir_no_portal", return_value={"dominio": None, "situacao": "portal_nao_verificado", "pistas": [], "motivo": "timeout"}), \
             mock.patch("scripts.pistas.gravar_lote", return_value={"gravadas": 0, "recusadas": 0}):
            rodar_municipios(f.name)
        os.unlink(f.name)
        v = gravado["municipios"]["1200013"]
        return v["situacao"] == "lido" and v["pistas"] == 3 and v["ultima_tentativa"]["situacao"] == "portal_nao_verificado"

    return rodar_autoteste({
        "rota 1b: busca no domínio acha o portal e o link; busca fora do ar não vira ausência": t_rota_1b_busca_no_dominio,
        "portal: http quando https falha, SPA pelo render, e a lacuna nomeia cada falha": t_portal_http_render_e_motivo,
        "§25 sítio da prefeitura: uma linha do log por município, fila do cadastro": t_sitio_uma_linha_por_municipio,
        "releitura que falha não troca o lido de antes": t_lido_nao_regride_por_falha,
        "portal: endereço oficial do cadastro primeiro; home que só monta por JavaScript é renderizada": t_endereco_oficial_e_home_renderizada,
        "§186 filtro de link aceita documento e recusa navegação": t_filtro_de_link_aceita_documento_e_recusa_navegacao,
        "§186 purga tira o ruído e preserva página e canal 1": t_purga_tira_ruido_e_preserva_pagina_e_canal_1,
        "domínio conhecido (BA/saúde)": t_dominio_conhecido,
        "domínio padrão (fallback declarado)": t_dominio_padrao,
        "wp-json: extrai só PDFs, com título e data": t_wp_json_parse,
        "wp-json: falha, muro ou não-WordPress = vazio e NÃO verificado": t_wp_json_tolerante_a_falha,
        "fatia anda por noite e cobre os 54 alvos em 3 noites": t_fatia_da_noite,
        "achado de saúde vai à fila do juiz de saúde, oficial e não promovível": t_pistas_de_saude,
        "dedup por hash + trava absoluta (campos de nascença)": t_dedup_e_trava,
        "garantia estrutural: nunca escreve nos bancos": t_trava_estrutural,
        "portal da prefeitura: endereço padrão e identidade da página": t_dominios_e_identidade_do_portal,
        "portal da prefeitura: links da home, só candidatos e absolutos": t_links_da_home_so_candidatos_e_absolutos,
        "portal da prefeitura: href de molde não derruba a leitura": t_href_de_molde_nao_derruba,
        "portal da prefeitura: a pista passa pela porta única": t_pista_do_portal_passa_pela_porta,
        "portal da prefeitura: recusa e endereço mudo não viram plano nem ausência de plano": t_portal_recusa_e_ausencia_nao_viram_plano,
        "portal da prefeitura: wp-json e links, sem escrever em data/": t_portal_le_wp_json_e_links_sem_escrever,
        "403 visto de fora: com a cópia que a ponte trouxe do Brasil, o portal é lido e não vira recusa": t_403_de_fora_le_a_copia_do_brasil,
        "pausa por host em paralelo: nunca dois pedidos ao mesmo host sem a pausa": t_pausa_por_host_em_paralelo,
        "rodada de municípios: retoma no dia e grava o lido no prazo": t_rodada_de_municipios_retoma_e_grava_no_prazo,
        "prazo: o portal lento não segura a gravação além da espera curta": t_prazo_nao_espera_o_portal_lento,
        "bateria: fora de municipal_completo primeiro, capital e depois população": t_ordem_da_bateria,
    })


RENDERIZADOR = RAIZ / "scripts" / "renderizar_pagina.js"

# Termos que fazem um link virar candidato na página renderizada (§185, apertado no §186).
#
# A primeira versão aceitava "emerg", "decreto", "portaria", "resolu" e "document", e a rodada real
# de 23/09 mostrou o preço: entraram na fila humana "Acionar Corpo de Bombeiros", "Portaria de
# Nomeação COMPDEC — Modelo", "Rede de Radioamadores" e até a âncora de compartilhamento "Mais…".
# Fila de triagem com ruído é pior que fila curta: ela gasta o tempo humano que devia julgar
# documento. Termo que falta reduz recall; termo largo demais destrói a utilidade da fila.
TERMOS_NO_LINK = ("plano", "plancon", "conting", "nota tecnica", "nota técnica", "el nino",
                  "el niño", "enos", "seca", "estiagem", "incend", "queimad", "arbovir", "dengue")

# Endereços que nunca são documento, por mais que o texto casse: navegação, âncora e compartilhamento.
LINKS_QUE_NAO_SAO_DOCUMENTO = ("addtoany", "javascript:", "/servicos/", "facebook.com", "twitter.com",
                               "x.com/intent", "whatsapp", "linkedin.com", "/imprimir", "mailto:",
                               "#content", "#main")
MAXIMO_LINKS_POR_PAGINA = 25   # teto por página: a fila é para leitura humana, não para despejo


# O ato que APROVA um plano é achado tão relevante quanto o plano (§180: é ele que decide se o
# registro é `documentado`). Mas "Portaria de Nomeação COMPDEC — Modelo" não é nada disso. A
# diferença está na companhia: ato + verbo de aprovação, ou ato + nome/sigla de plano.
RE_ATO_DE_PLANO = re.compile(
    r"(resolu[çc]|decreto|portaria|lei)[^|]{0,80}?"
    r"(aprova|institui|homologa|adota|plano|plancon|\bpes\b|\bpas\b)",
    re.IGNORECASE)


def link_e_candidato(href: str, texto: str) -> bool:
    """O link merece entrar na fila de triagem humana? Função pura, testável (§186)."""
    u = (href or "").lower()
    alvo = f"{u} {(texto or '').lower()}"
    if not u.startswith("http") or u.rstrip("/").endswith("#") or any(x in u for x in LINKS_QUE_NAO_SAO_DOCUMENTO):
        return False
    if "#" in u and not u.lower().endswith(".pdf"):
        return False
    if any(termo in alvo for termo in TERMOS_NO_LINK):
        return True
    return bool(RE_ATO_DE_PLANO.search(alvo))


def purgar_ruido_renderizado(fila: dict) -> list:
    """Tira da fila os links do canal renderizado que o filtro apertado do §186 não aceita mais.

    Nunca mexe em item do canal 1 (wp-json), nem na PÁGINA registrada — só nos links que ela gerou,
    que são os que entraram por filtro largo. Devolve o que saiu, para o relatório."""
    fora, ficam = [], []
    for i in fila.get("itens", []):
        if i.get("canal") == "renderizado/link" and not link_e_candidato(i.get("url", ""), i.get("titulo") or ""):
            fora.append(i)
        else:
            ficam.append(i)
    fila["itens"] = ficam
    return fora


def _renderizar(url: str, origem: str, rodar=None) -> dict:
    """A página como o navegador a vê ({ok, titulo, texto, links, n_links, erro}); nunca levanta.
    O navegador não passa por buscar(), então o rastro do robots é deixado aqui (§185): são
    exatamente estes os acessos que contrariam o pedido do sítio."""
    import json as _json
    import subprocess as _sub
    rodar = rodar or (lambda cmd: _sub.run(cmd, capture_output=True, text=True, timeout=180, encoding="utf-8"))
    host = url.split("//", 1)[-1].split("/", 1)[0].lower()
    if robots_permite(host, url) is False:
        try:
            registrar_acesso_contra_robots(host, url, origem)
        except Exception:  # noqa: BLE001
            pass
    try:   # a falha diz o que foi: prazo do processo, queda sem saída (com o fim do stderr) ou saída ilegível
        r = rodar(["node", str(RENDERIZADOR), url])
        return _json.loads(r.stdout) if (r.stdout or "").strip() else {"ok": False, "erro": f"renderizador caiu sem saída: {(r.stderr or '')[-160:]}"}
    except _sub.TimeoutExpired:
        return {"ok": False, "erro": "renderizador passou de 180 s"}
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "erro": f"saída do renderizador ilegível: {type(e).__name__}"}


def descobrir_renderizado(uf: str, setor: str, url: str, fila: dict, rodar=None) -> list:
    """Canal 2 da descoberta (§185, 23/09/2026): a página como o navegador a vê.

    POR QUE EXISTE. O canal 1 é a API do WordPress, e ela não responde em boa parte dos portais:
    na releitura de 23/09, oito alvos devolveram 404, 410, JSON inválido ou 401. Pior, o portal da
    Defesa Civil do MT é Liferay e diz, em texto, "este site precisa que o seu navegador tenha
    JAVASCRIPT ativo": o conteúdo existe, os links existem, e o cliente HTTP recebe o esqueleto. Foi
    assim que o Planejamento Estratégico 2026 do MT — que anuncia o "inédito Plano Estadual de
    Defesa Civil" e o suporte a 20 PLANCONs municipais — ficou invisível para toda rodada anterior.

    O QUE FAZ: renderiza a página com navegador real (scripts/renderizar_pagina.js, cliente
    identificado), preserva o HTML renderizado como evidência, e registra na MESMA fila do canal 1
    o texto visível e cada link candidato. O que NÃO faz: decidir que existe plano. As três travas
    do módulo continuam valendo — nada entra no banco, todo item nasce `promovivel: false`, e a
    promoção só pelo juiz automático, com documento oficial (D7)."""
    render = _renderizar(url, "descobrir_planos/renderizado", rodar)
    if not render.get("ok"):
        registrar_lacuna(f"render de {url[:60]}", str(render.get("erro"))[:120],
                         canal="descoberta renderizada", camada=1, uf=uf)
        return []

    hash_pagina = None
    try:
        hash_pagina = preservar_evidencia((render.get("texto") or "").encode("utf-8"), url, "txt",
                                          "descobrir_planos/renderizado")
    except Exception:  # noqa: BLE001 — sem evidência o achado ainda vale como pista, declarada
        pass

    achados = [{"uf": uf, "setor": setor, "url": url, "titulo": render.get("titulo"),
                "data_publicacao": None, "dominio": (url.split("//", 1)[-1].split("/", 1)[0]),
                "canal": "renderizado", "texto_visivel": (render.get("texto") or "")[:4000],
                "hash_evidencia": hash_pagina}]
    candidatos = 0
    for l in render.get("links") or []:
        if candidatos >= MAXIMO_LINKS_POR_PAGINA:
            break
        if link_e_candidato(l.get("href", ""), l.get("texto", "")):
            candidatos += 1
            achados.append({"uf": uf, "setor": setor, "url": l["href"], "titulo": l.get("texto"),
                            "data_publicacao": None, "dominio": (l["href"].split("//", 1)[-1].split("/", 1)[0]),
                            "canal": "renderizado/link", "achado_em": url, "hash_evidencia": None})
    novos = registrar(fila, achados)
    log_busca("descoberta renderizada", 1, [url], "pista" if novos else "consultado sem achado",
              uf=uf, n_resultados=len(novos),
              resultados=f"{render.get('n_links')} link(s) na página; {len(novos)} pista(s) inédita(s)")
    return novos


# ---------------------------------------------------------------------------------------------
# Busca dirigida por município (22/10/2026, HANDOVER_REPOSITORIOS_DE_PLANOS_MUNICIPAIS §1.8).
# Canal "portal da prefeitura" da rodada dirigida pela relação do S2iD (`data/s2id_plancon.json`).
# O endereço é o padrão `<município>.<uf>.gov.br` e só vale se a página SE IDENTIFICA como a prefeitura
# do município (mesma disciplina de `descobrir_dominios.py`): endereço que não responde assim é busca
# não feita, nunca "sem plano". Acha-se por wp-json (PDF anexado) ou pelos links da home em HTML
# estático; site que só monta a página por JavaScript fica "não verificado" (o renderizador grava na
# fila por UF e setor, que não tem município). A pista entra pela porta única e segue ao juiz.
# ---------------------------------------------------------------------------------------------
TERMOS_MUNICIPIO = ("plano de contingência", "defesa civil")
LIMITE_PDF_POR_MUNICIPIO = 3
RECUSAS_DE_FONTE = (401, 403, 429, 451)
RESULTADO_DA_RODADA = "s2id_busca_dirigida.json"
PAUSA_POR_DOMINIO = 2.0
WORKERS_MUNICIPAIS = 8
"""Municípios em paralelo (22/10/2026, regime de prioridade §6.2). Cada município é outro domínio:
o que se serializa é o pedido ao MESMO host, por `_pedido_ao_host`. A política de acesso não muda."""

_HOSTS = {}                      # host -> [trava do host, instante do último pedido (monotonic)]
_HOSTS_LOCK = threading.Lock()


@contextlib.contextmanager
def _pedido_ao_host(host: str, dormir=None):
    """Um pedido por vez ao mesmo host, com PAUSA_POR_DOMINIO entre dois (§11). Hosts diferentes
    andam em paralelo. O instante conta a partir do FIM do pedido, como antes."""
    with _HOSTS_LOCK:
        par = _HOSTS.setdefault(host, [threading.Lock(), 0.0])
    with par[0]:
        falta = PAUSA_POR_DOMINIO - (time.monotonic() - par[1])
        if falta > 0:
            (dormir or time.sleep)(falta)
        try:
            yield
        finally:
            par[1] = time.monotonic()


RECUSAS_DO_BRASIL = set()   # hosts que recusaram também à ponte no Brasil (lotes de `ponte_brasil.json`)
INICIO_DO_CICLO = "2026-06-29"   # Boletim nº 1: cópia arquivada do site só vale como consulta se for do ciclo
CANDIDATOS_V = 8   # 03/12/2026: render de toda home, busca fora de .gov.br, recusa do Brasil (7 = 12/11/2026: + cópia arquivada quando o site recusa ou não responde (6 = sítio do GDF para Brasília, 10/11; 5 = `http` e home SPA pelo render, 07/11; 4 = Wikidata P856, render e busca 1b, 05/11))

_SPARQL = ("SELECT ?c ?u WHERE { ?m wdt:P1585 ?c ; wdt:P856 ?u . }")
_REDES = ("facebook.", "instagram.", "twitter.", "x.com", "youtube.", "wikipedia.", "linktr.ee")


def enderecos_oficiais(buscar=None) -> dict:
    """{código IBGE (7): endereço} do cadastro público (Wikidata, propriedades P1585 e P856), numa só
    consulta. É candidato, não prova: `identifica_prefeitura` decide. Falha vira lacuna declarada e {}."""
    try:
        url = "https://query.wikidata.org/sparql?format=json&query=" + urllib.parse.quote(_SPARQL)
        linhas = json.loads((buscar or buscar_uma_vez)(url, timeout=60))["results"]["bindings"]
    except Exception as e:  # noqa: BLE001
        registrar_lacuna("endereços oficiais (Wikidata)", str(e)[:120], canal="portal da prefeitura", camada=1)
        return {}
    achados = {}
    for l in linhas:
        host = urllib.parse.urlparse(l["u"]["value"]).netloc.lower()
        if host and not any(r in host for r in _REDES):
            achados.setdefault(str(l["c"]["value"]).zfill(7), host)
    return achados


_UFS = frozenset("ac al ap am ba ce df es go ma mt ms mg pa pb pr pe pi rj rn rs ro rr sc sp se to".split())


def host_admissivel(host: str, uf: str) -> bool:
    """09/11/2026: o endereço do cadastro ou da busca só é candidato a prefeitura de `uf` se não for de outro
    estado (`.rn.gov.br` para município do MS) nem de turismo (`riotur.rio`) ou de tributos (`daminternet.rio.rj.gov.br`). Pura."""
    h = str(host or "").lower()
    m = re.search(r"\.([a-z]{2})\.gov\.br$", h)
    return not (m and m.group(1) in _UFS and m.group(1) != uf.lower()) and not re.search(r"(tur(ismo)?|tribut\w*|daminternet|nfse|fazenda)(\.|-|$)", h.split(".")[0] + ".")


def hosts_por_busca(nome: str, uf: str, busca, ja_tentados=()) -> tuple:
    """(hosts, respondeu): endereços `.gov.br` que a busca aponta para a prefeitura, sem os já tentados.
    `busca(consulta)` é o metabuscador do site. Candidato, não prova: `identifica_prefeitura` decide.
    Falha da busca é `respondeu=False` (tentativa), nunca ausência."""
    try:
        resultados = busca(f"prefeitura de {nome} {uf} site:gov.br").get("results") or []
    except Exception:  # noqa: BLE001 — metabuscador fora do ar
        return [], False
    hosts = []
    for r in resultados:
        h = urllib.parse.urlparse(str(r.get("url") or "")).netloc.lower()
        if ((h.endswith(f".{uf.lower()}.gov.br") or _so_letras(nome) in _so_letras(h)) and h not in hosts and h not in ja_tentados   # 03/12/2026: `.com.br` com o nome do município (62 sem DNS nos padrões)
                and host_admissivel(h, uf) and not any(x in h for x in _REDES)):
            hosts.append(h)
    return hosts[:3], True


def links_por_busca(nome: str, dominio: str, busca) -> list:
    """[(url, titulo)] de plano no próprio domínio da prefeitura, pela consulta `site:<domínio>`. Pura salvo a busca."""
    try:
        resultados = busca(f"site:{dominio} plano de contingência {nome}").get("results") or []
    except Exception:  # noqa: BLE001
        return []
    return [(r["url"], " ".join(str(r.get("title") or "").split())) for r in resultados
            if urllib.parse.urlparse(str(r.get("url") or "")).netloc.lower().removeprefix("www.") == dominio.removeprefix("www.")
            and link_e_candidato(r["url"], str(r.get("title") or ""))][:MAXIMO_LINKS_POR_PAGINA]


def dominios_do_municipio(nome: str, uf: str, oficial: str = None) -> list:
    """Os endereços a tentar, em ordem: o oficial do cadastro, se houver, e os padrão (`CANDIDATOS_V`
    sobe quando a lista muda). Função pura."""
    n, sufixo = _so_letras(nome), f".{uf.lower()}.gov.br"
    ente = ["df.gov.br"] if uf.upper() == "DF" else []   # 10/11/2026: o DF acumula as competências municipais (METODOLOGIA §14): o sítio do GDF é o do ente
    padrao = [n + sufixo, f"www.{n}{sufixo}", f"prefeiturade{n}{sufixo}", f"prefeitura{n}{sufixo}", f"pm{n}{sufixo}"]
    return ente + ([oficial] if oficial and oficial not in padrao + ente and host_admissivel(oficial, uf) else []) + padrao


def nome_da_falha(e: Exception) -> str:
    """O nome curto da falha de rede, para a lacuna declarada (DNS, timeout, TLS, conexão). Pura."""
    t = f"{type(e).__name__}: {e}".lower()
    if "name or service" in t or "nodename" in t or "getaddrinfo" in t or "errno -2" in t:
        return "DNS"
    if "timed out" in t or "timeout" in t:
        return "timeout"
    if "ssl" in t or "certificate" in t or "tls" in t:
        return "TLS"
    if "connection refused" in t or "errno 111" in t:
        return "conexão recusada"
    return type(e).__name__


def identifica_prefeitura(html: str, nome: str) -> bool:
    """A página diz ser a prefeitura do município (nome e a palavra "prefeitura" ou "município"). Pura.

    12/11/2026: entidade HTML (`S&atilde;o`) é texto, não marcação — 261 municípios caíam aqui."""
    import html as _html
    t = " ".join(re.sub(r"[^a-z0-9]+", " ", sem_acento(_html.unescape(re.sub(r"<[^>]+>", " ", str(html or "")[:300000])))).split())
    palavras = re.sub(r"[^a-z0-9]+", " ", sem_acento(nome)).split()
    nome_inteiro = bool(palavras) and re.search(r"\b" + r"\s".join(palavras) + r"\b", t)
    if _so_letras(nome) == "brasilia":   # 10/11/2026: o ente de Brasília é o GDF
        return "governo do distrito federal" in t
    return bool(nome_inteiro) and ("prefeitura" in t or "municipio" in t)


def links_da_pagina(html: str, base: str) -> list:
    """[(href, texto)] dos links candidatos a plano na página, no teto da página. Função pura."""
    achados = []
    for m in re.finditer(r'<a\s[^>]*href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', str(html or ""), re.I | re.S):
        try:
            href = urllib.parse.urljoin(base, m.group(1).strip())
        except ValueError:   # 07/11/2026: href de molde (`//[facebook_entidade]/…`) derrubou o lote 2 do cadastro
            continue
        texto = " ".join(re.sub(r"<[^>]+>", " ", m.group(2)).split())
        if link_e_candidato(href, texto) and href not in [h for h, _ in achados]:
            achados.append((href, texto))
        if len(achados) >= MAXIMO_LINKS_POR_PAGINA:
            break
    return achados


def pistas_do_portal(nome: str, uf: str, ibge: str, dominio: str, itens: list, hoje: str) -> list:
    """Pistas no esquema da porta única, a partir de [(url, titulo, data, hash)]. Função pura."""
    from consultar_querido_diario import STATUS_DA_PISTA
    return [{"documento_oficial_confirmado": None, "promovivel": False,   # trava de campo (R7)
             "municipio": nome, "uf": uf, "ibge": str(ibge).zfill(7), "url": url,
             "titulo": f"Portal da prefeitura de {nome}/{uf} ({dominio}): {titulo}"[:300],
             "trecho": " ".join(str(titulo or "").split())[:500], "data_publicacao": data or None,
             "origem": "descoberta", "hash_evidencia": h, "status": STATUS_DA_PISTA,
             "data": hoje, "registrado_em": hoje}
            for url, titulo, data, h in itens]


def descobrir_no_portal(nome: str, uf: str, ibge: str, hoje: str, oficial: str = None, busca=None) -> dict:
    """Um município, um canal. Devolve {dominio, situacao, pistas}; nunca levanta.

    `situacao`: `recusa_de_fonte` (401/403/429/451 ou muro de robô: respeita-se e registra-se),
    `portal_nao_verificado` (o endereço padrão não respondeu como a prefeitura: tentativa, não
    verificação), `nao_verificado` (a prefeitura respondeu, mas sem API e sem link de plano em HTML
    estático: pode depender de JavaScript) ou `lido` (a API respondeu ou a home trouxe links).
    Uma pausa de PAUSA_POR_DOMINIO s separa os pedidos ao mesmo host (§11)."""
    import urllib.error
    dominio = home = None
    nao_serve = False   # a busca falhou: tentativa, não ausência
    falhas = []         # 07/11/2026: cada endereço que não serviu, com o nome da falha — a lacuna diz por quê
    render = None       # a home que só monta por JavaScript, como o navegador a vê (uma vez por município)

    def ler_home(dominios):
        """(dominio, home): o primeiro endereço que responde como a prefeitura; recusa vai a `recusados`.

        07/11/2026 (697 prioritários parados em `portal_nao_verificado`): tenta `https` e depois `http`
        (prefeitura pequena sem TLS), e a home que não se identifica no HTML estático é renderizada antes
        de ser descartada (SPA). Falha de rede recebe nome em `falhas` em vez de ser engolida.

        09/11/2026: a recusa é do HOST que recusou, ainda não identificado como a prefeitura (83 dos 1.530
        fora de `municipal_completo` pararam no 403 de www.ibge.gov.br, câmara ou bombeiros vindos do
        Wikidata, sem tentar o endereço padrão). Respeita-se: o host e o seu `www.` não são pedidos de novo;
        os outros candidatos seguem, e só sem prefeitura identificada a recusa é o veredito."""
        nonlocal render
        for d in dominios:
            if d.removeprefix("www.") in recusados:
                continue
            corpo = recusa = None
            for esquema in ("https", "http"):
                try:
                    with _pedido_ao_host(d):
                        corpo = buscar_uma_vez(f"{esquema}://{d}/", timeout=15)
                    break
                except urllib.error.HTTPError as e:
                    corpo = pela_ponte(f"{esquema}://{d}/", e, "descobrir_planos")   # 403 visto de fora: a sonda decide
                    if corpo is not None:
                        break
                    if e.code in RECUSAS_DE_FONTE:   # 03/12/2026: o 403 de fora diz se o Brasil confirmou (199 calados)
                        recusa = f"HTTP {e.code}" + {True: ", também do Brasil (ponte)", False: ", de fora; aguarda a ponte"}.get(d.removeprefix("www.") in RECUSAS_DO_BRASIL) * (e.code == 403)
                    else:
                        falhas.append(f"{d}: HTTP {e.code}")
                    break   # resposta do servidor: o outro esquema não muda o veredito
                except MuroDeRobo as e:
                    recusa = f"muro de robô ({e})"
                    break
                except Exception as e:  # noqa: BLE001 — DNS, timeout e TLS: o endereço não serve neste esquema
                    # 18/11/2026: o portal que não conversa com o robô de fora do país se lê pela cópia da ponte no
                    # Brasil; sem cópia, vira pedido a ela (nome que não resolve, recusa e muro nunca).
                    corpo = pela_ponte(f"{esquema}://{d}/", e, "descobrir_planos")
                    if corpo is not None:
                        break
                    falhas.append(f"{esquema}://{d}: {nome_da_falha(e)}")
            if recusa:
                registrar_lacuna(f"portal de {nome}/{uf}", f"recusa {recusa} em {d}", canal="portal da prefeitura", camada=1, uf=uf)
                recusados.setdefault(d.removeprefix("www."), {"dominio": d, "situacao": "recusa_de_fonte", "motivo": recusa, "pistas": []})
            if corpo is None:
                continue
            texto = decodificar_pagina(corpo[:300000])[0]
            if identifica_prefeitura(texto, nome):
                return d, texto
            if render is None:   # 03/12/2026: toda home que responde sem se identificar, não só a que parece SPA (55 paradas)
                with _pedido_ao_host(d):
                    render = _renderizar(f"https://{d}/", "descobrir_planos/portal")
                if render.get("ok") and identifica_prefeitura(render.get("texto"), nome):
                    return d, ""   # sem HTML estático: os links vêm do render, abaixo
                render = None
            falhas.append(f"{d}: respondeu, mas não se identifica como a prefeitura de {nome}")
        return None, None

    recusados = {}      # 09/11/2026: host (sem `www.`) que recusou -> o veredito; nunca pedido de novo
    tentados = dominios_do_municipio(nome, uf, oficial)
    dominio, home = ler_home(tentados)
    if not dominio and busca:   # rota 1b: o endereço que a busca aponta só vale se a home se identificar
        achados, ok = hosts_por_busca(nome, uf, busca, tentados)
        nao_serve = not ok
        dominio, home = ler_home(achados)
    if not dominio:   # 12/11/2026 (editoria): antes de desistir, a cópia pública do site no Internet Archive
        for d in (list(recusados) + tentados)[:2]:
            with _pedido_ao_host("web.archive.org"):
                corpo, captura = copia_arquivada(f"https://{d}/", buscar_uma_vez)
            texto = decodificar_pagina(corpo[:300000])[0] if corpo else ""
            if identifica_prefeitura(texto, nome):   # o site não é pedido de novo: os links saem da cópia
                no_ciclo = captura >= INICIO_DO_CICLO   # 03/12/2026: a cópia antiga não apaga a recusa nem a falha do site vivo
                itens = [(h, t, None, None) for h, t in links_da_pagina(texto, f"https://{d}/")]
                veredito = {} if no_ciclo or not recusados else next(iter(recusados.values()))
                return {"situacao": "lido" if no_ciclo else "portal_nao_verificado", **veredito, "dominio": d,
                        "pistas": pistas_do_portal(nome, uf, ibge, d, itens, hoje), "motivo": "; ".join(
                            [veredito.get("motivo") or ""] * bool(veredito) + [f"cópia arquivada de {captura}" + ("" if no_ciclo else ", anterior ao ciclo")] + falhas * (not no_ciclo))[:400]}
    if not dominio and recusados:
        return next(iter(recusados.values()))
    if not dominio:
        return {"dominio": None, "situacao": "portal_nao_verificado", "pistas": [],
                "motivo": "a busca não respondeu" if nao_serve else "; ".join(falhas)[:400] or None}
    itens, vistos, respondeu = [], set(), False
    for termo in TERMOS_MUNICIPIO:
        with _pedido_ao_host(dominio):
            achados, ok = consultar_wp_json(dominio, termo)
        respondeu = respondeu or ok
        for a in achados:
            if a["url"] in vistos or len(vistos) >= LIMITE_PDF_POR_MUNICIPIO:
                continue
            vistos.add(a["url"])
            h = None
            try:   # uma tentativa: 401/403/429/451 no PDF não se repete
                with _pedido_ao_host(urllib.parse.urlparse(a["url"]).netloc.lower()):
                    h = preservar_evidencia(buscar_uma_vez(a["url"], timeout=40), a["url"], "pdf", "descobrir_planos")
            except Exception:  # noqa: BLE001 — sem a cópia a pista vale, declarada sem hash
                pass
            itens.append((a["url"], a["titulo"], (a["data_publicacao"] or "")[:10], h))
    for href, texto in links_da_pagina(home, f"https://{dominio}/"):
        if href not in vistos:
            vistos.add(href)
            itens.append((href, texto, None, None))
    # 07/11/2026 (415 prioritários em `nao_verificado` sem motivo): cada porta que não serviu é nomeada.
    etapas = [] if respondeu else ["sem API", f"{len(itens)} link(s) candidato(s) no HTML"]
    if not (respondeu or itens):   # a home só monta por JavaScript: a página como o navegador a vê
        if render is None:
            with _pedido_ao_host(dominio):
                render = _renderizar(f"https://{dominio}/", "descobrir_planos/portal")
        for l in (render.get("links") or []) if render.get("ok") else []:
            if l["href"] not in vistos and link_e_candidato(l.get("href", ""), l.get("texto", "")) and len(vistos) < MAXIMO_LINKS_POR_PAGINA:
                vistos.add(l["href"])
                itens.append((l["href"], l.get("texto"), None, None))
        respondeu = bool(render.get("ok"))
        etapas.append("render: " + (f"{len(render.get('links') or [])} link(s)" if respondeu else str(render.get("erro") or "sem resposta")[:80]))
    if not (respondeu or itens) and busca:   # rota 1b: a prefeitura sem link em HTML estático, pela busca no domínio
        for url, titulo in links_por_busca(nome, dominio, busca):
            if url not in vistos and len(vistos) < MAXIMO_LINKS_POR_PAGINA:
                vistos.add(url)
                itens.append((url, titulo, None, None))
        etapas.append(f"busca no domínio: {len(itens)} link(s)")
    situacao = "lido" if (respondeu or itens) else "nao_verificado"
    return {"dominio": dominio, "situacao": situacao, "pistas": pistas_do_portal(nome, uf, ibge, dominio, itens, hoje),
            **({} if situacao == "lido" else {"motivo": "; ".join(etapas)})}


def registrar_consulta_do_sitio(nome: str, uf: str, ibge: str, r: dict) -> None:
    """Uma linha do log por município (canal `site_municipal`, município e UF estruturados): é o que o
    `niveis_do_log` (recalcular_mare.py, §25) conta como a consulta do sítio da prefeitura. Só `lido` é consulta
    feita (a home se identificou como a prefeitura e foi lida); endereço que não respondeu como a prefeitura,
    recusa e a prefeitura sem API nem link em HTML estático ficam `erro`/sem nível, nunca ausência afirmada."""
    sit = r["situacao"]
    if sit == "lido":
        decisao = "pista" if r["pistas"] else "consultado sem achado"
    else:
        decisao = "erro"
    log_busca("site_municipal", 3, [r.get("dominio") or "dominio padrao"], decisao, uf=uf, municipio=nome, ibge=ibge,
              n_resultados=len(r["pistas"]), resultados=f"{sit}: {r.get('motivo') or ''}"[:200])


PARADOS = ("portal_nao_verificado", "nao_verificado")   # tentativa sem leitura: nunca ausência, nunca recusa


def _lista_de_endereco_mudou(v: dict, refazer_parados: bool = False, hosts_da_ponte=frozenset()) -> bool:
    """O município sem portal achado ou sem página lida hoje, com a lista de antes de `CANDIDATOS_V`: refaz-se
    no mesmo dia (só esse caso; o que foi lido ou recusado não se repete). Com `refazer_parados`, todo parado
    de hoje se refaz (07/11/2026: a válvula que mede o canal renderizado depois do #1599). Função pura.

    27/11/2026: o 403 visto de fora só é recusa depois da sonda da ponte. Se a ponte trouxe do Brasil a página
    do domínio depois da leitura que o registrou (`ponte_vista` falso), a leitura se refaz uma vez, pela cópia;
    a próxima já nasce com `ponte_vista` e não se repete. Recusa confirmada do Brasil nunca vira cópia."""
    mudou = v.get("candidatos") != CANDIDATOS_V   # 12/11/2026: a recusa também se refaz quando há alternativa nova
    recusa = v.get("situacao") == "recusa_de_fonte"
    de_fora = (recusa and str(v.get("motivo") or "").startswith("HTTP 403") and not v.get("ponte_vista")
               and (v.get("dominio") or "").removeprefix("www.") in hosts_da_ponte)
    return (v.get("situacao") in PARADOS and (refazer_parados or mudou)) or (recusa and mudou) or de_fora


def hosts_com_copia_da_ponte() -> frozenset:
    """Os hosts (sem `www.`) com cópia trazida pela ponte no Brasil (`data/ponte_brasil.json`); de quebra, os que ela viu recusar."""
    doc = ler(PONTE, {}) or {}
    RECUSAS_DO_BRASIL.update(h.removeprefix("www.") for lote in (doc.get("lotes") or {}).values() for h in lote.get("recusas") or [])
    return frozenset((urllib.parse.urlsplit(u).hostname or "").removeprefix("www.") for u in doc.get("copias") or {})


def fatia(fila: list, k: int, n: int) -> list:
    """A fatia `k` de `n` da fila (k de 1 a n), pela posição: lotes paralelos do cadastro inteiro
    (07/11/2026: 3.476 municípios sem o canal do sítio não cabem num run). Função pura."""
    return fila[k - 1::n] if 1 <= k <= n else fila


def ordem_da_bateria(codigos: list, por_cod: dict, niveis: dict, pop: dict) -> list:
    """09/11/2026: quem ainda não é `municipal_completo` vem antes (o sítio é o canal que falta aos 1.530); dentro
    de cada grupo, capitais e depois população, por `ordem_de_busca` (a mesma ordem, sem cópia). Função pura."""
    from coletar_planos_arboviroses import ordem_de_busca
    ref = [{**por_cod[c], "codigo_ibge": int(c)} for c in codigos if c in por_cod]
    rank = {i: n for n, (i, _, _) in enumerate(ordem_de_busca(ref, pop, {}))}
    return sorted(codigos, key=lambda c: (niveis.get(c) == "municipal_completo", rank.get(c, len(rank))))


ESPERA_NO_PRAZO = 20   # segundos; abaixo dos 60 s de cortesia do invólucro (`saude_pipeline`), com folga para gravar


def rodar_municipios(caminho: str, limite: int = None, busca=None, refazer_parados: bool = False,
                     fatia_k_n: tuple = (1, 1)) -> int:
    """A fila da relação do S2iD pelo portal da prefeitura. Retomável no mesmo dia; o prazo do elo
    (`prazo=Nmin`) chega como SIGINT e o que foi lido é gravado."""
    from scripts.pistas import gravar_lote
    doc = json.load(open(caminho, encoding="utf-8"))
    por_cod, _ = referencia_ibge()
    hoje = hoje_editorial().isoformat()
    feitos = ler(RESULTADO_DA_RODADA, {"municipios": {}})
    feitos.setdefault("municipios", {})
    # `fila` (códigos), `municipios` (cadastro: municipios_prioritarios.json) ou a lista inteira
    # (municipios_ibge_referencia.json), como em buscar_planos_fontes_abertas
    cadastro = doc if isinstance(doc, list) else doc.get("municipios", [])
    niveis = ler("verificacao_municipal.json", [])
    niveis = {str(v["ibge"]).zfill(7): v["nivel_verificacao"] for v in niveis} if isinstance(niveis, list) else {}
    ponte = hosts_com_copia_da_ponte()
    fila = [c for c in fatia(ordem_da_bateria(doc.get("fila") if isinstance(doc, dict) and doc.get("fila")
                                              else [str(m["codigo_ibge"]).zfill(7) for m in cadastro],
                                              por_cod, niveis, ler("populacao_censo2022.json", {}) or {}), *fatia_k_n)
            if c in por_cod and (feitos["municipios"].get(c, {}).get("consultado_em") != hoje
                                 or _lista_de_endereco_mudou(feitos["municipios"][c], refazer_parados, ponte))]
    pistas, lidos, gravados = [], 0, set()
    todo = fila[:limite] if limite else fila
    oficiais = enderecos_oficiais() if todo else {}

    def _registrar(cod, r):   # na thread principal: uma escrita por vez, sem perder linha
        nonlocal lidos
        pistas.extend(r["pistas"])
        antes = feitos["municipios"].get(cod, {})
        if r["situacao"] in PARADOS and antes.get("situacao") == "lido":   # 11/11/2026: timeout do runner não apaga o lido (S14: 6 capitais regrediram)
            antes["ultima_tentativa"] = {"consultado_em": hoje, "situacao": r["situacao"], "motivo": r.get("motivo")}
        else:
            feitos["municipios"][cod] = {"consultado_em": hoje, "dominio": r["dominio"], "situacao": r["situacao"],
                                         "motivo": r.get("motivo"), "pistas": len(r["pistas"]),
                                         "candidatos": CANDIDATOS_V,
                                         "ponte_vista": (r["dominio"] or "").removeprefix("www.") in ponte}
        gravados.add(cod)
        lidos += 1
        registrar_consulta_do_sitio(por_cod[cod]["nome"], por_cod[cod]["uf"], cod, r)

    def _um(c):   # defeito num município é registro dele, nunca a queda do lote (07/11/2026, lote 2 do cadastro)
        try:
            return descobrir_no_portal(por_cod[c]["nome"], por_cod[c]["uf"], c, hoje, oficiais.get(c), busca)
        except Exception as e:  # noqa: BLE001
            return {"dominio": None, "situacao": "nao_verificado", "pistas": [],
                    "motivo": f"defeito do coletor: {type(e).__name__}: {str(e)[:120]}"}

    pool = ThreadPoolExecutor(max_workers=WORKERS_MUNICIPAIS)
    futuros = {pool.submit(_um, c): c for c in todo}
    try:
        for f in as_completed(futuros):
            _registrar(futuros[f], f.result())
    except KeyboardInterrupt:
        # Prazo: o invólucro dá 60 s entre o SIGINT e o SIGKILL. Os que não começaram ficam para depois; os em
        # curso têm ESPERA_NO_PRAZO s e o resto é refeito no dia seguinte. 26/11/2026: esperar todos os em curso
        # (portal com render) passou dos 60 s, o SIGKILL chegou antes da gravação e 157 min de leitura se perderam.
        print("[prazo] interrompido; gravando o que foi lido.", flush=True)
        for f in futuros:
            f.cancel()
        _esperar(futuros, timeout=ESPERA_NO_PRAZO)
        for f, cod in futuros.items():
            if f.done() and not f.cancelled() and cod not in gravados and f.exception() is None:
                _registrar(cod, f.result())
    finally:
        pool.shutdown(wait=False, cancel_futures=True)
    balanco = gravar_lote(pistas, origem="descoberta")
    feitos["gerado_em"] = hoje
    gravar(RESULTADO_DA_RODADA, feitos)
    por_situacao = {}
    for v in feitos["municipios"].values():
        sit = v.get("situacao") or "sem_situacao"
        por_situacao[sit] = por_situacao.get(sit, 0) + 1
    decisao = "pista" if pistas else "consultado sem achado" if por_situacao.get("lido") else "acesso"
    log_busca("descobrir_planos", 3, [caminho], decisao,
              n_resultados=len(pistas),
              resultados=f"{lidos} município(s) pelo portal da prefeitura; {por_situacao}; "
                         f"fila: {balanco.get('gravadas')} gravada(s), {balanco.get('recusadas')} recusada(s)")
    print(f"Portal da prefeitura: {lidos} município(s); {por_situacao}; porta única: "
          f"{balanco.get('gravadas')} gravada(s), {balanco.get('recusadas')} recusada(s) {balanco.get('motivos') or ''}")
    return 0


def main() -> int:
    if "--autoteste" in sys.argv:
        return autoteste()

    limite = 10
    if "--limite" in sys.argv:
        limite = int(sys.argv[sys.argv.index("--limite") + 1])
    if "--municipios" in sys.argv:   # busca dirigida pela relação do S2iD, canal do portal da prefeitura
        from buscar_planos_fontes_abertas import buscar_web   # o mesmo metabuscador e ritmo da busca web
        import subprocess   # 03/12/2026: rota ausente no executor não vira falha do site (130 "render: sem resposta", 63 "a busca não respondeu")
        sem = [n for n, ok in (("Node + Playwright (precisa_node)", subprocess.run(["node", "-e", "require('playwright')"], cwd=RAIZ, capture_output=True).returncode == 0),
                               ("metabuscador (precisa_searxng)", hosts_por_busca("Brasília", "DF", buscar_web)[1])) if not ok]
        if sem:
            raise SystemExit("✗ rota ausente no executor, nada foi lido: " + ", ".join(sem))
        return rodar_municipios(sys.argv[sys.argv.index("--municipios") + 1],
                                int(sys.argv[sys.argv.index("--limite") + 1]) if "--limite" in sys.argv else None,
                                buscar_web,   # 03/12/2026: a busca é rota do portal, não opção (`--busca-dominio` não muda nada)
                                "--refazer-parados" in sys.argv,
                                tuple(int(x) for x in sys.argv[sys.argv.index("--fatia") + 1].split("/")) if "--fatia" in sys.argv else (1, 1))
    setores = ["saude", "defesa_civil"]
    if "--setor" in sys.argv:
        setores = [sys.argv[sys.argv.index("--setor") + 1]]
    # §185: alvo por UF. A releitura das fontes que o §182 mostrou falsamente suspensas precisa
    # bater em quatro UFs específicas, não na lista inteira em ordem alfabética.
    ufs = UFS
    if "--uf" in sys.argv:
        ufs = [u.strip().upper() for u in sys.argv[sys.argv.index("--uf") + 1].split(",") if u.strip()]

    fila = carregar_fila()
    # §185: canal renderizado, dirigido a uma página. Exige --uf e --setor, porque a pista nasce
    # atribuída a um alvo — pista sem UF não serve para nada a jusante.
    if "--limpar-ruido" in sys.argv:
        fora = purgar_ruido_renderizado(fila)
        sincronizar_pistas("pistas_descobertas.json", fila, origem="descoberta", ler_fn=ler, gravar_fn=gravar)
        print(f"{len(fora)} link(s) do canal renderizado saíram da fila pelo filtro do §186:")
        for i in fora[:20]:
            print(f"  − [{i['uf']}/{i['setor']}] {str(i.get('titulo'))[:46]:46s} {i['url'][:70]}")
        if len(fora) > 20:
            print(f"  … e mais {len(fora) - 20}")
        print(f"fila fica com {len(fila['itens'])} item(ns).")
        return 0
    if "--renderizar" in sys.argv:
        url = sys.argv[sys.argv.index("--renderizar") + 1]
        if "--uf" not in sys.argv or "--setor" not in sys.argv:
            print("--renderizar exige --uf e --setor"); return 1
        uf = sys.argv[sys.argv.index("--uf") + 1].upper()
        setor = sys.argv[sys.argv.index("--setor") + 1]
        novos = descobrir_renderizado(uf, setor, url, fila)
        sincronizar_pistas("pistas_descobertas.json", fila, origem="descoberta", ler_fn=ler, gravar_fn=gravar)
        print(f"Canal renderizado: {len(novos)} pista(s) inédita(s) de {url}")
        for n in novos:
            print(f"  · [{n['uf']}/{n['setor']}] {str(n.get('titulo'))[:70]} — {n['url'][:80]}")
        print("  → NENHUMA é promovível — trava absoluta (R7).")
        return 0
    alvos = [(uf, setor) for setor in setores for uf in ufs]
    total_novos = consultas = responderam = 0
    try:
        for uf, setor in fatia_da_noite(alvos, limite, int(time.time() // 86400)):
            novos, respondeu = descobrir(uf, setor, fila)
            consultas += 1
            responderam += respondeu
            total_novos += len(novos)
    except KeyboardInterrupt:
        # Prazo próprio do comando (`prazo=Nmin` no elo, saude_pipeline): o SIGINT chega aqui, e o
        # que já foi achado é gravado em vez de perdido (salvamento parcial, item 3 de 16/10).
        print(f"[prazo] interrompido depois de {consultas} alvo(s); gravando o que foi achado.")

    sincronizar_pistas("pistas_descobertas.json", fila, origem="descoberta", ler_fn=ler, gravar_fn=gravar)
    # Item B do handover da auditoria do funil (27/09/2026): a rodada conta por etapa, para que
    # "está encontrando?" se responda sem abrir o código. Contagem não decide nada.
    # Defeito 3 da auditoria: este coletor está agendado 4x ao dia e tinha UMA execução em todo o
    # log_buscas.json — rodava e não registrava o que fazia, o que o tornava invisível ao
    # instrumento pelo qual se responde "está encontrando?".
    funil.registrar("descobrir_planos", alvos_consultados=consultas, alvos_verificados=responderam,
                    achados_novos=total_novos,
                    fila_acumulada=len(fila["itens"]))
    log_busca("descobrir_planos", 3, [f"{len(setores)} setor(es)"],
              "pista" if total_novos else "consultado sem achado",
              n_resultados=total_novos,
              resultados=f"{consultas} alvo(s) consultado(s), {responderam} com resposta da API; "
                         f"{total_novos} achado(s) inédito(s); "
                         f"fila com {len(fila['itens'])} item(ns)")
    print(f"Descoberta via wp-json: {consultas} alvo(s) consultado(s), {responderam} verificado(s) "
          f"— a API respondeu ({'/'.join(setores)}).")
    if total_novos:
        print(f"[ACHADOS NOVOS] {total_novos} para o juiz automático (status pendente_confirmacao_documento):")
        for p in fila["itens"][-total_novos:]:
            print(f"  · [{p['uf']}/{p['setor']}] {p['titulo'][:80] or p['url']}")
        print("  → NENHUM foi confirmado nem é promovível — trava absoluta. Ver data/pistas_descobertas.json.")
    else:
        print(f"Nenhum achado inédito (fila com {len(fila['itens'])} itens acumulados).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
