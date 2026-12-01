#!/usr/bin/env python3
"""
coletar_diarios_io.py
=====================
Diários oficiais municipais publicados na plataforma do IO (`diario.io.org.br/<cliente>`, sites `sai.io.org.br`),
com a API pública `diof.io.org.br/api/diario-oficial/…` que o próprio portal usa.

POR QUE EXISTE (editoria, 28–30/11/2026): na medição de 29–30/11 (válvula 46396920460) é o segundo sistema mais
apontado pelos sites de prefeitura sem diário lido pelo MARÉ, quase todos na Bahia.

COMO LÊ: a lista de cidades é a que as próprias prefeituras apontam (`config/diarios_io.json`: o código de cliente
achado no link do diário do site oficial e conferido pelo nome da cidade que a API devolve). Para cada cidade, a
busca do arquivo (`edicoes-anteriores-group`, o mesmo POST do portal) procura no sumário das edições do período
"emergência", "calamidade" e "contingência". De cada edição achada, o PDF é baixado, preservado e lido: decreto
pela regra única (`classificar_trechos`) entra em `atos_resposta.json`; plano de contingência vira pista pela
porta única. A edição é da própria prefeitura: não há atribuição por proximidade.

O que nunca faz: gravar em municipios.json, estados.json, indice.json ou saude; contornar recusa (a busca passa
pela porta da rede do diário consorciado, que espera e detecta muro de robô; o PDF, por `coletores_base.buscar`).

USO
  python3 coletar_diarios_io.py --autoteste
  python3 coletar_diarios_io.py [--desde 2026-06-29] [--limite N]
"""
import json, re, sys

from coletores_base import (desde_de, carimbar_atos, preservar_evidencia, log_busca, registrar_lacuna, marcar_fonte_consultada,
                            referencia_ibge, ler, gravar, rodar_autoteste, hoje_editorial, INICIO_DO_CICLO, RAIZ)
from coletar_diarios_consorciados import nova_sessao, sessao_post
from coletar_diarios_municipais import classificar_trechos
from coletar_diarios_dosp import trechos_do_texto, ler_edicao
from scripts.pistas import gravar_lote

FONTE = "Diário oficial municipal (IO / diario.io.org.br)"
API = "https://diof.io.org.br/api/diario-oficial/"
CONFIG = RAIZ / "config" / "diarios_io.json"
TERMOS = ("emergência", "calamidade", "contingência")
# 30/11/2026 (válvula 46460476064): a API devolve 400 sem a origem do portal público e 200 com ela, cliente
# identificado. Não é recusa: é o cabeçalho que o navegador manda.
PORTAL = {"Origin": "https://diario.io.org.br", "Referer": "https://diario.io.org.br/"}   # a busca é no sumário da edição, por trecho


def edicoes_da_resposta(corpo: bytes) -> list:
    """[{edicao, data (aaaa-mm-dd), arquivo, sumario}] da resposta do arquivo. Função pura."""
    j = json.loads(corpo.decode("utf-8", "replace") or "{}")
    saida = []
    for grupo in j.get("data") or []:
        for e in grupo.get("elements") or []:
            data = str(e.get("dat_envio") or "")[:10]
            if not e.get("des_arquivoa4") or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", data):
                continue
            sumario = re.sub(r"<[^>]+>", " ", e.get("des_observacao") or "")
            saida.append({"edicao": str(e.get("cod_documento") or ""), "data": data, "arquivo": e["des_arquivoa4"],
                          "sumario": re.sub(r"\s+", " ", sumario).strip()})
    return saida


def buscar_edicoes(cliente: str, termo: str, desde: str, ate: str, post_fn=None) -> list:
    """Edições da cidade cujo sumário tem o termo, no período (até 100 por pedido, página a página)."""
    post_fn = post_fn or sessao_post
    opener, _ = nova_sessao()
    achadas, pagina = [], 1
    while True:
        corpo = post_fn(opener, API + "edicoes-anteriores-group",
                        {"cod_cliente": int(cliente), "dat_envio_ini": desde, "dat_envio_fim": ate, "edicao": None,
                         "des_observacao": termo, "page": pagina, "itemsPerPage": 100}, como_json=True,
                        cabecalhos=PORTAL)
        itens = edicoes_da_resposta(corpo)
        achadas += itens
        paginas = int((json.loads(corpo.decode("utf-8", "replace") or "{}").get("pages")) or 1)
        if not itens or pagina >= paginas or pagina >= 20:
            return achadas
        pagina += 1


def br(iso: str) -> str:
    a, m, d = iso.split("-"); return f"{d}/{m}/{a}"


