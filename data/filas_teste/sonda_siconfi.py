import json, urllib.request, collections
B = "https://apidatalake.tesouro.gov.br/ords/siconfi/tt/"
def get(u):
    req = urllib.request.Request(u, headers={"User-Agent": "MonitorElNino/sonda (monitorelnino.com.br)"})
    return json.loads(urllib.request.urlopen(req, timeout=120).read())
for anexo in ("DCA-Anexo I-E", "DCA-Anexo I-C"):
    d = get(B + "dca?an_exercicio=2025&id_ente=3304557&no_anexo=" + urllib.parse.quote(anexo))
    it = d.get("items", [])
    print("##", anexo, len(it), "colunas:", sorted({x["coluna"] for x in it}))
    for x in it:
        c = x["conta"]
        if anexo.endswith("I-E") and (c[:3] in ("17 ", "18 ", "17.", "18.") or c.startswith("06.182") or "Total" in c) and x["coluna"] == "Despesas Liquidadas":
            print("  ", repr(c), x["valor"])
        if anexo.endswith("I-C") and (c.startswith("1.1") or c.startswith("1.0") or "Receitas Correntes" in c) and len(c) < 120:
            print("  ", repr(c), "|", x["coluna"], x["valor"])
d = get(B + "rreo?an_exercicio=2025&nr_periodo=6&co_tipo_demonstrativo=RREO&no_anexo=" + urllib.parse.quote("RREO-Anexo 03") + "&id_ente=3304557")
it = d.get("items", [])
print("## RREO 03", len(it), sorted({x["coluna"] for x in it})[:20])
for x in it:
    if "LÍQUIDA" in x["conta"].upper(): print("  ", repr(x["conta"]), "|", x["coluna"], x["valor"])
