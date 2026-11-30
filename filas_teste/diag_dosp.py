import sys; sys.path.insert(0,'.')
from coletar_diarios_consorciados import nova_sessao, sessao_get, sessao_post
import coletar_diarios_dosp as c, re
for slug in ("balsamo","ALVARO_DE_CARVALHO","americo_de_campos"):
    op,_=nova_sessao(); u=f"{c.BASE}/pesquisar.php?c={slug}"
    try:
        g=sessao_get(op,u); print("GET",slug,len(g or b""), (g or b"")[:200])
        for termo in ("emergência","situação de emergência"):
            r=sessao_post(op,u,{"termo":termo,"secao":"","subsecao":"","datai":"29.06.2026","dataf":"30.11.2026","btnSubmitsrc":"Pesquisar"})
            t=r.decode("utf-8","replace"); print("POST",slug,termo,len(t),t.count("res-card"),len(c.parse_resultados(t)))
            i=t.find("res-"); print("  trecho:",re.sub(r"\s+"," ",t[max(0,i-200):i+400]) if i>=0 else re.sub(r"\s+"," ",t[-600:]))
    except Exception as e: print("ERRO",slug,repr(e))
