import re, urllib.request
B = "https://www.gov.br/saude/pt-br/"
def get(u):
    return urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "MonitorElNino/sonda (monitorelnino.com.br)"}), timeout=60).read().decode("utf-8", "replace")
t = get(B + "composicao/svsa/saude-ambiental/vigiar/monitoramento-de-incendios-florestais/2026")
i = t.find("Semana Epidemiológica 47"); print("=== bloco do item\n", t[i-1500:i+900])
for p in ("composicao/svsa/saude-ambiental/vigiar/monitoramento-de-incendios-florestais/2025", "composicao/svsa/saude-ambiental/vigiar/monitoramento-de-incendios-florestais/2024",
          "composicao/svsa/saude-ambiental/vigiar/monitoramento-de-incendios-florestais/2026?b_start:int=15"):
    try:
        x = get(B + p); its = re.findall(r'<a href="([^"]+)"[^>]*class="summary url"[^>]*>([^<]+)</a>', x)
        print("\n##", p, len(x), len(its)); [print("  -", a[1][:120], "|", a[0][-90:]) for a in its[:40]]
    except Exception as e: print("## ERRO", p, e)
m = re.search(r'<a href="([^"]+)"[^>]*class="summary url"', t)
if m:
    u = m.group(1); x = get(u) if u.startswith("http") else get("https://www.gov.br" + u)
    print("\n=== item", u, len(x)); j = x.find('id="content-core"'); print(x[j:j+2500])
    print("links pdf:", re.findall(r'href="([^"]+\.pdf[^"]*)"', x)[:5])
