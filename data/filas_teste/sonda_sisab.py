import re, sys
sys.path.insert(0, ".")
from coletar_sisab import formulario, RELATORIO
from coletores_base import Sessao
s = Sessao(timeout=300)
f = formulario(s.pedir(RELATORIO).decode("utf-8", "replace"))
cods = f.get("codigos")
print("formulário:", list(f), type(cods).__name__, len(cods or []))
itens = cods.items() if isinstance(cods, dict) else [(c, "") for c in (cods or [])]
for c, n in itens:
    if re.match(r"(F7\d|F8\d|S0\d|S1\d|S7\d|S8\d|S9\d|H1\d|L0\d|B35|B36|B85|B86)-", c): print(" ", c, n)
