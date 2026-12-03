#!/usr/bin/env python3
"""
coletar_diarios_dosp.py
=======================
Diários oficiais municipais publicados no DiOE (P&P Colibri): `imprensaoficialmunicipal.com.br/<cidade>`,
com as edições em PDF em `dosp.com.br/diario/<uf>/<cidade>/…`.

POR QUE EXISTE (editoria, 28–30/11/2026): 3.352 municípios não têm o diário lido pelo MARÉ — nem o
Querido Diário os indexa nem eles publicam em diário de associação. A medição de 29/11 (válvula
46262923687) leu a página inicial dos sites dessas prefeituras: o sistema que mais aparece no link do
"Diário Oficial" é este, em 143 delas. Um leitor por sistema cobre todas as cidades que o usam.

COMO LÊ: a lista de cidades é a que as próprias prefeituras apontam (`config/diarios_dosp.json`: o link
do diário no site oficial, nunca um nome adivinhado). Para cada cidade, a busca por frase exata da
plataforma (`pesquisar.php?c=<cidade>`, a mesma do formulário público, que procura na íntegra da
edição) devolve as edições do período com "situação de emergência", "estado de calamidade pública" ou
"plano de contingência". De cada edição achada, o PDF é baixado, preservado e lido: decreto com número
(`classificar_trechos`, o mesmo critério do Querido Diário) entra em `atos_resposta.json`; menção a plano
de contingência vira pista pela porta única (`scripts.pistas.gravar_lote`), para o juiz.

O que nunca faz: atribuir por proximidade (a edição é da própria prefeitura), gravar em municipios.json,
estados.json, indice.json ou saude; contornar recusa (a sessão passa por `_pela_porta_da_rede`, que
espera, detecta muro de robô e respeita 401/403/429/451).

USO
  python3 coletar_diarios_dosp.py --autoteste
  python3 coletar_diarios_dosp.py [--desde 2026-06-29] [--limite N]
"""
import base64, json, re, sys, urllib.parse

from coletores_base import (TERMO_EMERGENCIA, TERMO_CALAMIDADE, TERMO_PLANO, desde_de, carimbar_atos, buscar,
                            preservar_evidencia, log_busca, registrar_lacuna, marcar_fonte_consultada, referencia_ibge,
                            ler, gravar, rodar_autoteste, hoje_editorial, RAIZ)
from coletar_diarios_consorciados import nova_sessao, sessao_get, sessao_post
from coletar_diarios_municipais import classificar_trechos
from scripts.pistas import gravar_lote

FONTE = "Diário oficial municipal (DiOE / imprensaoficialmunicipal.com.br)"
BASE = "https://www.imprensaoficialmunicipal.com.br"
CONFIG = RAIZ / "config" / "diarios_dosp.json"
TERMOS = ("situação de emergência", "estado de calamidade pública", "plano de contingência")
INICIO_CICLO = "2026-06-29"
JANELA = 260   # caracteres de cada lado da menção, no trecho levado ao classificador

# 30/11/2026 (válvula 46411824084, 137 cidades, zero edições): a busca NÃO devolve cartões em HTML. A página
# traz os resultados como dado, `var dioe = [{iddo, flag_extra, data, ano_do, edicao_do}]`, e o navegador
# desenha os cartões; o link da edição é `exibe_do.php?i=<base64(iddo)>&v=<termo>` (ou `link`, se vier).
_DIOE = re.compile(r"var dioe = (\[.*?\]);", re.S)
EXIBE = "https://www.dosp.com.br/exibe_do.php?i={i}&v={v}"


def parse_resultados(pagina: str, termo: str = "") -> list:
    """[{edicao, data (dd/mm/aaaa), url}] do dado `var dioe` da página de busca. Função pura."""
    saida = []
    for bloco in _DIOE.findall(pagina or ""):
        try:
            itens = json.loads(bloco)
        except ValueError:
            continue
        for d in itens if isinstance(itens, list) else []:
            if not isinstance(d, dict) or not d.get("iddo") or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(d.get("data", ""))):
                continue
            a, m, dia = str(d["data"]).split("-")
            ed = str(d.get("edicao_do") or "") + (" (extra)" if str(d.get("flag_extra")) == "1" else "")
            url = d.get("link") or EXIBE.format(i=base64.b64encode(str(d["iddo"]).encode()).decode(),
                                                v=urllib.parse.quote(termo))
            item = {"edicao": ed, "data": f"{dia}/{m}/{a}", "url": url}
            if item not in saida:
                saida.append(item)
    return saida


