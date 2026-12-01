#!/usr/bin/env python3
"""
coletar_diarios_famem.py
========================
Diário Oficial dos Municípios do Estado do Maranhão, da FAMEM (`diariooficial.famem.org.br`, edições em PDF em
`painel.siganet.net.br`): um diário único das prefeituras maranhenses que aderiram a ele.

POR QUE EXISTE (editoria, 28–30/11/2026): na medição de 29–30/11 (válvula 46396920460), 17 prefeituras do MA apontam
este diário no próprio site; nenhum leitor do MARÉ o lia. O Maranhão tinha, no corte de 30/11, 16.784 focos de
calor no ciclo e 8 municípios com emergência na base.

COMO LÊ: a pesquisa pública do portal (o formulário de "Publicações": texto, data de início, data de fim) procura no
conteúdo de cada publicação e devolve, por publicação, o título, a categoria e a prefeitura que publicou
(`PUBLICACAO_DONO`). A página de detalhe (`publicacoesDetalhes/<id>`) traz o texto integral do ato, que é
preservado e lido: decreto pela regra única (`classificar_trechos`) entra em `atos_resposta.json`, no município
dono da publicação; plano de contingência vira pista. Publicação de entidade que não é prefeitura de município do
MA (consórcio, câmara de outro nome) não entra: na dúvida, o classificador não classifica.

O que nunca faz: gravar em municipios.json, estados.json, indice.json ou saude; contornar recusa (a sessão passa pela
porta da rede do diário consorciado, que espera e detecta muro de robô).

USO
  python3 coletar_diarios_famem.py --autoteste
  python3 coletar_diarios_famem.py [--desde 2026-06-29]
"""
import html, json, re, sys, time

from coletores_base import (desde_de, carimbar_atos, preservar_evidencia, log_busca, registrar_lacuna, referencia_ibge, ler,
                            gravar, rodar_autoteste, hoje_editorial, normalizar_nome, INICIO_DO_CICLO, RAIZ)
from coletar_diarios_consorciados import nova_sessao, sessao_get, sessao_post, candidatos_da_uf
from coletar_diarios_municipais import classificar_trechos
from coletar_diarios_dosp import trechos_do_texto
from scripts.pistas import gravar_lote

FONTE = "Diário Oficial dos Municípios do Maranhão (FAMEM)"
BASE = "https://diariooficial.famem.org.br/dom/dom/"
TERMOS = ("situação de emergência", "estado de calamidade", "plano de contingência")
UF = "MA"
_DONO = re.compile(r"^\s*(?:prefeitura(?:\s+municipal)?|munic[íi]pio)\s+de\s+(.+?)\s*$", re.I)


def publicacoes(corpo: bytes) -> tuple:
    """(total filtrado, [{id, edicao, data (aaaa-mm-dd), titulo, categoria, dono}]) da pesquisa. Função pura."""
    j = json.loads(corpo.decode("utf-8", "replace") or "{}")
    saida = []
    for p in j.get("data") or []:
        data = str(p.get("TDO_DT_GERACAO") or "")[:10]
        if not p.get("TDC_ID") or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", data):
            continue
        saida.append({"id": str(p["TDC_ID"]), "edicao": str(p.get("TDO_EDICAO") or ""), "data": data,
                      "titulo": re.sub(r"\s+", " ", p.get("TDC_TITULO") or "").strip(),
                      "categoria": p.get("TDCT_DESCRICAO") or "", "dono": (p.get("PUBLICACAO_DONO") or "").strip()})
    return int(j.get("recordsFiltered") or len(saida)), saida


def municipio_dono(dono: str, candidatos: dict):
    """O código IBGE da prefeitura dona da publicação, ou None (consórcio, câmara, nome que não bate). Função pura."""
    m = _DONO.match(dono or "")
    return candidatos.get(normalizar_nome(m.group(1))) if m else None


def pesquisar(termo: str, desde: str, ate: str, post_fn=None, get_fn=None) -> list:
    """Publicações com o termo no período: o formulário guarda o filtro na sessão; a grade o lê."""
    post_fn, get_fn = post_fn or sessao_post, get_fn or sessao_get
    opener, _ = nova_sessao()
    br_ = lambda iso: "/".join(reversed(iso.split("-")))
    post_fn(opener, BASE + "todasPublicacoes/", {"caxPesquisa": termo, "caxDtInicio": br_(desde), "caxDtFim": br_(ate)})
    total, itens = publicacoes(get_fn(opener, BASE + f"pesquisaPublicacoes/?_={int(time.time() * 1000)}"))
    if total > len(itens):
        raise RuntimeError(f"a grade devolveu {len(itens)} de {total} publicações para {termo!r}: não se trunca calado")
    return itens


def br(iso: str) -> str:
    a, m, d = iso.split("-"); return f"{d}/{m}/{a}"


