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
import re, sys, urllib.parse

from coletores_base import buscar, desde_de, rodar_autoteste, normalizar_nome, INICIO_DO_CICLO, RAIZ
import coletar_diarios_dosp as dosp
from coletar_diarios_dosp import ler_edicao
from coletar_diarios_agape import br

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
    """O laço comum (`coletar_diarios_dosp.coletar`); aqui a página da cidade, que tem de conferir, e a busca por termo."""
    get = lambda url: (buscar_fn or buscar)(url, timeout=60, origem="coletar_diarios_dioenet").decode("utf-8", "replace")  # noqa: E731

    def edicoes(m, ref, desde, ate):
        lista = m["lista"].rstrip("/")
        if not cidade_confere(get(lista), ref["nome"]):
            raise ValueError(f"a página {lista} não é de {ref['nome']}")
        return [{"url": e["url"], "edicao": e["chave"], "data": br(e["data"]), "extra": [e["ementa"]]}
                for e in {e["chave"]: e for t in TERMOS for e in buscar_termo(lista, t, desde, get)}.values()]
    return dosp.coletar(desde, municipios=municipios, ler_edicao_fn=ler_edicao_fn or ler_edicao_do_portal, ler_fn=ler_fn,
                        gravar_fn=gravar_fn, fonte=FONTE, origem="coletar_diarios_dioenet", termos=TERMOS, config=CONFIG,
                        raiz=lambda m: m["lista"], edicoes=edicoes, rotulo="DIOENET")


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
        g = vars(dosp)   # o laço vive em coletar_diarios_dosp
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
