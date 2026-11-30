#!/usr/bin/env python3
"""Sonda de diagnóstico (ramo de válvula, nunca mesclado): texto integral dos informes de DF e PE e
teste de data no Painel de Excesso de Calor. Não grava nada."""
import datetime
import re
import coletar_boletim_df_arboviroses as DF
import coletar_boletim_pe_arboviroses as PE
import coletar_saude as CS
from coletores_base import buscar, buscar_com_reserva_wayback
from preservar_evidencias import extrair_texto_por_pagina


def mostra(nome, url, bruto, de=1):
    pags = extrair_texto_por_pagina(bruto, pdfplumber_primeiro=True)
    print(f"===== {nome} | {url} | {len(bruto)} bytes | {len(pags)} página(s)")
    for i, t in enumerate(pags, 1):
        if i >= de:
            print(f"----- {nome} página {i} ({len(t)} caracteres)")
            print(t[:7000])


try:
    html = buscar_com_reserva_wayback(DF.LISTAGEM, timeout=60).decode("utf-8", "replace")
    url, se = DF.extrair_link_mais_recente(html)
    mostra("DF", url, buscar_com_reserva_wayback(url, timeout=90), de=8)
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

print("===== CALOR: o painel aceita data?")
for sufixo in ("", "?date=2026-06-29", "?data=2026-06-29", "?d=2026-06-29", "2026-06-29", "?date=2026-10-01"):
    try:
        pag = buscar(CS.CALOR_MS_SITIO + sufixo, origem="painel_calor_ms").decode("utf-8", "replace")
        lido = CS.parse_calor_ms(pag)
        print(f"calor {sufixo or '(sem parâmetro)'}: {len(pag)} caracteres · data lida = {lido.get('data')} · resumo = {lido.get('resumo')}")
        if not sufixo:
            print("  parâmetros citados na página:", sorted(set(re.findall(r'searchParams\.get\("(\w+)"\)|[?&](\w+)=\$\{', pag)))[:20])
            print("  rotas citadas:", sorted(set(re.findall(r'"(/(?:api|_serverFn|data)[^"]{0,80})"', pag)))[:20])
            i = pag.find("minDate")
            print("  entorno de minDate:", pag[max(0, i - 500):i + 400].replace("\n", " "))
    except Exception as e:  # noqa: BLE001
        print(f"calor {sufixo}: falhou — {type(e).__name__}: {e}")