def coletar(desde: str = INICIO_DO_CICLO, pesquisar_fn=None, detalhe_fn=None, ler_fn=None, gravar_fn=None) -> dict:
    ler_ = ler_fn or ler
    gravar_ = gravar_fn or gravar
    pesquisar_fn = pesquisar_fn or pesquisar
    detalhe_fn = detalhe_fn or (lambda pid: sessao_get(nova_sessao()[0], BASE + f"publicacoesDetalhes/{pid}"))
    from julgar_e_aplicar_descobertas import texto_do_documento
    por_cod, _ = referencia_ibge()
    candidatos = candidatos_da_uf(por_cod, UF)
    ate = hoje_editorial().isoformat()
    atos = ler_("atos_resposta.json", {"eventos": []})
    vistos = {(e.get("nome"), e.get("uf"), e.get("data"), e.get("causa")) for e in atos.get("eventos", [])}
    balanco = {"publicacoes": 0, "sem_municipio": 0, "decretos": 0, "pistas": 0, "lacunas": 0}
    achadas = {}
    for termo in TERMOS:
        try:
            itens = pesquisar_fn(termo, desde, ate)
        except Exception as e:  # noqa: BLE001 — termo que falha é lacuna, nunca a queda da rodada
            registrar_lacuna(FONTE, f"{termo}: {type(e).__name__}: {str(e)[:120]}", canal="DOM", camada=1, uf=UF,
                             strings=[BASE + "todasPublicacoes/"])
            balanco["lacunas"] += 1
            continue
        for p in itens:
            achadas.setdefault(p["id"], p)
        log_busca("DOM", 1, [termo], "com_excerto" if itens else "coberto_sem_mencao", uf=UF,
                  n_resultados=len(itens), resultados=f"{len(itens)} publicação(ões) em {FONTE}")
    pistas = []
    for p in achadas.values():
        cod = municipio_dono(p["dono"], candidatos)
        if not cod:
            balanco["sem_municipio"] += 1
            continue
        url = BASE + f"publicacoesDetalhes/{p['id']}"
        try:
            bruto = detalhe_fn(p["id"])
        except Exception as e:  # noqa: BLE001
            registrar_lacuna(f"{FONTE}/{p['dono']}", f"publicação {p['id']} de {br(p['data'])} não lida: {type(e).__name__}",
                             canal="DOM", camada=1, uf=UF, ibge=cod, strings=[url])
            balanco["lacunas"] += 1
            continue
        balanco["publicacoes"] += 1
        ref = por_cod[cod]
        texto = texto_do_documento(bruto, url, "text/html") or ""
        # 30/11/2026 (1ª rodada: 20 publicações, zero decretos): o portal codifica o texto duas vezes
        # ("SITUA&Ccedil;&Atilde;O"); desfaz-se até o texto parar de mudar.
        while html.unescape(texto) != texto:
            texto = html.unescape(texto)
        h = preservar_evidencia(bruto, url, "html", "coletar_diarios_famem")
        decretos, planos = classificar_trechos([{"data": p["data"], "url": url,
                                                 "trechos": trechos_do_texto(texto) + [p["titulo"]]}])
        um = {}
        for d in decretos:
            if d["decreto"] not in um or (d.get("data_ato") and not um[d["decreto"]].get("data_ato")):
                um[d["decreto"]] = d
        for d in um.values():
            data_ato = d.get("data_ato") or br(p["data"])
            chave = (ref["nome"], ref["uf"], data_ato, d["tipo"])
            if chave in vistos:
                continue
            atos["eventos"].append({"nome": ref["nome"], "uf": ref["uf"], "ibge": cod, "data": data_ato,
                                    "causa": d["tipo"], "decreto": d["decreto"], "fonte": FONTE, "url": url,
                                    "lat": ref["lat"], "lon": ref["lon"], "canal": "DOM-consorciado",
                                    "hash_evidencia": h, "data_publicacao": br(p["data"])})
            vistos.add(chave); balanco["decretos"] += 1
        for pl in planos[:2]:
            pistas.append({"url_final": url, "tipo": "plano", "alvo": cod, "nivel": "B", "data": p["data"],
                           "origem": "coletar_diarios_famem", "titulo": f"{FONTE}: {p['titulo'][:120]}",
                           "trecho": pl["trecho"], "hash_evidencia": h})
    gravar_("atos_resposta.json", carimbar_atos(atos))
    if pistas:
        r = gravar_lote(pistas, origem="coletar_diarios_famem", ler_fn=ler_, gravar_fn=gravar_)
        balanco["pistas"] = r.get("gravadas")
        balanco["porta"] = {k: r.get(k) for k in ("recusadas", "motivos")}
    print(f"FAMEM: {balanco}")
    return balanco