def trechos_do_texto(texto: str) -> list:
    """Os trechos em volta de cada menção a um dos termos, para o classificador. Função pura."""
    t = " ".join((texto or "").split())
    # 30/11/2026 (FAMEM, São João do Soter): o termo vem também sem acento ("SITUAÇÃO DE EMERGENCIA"), e o
    # trecho em volta do decreto não era cortado. A busca casa com e sem acento.
    alvo = re.compile(rf"{TERMO_EMERGENCIA}|{TERMO_CALAMIDADE}|{TERMO_PLANO}", re.I)
    vistos, saida = set(), []
    for m in alvo.finditer(t):
        a, b = max(0, m.start() - JANELA), min(len(t), m.end() + JANELA)
        if any(abs(a - v) < JANELA for v in vistos):
            continue
        vistos.add(a); saida.append(t[a:b])
    return saida


def br(iso: str) -> str:
    a, m, d = iso.split("-"); return f"{d}.{m}.{a}"


def buscar_edicoes(slug: str, termo: str, desde: str, ate: str, get_fn=None, post_fn=None) -> list:
    """Edições da cidade com a frase exata no período. A sessão (cookie) vem da página do formulário."""
    get_fn, post_fn = get_fn or sessao_get, post_fn or sessao_post
    opener, _ = nova_sessao()
    url = f"{BASE}/pesquisar.php?c={slug}"
    get_fn(opener, url)
    corpo = post_fn(opener, url, {"termo": termo, "secao": "", "subsecao": "", "datai": br(desde),
                                  "dataf": br(ate), "btnSubmitsrc": "Pesquisar"})
    return parse_resultados(corpo.decode("utf-8", "replace"), termo)


def ler_edicao(url: str, buscar_fn=None) -> tuple:
    """(bytes do PDF, texto). O link `exibe_do.php` redireciona ao PDF da edição."""
    from julgar_e_aplicar_descobertas import texto_do_documento
    bruto = (buscar_fn or buscar)(url, timeout=90, origem="coletar_diarios_dosp")
    return bruto, texto_do_documento(bruto, url) or ""


