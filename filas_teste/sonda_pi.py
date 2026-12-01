import re, sys, pathlib, urllib.request, urllib.parse, http.cookiejar
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import coletar_diarios_piaui as m
from coletar_diarios_consorciados import UA
def rodada(nome, extra):
    jar = http.cookiejar.CookieJar(); op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
    def req(url, dados=None):
        h = {"User-Agent": UA, "Accept": "*/*", **extra}
        if dados is not None: h["Content-Type"] = "application/x-www-form-urlencoded"
        r = op.open(urllib.request.Request(url, data=dados, headers=h), timeout=60)
        return r.read().decode("latin-1", "replace"), r.headers
    pag, hd = req(m.BASE)
    print(nome, "SETCOOKIE", hd.get_all("Set-Cookie"), "JAR", [(c.name, c.value[:8], c.domain, c.path) for c in jar])
    campos, _ = m.formulario(pag)
    c = m.campos_da_busca(campos, "Fronteiras##@@Fronteiras", "decreto", "2026-06-29", "2026-12-01")
    r, hd2 = req(m.BASE, urllib.parse.urlencode(c).encode())
    g, e = m.endereco_da_grade(r)
    h, hd3 = req(g, None) if g else ("", None)
    print(nome, "INIT", campos.get("script_case_init"), "SESS", campos.get("script_case_session", "")[:8], "GRADE", g and g[-60:], e, "TAM", len(h), "FIELD", h.count("scGridField"), m._TOTAL.search(h))
rodada("A", {})
rodada("B", {"Referer": m.BASE})
rodada("C", {"Referer": m.BASE, "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8", "Accept-Language": "pt-BR,pt;q=0.9"})
