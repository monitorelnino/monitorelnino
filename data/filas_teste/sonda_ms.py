import re, urllib.request, html
B = "https://www.gov.br/saude/pt-br/"
P = ["acesso-a-informacao/participacao-social/conselhos-e-orgaos-colegiados/cme/alertas-epidemiologicos",
     "composicao/svsa/saude-ambiental/vigiar/monitoramento-de-incendios-florestais/2026",
     "composicao/svsa/resposta-a-emergencias/sala-nacional-de-emergencias-climaticas-em-saude/informes",
     "composicao/svsa/coes", "acesso-a-informacao/participacao-social/conselhos-e-orgaos-colegiados/cme",
     "composicao/svsa/cievs", "composicao/svsa/resposta-a-emergencias/cme"]
for p in P:
    try:
        r = urllib.request.urlopen(urllib.request.Request(B + p, headers={"User-Agent": "MonitorElNino/sonda (monitorelnino.com.br)"}), timeout=60)
        t = r.read().decode("utf-8", "replace")
        print("\n##", r.status, p, len(t))
        m = re.search(r'id="content-core"(.*?)<footer', t, re.S) or re.search(r'<main(.*?)</main>', t, re.S)
        corpo = m.group(1) if m else t
        for k in re.findall(r'(Publicado em|Atualizado em)\s*</span>\s*<span[^>]*>([^<]+)', t)[:2]: print("  ", k)
        for href, tx in re.findall(r'<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', corpo, re.S)[:60]:
            tx = html.unescape(re.sub(r"<[^>]+>|\s+", " ", tx)).strip()
            if tx: print("   -", tx[:110], "|", href[:160])
        print("   datas:", re.findall(r"\d{2}/\d{2}/\d{4}", corpo)[:20])
    except Exception as e:
        print("\n## ERRO", p, type(e).__name__, str(e)[:200])
