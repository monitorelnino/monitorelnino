#!/usr/bin/env python3
"""
seguir_pistas.py — o seguidor do Buscador 2 (26/10/2026)
========================================================
Substitui o seguidor de 22/09/2026 (§159), que só seguia notícia A/B por três rotas e deixava na fila
o resto: link do Google News nunca aberto, página inicial no lugar do documento, domínio de empresa,
o município errado. As regras vivem em `buscador2.py`; aqui elas são aplicadas à fila que já existe.

Para cada pista a seguir (B6: nível A primeiro, depois domínio de prefeitura com termo de plano):
  · rótulo de setor no campo município → fecha (B1);
  · redirecionador → abre; resolvido, a URL final entra como pista nova pela porta; não resolvido,
    fecha com "redirecionamento não resolvido" (B2);
  · fora da entrada (empresa, rede social, outro ente, outra UF) → fecha com o motivo (B3, B8);
  · página oficial que não é documento → um nível no mesmo domínio (B4), mapa do site quando
    ilegível (B9), `site:` + plano citado quando é notícia oficial sem link (B7);
  · notícia de veículo (rota) → os links que ela dá para o domínio oficial do ente; Querido Diário
    quando o município tem diário indexado.
E o documento oficial com termo de plano que o juiz não conseguiu ler (`inacessivel_persistente`)
volta à fila noutra noite, até três vezes (B5, B10).

Nada aqui julga, pontua ou apaga: a pista fechada continua no arquivo com o status anterior e o
motivo, e a recusa fica contada em `data/pistas_rejeitadas.json`. Pista nova só pela porta
(`scripts/pistas.gravar_lote`); o estado das pistas existentes, por `scripts/pistas.sincronizar`.

USO   python3 seguir_pistas.py [--limite 60] [--refazer-dias 7]
      python3 seguir_pistas.py --restante          # o que sobrou para a rodada seguinte (sem rede)
      python3 seguir_pistas.py --reprocessar --limite 2000   # a fila antiga, em lote da válvula
      python3 seguir_pistas.py --arquivo --limite 2000       # os links do Google News arquivados (B2)
      python3 seguir_pistas.py --autoteste
"""
import argparse, collections, datetime, json, re, sys, urllib.parse
import buscador2 as b2
from coletores_base import ler, gravar, rodar_autoteste, hoje_editorial
from scripts.pistas import id_da_pista

STATUS_PENDENTE = "pista — na fila, aguardando busca dirigida e juiz"
PREFIXO_FECHADA = "fechada — Buscador 2: "
TERMOS_QD = '"plano de contingência" OR plancon OR "plano municipal de proteção e defesa civil"'
QD_DESDE = "2025-10-01"
MAX_POR_ROTA = 4
BLOCO = 200   # URLs abertas entre duas gravações




def _url(p):
    return str(p.get("url_final") or p.get("url") or "")


def _data(s):
    try:
        return datetime.datetime.strptime(s, "%d/%m/%Y").date()
    except (TypeError, ValueError):
        return None


def candidatos_qd(pista, consultar):
    """Edições do Querido Diário do código IBGE da pista com os termos do plano (rota da notícia)."""
    params = urllib.parse.urlencode({"territory_ids": pista.get("ibge"), "querystring": TERMOS_QD,
                                     "published_since": QD_DESDE, "excerpt_size": 500,
                                     "number_of_excerpts": 1, "size": MAX_POR_ROTA})
    d = json.loads(consultar(params).decode("utf-8", "replace"))
    return [(g["url"], " ".join(((g.get("excerpts") or [""])[0]).split())[:600])
            for g in d.get("gazettes", [])[:MAX_POR_ROTA] if g.get("url") and g.get("excerpts")]


def e_rota(p) -> bool:
    return (str(p.get("status") or "").startswith("rota") or p.get("entrada") == "rota"
            or p.get("origem") == "imprensa")


RECUSAS_DA_PAGINA = ("MuroDeRobo", "HTTPError 401", "HTTPError 403", "HTTPError 429", "HTTPError 451")
PAGINAS_AUSENTES = (404, 410)   # página que não existe mais: lacuna datada, não falha de rede (26/10 → 02/12: laço noturno)


def classe_sem_via(falhas, lacuna="") -> str:
    """Por que a rodada não achou via para a pista. Função pura. 22/11/2026: o resumo juntava em
    "falha" a recusa da fonte (403, muro de robô), a queda de rede e a página lida sem candidato —
    1.223 pistas com via vazia, das quais 828 com falha registrada e 613 de recusa ou queda."""
    if lacuna:
        return "sem_legibilidade"
    if any(r in str(f) for f in falhas or [] for r in RECUSAS_DA_PAGINA):
        return "recusa_da_fonte"
    if falhas:
        return "falha_de_rede"
    return "sem_candidato"


def a_retentar(p: dict, d_hoje) -> bool:
    """A página que o seguidor não conseguiu abrir volta a ser aberta? Função pura. 15/11/2026: a falha
    ficava para sempre depois da janela de sete dias (1.284 de 3.266 páginas seguidas; em Mesquita/RJ a
    matéria da prefeitura que linka o plano falhou uma vez em 26/10 e nunca mais foi aberta). Recusa da
    fonte (muro de robô, 401, 403, 429, 451) não se retenta; o resto, até três vezes, em 1, 3 e 7 dias."""
    s = p.get("seguimento") or {}
    falhas = [f for f in s.get("falhas") or [] if str(f).startswith("pagina:")]
    if not falhas or any(r in str(f) for f in falhas for r in RECUSAS_DA_PAGINA):
        return False
    proxima = b2.proxima_tentativa(int(s.get("tentativas") or 1), _data(s.get("data")) or d_hoje)
    return bool(proxima) and proxima <= d_hoje


def falha_de_rede(p: dict) -> bool:
    """A última busca desta pista caiu na rede (queda ou tempo esgotado, sem recusa da fonte)? Função pura.

    25/11/2026: `seguir()` marca `buscador2_em` ao abrir a pista, antes de saber o resultado. Uma queda
    de rede contava como "vista", e o reprocessamento não a pegava de volta quando a rede voltasse: 191
    pistas de rj.gov.br, saude.mt.gov.br e paineldoclima.am.gov.br no lote 3. Só a busca que terminou
    (com ou sem achado) conta como vista; a que caiu continua elegível ao reprocessamento."""
    s = p.get("seguimento") or {}
    return classe_sem_via(s.get("falhas") or [], s.get("lacuna", "")) == "falha_de_rede"


PREFIXO_B2_SEM_RESOLVER = PREFIXO_FECHADA + "redirecionamento não resolvido"
TETO_BUSCAS_VEICULO = 300   # por rodada: a cota do metabuscador é o limite, não a fila (handover B2)


def titulo_de(p: dict, titulos_arquivados=None) -> str:
    """O título da pista, ou o que o arquivo da limpeza (26/10) guardou para ela. Pura.

    `compactar` (triagem de 19/10) tirou `titulo` e `trecho` das pistas encerradas: 1.863 links do
    Google News fechados pelo B2 chegaram sem título, e sem ele a busca no veículo não tem o que
    procurar. O título fica no arquivo da limpeza; a fila nova já o guarda (limpar_fila_de_pistas)."""
    return " ".join(str(p.get("titulo") or (titulos_arquivados or {}).get(p.get("id")) or "").split())


def e_b2_sem_busca(p: dict, titulos_arquivados=None) -> bool:
    """Link do Google News que o B2 fechou sem resolver, com veículo e título, e que a busca no veículo
    ainda não tentou. Função pura. É o que a reprocessamento reabre (B2, 23/11/2026)."""
    return (str(p.get("status") or "").startswith(PREFIXO_B2_SEM_RESOLVER) and not p.get("busca_veiculo_em")
            and bool(p.get("veiculo_dominio")) and bool(titulo_de(p, titulos_arquivados)))


def decidida_pelo_juiz(p: dict) -> bool:
    """Pista que o juiz já julgou (recusada ou promovida). Pura."""
    return str(p.get("status") or "").startswith(("pista — recusada pelo juiz", "promovida"))


