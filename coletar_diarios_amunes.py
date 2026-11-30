#!/usr/bin/env python3
"""
coletar_diarios_amunes.py
=========================
Diário Oficial dos Municípios do Espírito Santo (DOM/ES, AMUNES), publicado pela Imprensa Oficial do ES em
`ioes.dio.es.gov.br/dom`: uma edição por dia, de 500 a 760 páginas, com os atos de todas as prefeituras
associadas.

POR QUE EXISTE (editoria, 28–30/11/2026): na medição de 29–30/11 (válvula 46396920460), 26 prefeituras do ES
apontam este diário no próprio site; nenhum leitor do MARÉ o lia.

COMO LÊ: a busca pública da Imprensa Oficial (`/busca/busca/buscar/query/<p>/di:<ini>/df:<fim>/?q=…&subtheme=dom`,
a mesma que o site usa) devolve, por página de edição, o texto integral da página. Para cada termo procurado, as
páginas achadas são juntadas por edição, em ordem; o decreto que declara emergência ou calamidade
(`coletores_base.decretos_declaratorios`, a regra única dos leitores de diário) é atribuído ao município pelo
cabeçalho da prefeitura mais próximo antes dele (`localizar_municipio`, a regra do diário consorciado) ou, sem
cabeçalho, pelo "Município de <nome>/ES" escrito no próprio ato. Sem município identificável, não entra: na
dúvida, o classificador não classifica. Menção a plano de contingência vira pista pela porta única.

O que nunca faz: gravar em municipios.json, estados.json, indice.json ou saude; contornar recusa (a busca passa
por `coletores_base.buscar`, que respeita robots, ritmo e 401/403/429/451 e detecta muro de robô).

USO
  python3 coletar_diarios_amunes.py --autoteste
  python3 coletar_diarios_amunes.py [--desde 2026-06-29]
"""
import json, re, sys, urllib.parse

from coletores_base import (desde_de, carimbar_atos, buscar, preservar_evidencia, log_busca, registrar_lacuna,
                            referencia_ibge, ler, gravar, rodar_autoteste, hoje_editorial, normalizar_nome,
                            decretos_declaratorios, INICIO_DO_CICLO, RAIZ)
from coletar_diarios_consorciados import localizar_municipio, candidatos_da_uf, PAD_PLANO
from scripts.pistas import gravar_lote

FONTE = "Diário Oficial dos Municípios do Espírito Santo (DOM/ES, AMUNES)"
BUSCA = "https://ioes.dio.es.gov.br/busca/busca/buscar/query/{p}/di:{di}/df:{df}/?1=1&q={q}&subtheme=dom"
EDICAO = "https://ioes.dio.es.gov.br/portal/edicoes/download/{id}"
TERMOS = ('"situação de emergência"', '"estado de calamidade pública"', '"plano de contingência"')
UF = "ES"
POR_PAGINA = 10
MAX_PAGINAS = 60   # 600 páginas de diário por termo; acima disso a rodada registra lacuna, não trunca calada
# 30/11/2026 (1ª rodada, válvula 46455251641: 2 decretos atribuídos, 6 sem município): no DOM/ES o ato vem
# depois do rótulo da seção, "Protocolo 1904828 Jaguaré Decreto DECRETO Nº 440…" ou "Atos Prefeituras Alegre
# Decreto DECRETO N° 14.496…", e o cabeçalho "PREFEITURA MUNICIPAL DE X" perde a quebra de linha que a regra do
# consorciado espera. O rótulo é o primeiro critério; o nome escrito no ato, o segundo.
_ROTULO = re.compile(r"(?:Protocolo\s+\d+|Atos\s+Prefeituras)\s+((?:\S+\s+){0,4}?\S+)\s+Decreto\s*$", re.I)
_NO_ATO = re.compile(r"(?:munic[íi]pio|municipal)\s+de\s+((?:[A-ZÀ-Úa-zà-ú']+\s*){1,5})", re.I)


def paginas_da_busca(corpo: bytes) -> tuple:
    """(total, [{edicao, pagina, data (aaaa-mm-dd), texto}]) de uma resposta da busca. Função pura."""
    j = json.loads(corpo.decode("utf-8", "replace") or "{}")
    hits = (j.get("hits") or {})
    saida = []
    for h in hits.get("hits") or []:
        s = h.get("_source") or {}
        if not s.get("diario_id") or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(s.get("data", ""))):
            continue
        saida.append({"edicao": str(s["diario_id"]), "pagina": int(s.get("pagina") or 0), "data": s["data"],
                      "texto": re.sub(r"\s+", " ", s.get("conteudo") or "")})
    total = hits.get("total")
    total = total.get("value") if isinstance(total, dict) else total
    return int(total or 0), saida