def coletar(desde: str = INICIO_CICLO, limite: int = None, municipios: list = None, buscar_edicoes_fn=None,
            ler_edicao_fn=None, ler_fn=None, gravar_fn=None, fonte=FONTE, origem="coletar_diarios_dosp", termos=TERMOS,
            config=CONFIG, raiz=lambda m: f"{BASE}/{m['slug']}", edicoes=None, rotulo="DiOE", onde="com os termos") -> dict:
    """O laço comum dos diários municipais por provedor (DOSP, IO, DiOENET, Ágape): por município, as edições com os termos,
    a leitura de cada uma, decreto ao ato e plano à porta. O provedor entra por `edicoes(m, ref, desde, ate)`, que devolve
    [{url, edicao, data (dd/mm/aaaa), extra: trechos já lidos na busca}] e levanta quando a cidade não confere."""
    ler_, gravar_ = ler_fn or ler, gravar_fn or gravar
    buscar_edicoes_fn, ler_edicao_fn = buscar_edicoes_fn or buscar_edicoes, ler_edicao_fn or ler_edicao
    edicoes = edicoes or (lambda m, ref, d, a: [e for t in termos for e in buscar_edicoes_fn(m["slug"], t, d, a)])
    if municipios is None:
        municipios = json.loads(config.read_text(encoding="utf-8"))["municipios"]
    por_cod, _ = referencia_ibge()
    ate = hoje_editorial().isoformat()
    atos = ler_("atos_resposta.json", {"eventos": []})
    vistos = {(e.get("nome"), e.get("uf"), e.get("data"), e.get("causa")) for e in atos.get("eventos", [])}
    pistas, balanco, lidas = [], {"cidades": 0, "edicoes": 0, "decretos": 0, "pistas": 0, "lacunas": 0}, set()
    for m in (municipios[:limite] if limite else municipios):
        cod = str(m["ibge"]).zfill(7)
        ref = por_cod.get(cod)
        if not ref:
            continue
        lacuna = lambda motivo, url: registrar_lacuna(f"{fonte}/{ref['nome']}-{ref['uf']}", motivo, canal="DOM", camada=1,  # noqa: E731
                                                       uf=ref["uf"], municipio=ref["nome"], ibge=cod, strings=[url])
        try:
            achadas = list({e["url"]: e for e in edicoes(m, ref, desde, ate)}.values())
        except Exception as e:  # noqa: BLE001 — cidade que não abre é lacuna dela, nunca a queda da rodada
            lacuna(f"{type(e).__name__}: {str(e)[:120]}", raiz(m)); balanco["lacunas"] += 1
            continue
        balanco["cidades"] += 1
        decretos_c = pistas_c = 0
        for ed in sorted(achadas, key=lambda e: (iso_de(e["data"]), str(e.get("edicao")))):
            if ed["url"] in lidas:
                continue
            lidas.add(ed["url"])
            try:
                lido = ler_edicao_fn(ed["url"])
                (ed["url"], bruto, texto) = lido if len(lido) == 3 else (ed["url"], *lido)   # o DiOENET devolve o PDF final
            except Exception as e:  # noqa: BLE001
                lacuna(f"edição {ed.get('edicao') or ''} de {ed['data']} não lida: {type(e).__name__}", ed["url"])
                balanco["lacunas"] += 1
                continue
            balanco["edicoes"] += 1
            h = preservar_evidencia(bruto, ed["url"], "pdf", origem)
            decretos, planos = classificar_trechos([{"data": iso_de(ed["data"]), "url": ed["url"],
                                                     "trechos": trechos_do_texto(texto) + ed.get("extra", [])}])
            um = {}   # o mesmo decreto vem do PDF e da ementa: fica o que traz a data do próprio ato
            for d in decretos:
                if d["decreto"] not in um or (d.get("data_ato") and not um[d["decreto"]].get("data_ato")):
                    um[d["decreto"]] = d
            for d in um.values():
                data_ato = d.get("data_ato") or ed["data"]   # a data do próprio decreto, se a epígrafe a traz
                chave = (ref["nome"], ref["uf"], data_ato, d["tipo"])
                if chave in vistos:
                    continue
                atos["eventos"].append({"nome": ref["nome"], "uf": ref["uf"], "ibge": cod, "data": data_ato,
                                        "causa": d["tipo"], "decreto": d["decreto"], "fonte": fonte, "url": ed["url"],
                                        "lat": ref["lat"], "lon": ref["lon"], "canal": "DOM", "hash_evidencia": h,
                                        "data_publicacao": ed["data"]})
                vistos.add(chave); decretos_c += 1
            for p in planos[:3]:   # a mesma edição repete o plano; três trechos bastam ao juiz
                pistas.append({"url_final": ed["url"], "tipo": "plano", "alvo": cod, "nivel": "B", "data": iso_de(ed["data"]),
                               "origem": origem, "titulo": f"Diário oficial de {ref['nome']}, "
                               + (f"edição {ed['edicao']}, " if ed.get("edicao") else "") + ed["data"],
                               "trecho": p["trecho"], "hash_evidencia": h})
                pistas_c += 1
        balanco["decretos"] += decretos_c; balanco["pistas"] += pistas_c
        resultado = f"{len(achadas)} edição(ões) {onde}; {decretos_c} decreto(s), {pistas_c} pista(s)"
        marcar_fonte_consultada([cod], fonte, "nao_verificado", resultado=resultado)
        log_busca("DOM", 1, list(termos), "registro" if decretos_c else ("com_excerto" if achadas else "coberto_sem_mencao"),
                  uf=ref["uf"], municipio=ref["nome"], ibge=cod, n_resultados=len(achadas), resultados=resultado)
    gravar_("atos_resposta.json", carimbar_atos(atos))
    if pistas:
        r = gravar_lote(pistas, origem=origem, ler_fn=ler_, gravar_fn=gravar_)
        balanco["porta"] = {k: r.get(k) for k in ("gravadas", "recusadas", "motivos")}
    print(f"{rotulo}: {balanco}")
    return balanco


