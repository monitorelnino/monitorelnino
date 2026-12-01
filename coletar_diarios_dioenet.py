#!/usr/bin/env python3
"""
coletar_diarios_dioenet.py
==========================
Diários oficiais municipais publicados no DIOENET (`dioenet.com.br`, `plenussistemas.dioenet.com.br`,
`govbrdioenet.com.br`): uma página por cidade, `/list/<cidade>`, com a busca pública `?pesquisa=<termo>` que o
próprio portal oferece e que devolve as edições cuja publicação tem o termo, da mais recente à mais antiga.

POR QUE EXISTE (editoria, 30/11/2026): na medição de 29–30/11 (válvula 46396920460), 14 prefeituras em sete UFs
apontam este sistema no próprio site; nenhum leitor do MARÉ o lia.

COMO LÊ: a lista de cidades é a que as próprias prefeituras apontam (`config/diarios_dioenet.json`). Antes de ler, o
nome da cidade é conferido no cabeçalho da página ("Piquerobi - São Paulo"); se não bater, a cidade vira lacuna. Para
cada termo (emergência, calamidade, contingência), as páginas da busca são lidas até a primeira edição anterior ao
início da janela. Cada edição achada leva ao PDF dela, que é baixado, preservado e lido: decreto pela regra única
(`classificar_trechos`) entra em `atos_resposta.json`; plano de contingência vira pista pela porta única.

O que nunca faz: gravar em municipios.json, estados.json, indice.json ou saude; contornar recusa (tudo passa por
`coletores_base.buscar`, que respeita robots, ritmo e 401/403/429/451 e detecta muro de robô).

USO
  python3 coletar_diarios_dioenet.py --autoteste
  python3 coletar_diarios_dioenet.py [--desde 2026-06-29 | --ultimos-dias 8]
"""
import html as html_lib
import json, re, sys, urllib.parse

from coletores_base import (carimbar_atos, buscar, preservar_evidencia, log_busca, registrar_lacuna, desde_de,
                            marcar_fonte_consultada, referencia_ibge, ler, gravar, rodar_autoteste,
                            normalizar_nome, INICIO_DO_CICLO, RAIZ)
from coletar_diarios_municipais import classificar_trechos
from coletar_diarios_dosp import trechos_do_texto, ler_edicao
from coletar_diarios_agape import br
from scripts.pistas import gravar_lote

FONTE = "Diário oficial municipal (DIOENET)"
CONFIG = RAIZ / "config" / "diarios_dioenet.json"
TERMOS = ("emergência", "calamidade", "contingência")
MAX_PAGINAS = 10
_EDICAO = re.compile(r"Di[áa]rio Oficial de (\d{2})/(\d{2})/(\d{4})\s+Edi[çc][ãa]o n[ºo°]\s*(\d+)(\s+Extra)?", re.I)


def texto_limpo(pagina: str) -> str:
    """O texto visível da página, com as entidades resolvidas. Função pura."""
    t = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", pagina or "")
    t = re.sub(r"<[^>]+>", " ", t)
    for _ in range(2):   # o portal escapa a ementa duas vezes em parte das cidades (&amp;uacute;)
        t = html_lib.unescape(t)
    return re.sub(r"\s+", " ", t).strip()


def cidade_confere(pagina: str, nome: str) -> bool:
    """O cabeçalho da página traz o nome da cidade ("Piquerobi - São Paulo"). Função pura."""
    return f" {normalizar_nome(nome)} " in f" {normalizar_nome(texto_limpo(pagina)[:600])} "


def edicoes_da_pagina(pagina: str, base: str) -> list:
    """[{data (aaaa-mm-dd), chave, url, ementa}] na ordem da página. O PDF é o link `uploads/…?utm_edicao=<chave>`
    da mesma edição; edição sem PDF fica de fora. Função pura."""
    links = {}
    for href, chave in re.findall(r'href=["\']([^"\']*/uploads/[^"\'?]+\?utm_edicao=(\w+))["\']', pagina or "", re.I):
        links.setdefault(chave.lower(), urllib.parse.urljoin(base, html_lib.unescape(href)))
    t = texto_limpo(pagina)
    marcas = list(_EDICAO.finditer(t))
    saida = []
    for i, m in enumerate(marcas):
        dd, mm, aa, num, extra = m.groups()
        chave = f"{num}_extra" if extra else num
        if chave not in links:
            continue
        fim = marcas[i + 1].start() if i + 1 < len(marcas) else len(t)
        saida.append({"data": f"{aa}-{mm}-{dd}", "chave": chave, "url": links[chave], "ementa": t[m.end():fim][:3000]})
    return saida


