#!/usr/bin/env python3
"""Sonda 2 (ramo de válvula, nunca mesclado): busca do dioenet e formulário ScriptCase do diário dos
municípios do Piauí. Só lê e imprime; cliente identificado."""
import re
import urllib.parse
from coletores_base import buscar


def limpo(h):
    h = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", h)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", h)).strip()


def pega(url, n=3000, bruto=False):
    print(f"===== {url}")
    try:
        h = buscar(url, timeout=40).decode("utf-8", "replace")
    except Exception as e:  # noqa: BLE001
        print("  falhou:", type(e).__name__, str(e)[:300]); return ""
    print("  tamanho:", len(h))
    print("  TEXTO", (h if bruto else limpo(h))[:n])
    return h


for host in ("https://www.dioenet.com.br", "https://plenussistemas.dioenet.com.br", "https://www.govbrdioenet.com.br"):
    h = pega(host + "/", 2500)
    print("  LISTAS", sorted(set(re.findall(r"/list/([\w-]+)", h)))[:300])
for u in ("https://www.dioenet.com.br/list/piquerobi?pesquisa=" + urllib.parse.quote("emergência"),
          "https://plenussistemas.dioenet.com.br/list/pedra-branca-do-amapari?pesquisa=" + urllib.parse.quote("decreto") + "&secao=",
          "https://plenussistemas.dioenet.com.br/diario/publicacoes/38421",
          "https://www.govbrdioenet.com.br/list/platina?pesquisa=" + urllib.parse.quote("decreto")):
    h = pega(u, 3500)
    print("  LINKS", [l for l in sorted(set(re.findall(r'(?i)href=["\']([^"\'#]+)', h))) if re.search(r"(?i)upload|public|diario", l)][:30])
# Piauí: o formulário e o JS de busca do ScriptCase
h = pega("https://www.diarioficialdosmunicipios.org/consulta/ConPublicacaoGeral/ConPublicacaoGeral.php", 1500)
print("  HIDDEN", re.findall(r'(?i)<input[^>]*type=["\']?hidden[^>]*>', h)[:40])
for nome in ("nomemunicipio", "nomedoc", "nomeentidade", "data_cond", "nomedoc_cond"):
    i = h.find(f'name="{nome}"')
    print(f"  CAMPO {nome}:", re.sub(r"\s+", " ", h[max(0, i - 200):i + 600]) if i >= 0 else "não achado")
for js in ("ConPublicacaoGeral_ajax_search.js", "ConPublicacaoGeral_ajax.js"):
    pega("https://www.diarioficialdosmunicipios.org/consulta/ConPublicacaoGeral/" + js, 6000, bruto=True)
pega("https://www.diarioficialdosmunicipios.org/edicoes_anteriores_esc_ano.html", 2500)
pega("https://www.diarioficialdosmunicipios.org/robots.txt", 800, bruto=True)