def buscar_termo(termo: str, desde: str, ate: str, buscar_fn=None) -> list:
    """Todas as páginas de diário com o termo no período (a busca devolve 10 por vez)."""
    buscar_fn = buscar_fn or buscar
    achadas, p = [], 0
    while True:
        url = BUSCA.format(p=p, di=desde, df=ate, q=urllib.parse.quote(termo))
        total, itens = paginas_da_busca(buscar_fn(url, timeout=60, origem="coletar_diarios_amunes"))
        achadas += itens
        p += 1
        if not itens or p * POR_PAGINA >= total:
            return achadas
        if p >= MAX_PAGINAS:
            raise RuntimeError(f"{total} páginas para {termo}: acima do teto de {MAX_PAGINAS * POR_PAGINA}")


def por_edicao(paginas: list) -> dict:
    """{edição: (data, texto das páginas achadas, em ordem, sem repetir)}. Função pura."""
    grupos = {}
    for pg in paginas:
        grupos.setdefault(pg["edicao"], {"data": pg["data"], "paginas": {}})["paginas"][pg["pagina"]] = pg["texto"]
    return {ed: (g["data"], " ".join(g["paginas"][n] for n in sorted(g["paginas"]))) for ed, g in grupos.items()}


def _nome_em(trecho: str, candidatos: dict):
    """O nome de município mais longo, das 5 primeiras palavras do trecho, que existe na UF. Função pura."""
    palavras = re.sub(r"[/\-–,.;:]", " ", trecho).split()[:5]
    for n in range(len(palavras), 0, -1):
        cod = candidatos.get(normalizar_nome(" ".join(palavras[:n])))
        if cod:
            return " ".join(palavras[:n]), cod
    return None, None


def municipio_do_ato(texto: str, pos: int, candidatos: dict) -> tuple:
    """Rótulo da seção antes do ato; senão, o "Município de <nome>" escrito no ato; senão, o cabeçalho da
    prefeitura mais próximo antes dele. Função pura."""
    r = _ROTULO.search(texto[max(0, pos - 160):pos])
    if r:
        nome, cod = _nome_em(r.group(1), candidatos)
        if cod:
            return nome, cod
    for m in _NO_ATO.finditer(texto, pos, pos + 2500):
        nome, cod = _nome_em(m.group(1), candidatos)
        if cod:
            return nome, cod
    return localizar_municipio(texto, pos, candidatos)


def br(iso: str) -> str:
    a, m, d = iso.split("-"); return f"{d}/{m}/{a}"


def coletar(desde: str = INICIO_DO_CICLO, buscar_fn=None, ler_fn=None, gravar_fn=None, evidencia_fn=None) -> dict:
    ler_ = ler_fn or ler
    gravar_ = gravar_fn or gravar
    evidencia_fn = evidencia_fn or preservar_evidencia
    por_cod, _ = referencia_ibge()
    candidatos = candidatos_da_uf(por_cod, UF)
    ate = hoje_editorial().isoformat()
    atos = ler_("atos_resposta.json", {"eventos": []})
    vistos = {(e.get("nome"), e.get("uf"), e.get("data"), e.get("causa")) for e in atos.get("eventos", [])}
    balanco = {"paginas": 0, "edicoes": 0, "decretos": 0, "sem_municipio": 0, "pistas": 0, "lacunas": 0}
    paginas = []
    for termo in TERMOS:
        try:
            achadas = buscar_termo(termo, desde, ate, buscar_fn)
        except Exception as e:  # noqa: BLE001 — termo que falha é lacuna, nunca a queda da rodada
            registrar_lacuna(FONTE, f"{termo}: {type(e).__name__}: {str(e)[:120]}", canal="DOM", camada=1, uf=UF,
                             strings=[BUSCA.format(p=0, di=desde, df=ate, q=urllib.parse.quote(termo))])
            balanco["lacunas"] += 1
            continue
        paginas += achadas
        log_busca("DOM", 1, [termo], "com_excerto" if achadas else "coberto_sem_mencao", uf=UF,
                  n_resultados=len(achadas), resultados=f"{len(achadas)} página(s) de {FONTE}")
    balanco["paginas"] = len(paginas)
    pistas = []
    for ed, (data, texto) in sorted(por_edicao(paginas).items()):
        balanco["edicoes"] += 1
        url = EDICAO.format(id=ed)
        h = evidencia_fn(json.dumps({"edicao": ed, "data": data, "texto": texto}, ensure_ascii=False).encode("utf-8"),
                         url, "json", "coletar_diarios_amunes")
        for d in decretos_declaratorios(texto):
            nome, cod = municipio_do_ato(texto, d["pos"], candidatos)
            if not cod:
                balanco["sem_municipio"] += 1
                continue
            ref = por_cod[cod]
            data_ato = d["data"] or br(data)
            chave = (ref["nome"], ref["uf"], data_ato, d["tipo"])
            if chave in vistos:
                continue
            atos["eventos"].append({"nome": ref["nome"], "uf": ref["uf"], "ibge": cod, "data": data_ato,
                                    "causa": d["tipo"], "decreto": f"Decreto municipal nº {d['numero']}",
                                    "fonte": FONTE, "url": url, "lat": ref["lat"], "lon": ref["lon"],
                                    "canal": "DOM-consorciado", "hash_evidencia": h, "data_publicacao": br(data)})
            vistos.add(chave); balanco["decretos"] += 1
        for m in PAD_PLANO.finditer(texto):
            nome, cod = municipio_do_ato(texto, m.start(), candidatos)
            pistas.append({"url_final": url, "tipo": "plano", "alvo": cod or UF, "nivel": "B", "data": data,
                           "origem": "coletar_diarios_amunes", "titulo": f"{FONTE}, edição de {br(data)}",
                           "trecho": texto[max(0, m.start() - 100):m.end() + 160], "hash_evidencia": h})
    gravar_("atos_resposta.json", carimbar_atos(atos))
    if pistas:
        r = gravar_lote(pistas, origem="coletar_diarios_amunes", ler_fn=ler_, gravar_fn=gravar_)
        balanco["pistas"] = r.get("gravadas")
        balanco["porta"] = {k: r.get(k) for k in ("recusadas", "motivos")}
    print(f"DOM/ES: {balanco}")
    return balanco


