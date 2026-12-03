import sys, collections
sys.path.insert(0, ".")
from coletar_datasus_dbc import arquivos_do_sinan, listar_ftp, baixar_ftp, ler_dbc, SINAN
for pref in ("TUBE", "SDTA"):
    arqs = arquivos_do_sinan(pref); print("\n##", pref, len(arqs), arqs[-3:])
    todos = [n for n, _ in listar_ftp(f"{SINAN}/FINAIS") if n.upper().startswith(pref)] + [n for n, _ in listar_ftp(f"{SINAN}/PRELIM") if n.upper().startswith(pref)]
    print("  nomes:", todos[:30])
    if not arqs: continue
    cam = arqs[-1][0]; dados = baixar_ftp(cam); desc, linhas = ler_dbc(dados)
    print("  arquivo", cam, len(dados), "campos:", [d[0] if isinstance(d, (list, tuple)) else d for d in desc][:80])
    linhas = list(linhas); print("  registros:", len(linhas))
    for campo in ("SITUA_ENCE", "DT_ENCERRA", "DT_DIAG", "DT_NOTIFIC", "SG_UF_NOT", "SG_UF", "TP_AGENTE", "DT_INIC_TR", "ID_AGRAVO", "TP_SURTO", "DT_SIN_PRI"):
        if linhas and campo in linhas[0]:
            print(" ", campo, collections.Counter((r.get(campo) or "")[:6] for r in linhas).most_common(12))
    print("  exemplo:", {k: v for k, v in list(linhas[0].items())[:40]} if linhas else None)