def pdf_da_edicao(pagina: str):
    """O endereço do PDF da edição na página do visualizador (`viewer.php?…&file=<PDF>`), ou None. Função pura.

    01/12/2026: o link `uploads/…?utm_edicao=` da lista abre o visualizador, não o PDF. Lido como documento, ele
    dava ~200 caracteres e nenhum decreto: Piquerobi (decreto 062/2026, 29/10) só aparecia na ementa."""
    m = re.search(r'viewer\.php\?[^"\']*?\bfile=(https?://[^"\'&\s]+\.pdf)', pagina or "", re.I)
    return html_lib.unescape(m.group(1)) if m else None


def ler_edicao_do_portal(url: str, buscar_fn=None) -> tuple:
    """(url do PDF, bytes, texto) da edição: a página do visualizador leva ao PDF, que é o documento lido."""
    buscar_fn = buscar_fn or buscar
    bruto = buscar_fn(url, timeout=60, origem="coletar_diarios_dioenet")
    if not bruto.startswith(b"%PDF"):
        pdf = pdf_da_edicao(bruto.decode("utf-8", "replace"))
        if not pdf:
            raise ValueError("página da edição sem o PDF no visualizador")
        url = pdf
    bruto, texto = ler_edicao(url, buscar_fn=buscar_fn)
    return url, bruto, texto


def buscar_termo(lista: str, termo: str, desde: str, get_fn) -> list:
    """As edições com o termo desde `desde`, página por página, até a primeira mais antiga que a janela."""
    achadas = []
    for pagina in range(1, MAX_PAGINAS + 1):
        url = f"{lista}?pesquisa={urllib.parse.quote(termo)}" + (f"&pagina={pagina}" if pagina > 1 else "")
        eds = edicoes_da_pagina(get_fn(url), lista)
        achadas += [e for e in eds if e["data"] >= desde]
        if not eds or min(e["data"] for e in eds) < desde:
            break
    return achadas