def coletar(desde: str = INICIO_DO_CICLO, limite: int = None, municipios: list = None, buscar_edicoes_fn=None,
            ler_edicao_fn=None, ler_fn=None, gravar_fn=None) -> dict:
    ler_ = ler_fn or ler
    gravar_ = gravar_fn or gravar
    buscar_edicoes_fn = buscar_edicoes_fn or buscar_edicoes
    ler_edicao_fn = ler_edicao_fn or ler_edicao
    if municipios is None:
        municipios = json.loads(CONFIG.read_text(encoding="utf-8"))["municipios"]
    por_cod, _ = referencia_ibge()
    ate = hoje_editorial().isoformat()
    atos = ler_("atos_resposta.json", {"eventos": []})
    vistos = {(e.get("nome"), e.get("uf"), e.get("data"), e.get("causa")) for e in atos.get("eventos", [])}
    pistas, balanco = [], {"cidades": 0, "edicoes": 0, "decretos": 0, "pistas": 0, "lacunas": 0}
    for m in (municipios[:limite] if limite else municipios):
        cod = str(m["ibge"]).zfill(7)
        ref = por_cod.get(cod)
        if not ref:
            continue
        achadas = []
        try:
            for termo in TERMOS:
                achadas += buscar_edicoes_fn(m["cliente"], termo, desde, ate)
        except Exception as e:  # noqa: BLE001 — cidade que não abre é lacuna dela, nunca a queda da rodada
            registrar_lacuna(f"{FONTE}/{ref['nome']}-{ref['uf']}", f"{type(e).__name__}: {str(e)[:120]}", canal="DOM",
                             camada=1, uf=ref["uf"], municipio=ref["nome"], ibge=cod,
                             strings=[f"https://diario.io.org.br/{m['cliente']}"])
            balanco["lacunas"] += 1
            continue
        balanco["cidades"] += 1
        decretos_c = pistas_c = 0
        for ed in {e["arquivo"]: e for e in achadas}.values():
            url = API + f"download/{ed['arquivo']}.pdf"
            try:
                bruto, texto = ler_edicao_fn(url)
            except Exception as e:  # noqa: BLE001
                registrar_lacuna(f"{FONTE}/{ref['nome']}-{ref['uf']}", f"edição {ed['edicao']} de {br(ed['data'])} não "
                                 f"lida: {type(e).__name__}", canal="DOM", camada=1, uf=ref["uf"], municipio=ref["nome"],
                                 ibge=cod, strings=[url])
                balanco["lacunas"] += 1
                continue
            balanco["edicoes"] += 1
            h = preservar_evidencia(bruto, url, "pdf", "coletar_diarios_io")
            decretos, planos = classificar_trechos([{"data": ed["data"], "url": url, "trechos": trechos_do_texto(texto)}])
            for d in decretos:
                data_ato = d.get("data_ato") or br(ed["data"])
                chave = (ref["nome"], ref["uf"], data_ato, d["tipo"])
                if chave in vistos:
                    continue
                atos["eventos"].append({"nome": ref["nome"], "uf": ref["uf"], "ibge": cod, "data": data_ato,
                                        "causa": d["tipo"], "decreto": d["decreto"], "fonte": FONTE, "url": url,
                                        "lat": ref["lat"], "lon": ref["lon"], "canal": "DOM", "hash_evidencia": h,
                                        "data_publicacao": br(ed["data"])})
                vistos.add(chave); decretos_c += 1
            for p in planos:
                pistas.append({"url_final": url, "tipo": "plano", "alvo": cod, "nivel": "B", "data": ed["data"],
                               "origem": "coletar_diarios_io",
                               "titulo": f"Diário oficial de {ref['nome']}, edição {ed['edicao']}",
                               "trecho": p["trecho"], "hash_evidencia": h})
                pistas_c += 1
        balanco["decretos"] += decretos_c; balanco["pistas"] += pistas_c
        resultado = f"{len(achadas)} edição(ões) com os termos no sumário; {decretos_c} decreto(s), {pistas_c} pista(s)"
        marcar_fonte_consultada([cod], FONTE, "nao_verificado", resultado=resultado)
        log_busca("DOM", 1, list(TERMOS), "registro" if decretos_c else ("com_excerto" if achadas else "coberto_sem_mencao"),
                  uf=ref["uf"], municipio=ref["nome"], ibge=cod, n_resultados=len(achadas), resultados=resultado)
    gravar_("atos_resposta.json", carimbar_atos(atos))
    if pistas:
        r = gravar_lote(pistas, origem="coletar_diarios_io", ler_fn=ler_, gravar_fn=gravar_)
        balanco["porta"] = {k: r.get(k) for k in ("gravadas", "recusadas", "motivos")}
    print(f"IO: {balanco}")
    return balanco