def iso_de(dbr: str) -> str:
    d, m, a = dbr.split("/"); return f"{a}-{m}-{d}"


PAGINA = ("<script>function pageselectCallback(){ var dioe = null; }\n var dioe = [\n {\n \"iddo\": 840056,\n"
          " \"flag_extra\": 0,\n \"data\": \"2026-06-29\",\n \"ano_do\": 10,\n \"edicao_do\": \"1837\"\n },"
          " {\"iddo\": 840099, \"flag_extra\": 1, \"data\": \"2026-06-30\", \"ano_do\": 10, \"edicao_do\": \"1838\"}\n];"
          "\n var optInit = 1;</script>")


def autoteste() -> int:
    def t1():  # o dado `var dioe`, como a página real o traz (30/11/2026)
        r = parse_resultados(PAGINA, "situação de emergência")
        return (len(r) == 2 and r[0] == {"edicao": "1837", "data": "29/06/2026", "url":
                "https://www.dosp.com.br/exibe_do.php?i=ODQwMDU2&v=situa%C3%A7%C3%A3o%20de%20emerg%C3%AAncia"}
                and r[1]["edicao"] == "1838 (extra)")
    def t2():  # página sem resultado (`var dioe = []`) ou só com o `null` da função: lista vazia, nunca exceção
        return (parse_resultados("var dioe = null; var dioe = [];") == [] and parse_resultados("") == []
                and parse_resultados("var dioe = [{oops];") == [])
    def t3c():  # 30/11/2026: o termo sem acento também corta o trecho em volta do decreto
        tr = trechos_do_texto("x " * 50 + "DECRETO Nº 162, de 18 DE NOVEMBRO DE 2026. DECLARA SITUAÇÃO DE EMERGENCIA NA "
                              "ÁREA URBANA DO MUNICIPIO DE SÃO JOÃO DO SÓTER - MA, AFETADAS POR ESTIAGEM")
        d, _ = classificar_trechos([{"data": "2026-11-24", "url": "u", "trechos": tr}])
        return len(tr) == 1 and [x["decreto"] for x in d] == ["Decreto municipal nº 162"]
    def t3():
        t = ("x " * 300 + "DECRETO Nº 4.120/2026 Declara situação de emergência no Município em razão da estiagem. "
             + "y " * 300 + "Aprova o Plano Municipal de Contingência de Proteção e Defesa Civil.")
        tr = trechos_do_texto(t)
        d, p = classificar_trechos([{"data": "2026-07-02", "url": "u", "trechos": tr}])
        return len(tr) == 2 and len(d) == 1 and d[0]["decreto"] == "Decreto municipal nº 4.120/2026" and len(p) == 1
    def t3b():  # 30/11/2026, textos reais da 1ª rodada: só o próprio ato conta, com a data da epígrafe
        ato = ("DECRETO Nº 878, DE 31 DE AGOSTO DE 2026 Declara SITUAÇÃO DE EMERGÊNCIA em razão dos eventos "
               "climáticos envolvendo chuvas de granizo.")
        falsos = ["CONSIDERANDO o Decreto Municipal nº 878, de 31 de agosto de 2026, que declarou SITUAÇÃO DE EMERGÊNCIA",
                  "Fica revogado em seu inteiro teor o Decreto Municipal nº 5.142, de 27 de janeiro de 2025, que declarou situação de emergência",
                  "Conforme a Prefeitura de Ribeirão Preto, o Decreto Municipal nº 143/2026 declarou Situação de Emergência naquele município",
                  "prorroga o Decreto nº 12/2026, que declara situação de emergência",
                  "DECRETO Nº 11, DE 20 DE OUTUBRO DE 2026. Declara estado de calamidade pública decorrente da pandemia da Covid-19"]
        com_sigla = ["DECRETO Nº 824/2026 – GAP/PMS, DE 09 DE NOVEMBRO DE 2026. DECLARA SITUAÇÃO DE EMERGÊNCIA EM ÁREAS "
                     "DO MUNICÍPIO DE SANTARÉM AFETADAS POR INCÊNDIOS FLORESTAIS",
                     "DECRETO Nº 0068/2026GAB/PMI DECLARA SITUAÇÃO DE EMERGÊNCIA NAS ÁREAS RURAL, RIBEIRINHA E URBANA",
                     "CONSIDERANDO que o Decreto Municipal nº 774/2026 – GAP/PMS disciplina a situação de emergência por estiagem"]
        d, _ = classificar_trechos([{"data": "2026-09-11", "url": "u", "trechos": [ato] + falsos + com_sigla}])
        # a citação datada do 878 (falsos[0]) conta, com a data do próprio decreto: na gravação vira o mesmo evento
        por = {}
        for x in d:
            por.setdefault(x["decreto"], set()).add(x["data_ato"])
        return por == {"Decreto municipal nº 878": {"31/08/2026"}, "Decreto municipal nº 824/2026": {"09/11/2026"},
                       "Decreto municipal nº 0068/2026": {""}}
    def t4():  # rodada inteira com rede e banco falsos: decreto vai ao ato, plano vai à porta, nada em data/
        banco = {"atos_resposta.json": {"eventos": []}, "pistas_imprensa.json": {"pistas": []}}
        texto = ("DECRETO Nº 77/2026 Declara situação de emergência nas áreas afetadas pela estiagem. "
                 "Institui o Plano de Contingência municipal para a estiagem 2026.")
        import coletores_base as cb
        orig = (cb.preservar_evidencia, cb.marcar_fonte_consultada, cb.log_busca, cb.registrar_lacuna)
        g = globals()
        salvos = {k: g[k] for k in ("preservar_evidencia", "marcar_fonte_consultada", "log_busca", "registrar_lacuna")}
        g["preservar_evidencia"] = lambda *a, **k: "h" * 64
        g["marcar_fonte_consultada"] = g["log_busca"] = g["registrar_lacuna"] = lambda *a, **k: None
        try:
            b = coletar(municipios=[{"ibge": "3504800", "slug": "balsamo"}],
                        buscar_edicoes_fn=lambda slug, termo, d, a: [{"edicao": "1837", "data": "29/06/2026", "url": "https://www.dosp.com.br/exibe_do.php?i=ODQwMDU2"}],
                        ler_edicao_fn=lambda u: (b"%PDF-", texto),
                        ler_fn=lambda n, padrao=None: banco.get(n, padrao), gravar_fn=lambda n, d: banco.__setitem__(n, d))
        finally:
            g.update(salvos)
        ev = banco["atos_resposta.json"]["eventos"]
        return (b["decretos"] == 1 and len(ev) == 1 and ev[0]["canal"] == "DOM" and ev[0]["data"] == "29/06/2026"
                and ev[0]["decreto"] == "Decreto municipal nº 77/2026" and b["pistas"] == 1
                and len(banco["pistas_imprensa.json"]["pistas"]) == 1)
    def t5():  # trava estrutural: o fonte não escreve nos bancos do índice
        fonte = (RAIZ / "coletar_diarios_dosp.py").read_text(encoding="utf-8").split("def autoteste")[0]
        return not re.search(r"gravar\w*\(\s*[\"'](municipios|estados|indice|saude_uf|monitor_saude)\.json", fonte)
    return rodar_autoteste({"o dado var dioe da busca vira edição, data e link": t1, "busca vazia é lista vazia": t2,
                            "trecho em volta da menção classifica decreto e plano": t3,
                            "termo sem acento também corta o trecho": t3c,
                            "citação sem data, revogação, outro município e Covid não viram decreto; sigla após o número e citação datada viram": t3b,
                            "rodada falsa: decreto ao ato, plano à porta única": t4,
                            "não escreve nos bancos do índice": t5})


if __name__ == "__main__":
    if "--autoteste" in sys.argv:
        sys.exit(autoteste())
    desde = desde_de(sys.argv, INICIO_CICLO)   # --desde AAAA-MM-DD ou --ultimos-dias N (elo da noite)
    limite = int(sys.argv[sys.argv.index("--limite") + 1]) if "--limite" in sys.argv else None
    coletar(desde, limite)
