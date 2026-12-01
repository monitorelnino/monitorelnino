#!/usr/bin/env python3
"""Sonda (válvula, nunca mesclada): o texto da edição 907 de Piquerobi e o cabeçalho de Acauã."""
import re
import urllib.parse
import coletar_diarios_dioenet as D
from coletar_diarios_dosp import ler_edicao, trechos_do_texto
from coletar_diarios_municipais import classificar_trechos
from coletores_base import buscar, decretos_declaratorios

g = lambda u: buscar(u, timeout=60, origem="sonda").decode("utf-8", "replace")
eds = D.buscar_termo("https://www.dioenet.com.br/list/piquerobi", "emergência", "2026-06-29", g)
for e in eds:
    print("EDIÇÃO", e["chave"], e["data"], e["url"])
ed = next((e for e in eds if e["chave"] == "907"), None)
if ed:
    bruto, texto = ler_edicao(ed["url"])
    print("PDF", len(bruto), bruto[:8], "texto:", len(texto))
    t = " ".join(texto.split())
    for m in re.finditer(r"(?i)emerg", t):
        print("  …", t[max(0, m.start() - 400):m.start() + 300])
        break
    print("DECRETOS", decretos_declaratorios(t))
    print("TRECHOS", len(trechos_do_texto(texto)))
    print("CLASSIFICA", classificar_trechos([{"data": ed["data"], "url": ed["url"], "trechos": trechos_do_texto(texto) + [ed["ementa"]]}])[0])
    print("EMENTA", ed["ementa"][:1500])
p = g("https://plenussistemas.dioenet.com.br/list/acaua")
print("ACAUA", D.texto_limpo(p)[:700])