def autoteste() -> int:
    def resposta(hits, total):
        return json.dumps({"hits": {"total": total, "hits": [{"_id": f"{e}_{p}", "_source": {
            "conteudo": t, "data": d, "diario_id": e, "pagina": str(p)}} for e, p, d, t in hits]}}).encode()
    P273 = ("DOM/ES - Edição Nº3.137 273 PREFEITURA MUNICIPAL DE LARANJA DA TERRA DECRETO Nº 4.210, DE 27 DE "
            "NOVEMBRO DE 2026 Declara situação de emergência nas áreas do Município afetadas por tempestade local")
    P274 = ("DOM/ES - Edição Nº3.137 274 DECRETA: Art. 1º. Fica declarada situação de emergência nas áreas do "
            "Município de Laranja da Terra/ES atingidas pelo desastre.")
    P290 = ("DOM/ES - Edição Nº3.137 290 PREFEITURA MUNICIPAL DE SANTA LEOPOLDINA PLANO DE CONTINGÊNCIA DE "
            "PROTEÇÃO E DEFESA CIVIL do Município de Santa Leopoldina para chuvas intensas.")
    SEM = ("DOM/ES - Edição Nº3.130 12 DECRETO Nº 77/2026, DE 02 DE OUTUBRO DE 2026 Declara situação de "
           "emergência nas áreas afetadas pela estiagem")

    def t1():  # a resposta da busca vira páginas com edição, página, data e texto
        tot, it = paginas_da_busca(resposta([("11684", 274, "2026-11-30", P274)], 69))
        return tot == 69 and it == [{"edicao": "11684", "pagina": 274, "data": "2026-11-30", "texto": P274}]
    def t2():  # resposta vazia ou quebrada não vira página
        return paginas_da_busca(b'{"hits":{"total":0,"hits":[]}}') == (0, []) and \
            paginas_da_busca(resposta([("", 1, "2026-11-30", "x")], 1))[1] == []
    def t3():  # a busca anda de 10 em 10 até o total
        chamadas = []
        def falso(url, **kw):
            chamadas.append(url)
            p = int(re.search(r"/query/(\d+)/", url).group(1))
            return resposta([("1", p * 10 + i, "2026-07-01", "x") for i in range(10 if p < 2 else 3)], 23)
        r = buscar_termo('"situação de emergência"', "2026-06-29", "2026-11-30", falso)
        return len(r) == 23 and len(chamadas) == 3 and "/query/2/" in chamadas[-1]
    def t4():  # páginas da mesma edição em ordem; o ato vai para o município do cabeçalho ou do próprio texto
        g = por_edicao([{"edicao": "1", "pagina": 274, "data": "2026-11-30", "texto": "B"},
                        {"edicao": "1", "pagina": 273, "data": "2026-11-30", "texto": "A"}])
        cand = {normalizar_nome("Laranja da Terra"): "3203106"}
        return (g == {"1": ("2026-11-30", "A B")}
                and municipio_do_ato(P273, P273.find("DECRETO"), cand) == ("LARANJA DA TERRA", "3203106")
                and municipio_do_ato("x " + P274, 2, cand) == ("Laranja da Terra", "3203106")
                and municipio_do_ato(SEM, 0, cand) == (None, None)
                and rotulo_ok())
    def rotulo_ok():  # textos reais da 1ª rodada (30/11/2026)
        c = {normalizar_nome(n): str(i) for i, n in enumerate(["Jaguaré", "Itarana", "Alegre", "Santa Leopoldina",
                                                                  "Laranja da Terra", "Itaguaçu"])}
        casos = [("assinam o presente. Itarana/ES, 13 de novembro de 2026. CONTRATANTE: MUNICÍPIO DE ITARANA Protocolo "
                  "1904828 Jaguaré Decreto PREFEITURA MUNICIPAL DE JAGUARÉ DECRETO Nº 440, DE 13 DE NOVEMBRO DE 2026", "0"),
                 ("Itaguaçu/ES, 27 de novembro de 2026 DARLY DETTMANN Prefeito Municipal Protocolo 1913425 Itarana Decreto "
                  "DECRETO Nº 2.455/2026 DECLARA SITUAÇÃO DE EMERGÊNCIA", "1"),
                 ("Atos Prefeituras Alegre Decreto DECRETO N° 14.496/2026 Declara Situação de Emergência em Alegre/ES", "2"),
                 ("Protocolo 1896570 Santa Leopoldina Decreto DECRETO Nº 614, de 21 de outubro de 2026.", "3"),
                 ("Código de Autenticação: 9ebb4356 DOM/ES - Edição Nº3.135 295 DECRETO Nº 0904/2026 DECLARA SITUAÇÃO DE "
                  "EMERGÊNCIA EM TODO TERRITÓRIO. O PREFEITO MUNICIPAL DE LARANJA DA TERRA/ES, no uso", "4")]
        return all(municipio_do_ato(tx, tx.find("DECRETO N"), c)[1] == esperado for tx, esperado in casos)
    def t5():  # rodada falsa: decreto ao ato com a data do decreto, sem município não entra, plano à porta
        mem = {"atos_resposta.json": {"eventos": []}, "pistas_imprensa.json": {"pistas": []}}
        def falso(url, **kw):
            if "/query/0/" not in url:
                return resposta([], 0)
            if "plano" in urllib.parse.unquote(url):
                return resposta([("11684", 290, "2026-11-30", P290)], 1)
            return resposta([("11684", 273, "2026-11-30", P273), ("11684", 274, "2026-11-30", P274),
                             ("11600", 12, "2026-10-03", SEM)], 3)
        g = globals()
        salvos = {k: g[k] for k in ("log_busca", "registrar_lacuna")}
        g["log_busca"] = g["registrar_lacuna"] = lambda *a, **k: None   # o log e a lacuna gravam em data/
        try:
            b = coletar(buscar_fn=falso, ler_fn=lambda n, p=None: mem.get(n, p),
                        gravar_fn=lambda n, d: mem.__setitem__(n, d), evidencia_fn=lambda *a: "h")
        finally:
            g.update(salvos)
        ev = mem["atos_resposta.json"]["eventos"]
        return (b["decretos"] == 1 and b["sem_municipio"] == 1 and len(ev) == 1 and ev[0]["nome"] == "Laranja da Terra"
                and ev[0]["data"] == "27/11/2026" and ev[0]["data_publicacao"] == "30/11/2026"
                and ev[0]["canal"] == "DOM-consorciado" and b["pistas"] == 1)
    def t6():  # trava estrutural: nunca escreve nos bancos do índice
        fonte = (RAIZ / "coletar_diarios_amunes.py").read_text(encoding="utf-8").split("def autoteste")[0]
        return not re.search(r"gravar\w*\(\s*[\"'](municipios|estados|indice|saude_uf|monitor_saude)\.json", fonte)
    return rodar_autoteste({"resposta da busca vira página com edição e texto": t1, "busca vazia ou quebrada": t2,
                            "busca anda de 10 em 10 até o total": t3,
                            "páginas por edição; município pelo cabeçalho ou pelo ato": t4,
                            "rodada falsa: decreto ao ato, sem município fica fora, plano à porta": t5,
                            "não escreve nos bancos do índice": t6})


if __name__ == "__main__":
    if "--autoteste" in sys.argv:
        sys.exit(autoteste())
    desde = desde_de(sys.argv, INICIO_DO_CICLO)   # --desde AAAA-MM-DD ou --ultimos-dias N (elo da noite)
    coletar(desde)