def sem_titulo(pistas, titulos_arquivados=None) -> list:
    """Tranche do reprocessamento sem busca no veículo (decisão da A1, 30/11): só as pistas sem título,
    porque a busca no veículo precisa do título; e só as que o juiz ainda não julgou (decisão da editoria,
    01/12: as decisões sem documento ficam fora desta rodada; sem isso a tranche relia 1.629 já julgadas).
    Função pura."""
    return [p for p in pistas if not titulo_de(p, titulos_arquivados) and not decidida_pelo_juiz(p)]


def da_tranche(fila: dict, ligada: bool, titulos_arquivados=None) -> dict:
    """Filtro da tranche aplicado a cada bloco. O loop relê a fila do disco depois do primeiro bloco; sem
    este filtro ali, os blocos seguintes voltavam a pistas com título e faziam busca no veículo (30/11)."""
    return {"pistas": sem_titulo(fila["pistas"], titulos_arquivados)} if ligada else fila


BUSCA_CEGA_ATE = "2026-11-24"   # buscas no veículo gravadas até esta data usaram o dict do SearXNG (bug de 24/11): zero resultado


def reabrir_buscas_cegas(fila: dict, hoje_iso: str, titulos_arquivados=None) -> int:
    """Reabre a B2 fechada por uma busca no veículo que o bug de 24/11 fez vazia. Pura sobre a fila.

    1.684 pistas (run 45305563320, 24/11) foram fechadas como "redirecionamento não resolvido" depois de
    uma busca que nunca leu resultado. Voltam a pendente, com o título do arquivo, e a marca da busca sai
    (vazia, para a fila gravar o apagamento). Idempotente: a busca nova grava outra data, que não entra.
    `sincronizar` mescla campo a campo, por isso o apagamento é "" e não remoção."""
    n = 0
    for p in fila.get("pistas") or []:
        bv = str(p.get("busca_veiculo_em") or "")[:10]
        if (str(p.get("status") or "").startswith(PREFIXO_B2_SEM_RESOLVER) and bv and bv <= BUSCA_CEGA_ATE
                and titulo_de(p, titulos_arquivados)):
            p["status_anterior"] = p.get("status")
            p["status"] = STATUS_PENDENTE
            p["busca_veiculo_em"] = ""
            p["tentativas_busca_veiculo"] = []
            p["buscador2_em"] = ""
            p["reaberta_em"] = hoje_iso
            n += 1
    return n


def a_seguir(p: dict, d_hoje, refazer_dias: int = 7, reprocessar: bool = False, titulos_arquivados=None) -> bool:
    """A pista entra nesta rodada do seguidor? Um critério só para `seguir()` e `restantes()`. Pura.

    Na noite, só o que chegou na janela de `refazer_dias` (a fila antiga é do reprocessamento, que
    corre pela válvula em lotes): sem isso o restante da noite seria a fila inteira, e a reserva
    redispararia o elo até as 08:00. No reprocessamento, toda pista que o Buscador 2 ainda não viu."""
    if reprocessar and e_b2_sem_busca(p, titulos_arquivados):
        return True
    if p.get("retentar_busca_veiculo_em") and str(p["retentar_busca_veiculo_em"])[:10] <= d_hoje.isoformat() \
            and str(p.get("status") or "").startswith("pista"):
        return True
    status = str(p.get("status") or "")
    if not (status.startswith(("pista", "pendente_confirmacao_documento")) or e_rota(p)) \
            or "inacessivel_persistente" in status:
        return False
    if a_retentar(p, d_hoje):
        return True
    if reprocessar:
        if p.get("buscador2_em") and not falha_de_rede(p):   # vista = a busca terminou, não caiu na rede
            return False
    elif str(p.get("registrado_em") or "9999")[:10] < (d_hoje - datetime.timedelta(days=refazer_dias)).isoformat():
        return False   # sem data de registro (pendência do descobrir_planos) = nunca vista: entra
    if str(p.get("origem_do_coletor") or p.get("origem") or "").startswith(("seguimento", "buscador2")):
        return False   # filho do seguidor: um nível só (B4)
    url = _url(p)
    if b2.e_documento(url) and not b2.eh_redirecionador(url) and not e_rota(p):
        return not b2.classe_da_pista(p)[0]   # documento: o juiz lê; só se segue para fechar o que está fora
    s = p.get("seguimento") or {}
    visto = _data(s.get("data"))
    if visto and (d_hoje - visto).days < refazer_dias and not s.get("falhas"):
        return False
    return True


def retentar(p: dict, d_hoje) -> bool:
    """Documento oficial com termo de plano que o juiz não leu volta à fila? (B5, B10) Pura."""
    if "inacessivel_persistente" not in str(p.get("status") or "") or not b2.volta_a_fila(p):
        return False
    feitas = p.get("retentativas_buscador2") or []
    if len(feitas) >= b2.TENTATIVAS_DO_BUSCADOR:
        return False
    devida = p.get("retentar_buscador2_em")
    return not devida or devida <= d_hoje.isoformat()


def restantes(fila: dict, hoje: str, refazer_dias: int = 7) -> int:
    """O que sobrou para a rodada seguinte: pistas a seguir que a noite ainda não tocou. Maior que zero,
    o elo grava `.parcial` e a reserva o redispara (fila reentrante). Quem já foi seguido hoje não conta."""
    d_hoje = datetime.datetime.strptime(hoje, "%d/%m/%Y").date()
    return sum(1 for p in fila.get("pistas") or []   # a retentativa não segura a noite: entra quando sobra orçamento
               if a_seguir(p, d_hoje, refazer_dias) and not a_retentar(p, d_hoje)
               and p.get("buscador2_em") != d_hoje.isoformat())