GRADE = json.dumps({"draw": 0, "recordsTotal": 2, "recordsFiltered": 2, "data": [
    {"TDC_ID": "704496", "TDO_DT_GERACAO": "2026-11-24 05:00:02", "TDO_EDICAO": "3984",
     "TDC_TITULO": "DECRETO Nº 162, DE 18 DE NOVEMBRO DE 2026 - SITUAÇÃO DE EMERGENCIA NA ÁREA URBANA, RIBEIRINHA E RURAL.",
     "TDCT_DESCRICAO": "DECRETO", "PUBLICACAO_DONO": "Prefeitura Municipal de Lago Verde"},
    {"TDC_ID": "704497", "TDO_DT_GERACAO": "2026-11-24 05:00:02", "TDO_EDICAO": "3984", "TDC_TITULO": "AVISO",
     "TDCT_DESCRICAO": "AVISO", "PUBLICACAO_DONO": "Consórcio Intermunicipal do Vale"}]}).encode()


def autoteste() -> int:
    def t1():  # a grade vira publicação com id, data, título e dono
        tot, it = publicacoes(GRADE)
        return tot == 2 and it[0]["id"] == "704496" and it[0]["data"] == "2026-11-24" and it[1]["dono"].startswith("Cons")
    def t2():  # só prefeitura de município do MA tem dono; consórcio e nome que não bate, não
        c = {normalizar_nome("Lago Verde"): "2105906"}
        return (municipio_dono("Prefeitura Municipal de Lago Verde", c) == "2105906"
                and municipio_dono("Consórcio Intermunicipal do Vale", c) is None
                and municipio_dono("Prefeitura Municipal de Lago Azul", c) is None)
    def t3():  # a grade incompleta é recusa, não truncamento
        def post(*a, **k): return b""
        def get(*a, **k): return json.dumps({"recordsFiltered": 30, "data": json.loads(GRADE)["data"]}).encode()
        try:
            pesquisar("x", "2026-06-29", "2026-11-30", post, get); return False
        except RuntimeError:
            return True
    def t4():  # rodada falsa: decreto ao dono com a data do ato; consórcio fora; nada em data/
        g = globals()
        salvos = {k: g[k] for k in ("preservar_evidencia", "log_busca", "registrar_lacuna")}
        g["preservar_evidencia"] = lambda *a, **k: "h"
        g["log_busca"] = g["registrar_lacuna"] = lambda *a, **k: None
        mem = {"atos_resposta.json": {"eventos": []}, "pistas_imprensa.json": {"pistas": []}}
        pagina = ("<html><body>" + "x " * 100 + "DECRETO N&amp;ordm; 162, DE 18 DE NOVEMBRO DE 2026 DECLARA SITUA&amp;Ccedil;"
                  "&amp;Atilde;O DE EMERG&amp;Ecirc;NCIA na área urbana, ribeirinha e rural do Município de Lago Verde. "
                  "DECRETO Nº 20/2026, DE 27 DE OUTUBRO DE 2026. DECLARA SITUAÇÃO DE EMERGÊNCIA ECONÔMICA NO SETOR "
                  "AGROPECUÁRIO." + "</body></html>").encode()   # texto real da 1ª rodada, codificado duas vezes
        try:
            b = coletar(pesquisar_fn=lambda t, d, a: publicacoes(GRADE)[1] if "emergência" in t else [],
                        detalhe_fn=lambda pid: pagina,
                        ler_fn=lambda n, p=None: mem.get(n, p), gravar_fn=lambda n, d: mem.__setitem__(n, d))
        finally:
            g.update(salvos)
        ev = mem["atos_resposta.json"]["eventos"]
        return (b["decretos"] == 1 and b["sem_municipio"] == 1 and len(ev) == 1 and ev[0]["nome"] == "Lago Verde"
                and ev[0]["data"] == "18/11/2026" and ev[0]["data_publicacao"] == "24/11/2026")
    def t5():  # trava estrutural: nunca escreve nos bancos do índice
        fonte = (RAIZ / "coletar_diarios_famem.py").read_text(encoding="utf-8").split("def autoteste")[0]
        return not re.search(r"gravar\w*\(\s*[\"'](municipios|estados|indice|saude_uf|monitor_saude)\.json", fonte)
    return rodar_autoteste({"grade vira publicação com dono": t1, "dono só se for prefeitura do MA": t2,
                            "grade incompleta é recusa": t3, "rodada falsa: decreto ao dono, consórcio fora": t4,
                            "não escreve nos bancos do índice": t5})


if __name__ == "__main__":
    if "--autoteste" in sys.argv:
        sys.exit(autoteste())
    desde = desde_de(sys.argv, INICIO_DO_CICLO)   # --desde AAAA-MM-DD ou --ultimos-dias N (elo da noite)
    coletar(desde)
