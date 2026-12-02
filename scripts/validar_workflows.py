#!/usr/bin/env python3
"""Valida os workflows do GitHub Actions com detecção de CHAVE DUPLICADA (o pyyaml aceita em
silêncio; o GitHub recusa o workflow inteiro — 03/09/2026: um 'env' duplicado quebrou a rotina).
Roda no portão 1 (verificar_estrutura.js chama este script) e na checagem de PR."""
import glob, pathlib, sys, yaml
class Dup(yaml.SafeLoader): pass
def cons(loader, node):
    keys = [loader.construct_object(k) for k, _ in node.value]
    dup = [k for k in keys if keys.count(k) > 1]
    if dup: raise ValueError(f"chave duplicada {sorted(set(dup))}")
    return yaml.SafeLoader.construct_mapping(loader, node, deep=True)
Dup.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, cons)
erros = 0
carregados = {}
for f in sorted(glob.glob(".github/workflows/*.yml")):
    try: carregados[f] = yaml.load(open(f, encoding="utf-8"), Loader=Dup)
    except Exception as e: print(f"  ✗ {f}: {e}"); erros += 1

# Todo job tem `timeout-minutes` abaixo de 360 (job pendurado não é job vermelho e para a fila).
# Todo `run:` passa em `bash -n`, com as expressões `${{ ... }}` trocadas por valor inócuo antes.
import re as _re
import subprocess as _sp
import tempfile as _tmp

_RE_EXPRESSAO = _re.compile(r"\$\{\{[^}]*\}\}")
erros_de_shell = []
for f, wf in carregados.items():
    for nome, job in ((wf or {}).get("jobs") or {}).items():
        if not isinstance(job, dict):
            continue
        for i, passo in enumerate(job.get("steps") or []):
            corpo = passo.get("run") if isinstance(passo, dict) else None
            if not corpo:
                continue
            limpo = _RE_EXPRESSAO.sub("x", corpo)
            with _tmp.NamedTemporaryFile("w", suffix=".sh", delete=False,
                                         encoding="utf-8", newline="\n") as t:
                t.write(limpo)
                caminho = t.name
            r = _sp.run(["bash", "-n", caminho], capture_output=True, text=True)
            pathlib.Path(caminho).unlink(missing_ok=True)
            if r.returncode != 0:
                rotulo = passo.get("name") or f"passo {i + 1}"
                detalhe = r.stderr.strip().splitlines()[-1] if r.stderr.strip() else "shell invalido"
                erros_de_shell.append(f"{f}: job '{nome}', {rotulo}: {detalhe}")
for m in erros_de_shell:
    print(f"  X {m}")
erros += len(erros_de_shell)

# Nenhum passo tem `run` com `with` ou `uses`: o GitHub rejeita o arquivo e o YAML não acusa.
passo_ambiguo = []
for f, wf in carregados.items():
    for nome, job in ((wf or {}).get("jobs") or {}).items():
        for i, passo in enumerate((job or {}).get("steps") or []):
            if not isinstance(passo, dict):
                continue
            rotulo = passo.get("name") or f"passo {i + 1}"
            if "run" in passo and "uses" in passo:
                passo_ambiguo.append(f"{f}: job '{nome}', {rotulo}: tem `run` E `uses` — um passo "
                                     f"ou executa um comando, ou usa uma ação")
            if "run" in passo and "with" in passo:
                passo_ambiguo.append(f"{f}: job '{nome}', {rotulo}: tem `run` E `with` — `with` é "
                                     f"de ação (`uses`); o GitHub rejeita o arquivo inteiro e o "
                                     f"workflow passa a aparecer com o caminho no lugar do nome")
for m in passo_ambiguo:
    print(f"  X {m}")
erros += len(passo_ambiguo)

# `secrets` não existe em `if`: o GitHub rejeita o arquivo; o segredo se testa dentro do `run`.
segredo_em_if = []
for f, wf in carregados.items():
    for nome, job in ((wf or {}).get("jobs") or {}).items():
        alvos = [("job", job.get("if"))]
        for i, passo in enumerate((job or {}).get("steps") or []):
            alvos.append((passo.get("name") or f"passo {i + 1}", (passo or {}).get("if")))
        for rotulo, condicao in alvos:
            if condicao and "secrets." in str(condicao):
                segredo_em_if.append(
                    f"{f}: job '{nome}', {rotulo}: `secrets` em `if` — o contexto não existe ali e "
                    f"o GitHub rejeita o arquivo; teste a variável dentro do `run`")