def seguir(fila, hoje, abrir=None, abrir_final=None, consultar_qd_=None, buscar_web_=None,
           cobertura_qd=frozenset(), limite=60, refazer_dias=7, reprocessar=False, parar=None,
           titulos_arquivados=None, contador_buscas=None, ja_tentadas=frozenset()):
    """Segue as pistas na ordem do B6, com até `limite` URLs abertas na rede (fechar o que está fora da
    entrada não abre nada e não conta). Planeja só em memória e devolve a estatística:
    `novas_lista` vai à porta, `fechadas_lista` vai às rejeitadas, e o estado das existentes
    (`seguimento`, status de fechada ou de volta à fila) fica nos próprios dicionários da fila.

    `abrir(url) -> bytes` e `abrir_final(url) -> url` são a rede, injetadas (o autoteste não usa)."""
    d_hoje = datetime.datetime.strptime(hoje, "%d/%m/%Y").date()
    hoje_iso = d_hoje.isoformat()
    pistas = fila["pistas"]
    existentes = {b2.url_normalizada(_url(p)) for p in pistas}
    est = {"seguidas": 0, "candidatos": 0, "novas": 0, "resolvidas": 0, "retentadas": 0, "lacunas": 0,
           "rotas_falharam": 0, "por_via": collections.Counter(), "motivos": collections.Counter(),
           "novas_lista": [], "fechadas_lista": [], "buscas_veiculo": 0,
           "veiculo_brutos": 0, "veiculo_vazias": 0, "veiculo_erros": 0, "motor_sem_resposta": 0,
           "veiculo_hosts": collections.Counter(), "tentadas_ids": []}
    # o contador é da RODADA, não da chamada: a rodada segue a fila em blocos de BLOCO URLs (cada um uma
    # chamada de seguir()). Com o contador zerado por bloco, o teto de 300 valia por bloco: 1.500 buscas
    # no lote de 24/11 (run 45305563320).
    buscas = contador_buscas if contador_buscas is not None else [0]

    ao_item = {"brutos": 0}

    def busca_capada(q):
        """A busca no veículo (SearXNG) com teto por rodada: sem teto, a cota do motor zera na primeira hora.

        24/11/2026 (Buscador 2, instrumentação): o metabuscador devolve o JSON inteiro do SearXNG
        ({"results": [...]}); `busca_no_veiculo` itera uma LISTA. Iterar o dict dava chaves como
        resultados, nenhuma URL, e nenhuma busca no veículo jamais resolvia (0 de 1.500 em 24/11). Aqui a
        resposta vira lista; a falha do motor conta e não derruba a rodada."""
        if not buscar_web_ or buscas[0] >= TETO_BUSCAS_VEICULO:
            return []
        buscas[0] += 1
        try:
            bruto = buscar_web_(q)
        except Exception:  # noqa: BLE001 — motor fora do ar: conta, e a pista não fecha
            est["veiculo_erros"] += 1
            return []
        resultados = (bruto.get("results") or []) if isinstance(bruto, dict) else (bruto or [])
        est["veiculo_brutos"] += len(resultados)
        ao_item["brutos"] += len(resultados)
        if not resultados:
            est["veiculo_vazias"] += 1
        est["veiculo_hosts"].update(b2.host_de(r.get("url")) for r in resultados[:5] if isinstance(r, dict) and r.get("url"))
        return resultados

    def fechar(p, motivo):
        p["status_anterior"] = p.get("status")
        p["status"] = PREFIXO_FECHADA + motivo
        p["fechada_em"] = hoje_iso
        est["fechadas_lista"].append((p, motivo))
        est["motivos"][motivo.split(" (")[0].split(":")[0]] += 1

    def nova(p, url, ancora, via):
        n = b2.url_normalizada(url)
        if not n or n in existentes:
            return 0
        existentes.add(n)
        # o nome do arquivo entra no trecho com espaços: é nele que a porta lê o tipo (plano, decreto)
        arquivo = urllib.parse.unquote(urllib.parse.urlsplit(url).path.rsplit("/", 1)[-1])
        ancora = " ".join(x for x in (ancora, re.sub(r"[-_.+]+", " ", arquivo)) if x).strip()
        item = {"municipio": p.get("municipio"), "uf": p.get("uf"), "ibge": p.get("ibge"),
                "alvo": p.get("alvo"), "url": url, "titulo": ancora or p.get("titulo"),
                "trecho": ancora or p.get("trecho") or url, "data": hoje, "origem": "buscador2",
                "via_buscador2": via, "nivel": p.get("nivel") or p.get("nivel_confianca"),
                "pista_origem": p.get("id")}
        item["id"] = id_da_pista({"ibge": item["ibge"], "url": url, "trecho": item["trecho"]})
        est["novas_lista"].append(item)
        return 1

    rede = [0]

    def precisa_de_rede(p, url):
        if b2.rotulo_no_lugar_do_municipio(p.get("municipio")):
            return False
        if b2.eh_redirecionador(url) or (not p.get("url_final") and b2.eh_redirecionador(p.get("url"))):
            return True
        classe = b2.classe_da_pista(p)[0]
        return (bool(classe) or e_rota(p)) and not (b2.e_documento(url) and not e_rota(p))

    for p in sorted((p for p in pistas if a_seguir(p, d_hoje, refazer_dias, reprocessar, titulos_arquivados)),
                    key=b2.prioridade):
        if parar and parar[0]:
            break   # o prazo do elo chegou (SIGINT do invólucro): grava o que já se fez
        url = _url(p)
        chave = p.get("id") or url
        if chave in ja_tentadas:
            continue   # tentada nesta rodada: a queda de rede volta à fila, mas não se repete no mesmo run (B2, 01/12)
        if precisa_de_rede(p, url):
            if rede[0] >= limite:
                continue
            rede[0] += 1
        est["seguidas"] += 1
        est["tentadas_ids"].append(chave)
        p["buscador2_em"] = hoje_iso
        if p.get("veiculo_dominio") and titulo_de(p, titulos_arquivados) and b2.eh_redirecionador(url):
            p["busca_veiculo_em"] = hoje_iso   # tentada agora: a fila não a reabre a cada rodada (B2, 27/11: antes só fechadas)
        if b2.rotulo_no_lugar_do_municipio(p.get("municipio")):
            fechar(p, f"rótulo de setor no campo município ({p.get('municipio')}) (B1)")
            continue
        if b2.eh_redirecionador(url) or (not p.get("url_final") and b2.eh_redirecionador(p.get("url"))):
            # Sem a busca no veículo: 0 de ~4.000 links resolvidos em 3 lotes (27/10), 3,4 h de runner cada.
            titulo = titulo_de(p, titulos_arquivados)
            ao_item["brutos"] = 0
            final, como = b2.resolver(p.get("url"), abrir=abrir_final, veiculo=p.get("veiculo_dominio"),
                                      titulo=titulo, buscar_web=busca_capada if titulo else None)
            est["buscas_veiculo"] = buscas[0]
            if not final:
                if titulo and p.get("veiculo_dominio") and (not buscar_web_ or ao_item["brutos"] == 0):
                    # o motor não respondeu com nada (fora do ar, vazio ou erro): a pista não se fecha
                    # como definitiva; volta noutra noite (B10), até três tentativas, e depois fecha datada
                    est["motor_sem_resposta"] += 1
                    feitas = p.setdefault("tentativas_busca_veiculo", [])
                    feitas.append(hoje_iso)
                    prox = b2.proxima_tentativa(len(feitas), d_hoje)
                    if prox is None:
                        fechar(p, b2.lacuna_datada("motor de busca sem resposta em três noites (B10)", hoje_iso))
                    else:
                        p["retentar_busca_veiculo_em"] = prox.isoformat()
                    continue
                fechar(p, "redirecionamento não resolvido (B2)")
                continue
            p.pop("retentar_busca_veiculo_em", None)
            est["resolvidas"] += 1
            novas = nova(p, final, titulo, "B2")
            fechar(p, f"redirecionamento resolvido (B2): segue como pista nova pela porta ({b2.host_de(final)})")
            est["novas"] += novas
            continue
        classe, motivo = b2.classe_da_pista(p)
        if not classe and not e_rota(p):
            fechar(p, f"fora da entrada (B3/B8): {motivo}")
            continue
        cands, falhas, via, lacuna = [], [], "", ""
        if b2.e_documento(url) and not e_rota(p):
            via = "documento"
        else:
            try:
                corpo = abrir(url) if abrir else None
            except Exception as e:  # noqa: BLE001 — recusa e queda viram falha nomeada, nunca contorno
                corpo = None
                if getattr(e, "code", None) in PAGINAS_AUSENTES:
                    # 404/410: a página não existe mais — fato fechado com data, não queda de rede (sem laço)
                    lacuna = b2.lacuna_datada(f"página ausente (HTTP {e.code})", hoje_iso)
                else:
                    falhas.append(f"pagina: {type(e).__name__}" + (f" {e.code}" if getattr(e, "code", None) else ""))
            if corpo is not None:
                r = b2.candidatos_da_pagina(p, corpo, abrir=abrir, buscar_web=buscar_web_, hoje_iso=hoje_iso)
                cands, via, lacuna = r["candidatos"], r["via"], r["lacuna"]
        if e_rota(p) and consultar_qd_ and str(p.get("ibge")) in cobertura_qd:
            try:
                cands += candidatos_qd(p, consultar_qd_)
            except Exception as e:  # noqa: BLE001
                falhas.append(f"querido_diario: {type(e).__name__}")
        n_novas = sum(nova(p, u, a, via) for u, a in cands)
        est["candidatos"] += len(cands)
        est["novas"] += n_novas
        est["rotas_falharam"] += len(falhas)
        est["lacunas"] += bool(lacuna)
        est["por_via"][via or classe_sem_via(falhas, lacuna)] += 1
        p["seguimento"] = {"data": hoje, "via": via, "candidatos": len(cands), "pistas_novas": n_novas,
                           "falhas": falhas, **({"lacuna": lacuna} if lacuna else {}),
                           **({"tentativas": int((p.get("seguimento") or {}).get("tentativas") or 0) + 1} if falhas else {})}

    for p in pistas:
        if est["retentadas"] >= limite or not retentar(p, d_hoje):
            continue
        feitas = p.setdefault("retentativas_buscador2", [])
        feitas.append(hoje_iso)
        prox = b2.proxima_tentativa(len(feitas), d_hoje)
        p["status_anterior"] = p.get("status")
        p["status"] = STATUS_PENDENTE
        p["proxima_tentativa_em"] = hoje_iso
        p["retentar_buscador2_em"] = prox.isoformat() if prox else b2.lacuna_datada("documento não lido", hoje_iso)
        est["retentadas"] += 1
    est["rede"] = rede[0]
    return est


ARQUIVO_AGREGADORES = "arquivo/limpeza_26-10-2026/pistas_imprensa_retiradas.json"


