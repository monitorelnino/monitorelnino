"""Sonda de uma vez (A1, 30/11/2026; vive só no ramo coleta-dia, nunca na main): o PNCP aceita `uf` sem município?
Quanto pesa a UF por modalidade e ano, quanto custa uma chamada e se o item traz o código IBGE do município. Não grava."""
import json, sys, time, urllib.parse
sys.path.insert(0, ".")
from coletores_base import buscar_uma_vez
from buscar_planos_fontes_abertas import PNCP

def chamar(params):
    t = time.monotonic()
    try:
        corpo = buscar_uma_vez(PNCP + "?" + urllib.parse.urlencode(params), timeout=120)
    except Exception as e:  # noqa: BLE001
        if getattr(e, "code", None) in (401, 403, 429, 451):
            print(f"[sonda] recusa {e.code}: parada respeitada", flush=True); sys.exit(0)
        return f"ERRO {type(e).__name__}: {str(e)[:150]}", time.monotonic() - t
    d = json.loads(corpo or b"{}")
    itens = d.get("data") or []
    mun = sum(1 for c in itens if (c.get("orgaoEntidade") or {}).get("esferaId") == "M")
    ibge = sum(1 for c in itens if (c.get("unidadeOrgao") or {}).get("codigoIbge"))
    chaves = sorted((itens[0].get("unidadeOrgao") or {}).keys()) if itens else []
    return (f"total={d.get('totalRegistros')} paginas={d.get('totalPaginas')} itens={len(itens)} municipais={mun} "
            f"com_codigoIbge={ibge} unidadeOrgao={chaves}"), time.monotonic() - t

for uf in sys.argv[1:] or ["RS"]:
    for mod, tam in ((8, 50), (8, 500), (6, 50), (4, 50)):
        p = {"dataInicial": "20250101", "dataFinal": "20251231", "codigoModalidadeContratacao": mod, "uf": uf, "pagina": 1, "tamanhoPagina": tam}
        r, s = chamar(p)
        print(f"[sonda] uf={uf} ano=2025 mod={mod} tam={tam}: {r} ({s:.1f}s)", flush=True)
        time.sleep(15)