for m in segredo_em_if:
    print(f"  X {m}")
erros += len(segredo_em_if)

TETO_MAXIMO_MIN = 360   # o padrão do GitHub; declarar 360 é o mesmo que não declarar nada
sem_teto = []
for f, wf in carregados.items():
    for nome, job in ((wf or {}).get("jobs") or {}).items():
        if not isinstance(job, dict) or job.get("uses"):
            continue            # job que só chama workflow reutilizável herda o teto de lá
        t = job.get("timeout-minutes")
        if t is None:
            sem_teto.append(f"{f}: job '{nome}' sem timeout-minutes (herda 6 h do GitHub)")
        elif isinstance(t, int) and t >= TETO_MAXIMO_MIN:
            sem_teto.append(f"{f}: job '{nome}' com timeout-minutes={t} — igual ou maior que "
                            f"o padrão de {TETO_MAXIMO_MIN} min, não é teto nenhum")
for m in sem_teto:
    print(f"  ✗ {m}")
erros += len(sem_teto)

# O `git add` de quem reescreve página cobre todas as páginas (descarte em silêncio deixa o manifesto
# com o hash da versão não commitada).
paginas = sorted(pathlib.Path(".").glob("*.html"))
# Só cobra quem reescreve página (carimbar_assets, preencher_fallback_estatico, gerar_manifesto).
REESCREVE = ("carimbar_assets", "preencher_fallback_estatico", "gerar_manifesto")
for f, wf in carregados.items():
    texto = open(f, encoding="utf-8").read()
    if not any(x in texto for x in REESCREVE):
        continue
    for linha in texto.splitlines():
        t = linha.strip()
        if not t.startswith("git add ") or " -A" in t or " -u" in t:   # -u: toda página rastreada
            continue
        caminhos = t[len("git add "):].split()
        if "*.html" in caminhos or "." in caminhos:
            continue          # glob cobre as páginas de hoje e as de amanhã
        fora = [pg.name for pg in paginas if pg.name not in caminhos]
        if fora:
            print(f"  ✗ {f}: `git add` não cobre {len(fora)} página(s) que a cadeia de "
                  f"derivados reescreve: {', '.join(fora[:4])}"
                  f"{'…' if len(fora) > 4 else ''} — a mudança seria descartada em silêncio, "
                  f"e o manifesto guardaria o hash da versão que não foi commitada")
            erros += 1

# Todo portão de página declara `# assunto:` em portoes.yml, senão fica fora dos perfis rápidos.
import sys as _sys
_sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "scripts"))
try:
    from portoes_locais import comandos_do_workflow as _cmds
except Exception as _e:                                   # noqa: BLE001
    print(f"  ✗ não deu para derivar os portões para conferir o assunto: {_e}")
    erros += 1
else:
    _sem = [c for g, c, a in _cmds() if g == "paginas" and not (a - {"rapido"})]
    if _sem:
        print(f"  ✗ {len(_sem)} portão(ões) de página sem `# assunto:` declarado — ficariam fora "
              f"dos perfis `cor` e `texto` em silêncio: {', '.join(c[:46] for c in _sem[:3])}"
              f"{'…' if len(_sem) > 3 else ''}")
        erros += 1

# O grupo de concorrência do atualizar.yml é condicional em `apenas_repor_dominio` (§259).
import pathlib as _pl  # noqa: E402
_at = _pl.Path(__file__).resolve().parent.parent / ".github" / "workflows" / "atualizar.yml"
if _at.exists():
    _grupo = (yaml.safe_load(_at.read_text(encoding="utf-8")).get("concurrency") or {}).get("group", "")
    if "apenas_repor_dominio" not in str(_grupo):
        print("  ✗ atualizar.yml: o grupo de concorrência não é condicional em "
              "`apenas_repor_dominio` — a reposição urgente do domínio voltaria a esperar a "
              "rodada na fila, e é justamente quando ela é urgente que a rodada está correndo")
        erros += 1