def coletar(desde: str = INICIO_DO_CICLO, municipios: list = None, buscar_fn=None, ler_edicao_fn=None,
            ler_fn=None, gravar_fn=None) -> dict:
    ler_ = ler_fn or ler
    gravar_ = gravar_fn or gravar
    buscar_fn = buscar_fn or buscar
    ler_edicao_fn = ler_edicao_fn or ler_edicao_do_portal
    if municipios is None:
        municipios = json.loads(CONFIG.read_text(encoding="utf-8"))["municipios"]
    por_cod, _ = referencia_ibge()
    atos = ler_("atos_resposta.json", {"eventos": []})
    vistos = {(e.get("nome"), e.get("uf"), e.get("data"), e.get("causa")) for e in atos.get("eventos", [])}
    pistas, balanco = [], {"cidades": 0, "edicoes": 0, "decretos": 0, "pistas": 0, "lacunas": 0}
    get = lambda url: buscar_fn(url, timeout=60, origem="coletar_diarios_dioenet").decode("utf-8", "replace")
    for m in municipios:
        cod = str(m["ibge"]).zfill(7)
        ref = por_cod.get(cod)
        if not ref:
            continue
        lista = m["lista"].rstrip("/")
        try:
            if not cidade_confere(get(lista), ref["nome"]):
                raise ValueError(f"a página {lista} não é de {ref['nome']}")
            edicoes = {}
            for termo in TERMOS:
                for e in buscar_termo(lista, termo, desde, get):
                    edicoes.setdefault(e["chave"], e)
        except Exception as e:  # noqa: BLE001 — cidade que não abre é lacuna dela, nunca a queda da rodada
            registrar_lacuna(f"{FONTE}/{ref['nome']}-{ref['uf']}", f"{type(e).__name__}: {str(e)[:120]}", canal="DOM",
                             camada=1, uf=ref["uf"], municipio=ref["nome"], ibge=cod, strings=[lista])
            balanco["lacunas"] += 1
            continue
        balanco["cidades"] += 1
        decretos_c = pistas_c = 0
        for ed in sorted(edicoes.values(), key=lambda e: (e["data"], e["chave"])):
            try:
                ed["url"], bruto, texto = ler_edicao_fn(ed["url"])
            except Exception as e:  # noqa: BLE001
                registrar_lacuna(f"{FONTE}/{ref['nome']}-{ref['uf']}", f"edição {ed['chave']} de {br(ed['data'])} não lida: "
                                 f"{type(e).__name__}", canal="DOM", camada=1, uf=ref["uf"], municipio=ref["nome"],
                                 ibge=cod, strings=[ed["url"]])
                balanco["lacunas"] += 1
                continue
            balanco["edicoes"] += 1
            h = preservar_evidencia(bruto, ed["url"], "pdf", "coletar_diarios_dioenet")
            decretos, planos = classificar_trechos([{"data": ed["data"], "url": ed["url"],
                                                     "trechos": trechos_do_texto(texto) + [ed["ementa"]]}])
            um = {}   # o mesmo decreto vem do PDF e da ementa: fica o que traz a data do próprio ato
            for d in decretos:
                if d["decreto"] not in um or (d.get("data_ato") and not um[d["decreto"]].get("data_ato")):
                    um[d["decreto"]] = d
            for d in um.values():
                data_ato = d.get("data_ato") or br(ed["data"])
                chave = (ref["nome"], ref["uf"], data_ato, d["tipo"])
                if chave in vistos:
                    continue
                atos["eventos"].append({"nome": ref["nome"], "uf": ref["uf"], "ibge": cod, "data": data_ato,
                                        "causa": d["tipo"], "decreto": d["decreto"], "fonte": FONTE, "url": ed["url"],
                                        "lat": ref["lat"], "lon": ref["lon"], "canal": "DOM", "hash_evidencia": h,
                                        "data_publicacao": br(ed["data"])})
                vistos.add(chave); decretos_c += 1
            for p in planos[:3]:   # a mesma edição repete o plano; três trechos bastam ao juiz
                pistas.append({"url_final": ed["url"], "tipo": "plano", "alvo": cod, "nivel": "B", "data": ed["data"],
                               "origem": "coletar_diarios_dioenet",
                               "titulo": f"Diário oficial de {ref['nome']}, edição {ed['chave']}, {br(ed['data'])}",
                               "trecho": p["trecho"], "hash_evidencia": h})
                pistas_c += 1
        balanco["decretos"] += decretos_c; balanco["pistas"] += pistas_c
        resultado = f"{len(edicoes)} edição(ões) com os termos; {decretos_c} decreto(s), {pistas_c} pista(s)"
        marcar_fonte_consultada([cod], FONTE, "nao_verificado", resultado=resultado)
        log_busca("DOM", 1, list(TERMOS), "registro" if decretos_c else ("com_excerto" if edicoes else "coberto_sem_mencao"),
                  uf=ref["uf"], municipio=ref["nome"], ibge=cod, n_resultados=len(edicoes), resultados=resultado)
    gravar_("atos_resposta.json", carimbar_atos(atos))
    if pistas:
        r = gravar_lote(pistas, origem="coletar_diarios_dioenet", ler_fn=ler_, gravar_fn=gravar_)
        balanco["porta"] = {k: r.get(k) for k in ("gravadas", "recusadas", "motivos")}
    print(f"DIOENET: {balanco}")
    return balanco


# Fixture: trecho reduzido da busca real de Piquerobi por "emergência" (sonda do executor, 30/11/2026).
_PAGINA = ('<html><head><title>Piquerobi | DIOENET - Diários Eletrônicos</title></head><body>'
           '<h3>Piquerobi - São Paulo</h3><p>Buscou por: [ emergência ]</p>'
           '<div>Diário Oficial de 13/11/2026 Edição nº 918 <a href="https://www.dioenet.com.br/uploads/diarios/aef?utm_edicao=918">'
           'Visualizar a publicação</a> Ementa “Dispõe sobre a adoção de medidas de contenção de despesas” urgência ou '
           'emergência poderão ser atendidas</div>'
           '<div>Diário Oficial de 29/10/2026 Edição nº 907 <a href="https://www.dioenet.com.br/uploads/diarios/138?utm_edicao=907">'
           'Visualizar a publicação</a> Ementa “Declara situa&ccedil;&atilde;o de emergência no Município de Piquerobi em '
           'decorrência dos eventos climáticos adversos”</div>'
           '<div>Diário Oficial de 26/11/2026 Edição nº 927 Extra <a href="/uploads/diarios/f0b?utm_edicao=927_extra">'
           'Visualizar</a> Ementa edital</div>'
           '<div>Diário Oficial de 01/06/2026 Edição nº 659 <a href="https://www.dioenet.com.br/uploads/diarios/22c?utm_edicao=659">'
           'Visualizar</a> Ementa antiga</div></body></html>')


