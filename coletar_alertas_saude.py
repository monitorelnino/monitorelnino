#!/usr/bin/env python3
"""Alertas, informes e centros de operações de emergência em saúde, pela listagem pública (handover da central de 03/12/2026,
leva 2). Fontes em config/alertas_saude.json; grava data/saude_desfechos/alertas_saude.json.

Cada item da listagem é um evento (emissor, tipo, número, data, título, endereço, hash da linha); cada consulta fica
registrada com o hash da página e a data de atualização que ela declara, inclusive o dia sem item novo (D4: dia consultado
sem alerta é dado). Só a listagem (D6); peso zero, nenhuma página lê (D1); o evento não pontua (D5). Recusa da fonte
(401, 403, 429, muro de robô) fica registrada como recusa, nunca como "sem alerta".

    python3 coletar_alertas_saude.py               # todas as fontes
    python3 coletar_alertas_saude.py --autoteste   # sem rede, sem escrita
"""
import html
import json
import re
import sys
import urllib.parse
from pathlib import Path

from coletores_base import buscar, gravar, hoje, ler, rodar_autoteste, sha256

RAIZ = Path(__file__).resolve().parent
SAIDA = "saude_desfechos/alertas_saude.json"
ITEM = re.compile(r'<a\s([^>]*class="summary url"[^>]*)>(.*?)</a>(.*?)(?=<a\s[^>]*class="summary url"|$)', re.S)
DATA = re.compile(r"(\d{2})/(\d{2})/(\d{4})")
ATUALIZADO = re.compile(r"Atualizado em\s*</span>\s*<span[^>]*>\s*(\d{2}/\d{2}/\d{4})")
PROXIMA = re.compile(r'href="([^"]+b_start:int=\d+)"[^>]*>\s*Próximo')
_texto = lambda x: html.unescape(re.sub(r"<[^>]+>|\s+", " ", x)).strip()  # noqa: E731


def itens_da_listagem(pagina: str, base: str, links_com: str = None) -> list:
    """[{titulo, url, publicado_em}] dos itens de uma listagem do portal gov.br (Plone), com a primeira dd/mm/aaaa do item;
    página sem listagem (COEs) dá os links que contêm `links_com`. Pura."""
    if links_com:
        return [{"titulo": _texto(t), "url": u, "publicado_em": None} for u, t in dict(
            (urllib.parse.urljoin(base, html.unescape(h)), t) for h, t in re.findall(r'<a\s[^>]*href="([^"]+)"[^>]*>(.*?)</a>', pagina, re.S)
            if links_com in h and _texto(t)).items()]
    out = []
    for atributos, titulo, resto in ITEM.findall(pagina):
        href, d = re.search(r'href="([^"]+)"', atributos).group(1), DATA.search(resto[:3000])
        out.append({"titulo": _texto(titulo), "url": urllib.parse.urljoin(base, html.unescape(href)),
                    "publicado_em": f"{d.group(3)}-{d.group(2)}-{d.group(1)}" if d else None})
    return out


def numero(titulo: str):
    """'Alerta Epidemiológico nº 01/2026' → '01/2026'; 'Edição 19' → '19'; 'Semana Epidemiológica 47' → '47'. Pura."""
    m = re.search(r"n[ºo°]\s*(\d+\s*/\s*\d{4})|Edição\s+(\d+)|Semana Epidemiológica\s+(\d+)", titulo, re.I)
    return next((g.replace(" ", "") for g in m.groups() if g), None) if m else None


def consultar(fid: str, f: dict, buscar_fn=buscar) -> tuple:
    """(consulta, itens) de uma fonte, seguindo a paginação "Próximo"; a falha vira consulta com erro, nunca item."""
    url, paginas, itens = f["url"], [], []
    try:
        while url and len(paginas) < 20:
            corpo = buscar_fn(url, timeout=120, origem="coletar_alertas_saude")
            texto = corpo.decode("utf-8", "replace") if isinstance(corpo, bytes) else corpo
            paginas.append(texto)
            itens += itens_da_listagem(texto, url, f.get("links_com"))
            proxima = PROXIMA.search(texto)
            url = urllib.parse.urljoin(url, html.unescape(proxima.group(1))) if proxima else None
    except Exception as e:  # noqa: BLE001 — recusa ou queda: registra, não inventa "sem alerta"
        return {"fonte": fid, "url": f["url"], "erro": f"{type(e).__name__}: {str(e)[:160]}"}, []
    atual = ATUALIZADO.search(paginas[0]) if paginas else None
    return ({"fonte": fid, "url": f["url"], "paginas": len(paginas), "itens": len(itens),
             "hash": sha256("".join(paginas).encode("utf-8")),
             "atualizada_em": "-".join(reversed(atual.group(1).split("/"))) if atual else None}, itens)


