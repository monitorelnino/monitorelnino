import re, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import coletar_diarios_piaui as m
p = m.Portal()
c = m.campos_da_busca(p.campos, "Fronteiras##@@Fronteiras", "decreto", "2026-06-29", "2026-12-01")
r = p.post(m.BASE, c)
print("POST", len(r), r[:400].replace("\n", " "))
g, e = m.endereco_da_grade(r)
print("GRADE", g, e)
h = p.get(g)
print("TAM", len(h), "TR", len(re.findall("(?i)<tr", h)), "FIELD", h.count("scGridField"), "TOTAL", m._TOTAL.search(h))
i = h.find("scGridField"); print("TRECHO", h[max(0, i - 300):i + 1500].replace("\n", " "))
print("TEXTO", re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", h))[:1500])
print("LINHAS", m.linhas_da_grade(h)[1], m.linhas_da_grade(h)[0][:2])