def autoteste() -> int:
    def t1():  # cada edição com a data, a chave e o PDF dela; a ementa fica com a edição certa; entidade resolvida
        eds = edicoes_da_pagina(_PAGINA, "https://www.dioenet.com.br/list/piquerobi")
        return ([e["chave"] for e in eds] == ["918", "907", "927_extra", "659"]
                and eds[1]["data"] == "2026-10-29" and eds[1]["url"].endswith("utm_edicao=907")
                and "Declara situação de emergência" in eds[1]["ementa"] and "contenção" not in eds[1]["ementa"]
                and eds[2]["url"] == "https://www.dioenet.com.br/uploads/diarios/f0b?utm_edicao=927_extra")
    def t2():  # a página só vale se for da cidade
        return cidade_confere(_PAGINA, "Piquerobi") and not cidade_confere(_PAGINA, "Platina")
    def t3():  # a busca para na primeira página que passa do início da janela
        pedidos = []
        def get(url):
            pedidos.append(url)
            return _PAGINA
        eds = buscar_termo("https://www.dioenet.com.br/list/piquerobi", "emergência", "2026-06-29", get)
        return len(pedidos) == 1 and [e["chave"] for e in eds] == ["918", "907", "927_extra"]
    def t4():  # rodada falsa: página de outra cidade vira lacuna; decreto ao ato com a data dele; nada em data/
        g = globals()
        salvos = {k: g[k] for k in ("preservar_evidencia", "marcar_fonte_consultada", "log_busca", "registrar_lacuna")}
        g["preservar_evidencia"] = lambda *a, **k: "h"
        g["marcar_fonte_consultada"] = g["log_busca"] = g["registrar_lacuna"] = lambda *a, **k: None
        mem = {"atos_resposta.json": {"eventos": []}, "pistas_imprensa.json": {"pistas": []}}
        def falso(url, **kw):
            return (_PAGINA if "piquerobi" in url else "<h3>Outra - São Paulo</h3>").encode()
        texto = ("x " * 200 + "DECRETO Nº 2.301, DE 29 DE OUTUBRO DE 2026 Declara situação de emergência no Município "
                 "de Piquerobi em decorrência dos eventos climáticos adversos " + "y " * 200)
        try:
            b = coletar(municipios=[{"ibge": "3538303", "lista": "https://www.dioenet.com.br/list/piquerobi"},
                                    {"ibge": "3539707", "lista": "https://www.govbrdioenet.com.br/list/platina"}],
                        buscar_fn=falso,
                        ler_edicao_fn=lambda url: (url, b"%PDF", texto if url.endswith("=907") else "nada"),
                        ler_fn=lambda n, p=None: mem.get(n, p), gravar_fn=lambda n, d: mem.__setitem__(n, d))
        finally:
            g.update(salvos)
        ev = mem["atos_resposta.json"]["eventos"]
        return (b["lacunas"] == 1 and b["edicoes"] == 3 and len(ev) == 1 and ev[0]["nome"] == "Piquerobi"
                and ev[0]["data"] == "29/10/2026" and ev[0]["data_publicacao"] == "29/10/2026")
    def t6():  # o link da lista abre o visualizador; o documento lido é o PDF que ele carrega
        vis = ('<iframe src="https://www.dioenet.com.br/public/viewer/web/viewer.php?c=6b0&amp;file=https://www.dioenet.com.br'
               '/public/uploads/diarios/2026/10/138d.pdf"></iframe>')
        pedidos = []
        def falso(url, **kw):
            pedidos.append(url)
            return b"%PDF-1.4" if url.endswith(".pdf") else vis.encode()
        u, b, _t = ler_edicao_do_portal("https://www.dioenet.com.br/uploads/diarios/138d?utm_edicao=907", buscar_fn=falso)
        return (u == "https://www.dioenet.com.br/public/uploads/diarios/2026/10/138d.pdf" and b.startswith(b"%PDF")
                and pdf_da_edicao("<html>sem visualizador</html>") is None and len(pedidos) == 2)
    def t5():  # trava estrutural: nunca escreve nos bancos do índice
        fonte = (RAIZ / "coletar_diarios_dioenet.py").read_text(encoding="utf-8").split("def autoteste")[0]
        return not re.search(r"gravar\w*\(\s*[\"'](municipios|estados|indice|saude_uf|monitor_saude)\.json", fonte)
    return rodar_autoteste({"edições da página, com a ementa e o PDF de cada uma": t1, "cidade conferida no cabeçalho": t2,
                            "a busca para no início da janela": t3,
                            "rodada falsa: outra cidade é lacuna, decreto ao ato": t4,
                            "a edição é o PDF do visualizador, não a página dele": t6,
                            "não escreve nos bancos do índice": t5})


if __name__ == "__main__":
    if "--autoteste" in sys.argv:
        sys.exit(autoteste())
    coletar(desde_de(sys.argv, INICIO_DO_CICLO))