def montar(cfg: dict, anterior: dict, resultados: dict, dia: str) -> dict:
    """O arquivo novo: eventos antigos mais os novos (pelo endereço), e a consulta do dia por fonte. Pura."""
    eventos = dict(anterior.get("eventos") or {})
    consultas = dict(anterior.get("consultas") or {})
    for fid, (consulta, itens) in resultados.items():
        f = cfg["fontes"][fid]
        novos = 0
        for it in itens:
            if it["url"] not in eventos:
                novos += 1
                eventos[it["url"]] = {"fonte": fid, "emissor": f["emissor"], "tipo": f["tipo"], "titulo": it["titulo"],
                                      "numero": numero(it["titulo"]), "publicado_em": it["publicado_em"], "url": it["url"],
                                      "hash": sha256(json.dumps(it, sort_keys=True, ensure_ascii=False).encode("utf-8")),
                                      "visto_em": dia}
        consultas.setdefault(fid, {})[dia] = {**consulta, "novos": novos}
    return {"_governanca": cfg["_governanca"], "atualizado_em": dia, "eventos": dict(sorted(eventos.items())),
            "consultas": {k: dict(sorted(v.items())) for k, v in sorted(consultas.items())}}


_PAGINA = """<span class="documentModified"><span>Atualizado em</span>
        <span class="value">26/05/2026 09h48</span></span>
<article class="tileItem"><h2 class="tileHeadline"><a class="summary url" href="/saude/x/alerta-1" title="A">Alerta Epidemiológico nº 01/2026</a></h2>
<span class="documentByLine"><span class="summary-view-icon"><i class="icon-day"></i>
                        18/05/2026</span></span></article>
<article><a class="summary url" href="https://www.gov.br/saude/x/info-47">Informe | Semana Epidemiológica 47</a></article>
<a href="https://www.gov.br/saude/x?b_start:int=15">Próximo »</a>"""


def _autoteste() -> int:
    cfg = {"_governanca": "g", "fontes": {"a": {"emissor": "MS", "tipo": "alerta", "url": "https://www.gov.br/saude/x"}}}
    paginas = [_PAGINA, _PAGINA.replace("Próximo", "Fim").replace("alerta-1", "alerta-2")]
    c, itens = consultar("a", cfg["fontes"]["a"], lambda u, **k: paginas.pop(0).encode())
    um = montar(cfg, {}, {"a": (c, itens)}, "2026-12-03")
    dois = montar(cfg, um, {"a": (c, itens)}, "2026-12-04")
    recusa, _ = consultar("a", cfg["fontes"]["a"], lambda u, **k: (_ for _ in ()).throw(PermissionError("HTTP 403")))
    return rodar_autoteste({
        "listagem: título, endereço absoluto, data do item": lambda: itens[0] == {
            "titulo": "Alerta Epidemiológico nº 01/2026", "url": "https://www.gov.br/saude/x/alerta-1", "publicado_em": "2026-05-18"},
        "paginação segue o 'Próximo'": lambda: c["paginas"] == 2 and c["itens"] == 4 and c["atualizada_em"] == "2026-05-26",
        "número do alerta, da edição e da semana": lambda: (numero(itens[0]["titulo"]), numero(itens[1]["titulo"]),
                                                            numero("Informe da Sala Nacional - Edição 19")) == ("01/2026", "47", "19"),
        "dia sem item novo é dado: consulta registrada com novos = 0": lambda: dois["consultas"]["a"]["2026-12-04"]["novos"] == 0
                                                                         and len(dois["eventos"]) == 3,
        "página sem listagem: os links da seção (COEs)": lambda: [i["titulo"] for i in itens_da_listagem(
            '<a href="/s/coes/yanomami">COE Yanomami</a><a href="/s/outra">X</a>', "https://www.gov.br/s/coes", "/coes/")] == ["COE Yanomami"],
        "recusa da fonte é consulta com erro, nunca 'sem alerta'": lambda: "erro" in recusa and "itens" not in recusa,
    })


if __name__ == "__main__":
    if "--autoteste" in sys.argv:
        sys.exit(_autoteste())
    cfg = json.loads((RAIZ / "config/alertas_saude.json").read_text(encoding="utf-8"))
    res = {fid: consultar(fid, f) for fid, f in cfg["fontes"].items()}
    gravar(SAIDA, montar(cfg, ler(SAIDA, {}) or {}, res, hoje()))
    print("; ".join(f"{k}: {v[0].get('itens', v[0].get('erro'))}" for k, v in res.items()))