def titulos_do_arquivo() -> dict:
    """id → título das pistas arquivadas pela limpeza de 26/10 (só leitura; o arquivo é do repositório)."""
    try:
        itens = (json.load(open(ARQUIVO_AGREGADORES, encoding="utf-8")) or {}).get("itens") or []
    except (OSError, ValueError):
        return {}
    out = {}
    for item in itens:
        q = item.get("pista") or {}
        if q.get("id") and q.get("titulo"):
            out.setdefault(q["id"], q["titulo"])
    return out


def do_arquivo(itens, ja_tentadas, quantas) -> list:
    """B2 sobre o que a Limpeza arquivou (link do Google News): até `quantas` pistas ainda sem tentativa.
    Voltam só pelo resolvedor; a porta recusa o link opaco, então só a URL final entra. Pura."""
    saida, vistas = [], set()
    for i in itens:
        p = i.get("pista") or {}
        u = str(p.get("url") or "")[:400]
        if "Google News" in str(i.get("motivo")) and u and u not in ja_tentadas and u not in vistas:
            vistas.add(u)
            saida.append(dict(p, status=STATUS_PENDENTE))
            if len(saida) >= quantas:
                break
    return saida


def gravar_rodada(fila, est, ler_fn=ler, gravar_fn=gravar, estado=True) -> dict:
    """Leva a rodada ao disco pela porta: pistas novas (gravar_lote), estado das existentes
    (sincronizar, salvo `estado=False`: a fila do arquivo não é a fila viva) e as fechadas como recusa
    contada (rejeitar_lote). ESCREVE."""
    from scripts.pistas import gravar_lote, sincronizar, rejeitar_lote
    balanco = gravar_lote(est["novas_lista"], origem="buscador2", ler_fn=ler_fn, gravar_fn=gravar_fn)
    novos = {n["id"] for n in est["novas_lista"]}
    tocadas = {"pistas": [p for p in fila["pistas"] if p.get("id") not in novos
                          and (p.get("buscador2_em") or p.get("retentativas_buscador2") or p.get("reaberta_em"))]}
    if estado:
        sincronizar("pistas_imprensa.json", tocadas, origem="buscador2", ler_fn=ler_fn, gravar_fn=gravar_fn)
    rejeitar_lote([(p, "buscador2", m) for p, m in est["fechadas_lista"]], ler_fn=ler_fn, gravar_fn=gravar_fn)
    return balanco