RESPOSTA = json.dumps({"count": 1, "pages": 1, "page": 1, "data": [{"key": "2026-09-18T00:00:00", "elements": [
    {"cod_documento": 5088, "dat_envio": "2026-09-18T13:05:19", "des_arquivoa4": "2026_09_185088004251",
     "des_observacao": "<p><span>DECRETO Nº 27.950/2026 DECLARA SITUAÇÃO DE EMERGÊNCIA NO MUNICÍPIO.</span><br></p>"},
    {"cod_documento": 5089, "dat_envio": "sem data", "des_arquivoa4": "x"}]}]}).encode()


def autoteste() -> int:
    def t1():  # a resposta do arquivo vira edição com data, arquivo e sumário sem HTML
        r = edicoes_da_resposta(RESPOSTA)
        return r == [{"edicao": "5088", "data": "2026-09-18", "arquivo": "2026_09_185088004251",
                      "sumario": "DECRETO Nº 27.950/2026 DECLARA SITUAÇÃO DE EMERGÊNCIA NO MUNICÍPIO."}]
    def t2():  # resposta vazia não vira edição
        return edicoes_da_resposta(b'{"data":[]}') == [] and edicoes_da_resposta(b"") == []
    def t3():  # a busca vai em JSON, com o cliente, o período e o termo
        visto = {}
        def post(opener, url, campos, como_json=False, cabecalhos=None, **kw):
            visto.update(campos, url=url, json=como_json, origem=(cabecalhos or {}).get("Origin")); return RESPOSTA
        r = buscar_edicoes("425", "emergência", "2026-06-29", "2026-11-30", post)
        return (len(r) == 1 and visto["json"] and visto["cod_cliente"] == 425 and visto["des_observacao"] == "emergência"
                and visto["url"].endswith("edicoes-anteriores-group") and visto["origem"] == "https://diario.io.org.br")
    def t4():  # rodada falsa: decreto ao ato com a data do decreto, plano à porta, nada em data/
        import coletores_base as cb
        g = globals()
        salvos = {k: g[k] for k in ("preservar_evidencia", "marcar_fonte_consultada", "log_busca", "registrar_lacuna")}
        g["preservar_evidencia"] = lambda *a, **k: "h"
        g["marcar_fonte_consultada"] = g["log_busca"] = g["registrar_lacuna"] = lambda *a, **k: None
        mem = {"atos_resposta.json": {"eventos": []}, "pistas_imprensa.json": {"pistas": []}}
        texto = ("x " * 200 + "DECRETO Nº 27.950/2026, DE 15 DE SETEMBRO DE 2026 DECLARA SITUAÇÃO DE EMERGÊNCIA nas áreas "
                 "afetadas pela estiagem. " + "y " * 200 + "Aprova o Plano Municipal de Contingência de Defesa Civil.")
        try:
            b = coletar(municipios=[{"ibge": "2918001", "cliente": "425"}],
                        buscar_edicoes_fn=lambda c, t, d, a: edicoes_da_resposta(RESPOSTA),
                        ler_edicao_fn=lambda url: (b"%PDF", texto),
                        ler_fn=lambda n, p=None: mem.get(n, p), gravar_fn=lambda n, d: mem.__setitem__(n, d))
        finally:
            g.update(salvos)
        ev = mem["atos_resposta.json"]["eventos"]
        return (b["decretos"] == 1 and len(ev) == 1 and ev[0]["nome"] == "Jequié" and ev[0]["data"] == "15/09/2026"
                and ev[0]["data_publicacao"] == "18/09/2026" and ev[0]["canal"] == "DOM" and b["pistas"] == 1 and b["porta"]["gravadas"] == 1)
    def t5():  # trava estrutural: nunca escreve nos bancos do índice
        fonte = (RAIZ / "coletar_diarios_io.py").read_text(encoding="utf-8").split("def autoteste")[0]
        return not re.search(r"gravar\w*\(\s*[\"'](municipios|estados|indice|saude_uf|monitor_saude)\.json", fonte)
    return rodar_autoteste({"resposta do arquivo vira edição com sumário": t1, "resposta vazia": t2,
                            "busca em JSON com cliente, período e termo": t3,
                            "rodada falsa: decreto ao ato, plano à porta": t4, "não escreve nos bancos do índice": t5})


if __name__ == "__main__":
    if "--autoteste" in sys.argv:
        sys.exit(autoteste())
    desde = desde_de(sys.argv, INICIO_DO_CICLO)   # --desde AAAA-MM-DD ou --ultimos-dias N (elo da noite)
    limite = int(sys.argv[sys.argv.index("--limite") + 1]) if "--limite" in sys.argv else None
    coletar(desde, limite)
