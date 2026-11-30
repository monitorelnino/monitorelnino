#!/usr/bin/env python3
"""Sonda de diagnóstico (ramo de válvula, nunca mesclado): estrutura das páginas de três plataformas de
diário municipal ainda sem leitor. Só lê e imprime; cliente identificado; recusa encerra o endereço."""
import re
from coletores_base import buscar

ALVOS = [
    "https://www.diarioficialdosmunicipios.org/",
    "https://www.diarioficialdosmunicipios.org/consulta/ConPublicacaoGeral/ConPublicacaoGeral.php",
    "https://www.portalcr2.com.br/leis-e-atos/leis-marapanim",
    "https://www.portalcr2.com.br/entidade/quatipuru",
    "https://plenussistemas.dioenet.com.br/list/pedra-branca-do-amapari",
    "https://www.dioenet.com.br/list/piquerobi/",
    "https://www.govbrdioenet.com.br/list/platina",
]


def limpo(h):
    h = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", h)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", h)).strip()


for url in ALVOS:
    print(f"===== {url}")
    try:
        h = buscar(url, timeout=40).decode("utf-8", "replace")
    except Exception as e:  # noqa: BLE001
        print("  falhou:", type(e).__name__, str(e)[:300])
        continue
    print("  tamanho:", len(h))
    for f in re.findall(r"(?is)<form[^>]*>", h)[:6]:
        print("  FORM", f[:300])
    print("  INPUTS", sorted(set(re.findall(r'(?i)<(?:input|select|textarea)[^>]*\bname=["\']([^"\']+)', h)))[:60])
    print("  SCRIPTS", sorted(set(re.findall(r'(?i)<script[^>]*\bsrc=["\']([^"\']+)', h)))[:25])
    print("  ROTAS", sorted(set(re.findall(r'["\']((?:https?:)?/?/?[\w./:-]*(?:api|ajax|json|search|busca|pesquisa|download|pdf|consulta)[\w./?=&%:-]*)["\']', h, re.I)))[:50])
    print("  LINKS", [l for l in sorted(set(re.findall(r'(?i)href=["\']([^"\'#]+)', h))) if re.search(r"(?i)pdf|edic|diario|public|decret|download|list|ato", l)][:50])
    print("  TEXTO", limpo(h)[:2500])
    m = re.search(r"(?is)<script[^>]*>([^<]{200,})</script>", h)
    for s in re.findall(r"(?is)<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", h)[:8]:
        if re.search(r"(?i)ajax|fetch\(|\$\.post|\$\.get|axios|scriptcase|nm_", s):
            print("  JS", re.sub(r"\s+", " ", s)[:1500])