# Dois workflows agendados nunca no mesmo minuto (§272); a hora é livre, o minuto não.
_agendados = {}
for _p in sorted((_pl.Path(__file__).resolve().parent.parent / ".github" / "workflows").glob("*.yml")):
    _d = yaml.safe_load(_p.read_text(encoding="utf-8")) or {}
    _gat = _d[True] if True in _d else (_d.get("on") or {})
    if not isinstance(_gat, dict):
        continue
    for _c in (_gat.get("schedule") or []):
        _campos = str(_c.get("cron", "")).split()
        if len(_campos) != 5:
            continue
        for _hh in str(_campos[1]).split(","):
            if _hh.strip().isdigit():
                _agendados.setdefault((_campos[0], _hh.strip(), _campos[4]), []).append(_p.name)
for (_m, _h, _dia), _quais in sorted(_agendados.items()):
    if len(_quais) > 1:
        print(f"  ✗ dois workflows no mesmo minuto ({_h}:{_m} UTC, dia-da-semana {_dia}): "
              f"{', '.join(_quais)} — desloque o minuto de um deles")
        erros += 1

# Nenhum script cancela run de outro (item 3.2 de 05/10/2026); `cancel-in-progress` é grupo, não chamada.
import re as _re_cancel

_PADROES_DE_CANCELAMENTO = (
    (_re_cancel.compile(r"\bgh\s+run\s+cancel\b"), "gh run cancel"),
    (_re_cancel.compile(r"actions/runs/[^\s\"']*/cancel"), "chamada /cancel na API de runs"),
)
_RAIZ_CANCEL = _pl.Path(__file__).resolve().parent.parent
_CANCEL_IGNORA = ("arquivo/", "node_modules/", ".git/", "scripts/validar_workflows.py")

sys.path.insert(0, str(_RAIZ_CANCEL / "scripts"))
from _versionados import versionados  # noqa: E402 — o que o Git rastreia, não as cópias locais de trabalho
for _alvo in [_RAIZ_CANCEL / r for r in versionados(".github/workflows/*.yml", "*.py", "scripts/*.sh", fora=("arquivo", "node_modules"))]:
    _rel = _alvo.relative_to(_RAIZ_CANCEL).as_posix()
    if _rel.startswith(_CANCEL_IGNORA) or _rel in _CANCEL_IGNORA:
        continue
    try:
        _fonte = _alvo.read_text(encoding="utf-8", errors="replace")
    except OSError:
        continue
    for _n, _linha in enumerate(_fonte.splitlines(), start=1):
        _nua = _linha.strip()
        if _nua.startswith("#") or _nua.startswith("//"):
            continue
        for _padrao, _nome in _PADROES_DE_CANCELAMENTO:
            if _padrao.search(_nua):
                print(f"  ✗ {_rel}:{_n}: {_nome} — nenhum script cancela run de outro "
                      f"(item 3.2 de 05/10/2026). Cancelar é decisão de quem está ao teclado; "
                      f"automação que cancela apaga coleta sem aviso.")
                erros += 1
                break

# Nenhuma expressão vazia ou aberta sem fechar, nem em comentário: o GitHub resolve antes do shell.
import re as _re_expr

# `\$` escapado: sem a barra o `$` é âncora e o padrão nunca casa.
_VAZIA = _re_expr.compile(r'\$\{\{\s*\}\}')
_ABERTURA = _re_expr.compile(r'\$\{\{')
# Expressão completa casa até o PRIMEIRO `}}` (`format('x-{0}', …)` é legítima).
_COMPLETA = _re_expr.compile(r'\$\{\{.*?\}\}')