def autoteste():
    import buscador2
    S = {"PR": {"palotina": "Palotina"}, "SC": {"taio": "Taió", "blumenau": "Blumenau"},
         "_por_ibge": {"4117909": ("Palotina", "PR"), "4217808": ("Taió", "SC"), "4202404": ("Blumenau", "SC")}}
    buscador2._SLUGS = S
    base = lambda: {"pistas": [dict(x, registrado_em=x.get("registrado_em", "2026-10-25")) for x in [
        {"id": "n1", "municipio": "Palotina", "uf": "PR", "ibge": "4117909", "alvo": "4117909",
         "url": "https://jornal.com.br/palotina-plano", "status": "rota — notícia", "entrada": "rota",
         "nivel": "B"},
        {"id": "o1", "municipio": "Taió", "uf": "SC", "ibge": "4217808", "alvo": "4217808",
         "url": "https://taio.sc.gov.br/defesa-civil", "status": STATUS_PENDENTE, "nivel": "C"},
        {"id": "e1", "municipio": "Taió", "uf": "SC", "ibge": "4217808", "alvo": "4217808",
         "url": "https://www.cristalconsult.com.br/plano.pdf", "status": STATUS_PENDENTE, "nivel": "C"},
        {"id": "g1", "municipio": "Taió", "uf": "SC", "ibge": "4217808", "alvo": "4217808",
         "url": "https://news.google.com/rss/articles/CBMiAU_yqLopaco", "status": STATUS_PENDENTE, "nivel": "A"},
        {"id": "r1", "municipio": "defesa_civil", "uf": "AC", "alvo": "AC",
         "url": "https://www.speedtest.net/", "status": STATUS_PENDENTE, "nivel": "C"},
        {"id": "d1", "municipio": "Blumenau", "uf": "SC", "ibge": "4202404", "alvo": "4202404",
         "url": "https://blumenau.sc.gov.br/plancon-2026.pdf", "nivel": "C",
         "status": "pista — inacessivel_persistente: 5 tentativas sem leitura do documento"},
        {"id": "v1", "municipio": "Taió", "uf": "SC", "ibge": "4217808", "alvo": "4217808", "nivel": "C",
         "url": "https://www.grupoavanteservicos.com.br/x", "status": STATUS_PENDENTE,
         "registrado_em": "2026-09-01"}]]}
    NOTICIA = (b'<a href="https://palotina.pr.gov.br/arquivos/plancon-2026.pdf">PLANCON 2026</a>'
               b'<a href="https://facebook.com/palotina">Facebook</a>')
    PAGINA = (b"<html><body>" + b"Defesa Civil de Taio " * 20 +
              b'<a href="/arquivos/plano-de-contingencia-2026.pdf">Plano</a><a href="/turismo">Turismo</a></body></html>')
    abrir = lambda u: NOTICIA if "jornal" in u else PAGINA
    status = lambda f, i: next(p for p in f["pistas"] if p["id"] == i)["status"]

    def t_rota_e_b4_viram_pistas_novas():
        f = base(); e = seguir(f, "26/10/2026", abrir=abrir, abrir_final=lambda u: u)
        urls = sorted(n["url"] for n in e["novas_lista"])
        return urls == ["https://palotina.pr.gov.br/arquivos/plancon-2026.pdf",
                        "https://taio.sc.gov.br/arquivos/plano-de-contingencia-2026.pdf"] \
            and all(n["origem"] == "buscador2" for n in e["novas_lista"])

    def t_lixo_cai_com_motivo():
        f = base(); e = seguir(f, "26/10/2026", abrir=abrir, abrir_final=lambda u: u)
        return (status(f, "e1").startswith(PREFIXO_FECHADA + "fora da entrada (B3/B8): domínio não oficial")
                and status(f, "r1").startswith(PREFIXO_FECHADA + "rótulo de setor")
                and status(f, "g1") == PREFIXO_FECHADA + "redirecionamento não resolvido (B2)"
                and len(e["fechadas_lista"]) == 3
                and next(p for p in f["pistas"] if p["id"] == "e1")["status_anterior"] == STATUS_PENDENTE)

    def t_opaco_sem_titulo_nao_consulta_o_motor():
        f = base(); g = next(x for x in f["pistas"] if x["id"] == "g1")
        g.update(veiculo_dominio="jornal.example.com")   # sem título não há o que procurar: fecha com motivo
        q = []
        seguir(f, "26/10/2026", abrir=abrir, buscar_web_=lambda c: q.append(c) or [{"url": "https://jornal.example.com/n/1"}])
        return status(f, "g1") == PREFIXO_FECHADA + "redirecionamento não resolvido (B2)" and not q

    def t_b2_busca_no_veiculo_com_titulo_do_arquivo():
        f = base(); g = next(x for x in f["pistas"] if x["id"] == "g1")
        g.update(veiculo_dominio="jornal.example.com", status=PREFIXO_FECHADA + "redirecionamento não resolvido (B2)")
        q = []
        e = seguir(f, "26/10/2026", abrir=abrir, reprocessar=True, titulos_arquivados={"g1": "Taió aprova plano - Jornal"},
                   buscar_web_=lambda c: q.append(c) or [{"url": "https://jornal.example.com/n/1"}])
        return (e["resolvidas"] == 1 and e["buscas_veiculo"] == 1 and "Taió aprova plano" in q[0]
                and "site:jornal.example.com" in q[0] and g.get("busca_veiculo_em") == "2026-10-26"
                and any(n["url"] == "https://jornal.example.com/n/1" for n in e["novas_lista"]))

    def t_b2_teto_de_buscas_no_veiculo():
        pistas = [{"id": f"g{i}", "municipio": "Taió", "uf": "SC", "ibge": "4217808", "alvo": "4217808",
                   "url": f"https://news.google.com/rss/articles/CBMi{i}AU_yq", "nivel": "A",
                   "status": PREFIXO_FECHADA + "redirecionamento não resolvido (B2)",
                   "veiculo_dominio": "jornal.example.com", "registrado_em": "2026-10-25"}
                  for i in range(TETO_BUSCAS_VEICULO + 5)]
        q = []
        e = seguir({"pistas": pistas}, "26/10/2026", abrir=abrir, reprocessar=True, limite=10**6,
                   titulos_arquivados={p["id"]: "Taió aprova plano" for p in pistas},
                   buscar_web_=lambda c: q.append(c) or [])
        return len(q) == TETO_BUSCAS_VEICULO and e["buscas_veiculo"] == TETO_BUSCAS_VEICULO

    def t_b2_teto_vale_entre_blocos():
        def pistas_de(prefixo):
            return [{"id": f"{prefixo}{i}", "municipio": "Taió", "uf": "SC", "ibge": "4217808", "alvo": "4217808",
                     "url": f"https://news.google.com/rss/articles/CBMi{prefixo}{i}AU_yq", "nivel": "A",
                     "status": PREFIXO_FECHADA + "redirecionamento não resolvido (B2)",
                     "veiculo_dominio": "jornal.example.com", "registrado_em": "2026-10-25"} for i in range(200)]
        titulos = {}
        for pr in ("a", "b"):
            for p in pistas_de(pr):
                titulos[p["id"]] = "Taió aprova plano"
        q, contador = [], [0]
        for prefixo in ("a", "b"):   # dois blocos de 200, como na rodada
            seguir({"pistas": pistas_de(prefixo)}, "26/10/2026", abrir=abrir, reprocessar=True, limite=10**6,
                   titulos_arquivados=titulos, contador_buscas=contador,
                   buscar_web_=lambda c: q.append(c) or [])
        return len(q) == TETO_BUSCAS_VEICULO and contador[0] == TETO_BUSCAS_VEICULO

    def t_b2_reprocesso_so_reabre_o_que_tem_titulo_e_veiculo_e_nao_repete():
        g = {"id": "x", "status": PREFIXO_FECHADA + "redirecionamento não resolvido (B2)",
             "veiculo_dominio": "j.example.com", "url": "https://news.google.com/rss/articles/CBMi1AU",
             "registrado_em": "2026-10-25"}
        d = datetime.date(2026, 10, 26)
        return (not a_seguir(g, d, reprocessar=True)
                and a_seguir(g, d, reprocessar=True, titulos_arquivados={"x": "Plano"})
                and not a_seguir(dict(g, busca_veiculo_em="2026-10-25"), d, reprocessar=True,
                                 titulos_arquivados={"x": "Plano"}))

    def t_tranche_se_aplica_a_cada_releitura_do_bloco():
        com = {"id": "c", "titulo": "Plano de Taió"}
        sem = {"id": "s", "titulo": ""}
        rel = da_tranche({"pistas": [com, sem]}, True)
        return ([p["id"] for p in rel["pistas"]] == ["s"]
                and da_tranche({"pistas": [com, sem]}, False)["pistas"] == [com, sem]
                and [p["id"] for p in da_tranche(rel, True)["pistas"]] == ["s"])

    def t_tranche_sem_titulo_nao_busca_no_veiculo():
        com = {"id": "c", "titulo": "Plano de Taió"}
        sem = {"id": "s", "titulo": ""}
        arq = {"c2": "Plano"}
        julgada = {"id": "j", "titulo": "", "status": "pista — recusada pelo juiz: sem_documento_primario"}
        promovida = {"id": "p", "titulo": "", "status": "promovida — o juiz leu o documento"}
        return ([p["id"] for p in sem_titulo([com, sem, {"id": "c2"}], arq)] == ["s"]
                and [p["id"] for p in sem_titulo([com, sem])] == ["s"]
                and [p["id"] for p in sem_titulo([com, sem, julgada, promovida])] == ["s"])

    def t_tranche_com_retentativa_vencida_nao_busca_com_titulo():
        # gate do Buscador 2 (01/12): pista COM título e retentativa vencida, na tranche, faz 0 buscas no
        # veículo; sem o filtro da tranche (controle), faz 1 — o teste precisa morder
        com = {"id": "c", "titulo": "Plano de Taió", "status": "pista — B2 sem resolver",
               "veiculo_dominio": "jornal.example.com", "url": "https://news.google.com/rss/articles/CBMiX",
               "retentar_busca_veiculo_em": "2026-11-30", "tentativas_busca_veiculo": ["2026-11-27"],
               "registrado_em": "2026-11-25", "busca_veiculo_em": "2026-11-27"}
        chamadas = []

        def web(q):
            chamadas.append(q)
            return {"results": []}

        def rede(u):
            raise RuntimeError("sem rede no autoteste")

        def buscas_de(pistas):
            chamadas.clear()
            seguir({"pistas": [dict(p) for p in pistas]}, "02/12/2026", abrir=rede, abrir_final=lambda u: None,
                   buscar_web_=web, limite=50, reprocessar=True, titulos_arquivados={})
            return len(chamadas)

        return buscas_de(da_tranche({"pistas": [com]}, True, {})["pistas"]) == 0 and buscas_de([com]) == 1

    def t_reabre_buscas_cegas_uma_vez():
        g = {"id": "c", "status": PREFIXO_FECHADA + "redirecionamento não resolvido (B2)",
             "veiculo_dominio": "j.example.com", "url": "https://news.google.com/rss/articles/CBMi2AU",
             "busca_veiculo_em": "2026-11-24", "registrado_em": "2026-10-25"}
        nova = {"id": "n", "status": PREFIXO_FECHADA + "redirecionamento não resolvido (B2)",
                "veiculo_dominio": "j.example.com", "url": "https://news.google.com/rss/articles/CBMi3AU",
                "busca_veiculo_em": "2026-11-27", "registrado_em": "2026-10-25"}
        f = {"pistas": [g, nova]}
        t = {"c": "Plano", "n": "Plano"}
        n1 = reabrir_buscas_cegas(f, "2026-11-27", t)
        n2 = reabrir_buscas_cegas(f, "2026-11-27", t)
        return (n1 == 1 and n2 == 0 and g["status"] == STATUS_PENDENTE and not g["busca_veiculo_em"]
                and g["reaberta_em"] == "2026-11-27" and nova["status"].startswith(PREFIXO_FECHADA)
                and a_seguir(g, datetime.date(2026, 11, 27), reprocessar=True, titulos_arquivados=t))

    def t_b2_marca_a_busca_ao_tentar():
        p = {"id": "m", "municipio": "Taió", "uf": "SC", "ibge": "4217808", "alvo": "4217808",
             "registrado_em": "2026-10-25", "veiculo_dominio": "j.example.com", "titulo": "Plano de contingência",
             "url": "https://news.google.com/rss/articles/CBMi4AU", "status": STATUS_PENDENTE, "nivel": "A"}
        f = {"pistas": [p]}
        seguir(f, "26/10/2026", abrir=abrir, abrir_final=lambda u: None, buscar_web_=lambda q: {"results": []},
               limite=5)
        return p.get("busca_veiculo_em") == "2026-10-26"

    def t_redirecionador_resolvido_vira_pista_nova():
        f = base(); e = seguir(f, "26/10/2026", abrir=abrir, abrir_final=lambda u: "https://taio.sc.gov.br/plancon.pdf")
        return e["resolvidas"] == 1 and any(n["url"] == "https://taio.sc.gov.br/plancon.pdf" for n in e["novas_lista"]) \
            and status(f, "g1").startswith(PREFIXO_FECHADA + "redirecionamento resolvido")

    def t_b6_ordem_nivel_a_primeiro():
        abertas = []
        f = base(); seguir(f, "26/10/2026", abrir=lambda u: (abertas.append(u), PAGINA)[1],
                           abrir_final=lambda u: (abertas.append(u), u)[1], limite=1)
        return set(abertas) == {"https://news.google.com/rss/articles/CBMiAU_yqLopaco"}   # g1 é nível A

    def t_b10_documento_volta_ate_tres_vezes():
        f = base(); d = next(p for p in f["pistas"] if p["id"] == "d1")
        seguir(f, "26/10/2026", abrir=abrir, abrir_final=lambda u: u)
        volta1 = d["status"] == STATUS_PENDENTE and d["retentar_buscador2_em"] == "2026-10-27"
        d["status"] = "pista — inacessivel_persistente: 6"
        seguir(f, "26/10/2026", abrir=abrir)                 # antes da data: não volta
        cedo = d["status"].startswith("pista — inacessivel")
        for dia in ("27/10/2026", "29/10/2026", "30/11/2026", "30/12/2026"):
            d["status"] = "pista — inacessivel_persistente: x"
            seguir(f, dia, abrir=abrir)
        return volta1 and cedo and len(d["retentativas_buscador2"]) == 3 and "inacessivel" in d["status"]

    def t_fila_antiga_e_do_reprocessamento_e_limite_e_de_rede():
        f = base(); seguir(f, "26/10/2026", abrir=abrir, abrir_final=lambda u: u)
        noite_nao_toca = status(f, "v1") == STATUS_PENDENTE
        f2 = base(); e2 = seguir(f2, "26/10/2026", abrir=abrir, abrir_final=lambda u: u, limite=1,
                                 reprocessar=True)
        tocadas = {p["id"] for p in f2["pistas"] if p.get("buscador2_em")}
        e3 = seguir(f2, "26/10/2026", abrir=abrir, abrir_final=lambda u: u, reprocessar=True)
        return (noite_nao_toca and status(f2, "v1").startswith(PREFIXO_FECHADA)
                and tocadas == {"g1", "e1", "r1", "v1"} and e3["seguidas"] == 2
                and seguir(f2, "26/10/2026", abrir=abrir, reprocessar=True)["seguidas"] == 0)

    def t_sem_data_de_registro_entra_na_noite():
        f = base(); [q.pop("registrado_em", None) for q in f["pistas"]]
        return seguir(f, "26/10/2026", abrir=abrir, abrir_final=lambda u: u)["seguidas"] > 0

    def t_prazo_para_e_guarda_o_feito():
        f = base(); e = seguir(f, "26/10/2026", abrir=abrir, abrir_final=lambda u: u, parar=[True])
        return e["seguidas"] == 0 and e["rede"] == 0

    def t_restante_converge():
        f = base(); hoje = "26/10/2026"
        antes = restantes(f, hoje)
        seguir(f, hoje, abrir=lambda u: None, abrir_final=lambda u: u)
        return antes > 0 and restantes(f, hoje) == 0

    def t_qd_so_com_cobertura_e_falha_nao_quebra():
        chamadas = []
        def qd(params): chamadas.append(params); raise OSError("503")
        f = base(); e = seguir(f, "26/10/2026", abrir=lambda u: None, abrir_final=lambda u: u,
                               consultar_qd_=qd, cobertura_qd={"4117909"})
        return len(chamadas) == 1 and e["rotas_falharam"] >= 1

    def t_gravar_rodada_pela_porta():
        import json as _j
        disco = {"pistas_imprensa.json": base()}
        l = lambda n, padrao=None: _j.loads(_j.dumps(disco[n])) if n in disco else padrao
        def g(n, o, compacto=False): disco[n] = _j.loads(_j.dumps(o))
        f = l("pistas_imprensa.json"); e = seguir(f, "26/10/2026", abrir=abrir, abrir_final=lambda u: u)
        gravar_rodada(f, e, ler_fn=l, gravar_fn=g)
        fila = disco["pistas_imprensa.json"]["pistas"]
        return (len(fila) == 7 + 2 and disco["pistas_rejeitadas.json"]["total"] == 3
                and any(p["status"].startswith(PREFIXO_FECHADA) for p in fila))

    def t_arquivo_so_agregador_ainda_nao_tentado():
        gn = lambda u, m="redirecionamento não resolvido (Google News)": {"motivo": m, "pista": {"id": u, "url": u}}
        itens = [gn("https://news.google.com/rss/articles/A"), gn("https://news.google.com/rss/articles/A"),
                 gn("https://news.google.com/rss/articles/B"), gn("https://x.com/c", "sem relação com o tema"),
                 gn("https://news.google.com/rss/articles/D")]
        l = do_arquivo(itens, {"https://news.google.com/rss/articles/B"}, 5)
        return ([p["url"][-1] for p in l] == ["A", "D"] and all(p["status"] == STATUS_PENDENTE for p in l)
                and len(do_arquivo(itens, set(), 1)) == 1)

    def t_pagina_que_falhou_volta_e_recusa_nao():
        d = datetime.date
        pag = lambda falha, quando, n=1, reg="2026-10-01": {
            "id": "p", "municipio": "Taió", "uf": "SC", "ibge": "4217808", "alvo": "4217808", "registrado_em": reg,
            "url": "https://taio.sc.gov.br/noticia", "status": "pista — recusada pelo juiz: citacao_incompleta",
            "seguimento": {"data": quando, "via": "", "falhas": [falha], "tentativas": n}}
        import urllib.error
        def cai(u): raise urllib.error.HTTPError(u, 503, "x", None, None)
        f = {"pistas": [pag("pagina: HTTPError", "26/10/2026")]}
        seguir(f, "15/11/2026", abrir=cai)
        return (a_seguir(pag("pagina: HTTPError", "26/10/2026"), d(2026, 11, 15))            # fora da janela, volta
                and not a_seguir(pag("pagina: HTTPError", "15/11/2026"), d(2026, 11, 15))     # não no mesmo dia
                and not a_seguir(pag("pagina: HTTPError 403", "26/10/2026"), d(2026, 11, 15)) # recusa se respeita
                and not a_seguir(pag("pagina: MuroDeRobo", "26/10/2026"), d(2026, 11, 15))
                and not a_seguir(pag("pagina: URLError", "26/10/2026", n=3), d(2026, 11, 15)) # três e para
                and restantes({"pistas": [pag("pagina: URLError", "26/10/2026")]}, "15/11/2026") == 0
                and f["pistas"][0]["seguimento"]["falhas"] == ["pagina: HTTPError 503"]       # a falha diz o código
                and f["pistas"][0]["seguimento"]["tentativas"] == 2)

    def t_pagina_ausente_fecha_com_lacuna_sem_laco():
        import urllib.error
        d = datetime.date
        def sumiu(codigo):
            def abrir_(u): raise urllib.error.HTTPError(u, codigo, "x", None, None)
            return abrir_
        pista = lambda: {"id": "a", "municipio": "Taió", "uf": "SC", "ibge": "4217808", "alvo": "4217808",
                         "registrado_em": "2026-10-01", "url": "https://taio.sc.gov.br/sumido",
                         "status": "pista — recusada pelo juiz: citacao_incompleta"}
        ok = True
        for codigo in PAGINAS_AUSENTES:
            f = {"pistas": [pista()]}
            seguir(f, "25/11/2026", abrir=sumiu(codigo), reprocessar=True)
            p = f["pistas"][0]
            s = p["seguimento"]
            ok = ok and (not s["falhas"] and s.get("lacuna", "").startswith(f"página ausente (HTTP {codigo})")
                         and not falha_de_rede(p) and not a_retentar(p, d(2025, 11, 26))
                         and not a_seguir(p, d(2025, 11, 26), reprocessar=True)   # vista: não volta ao reprocesso
                         and not a_seguir(p, d(2025, 11, 27), reprocessar=True))
        g = {"pistas": [pista()]}
        seguir(g, "25/11/2026", abrir=sumiu(503), reprocessar=True)
        return ok and falha_de_rede(g["pistas"][0]) and g["pistas"][0]["seguimento"]["falhas"] == ["pagina: HTTPError 503"]

    def t_classe_sem_via_separa_recusa_de_rede():
        return (classe_sem_via(["pagina: HTTPError 403"]) == "recusa_da_fonte"
                and classe_sem_via(["pagina: MuroDeRobo"]) == "recusa_da_fonte"
                and classe_sem_via(["pagina: URLError"]) == "falha_de_rede"
                and classe_sem_via([], "página não legível até 2026-11-21") == "sem_legibilidade"
                and classe_sem_via([]) == "sem_candidato")

    def gn_b2(i, status=STATUS_PENDENTE, **kw):
        return dict({"id": f"m{i}", "municipio": "Taió", "uf": "SC", "ibge": "4217808", "alvo": "4217808",
                     "url": f"https://news.google.com/rss/articles/CBMi{i}AU_yq", "nivel": "A",
                     "titulo": "Taió aprova plano - Jornal", "veiculo_dominio": "jornal.example.com",
                     "status": status, "registrado_em": "2026-10-25"}, **kw)

    NA_FORMA_DO_SEARXNG = {"query": "x", "results": [{"url": "https://jornal.example.com/n/1", "title": "Taió aprova plano"}]}

    def t_motor_no_formato_searxng_resolve():
        # o metabuscador devolve o JSON do SearXNG ({"results": [...]}); antes, a busca no veículo nunca achava nada
        f = {"pistas": [gn_b2(1)]}; e = seguir(f, "26/10/2026", abrir=abrir, reprocessar=True,
                                              buscar_web_=lambda c: NA_FORMA_DO_SEARXNG)
        return (e["resolvidas"] == 1 and e["veiculo_brutos"] == 1
                and any(n["url"] == "https://jornal.example.com/n/1" for n in e["novas_lista"]))

    def t_motor_mudo_nao_fecha_volta_com_data():
        f = {"pistas": [gn_b2(2)]}; e = seguir(f, "26/10/2026", abrir=abrir, reprocessar=True,
                                              buscar_web_=lambda c: {"results": []})
        p = f["pistas"][0]
        return (p["status"] == STATUS_PENDENTE and p["retentar_busca_veiculo_em"] == "2026-10-27"
                and len(p["tentativas_busca_veiculo"]) == 1 and e["motor_sem_resposta"] == 1
                and e["veiculo_vazias"] == 1 and not e["fechadas_lista"])

    def t_motor_com_erro_nao_fecha_e_conta():
        def cai(c): raise OSError("SearXNG sem resposta")
        f = {"pistas": [gn_b2(3)]}; e = seguir(f, "26/10/2026", abrir=abrir, reprocessar=True, buscar_web_=cai)
        return (f["pistas"][0]["status"] == STATUS_PENDENTE and e["veiculo_erros"] == 1
                and e["motor_sem_resposta"] == 1)

    def t_motor_mudo_tres_noites_fecha_com_data():
        p = gn_b2(4, tentativas_busca_veiculo=["2026-10-24", "2026-10-25"], retentar_busca_veiculo_em="2026-10-26")
        f = {"pistas": [p]}; seguir(f, "26/10/2026", abrir=abrir, reprocessar=True, buscar_web_=lambda c: {"results": []})
        return (p["status"].startswith(PREFIXO_FECHADA + "motor de busca sem resposta em três noites")
                and "2026-10-26" in p["status"] and len(p["tentativas_busca_veiculo"]) == 3)

    def t_motor_respondeu_sem_a_materia_fecha():
        # o motor respondeu com resultados que não são a matéria: fecha como antes, sem tentar de novo
        f = {"pistas": [gn_b2(5)]}; seguir(f, "26/10/2026", abrir=abrir, reprocessar=True,
                                          buscar_web_=lambda c: {"results": [{"url": "https://outro.example.com/x"}]})
        return f["pistas"][0]["status"] == PREFIXO_FECHADA + "redirecionamento não resolvido (B2)"

    def t_retentativa_vencida_volta_a_rodada():
        p = gn_b2(6, retentar_busca_veiculo_em="2026-10-26")
        return a_seguir(p, datetime.date(2026, 10, 26), reprocessar=True)

    def t_falha_de_rede_volta_ao_reprocesso_e_recusa_nao():
        d = datetime.date(2026, 11, 25)
        pag = lambda falha, buscada_em="25/11/2026", via="": {
            "id": "q", "municipio": "Taió", "uf": "SC", "ibge": "4217808", "alvo": "4217808",
            "registrado_em": "2026-10-01", "url": "https://taio.sc.gov.br/noticia",
            "status": "pista — recusada pelo juiz: citacao_incompleta", "buscador2_em": "2026-11-25",
            "seguimento": {"data": buscada_em, "via": via, "falhas": [falha] if falha else [], "tentativas": 3}}
        import urllib.error
        def cai(u): raise urllib.error.URLError("rede")
        f = {"pistas": [pag("pagina: URLError")]}
        seguir(f, "25/11/2026", abrir=cai, reprocessar=True)
        return (a_seguir(pag("pagina: URLError"), d, reprocessar=True)            # queda: volta ao reprocesso
                and not a_seguir(pag("pagina: HTTPError 403"), d, reprocessar=True)  # recusa se respeita
                and not a_seguir(pag("", via="B4"), d, reprocessar=True)              # busca que terminou: vista
                and f["pistas"][0]["buscador2_em"] == "2026-11-25"                   # a marca do dia segue
                and f["pistas"][0]["seguimento"]["falhas"] == ["pagina: URLError"]
                and a_seguir(f["pistas"][0], d, reprocessar=True))                    # e a próxima rodada a pega

    def t_rodada_nao_repete_pista_que_caiu_na_rede():
        import urllib.error
        d = datetime.date(2026, 11, 25)
        def cai(u): raise urllib.error.URLError("rede")
        q = lambda i: {"id": f"q{i}", "municipio": "Taió", "uf": "SC", "ibge": "4217808", "alvo": "4217808",
            "registrado_em": "2026-10-01", "url": f"https://taio.sc.gov.br/noticia{i}",
            "status": "pista — recusada pelo juiz: citacao_incompleta", "buscador2_em": "2026-11-24",
            "seguimento": {"data": "24/11/2026", "via": "", "falhas": ["pagina: URLError"], "tentativas": 1}}
        f = {"pistas": [q(1), q(2), q(3)]}
        e1 = seguir(f, "25/11/2026", abrir=cai, reprocessar=True, limite=10)
        ids = set(e1["tentadas_ids"])
        e2 = seguir(f, "25/11/2026", abrir=cai, reprocessar=True, limite=10, ja_tentadas=frozenset(ids))
        return (ids == {"q1", "q2", "q3"} and e2["seguidas"] == 0 and e2["tentadas_ids"] == []
                and a_seguir(q(1), d, reprocessar=True))  # a queda segue elegível na rodada seguinte

    try:
        return rodar_autoteste({
            "página que falhou volta fora da janela, até três vezes; recusa da fonte não volta; a falha diz o código":
                t_pagina_que_falhou_volta_e_recusa_nao,
            "reprocessamento: queda de rede não conta como vista (recusa e busca que terminou contam)":
                t_falha_de_rede_volta_ao_reprocesso_e_recusa_nao,
            "queda de rede não se repete no mesmo run (laço de 01/12)": t_rodada_nao_repete_pista_que_caiu_na_rede,
            "página ausente (404/410) fecha com lacuna datada, não volta por queda de rede (sem laço)":
                t_pagina_ausente_fecha_com_lacuna_sem_laco,
            "sem via, o resumo separa recusa da fonte, queda de rede e página sem candidato":
                t_classe_sem_via_separa_recusa_de_rede,
            "arquivo: só link de agregador ainda não tentado, sem repetição": t_arquivo_so_agregador_ainda_nao_tentado,
            "rota (notícia) e página oficial (B4) viram pistas novas de documento": t_rota_e_b4_viram_pistas_novas,
            "lixo cai com motivo (B1, B2, B3), com o status anterior guardado": t_lixo_cai_com_motivo,
            "link opaco sem título fecha sem consultar o motor (B2)": t_opaco_sem_titulo_nao_consulta_o_motor,
            "B2: busca no veículo com o título do arquivo, e a URL achada entra como pista nova": t_b2_busca_no_veiculo_com_titulo_do_arquivo,
            "B2: busca no veículo tem teto por rodada (300)": t_b2_teto_de_buscas_no_veiculo,
            "B2: a resposta do SearXNG (dict com results) é lida; a busca no veículo acha a matéria": t_motor_no_formato_searxng_resolve,
            "B2: motor mudo não fecha a pista: volta com data (B10)": t_motor_mudo_nao_fecha_volta_com_data,
            "B2: erro do motor não fecha a pista e é contado": t_motor_com_erro_nao_fecha_e_conta,
            "B2: motor mudo em três noites fecha com data": t_motor_mudo_tres_noites_fecha_com_data,
            "B2: motor que respondeu sem a matéria fecha como antes": t_motor_respondeu_sem_a_materia_fecha,
            "B2: nova tentativa vencida entra na rodada": t_retentativa_vencida_volta_a_rodada,
            "B2: o teto vale para a rodada inteira, somado entre blocos": t_b2_teto_vale_entre_blocos,
            "B2: o reprocessamento reabre só o que tem título e veículo, uma vez": t_b2_reprocesso_so_reabre_o_que_tem_titulo_e_veiculo_e_nao_repete,
            "B2: tranche sem título nunca vai à busca no veículo (A1, 30/11)": t_tranche_sem_titulo_nao_busca_no_veiculo,
            "B2: tranche com retentativa vencida e título não busca no veículo (gate 01/12)":
                t_tranche_com_retentativa_vencida_nao_busca_com_titulo,
            "B2: o filtro da tranche vale em cada releitura do bloco (30/11)": t_tranche_se_aplica_a_cada_releitura_do_bloco,
            "B2: busca de 24/11 (bug do dict) reabre uma vez; o que já foi buscado de novo não reabre":
                t_reabre_buscas_cegas_uma_vez,
            "B2: a busca tentada fica marcada, para a fila não a reabrir a cada rodada": t_b2_marca_a_busca_ao_tentar,
            "redirecionador resolvido: a URL final entra como pista nova (B2)": t_redirecionador_resolvido_vira_pista_nova,
            "B6: nível A é o primeiro da rodada": t_b6_ordem_nivel_a_primeiro,
            "B10: documento oficial não lido volta à fila, até três vezes": t_b10_documento_volta_ate_tres_vezes,
            "restante converge para zero depois de seguir (fila reentrante)": t_restante_converge,
            "prazo do elo (SIGINT) para a rodada sem perder o que já se fez": t_prazo_para_e_guarda_o_feito,
            "pista sem data de registro (descobrir_planos) é nunca vista: entra na noite":
                t_sem_data_de_registro_entra_na_noite,
            "fila antiga só no reprocessamento; o limite conta URL aberta, não fechamento":
                t_fila_antiga_e_do_reprocessamento_e_limite_e_de_rede,
            "Querido Diário só com cobertura; falha registrada sem quebrar": t_qd_so_com_cobertura_e_falha_nao_quebra,
            "a rodada grava só pela porta: novas, estado e rejeitadas": t_gravar_rodada_pela_porta,
        })
    finally:
        buscador2._SLUGS = None


