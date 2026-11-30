#!/usr/bin/env python3
"""Sonda de diagnóstico (ramo de válvula, nunca mesclado): imprime o texto que os leitores de DF e PE
recebem do informe mais recente. Não grava nada."""
import datetime
import coletar_boletim_df_arboviroses as DF
import coletar_boletim_pe_arboviroses as PE
from coletores_base import buscar, buscar_com_reserva_wayback
from preservar_evidencias import extrair_texto_por_pagina


def mostra(nome, url, bruto):
    pags = extrair_texto_por_pagina(bruto, pdfplumber_primeiro=True)
    print(f"===== {nome} | {url} | {len(bruto)} bytes | {len(pags)} página(s)")
    for i, t in enumerate(pags[:8], 1):
        print(f"----- {nome} página {i} ({len(t)} caracteres)")
        print(t[:6000])


try:
    html = buscar_com_reserva_wayback(DF.LISTAGEM, timeout=60).decode("utf-8", "replace")
    url, se = DF.extrair_link_mais_recente(html)
    print("DF link:", url, se)
    mostra("DF", url, buscar_com_reserva_wayback(url, timeout=90))
except Exception as e:  # noqa: BLE001
    print("DF falhou:", type(e).__name__, e)
try:
    html = buscar_com_reserva_wayback(PE.LISTAGEM, timeout=60).decode("utf-8", "replace")
    for url, se in PE.candidatos_por_se(html, datetime.date.today().year)[:3]:
        try:
            mostra("PE", url, buscar(url, timeout=40))
            break
        except Exception as e:  # noqa: BLE001
            print("PE candidato falhou:", url, type(e).__name__, e)
except Exception as e:  # noqa: BLE001
    print("PE falhou:", type(e).__name__, e)