for _p in sorted((_pl.Path(__file__).resolve().parent.parent / '.github' / 'workflows')
                 .glob('*.yml')):
    _rel = '.github/workflows/' + _p.name
    try:
        _fonte = _p.read_text(encoding='utf-8')
    except OSError:
        continue
    for _n, _linha in enumerate(_fonte.splitlines(), start=1):
        if _VAZIA.search(_linha):
            print(f'  ✗ {_rel}:{_n}: expressão VAZIA de contexto — o GitHub a avalia e '
                  f'REJEITA o arquivo inteiro. Nem em comentário: descreva, não escreva.')
            erros += 1
        elif len(_ABERTURA.findall(_linha)) != len(_COMPLETA.findall(_linha)):
            print(f'  ✗ {_rel}:{_n}: expressão aberta e não fechada na linha — '
                  f'o GitHub não consegue ler o arquivo.')
            erros += 1

    # Input referenciado tem de ser declarado: senão resolve vazio e o passo nunca acontece.
    try:
        _doc = yaml.safe_load(_fonte) or {}
    except Exception:
        _doc = {}
    _gatilhos = _doc.get(True) or _doc.get('on') or {}
    _declarados = set()
    for _bloco in ('workflow_call', 'workflow_dispatch'):
        _declarados |= set(((_gatilhos.get(_bloco) or {}).get('inputs') or {}))
    if _declarados or 'inputs.' in _fonte:
        for _nome in sorted(set(_re_expr.findall(r'\binputs\.(\w+)', _fonte))):
            if _nome not in _declarados:
                print(f'  ✗ {_rel}: usa `inputs.{_nome}` e não declara esse input — '
                      f'a expressão resolve para vazio e o passo que depende dela nunca acontece.')
                erros += 1

# `| tee` só com `shell: bash` (pipefail), e todo script chamado existe nesta árvore; lê-se o texto do `run:`.
_RE_SCRIPT = _re_expr.compile(r'\b(?:python3?|node|bash|sh)\s+((?:scripts/|\./)?[\w./-]+\.(?:py|js|sh))')
for _p in sorted((_pl.Path(__file__).resolve().parent.parent / '.github' / 'workflows')
                 .glob('*.yml')):
    _rel = '.github/workflows/' + _p.name
    try:
        _fonte = _p.read_text(encoding='utf-8')
    except OSError:
        continue
    _tem_shell = _re_expr.search(r'(?m)^\s*shell:\s*bash\s*$', _fonte) is not None
    if not _tem_shell:
        for _n, _linha in enumerate(_fonte.splitlines(), start=1):
            _nua = _linha.strip()
            if _nua.startswith('#') or '| tee' not in _nua:
                continue
            if '|| true' in _nua or '|| echo' in _nua or _nua.startswith(('echo', 'run: echo')):
                continue
            print(f'  ✗ {_rel}:{_n}: `| tee` num job sem `shell: bash` — o status do passo é o do '
                  f'`tee`, que é sempre 0, e a decisão que depende dele é falsa. Declare '
                  f'`defaults: run: shell: bash` no job, ou leia `$?` com redirecionamento.')
            erros += 1
    _raiz = _pl.Path(__file__).resolve().parent.parent
    for _n, _linha in enumerate(_fonte.splitlines(), start=1):
        _nua = _linha.strip()
        if _nua.startswith('#'):
            continue
        for _chamado in _RE_SCRIPT.findall(_nua):
            if '${{' in _nua or _chamado.startswith('/'):
                continue
            if not (_raiz / _chamado).exists():
                print(f'  ✗ {_rel}:{_n}: chama `{_chamado}`, que não existe nesta árvore — '
                      f'o passo falha por "No such file" e o workflow pode seguir verde.')
                erros += 1

# `steps.<id>` só vale para passo do próprio job (F40).
for f, wf in carregados.items():
    for _nome_job, _job in ((wf or {}).get("jobs") or {}).items():
        _passos = (_job or {}).get("steps") or []
        _ids = {str(_p.get("id")) for _p in _passos if isinstance(_p, dict) and _p.get("id")}
        _texto = yaml.safe_dump(_job, allow_unicode=True)
        for _ref in sorted(set(_re.findall(r"\bsteps\.([A-Za-z_][\w-]*)\.", _texto))):
            if _ref not in _ids:
                print(f"  ✗ {f}: job `{_nome_job}` lê `steps.{_ref}` e não tem passo com esse id — "
                      f"a expressão resolve vazio e o passo que depende dela nunca roda.")
                erros += 1

