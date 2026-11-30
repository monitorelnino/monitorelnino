#!/usr/bin/env python3
"""Medição (central, 29/11/2026): nos sites de prefeitura sem diário lido pelo MARÉ (nem Querido
Diário nem diário de associação), onde está o link do Diário Oficial e em que sistema ele roda.
Só lê a página inicial, com o cliente identificado de coletores_base. Não grava em data/."""
import json, re, sys, collections, urllib.parse
from concurrent.futures import ThreadPoolExecutor, as_completed
sys.path.insert(0, ".")
import coletores_base as cb

PALAVRA = re.compile(r"di[áa]rio\s*oficial|\bdom\b|imprensa\s*oficial|publica[çc][õo]es\s*oficiais|di[áa]rio\s*eletr[ôo]nico|\bdoe?m\b|diariooficial|diario-oficial|diario_oficial", re.I)
LINK = re.compile(r'<a\b[^>]*?href\s*=\s*["\']([^"\'#]+)["\'][^>]*>(.*?)</a>', re.I | re.S)

def um(a):
    url = f"https://{a['dominio']}/"
    try:
        corpo = cb.buscar(url, timeout=20, origem="medicao_diarios")
        t = corpo.decode("utf-8", "replace") if isinstance(corpo, bytes) else str(corpo)
    except Exception as e:
        return dict(a, situacao="falhou", erro=f"{type(e).__name__}: {str(e)[:80]}", links=[])
    achados = []
    for href, txt in LINK.findall(t):
        txt_l = re.sub(r"<[^>]+>", " ", txt)
        if PALAVRA.search(href) or PALAVRA.search(txt_l):
            u = urllib.parse.urljoin(url, href.strip())
            achados.append({"url": u[:300], "texto": " ".join(txt_l.split())[:80]})
    return dict(a, situacao="lido", links=achados[:12])

def main():
    alvo = json.load(open(sys.argv[1], encoding="utf-8"))
    saida = sys.argv[2]
    res = []
    with ThreadPoolExecutor(max_workers=16) as ex:
        fs = [ex.submit(um, a) for a in alvo]
        for i, f in enumerate(as_completed(fs)):
            res.append(f.result())
            if i % 200 == 0:
                json.dump(res, open(saida, "w", encoding="utf-8"), ensure_ascii=False)
                print(f"{i} lidos", flush=True)
    json.dump(res, open(saida, "w", encoding="utf-8"), ensure_ascii=False)
    c = collections.Counter(r["situacao"] for r in res)
    hosts = collections.Counter()
    for r in res:
        hs = {urllib.parse.urlsplit(l["url"]).hostname for l in r["links"]}
        for h in hs:
            if h and h.removeprefix("www.") != (r["dominio"] or "").removeprefix("www."):
                hosts[re.sub(r"^[^.]+\.(?=[^.]+\.[^.]+\.)", "*.", h)] += 1
    print("situacao", dict(c), "com link de diário", sum(1 for r in res if r["links"]))
    for h, n in hosts.most_common(40):
        print("HOST", n, h)
    for r in res:
        for l in r["links"]:
            h = urllib.parse.urlsplit(l["url"]).hostname or ""
            if h.removeprefix("www.") != (r["dominio"] or "").removeprefix("www."):
                print("MAP", r["ibge"], r["uf"], l["url"][:160], flush=True)

if __name__ == "__main__":
    main()
