import csv, io, json, re, unicodedata, urllib.request
UA = {"User-Agent": "MonitorElNino/sonda (monitorelnino.com.br)"}
get = lambda u: urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=120).read()
idx = get("https://repositorio.dados.gov.br/sgd/dominios/").decode("utf-8", "replace")
arqs = re.findall(r'href="([^"]+)"', idx); print("índice:", arqs[:30])
csvs = [a for a in arqs if a.lower().endswith(".csv")]
s = lambda t: re.sub(r"[^a-z]", "", unicodedata.normalize("NFKD", t or "").encode("ascii", "ignore").decode().lower())
for a in csvs[:3]:
    u = a if a.startswith("http") else "https://repositorio.dados.gov.br/sgd/dominios/" + a.lstrip("/")
    b = get(u); t = b.decode("utf-8-sig", "replace") if b[:3] == b"\xef\xbb\xbf" else b.decode("latin-1")
    print("\n##", u, len(b)); linhas = list(csv.reader(io.StringIO(t), delimiter=";" if t.count(";") > t.count(",") else ","))
    print("  cabeçalho:", linhas[0]); print("  ex:", linhas[1:4]); print("  linhas:", len(linhas))
    alvos = json.load(open("data/filas_teste/sem_dominio.json")); cab = [c.lower() for c in linhas[0]]
    achou = 0
    for al in alvos:
        n = s(al["nome"])
        hits = [l for l in linhas[1:] if n and any(n == s(x) for x in l) or any(("prefeitura" in s(x) or "municipio" in s(x)) and s(x).endswith(n) for x in l)]
        hits = [h for h in hits if al["uf"] in h] or hits
        if hits: achou += 1
        if hits and achou <= 25: print("  ", al["nome"], al["uf"], "→", [h[:3] for h in hits[:3]])
    print("  achados:", achou, "de", len(alvos))
