#!/usr/bin/env python3
"""Sonda 6 (válvula, nunca vai à main): fichas do AdaptaBrasil no catálogo do INPE (API documentada do GeoNetwork)."""
import json, re, urllib.request
UA = "MonitorElNino-MARE/1.0 (+https://monitorelnino.com.br; sonda de fontes do indice de prioridade)"
def get(url, data=None, h=None):
    try:
        req = urllib.request.Request(url, data=data, headers={"User-Agent": UA, **(h or {})})
        with urllib.request.urlopen(req, timeout=120) as r: return r.read()
    except Exception as e: print("ERRO", url, type(e).__name__, str(e)[:200])
B = "https://data.inpe.br/geonetwork/srv/api"
for uuid in ("adaptabrasil5050", "adaptabrasil50006", "adaptabrasil60001", "adaptabrasil2"):
    x = get(f"{B}/records/{uuid}/formatters/xml", h={"Accept": "application/xml"}) or b""
    print("==", uuid, len(x))
    for u in re.findall(rb"<gmd:URL>(.*?)</gmd:URL>", x): print("  URL", u.decode("utf-8", "replace"))
    for t in re.findall(rb"<gmd:title>\s*<gco:CharacterString>(.*?)</gco:CharacterString>", x)[:1]: print("  TIT", t.decode("utf-8", "replace"))
q = json.dumps({"query": {"query_string": {"query": "adaptabrasil"}}, "size": 0, "aggs": {}}).encode()
r = get(f"{B}/search/records/_search", data=q, h={"Content-Type": "application/json", "Accept": "application/json"})
print("BUSCA", (r or b"")[:600])