def _abrir(url):
    from coletores_base import buscar
    return buscar(url, timeout=30, origem="buscador2")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--autoteste", action="store_true")
    ap.add_argument("--limite", type=int, default=60)
    ap.add_argument("--refazer-dias", type=int, default=7)
    ap.add_argument("--restante", action="store_true")
    ap.add_argument("--reprocessar", action="store_true",
                    help="a fila antiga: toda pista que o Buscador 2 ainda não viu (válvula, lotes de --limite URLs)")
    ap.add_argument("--sem-titulo", action="store_true",
                    help="com --reprocessar: só as pistas sem título (tranche sem busca no veículo, A1 30/11)")
    ap.add_argument("--arquivo", action="store_true",
                    help="B2 sobre os links do Google News que a Limpeza arquivou (lotes de --limite URLs)")
    a = ap.parse_args()
    if a.autoteste:
        sys.exit(autoteste())
    fila = ler("pistas_imprensa.json") or {"pistas": []}
    hoje = hoje_editorial().strftime("%d/%m/%Y")
    if a.restante:
        print(restantes(fila, hoje, a.refazer_dias))
        sys.exit(0)
    cob = {k for k, v in ((ler("cobertura_qd.json") or {}).get("municipios") or {}).items()
           if isinstance(v, dict) and v.get("cobertura_qd")}
    try:
        from coletar_diarios_municipais import consultar_qd
        qd = lambda params: consultar_qd(params, timeout=40)
    except Exception:  # noqa: BLE001
        qd = None
    from monitorar_busca_web import web_do_metabuscador
    web = web_do_metabuscador()
    # Sem o degrau HTTP no redirecionador: o link opaco do Google News responde 200 com uma casca de
    # JavaScript e nunca redireciona (A1-08). Resolve-se pela URL embutida e pela busca no veículo.
    # Em blocos de até BLOCO URLs, cada um gravado ao fim: o lote de 2.000 da válvula leva horas, e o
    # prazo do invólucro (SIGINT) ou uma queda não podem levar consigo o que já se seguiu.
    import signal
    parar = [False]
    signal.signal(signal.SIGINT, lambda *_: parar.__setitem__(0, True))
    orcamento = a.limite
    if a.arquivo:
        itens = (json.load(open(ARQUIVO_AGREGADORES, encoding="utf-8")) or {}).get("itens") or []
        tentadas = {str(r.get("url"))[:400] for r in (ler("pistas_rejeitadas.json") or {}).get("rejeitadas", [])}
        while orcamento > 0 and not parar[0]:
            lote = do_arquivo(itens, tentadas, min(BLOCO, orcamento))
            if not lote:
                break
            fila = {"pistas": lote}
            e = seguir(fila, hoje, abrir=_abrir, abrir_final=None, buscar_web_=web, limite=len(lote),
                       reprocessar=True, parar=parar)
            balanco = gravar_rodada(fila, e, estado=False)
            tentadas |= {str(p.get("url"))[:400] for p, _ in e["fechadas_lista"]}
            orcamento -= max(e["rede"], 1)
            print(f"Buscador 2 (arquivo): {e['seguidas']} seguida(s) · {e['resolvidas']} resolvida(s) · "
                  f"{balanco['gravadas']} pista(s) nova(s) ({balanco['recusadas']} recusada(s) na porta) · "
                  f"{len(e['fechadas_lista'])} fechada(s) · SearXNG={'sim' if web else 'não'}", flush=True)
        sys.exit(0)
    titulos = titulos_do_arquivo() if a.reprocessar else None
    if a.sem_titulo:
        fila = da_tranche(fila, True, titulos)
    elif a.reprocessar:
        print(f"Buscador 2: {reabrir_buscas_cegas(fila, hoje_editorial().isoformat(), titulos)} pista(s) reaberta(s) "
              f"(busca de até {BUSCA_CEGA_ATE} feita sem resultado)", flush=True)
    contador_buscas = [0]   # teto de buscas no veículo por rodada, somado entre os blocos
    tentadas_rodada = set()  # pistas que a rodada já tentou: a fila de rede não as devolve no mesmo run
    while True:
        e = seguir(fila, hoje, abrir=_abrir, abrir_final=None, consultar_qd_=qd, buscar_web_=web,
                   cobertura_qd=cob, limite=min(BLOCO, orcamento), refazer_dias=a.refazer_dias,
                   reprocessar=a.reprocessar, parar=parar, titulos_arquivados=titulos,
                   contador_buscas=contador_buscas, ja_tentadas=frozenset(tentadas_rodada))
        tentadas_rodada |= set(e["tentadas_ids"])
        balanco = gravar_rodada(fila, e)
        orcamento -= e["rede"]
        print(f"Buscador 2: {e['seguidas']} seguida(s) · {len(e['fechadas_lista'])} fechada(s) {dict(e['motivos'])} · "
          f"{e['resolvidas']} redirecionamento(s) resolvido(s) · {e['candidatos']} candidato(s) · "
          f"{balanco['gravadas']} pista(s) nova(s) ({balanco['recusadas']} recusada(s) na porta) · "
          f"{e['retentadas']} documento(s) de volta à fila · {e['lacunas']} lacuna(s) · {e['buscas_veiculo']} busca(s) no veículo "
          f"(resultados {e['veiculo_brutos']}, vazias {e['veiculo_vazias']}, erros {e['veiculo_erros']}, motor sem resposta → fila {e['motor_sem_resposta']}; "
          f"hosts {dict(e['veiculo_hosts'].most_common(8))}) · vias {dict(e['por_via'])} · "
          f"SearXNG={'sim' if web else 'não'} · QD={'sim' if qd else 'não'} · tentadas nesta rodada {len(tentadas_rodada)}", flush=True)
        if parar[0] or orcamento <= 0 or e["seguidas"] == 0 or not a.reprocessar:
            break
        fila = da_tranche(ler("pistas_imprensa.json") or {"pistas": []}, a.sem_titulo, titulos)
