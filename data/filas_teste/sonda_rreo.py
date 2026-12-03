import json, urllib.request, urllib.parse
B = "https://apidatalake.tesouro.gov.br/ords/siconfi/tt/"
get = lambda u: json.loads(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "MonitorElNino/sonda (monitorelnino.com.br)"}), timeout=120).read())
for ibge in ("1100015", "2100055", "3100104"):
    for tipo in ("RREO", "RREO Simplificado"):
        for per in (6, 5):
            u = B + "rreo?" + urllib.parse.urlencode({"an_exercicio": 2025, "nr_periodo": per, "co_tipo_demonstrativo": tipo, "id_ente": ibge})
            it = get(u).get("items", [])
            anexos = sorted({x["anexo"] for x in it})
            rcl = [(x["anexo"], x["conta"][:60], x["coluna"], x["valor"]) for x in it if "LÍQUIDA" in x["conta"].upper() and "12" in x["coluna"]]
            print(ibge, tipo, per, len(it), anexos[:12], rcl[:3])