# Deploy sem "Deploy is live" é vermelho, salvo `f42-aviso-ok: <motivo>` no passo (F42).
_RE_DEPLOY_SO_AVISA = _re.compile(r'Deploy is live[^\n]*\n(?:[^\n]*\n){0,3}?[^\n]*::warning::')
for f, wf in carregados.items():
    for _nome_job, _job in ((wf or {}).get("jobs") or {}).items():
        for _p in (_job or {}).get("steps") or []:
            _run = (_p or {}).get("run") if isinstance(_p, dict) else None
            if _run and _RE_DEPLOY_SO_AVISA.search(_run) and "f42-aviso-ok:" not in _run:
                print(f"  ✗ {f}: job `{_nome_job}`, passo `{_p.get('name')}`: deploy sem "
                      f"\"Deploy is live\" só emite aviso — o passo sai verde com o site parado (F42).")
                erros += 1

# Chamador do `_coletor.yml` repassa toda chave opcional que o coletor lê (F67).
_chaves = [k for k, v in ((((carregados.get(".github/workflows/_coletor.yml") or {}).get(True) or
           (carregados.get(".github/workflows/_coletor.yml") or {}).get("on") or {}).get("workflow_call") or {})
           .get("secrets") or {}).items() if not (v or {}).get("required")]
for f, wf in carregados.items():
    for _nome_job, _job in ((wf or {}).get("jobs") or {}).items():
        if not str((_job or {}).get("uses") or "").endswith("/_coletor.yml"):
            continue
        _passados = (_job or {}).get("secrets")
        if _passados == "inherit":
            continue
        for _linha in str(((_job.get("with") or {}).get("comandos")) or "").splitlines():
            _tok = [t for t in _linha.split() if t.endswith(".py")]
            if not _tok or _linha.strip().startswith("#") or not pathlib.Path(_tok[0]).exists():
                continue
            _fonte = pathlib.Path(_tok[0]).read_text(encoding="utf-8", errors="ignore")
            for _k in _chaves:
                if _k in _fonte and _k not in (_passados or {}):
                    print(f"  ✗ {f}: job `{_nome_job}` roda `{_tok[0]}`, que lê `{_k}`, e não repassa o "
                          f"segredo ao `_coletor.yml` — a fonte fica em `aguardando_credencial` com a "
                          f"chave cadastrada (F67).")
                    erros += 1

# Workflow de que um elo depende só tem o coletor e seus `needs`; acessório vive à parte (F86).
_nome_de = {(wf or {}).get("name"): f for f, wf in carregados.items()}
_e_coletor = lambda j: str((j or {}).get("uses") or "").endswith("/_coletor.yml")
for f, wf in carregados.items():
    if not any(_e_coletor(j) for j in ((wf or {}).get("jobs") or {}).values()):
        continue
    _gatilho = ((wf or {}).get(True) or (wf or {}).get("on") or {})
    for _fonte_nome in ((_gatilho.get("workflow_run") or {}).get("workflows") or []) if isinstance(_gatilho, dict) else []:
        _fonte = _nome_de.get(_fonte_nome)
        _jobs = ((carregados.get(_fonte) or {}).get("jobs") or {})
        _antes = {n for j in _jobs.values() if _e_coletor(j)
                  for n in ([j.get("needs")] if isinstance(j.get("needs"), str) else (j.get("needs") or []))}
        for _nome_job, _job in _jobs.items():
            if (_e_coletor(_job) or _nome_job in _antes
                    or str((_job or {}).get("if") or "").startswith("github.event_name == 'workflow_dispatch'")):
                continue
            print(f"  ✗ {_fonte}: job `{_nome_job}` não é o coletor nem pré-requisito dele, e `{f}` só roda "
                  f"quando este run sai verde — a falha do acessório para a corrente (F86).")
            erros += 1

print("✓ WORKFLOWS OK — YAML válido, sem chave duplicada, todo job com teto de tempo, "
      "todo portão de página com assunto declarado, reposição do domínio fora da fila da rodada, "
      "nenhum script cancelando run de outro, nenhuma expressão de contexto vazia, "
      "nenhum deploy falho saindo verde, toda chave lida por coletor repassada ao elo, "
      "nenhum job acessório dentro de elo da corrente."
      if not erros else f"✗ WORKFLOWS: {erros} problema(s).")
sys.exit(1 if erros else 0)
