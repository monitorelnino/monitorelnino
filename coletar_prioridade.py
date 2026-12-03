#!/usr/bin/env python3
"""Dados municipais do índice de prioridade de investimento em adaptação (handover da central, 03/12/2026).

Só camada de dado, peso zero, sem cálculo (D1–D3; portão `prioridade`). Fontes declaradas em `config/prioridade_fontes.json`;
aqui, um leitor por tipo. Chave IBGE de 7 dígitos; nulo com motivo, nunca zero (D4); consulta com hash (D5).
Uso: coletar_prioridade.py <fonte> [...] | --autoteste"""
import json
import pathlib
import sys

from coletores_base import buscar, gravar, hoje_editorial, referencia_ibge, rodar_autoteste, sha256

RAIZ = pathlib.Path(__file__).resolve().parent
CONFIG = RAIZ / "config" / "prioridade_fontes.json"
SIDRA = "https://apisidra.ibge.gov.br/values"
# Convenção de sinais do IBGE: "-" é zero absoluto; ".." não se aplica; "..." não disponível; "X" omitido por sigilo.
SINAIS = {"-": 0, "..": "nao_se_aplica", "...": "nao_publicado", "X": "nao_publicado"}


def url_sidra(v: dict, referencia: str) -> str:
    """O endereço da consulta de uma variável, todos os municípios (N6). Pura."""
    cs = "".join(f"/c{c}/{','.join(map(str, ids))}" for c, ids in sorted((v.get("c") or {}).items()))
    return f"{SIDRA}/t/{v['tabela']}/n6/all/v/{v['v']}/p/{referencia}{cs}"


def ler_sidra(corpo: bytes) -> dict:
    """{código: valor ou motivo} somando as categorias pedidas; sinal do IBGE vira zero ou motivo. Pura."""
    linhas = json.loads(corpo.decode("utf-8"))
    if not linhas or "D1C" not in linhas[0]:
        raise ValueError("resposta do SIDRA sem cabeçalho D1C")
    partes = {}
    for l in linhas[1:]:
        v = str(l.get("V", "")).strip()
        partes.setdefault(str(l.get("D1C", "")).zfill(7), []).append(SINAIS[v] if v in SINAIS else float(v))
    # um motivo entre as partes não se soma: a soma sem ele seria um número menor que o verdadeiro
    return {c: next((x for x in ps if isinstance(x, str)), None) or (lambda t: int(t) if float(t).is_integer() else t)(sum(ps))
            for c, ps in partes.items()}


LEITORES = {"sidra": (url_sidra, ler_sidra)}


def montar(nome: str, decl: dict, lidos: dict, consultas: list, codigos: list, hoje: str) -> dict:
    """O arquivo da fonte: valores por município, motivo de cada nulo e a proveniência. Pura."""
    vals = {c: {v: lidos.get(v, {}).get(c, "nao_publicado" if v in lidos else "fonte_indisponivel") for v in decl["variaveis"]} for c in codigos}
    municipios = {c: {v: None if isinstance(x, str) else x for v, x in d.items()} for c, d in vals.items()}
    motivos = {c: m for c, d in vals.items() if (m := {v: x for v, x in d.items() if isinstance(x, str)})}
    return {"_governanca": "Camada de dado do índice de prioridade (D1–D4): peso zero, nenhuma página lê; nulo traz motivo em `motivos`.",
            **{k: decl[k] for k in ("fonte", "eixo", "licenca", "referencia")}, "coletado_em": hoje, "consultas": consultas, "municipios": municipios,
            "variaveis": {v: {k: d[k] for k in ("nome", "unidade")} for v, d in decl["variaveis"].items()}, "motivos": motivos}


def linhas_de_fontes(arquivos: dict) -> list:
    """Uma linha por variável para `fontes.json`: nome, eixo, fonte, unidade, referência, cobertura, licença, consulta. Pura."""
    return [{"variavel": f"{n}.{v}", **m, **{k: a[k] for k in ("eixo", "fonte", "referencia", "coletado_em", "licenca")},
             "cobertura": sum(1 for x in a["municipios"].values() if x.get(v) is not None), "de": len(a["municipios"]),
             "consulta": next((c["endpoint"] for c in a["consultas"] if c.get("variavel") == v), None)}
            for n, a in sorted(arquivos.items()) for v, m in a["variaveis"].items()]


def coletar(nome: str, decl: dict, hoje: str, codigos: list) -> dict:
    """Uma fonte inteira; falha de uma variável é `fonte_indisponivel` nela, nunca a queda das outras."""
    (endereco, leitor), lidos, consultas = LEITORES[decl["tipo"]], {}, []
    for var, v in decl["variaveis"].items():
        consultas.append(c := {"variavel": var, "endpoint": endereco(v, decl["referencia"]), "parametros": {}, "data": hoje})
        try:
            lidos[var] = leitor(corpo := buscar(c["endpoint"], timeout=180, origem="coletar_prioridade"))
            c.update(hash_resposta=sha256(corpo), itens=len(lidos[var]), bytes=len(corpo), fonte=decl["fonte"], versao=decl["referencia"])
        except Exception as e:  # noqa: BLE001 — a variável fica nula com motivo; a consulta falha fica registrada
            c["erro"] = f"{type(e).__name__}: {str(e)[:160]}"
    return montar(nome, decl, lidos, consultas, codigos, hoje)


def autoteste() -> int:
    corpo = json.dumps([{"D1C": "Município (Código)", "V": "Valor"}, {"D1C": "1100015", "V": "10"}, {"D1C": "1100015", "V": "5"},
                        {"D1C": "1100023", "V": "-"}, {"D1C": "1100031", "V": "..."}]).encode()
    lido = ler_sidra(corpo)
    decl = {"fonte": "F", "eixo": "social", "licenca": "L", "referencia": "2022",
            "variaveis": {"a": {"nome": "A", "unidade": "u", "tabela": 1, "v": 2, "c": {"287": [3, 4]}}, "b": {"nome": "B", "unidade": "u"}}}
    arq = montar("x", decl, {"a": lido}, [{"variavel": "a", "endpoint": "e"}], ["1100015", "1100023", "1100031", "1100049"], "2026-12-03")
    return rodar_autoteste({
        "endereço do SIDRA com categorias somadas": lambda: url_sidra(decl["variaveis"]["a"], "2022") == f"{SIDRA}/t/1/n6/all/v/2/p/2022/c287/3,4",
        "categorias somam; '-' é zero; '...' é nulo com motivo": lambda: lido == {"1100015": 15, "1100023": 0, "1100031": "nao_publicado"},
        "fora da resposta é nao_publicado; variável sem consulta é fonte_indisponivel": lambda: (
            arq["municipios"]["1100049"] == {"a": None, "b": None} and arq["motivos"]["1100049"] == {"a": "nao_publicado", "b": "fonte_indisponivel"}
            and arq["municipios"]["1100023"]["a"] == 0 and arq["motivos"]["1100023"] == {"b": "fonte_indisponivel"}),
        "fontes.json: cobertura conta só valor, nulo não": lambda: linhas_de_fontes({"x": arq})[0]["cobertura"] == 2,
    })


def main() -> int:
    if "--autoteste" in sys.argv:
        return autoteste()
    decls = json.loads(CONFIG.read_text(encoding="utf-8"))
    pedidas = [a for a in sys.argv[1:] if not a.startswith("-")]
    if not pedidas or any(p not in decls for p in pedidas):
        raise SystemExit(f"✗ diga a fonte: {', '.join(k for k in decls if not k.startswith('_'))}")
    hoje, codigos = hoje_editorial().isoformat(), sorted(referencia_ibge()[0])
    for p in pedidas:
        arq = coletar(p, decls[p], hoje, codigos)
        gravar(f"prioridade/{p}.json", arq, compacto=True)
        print(f"{p}: " + "; ".join(f"{l['variavel'].split('.')[1]} {l['cobertura']}/{l['de']}" for l in linhas_de_fontes({p: arq})))
    todos = {f.stem: json.loads(f.read_text(encoding="utf-8")) for f in sorted((RAIZ / "data/prioridade").glob("*.json")) if f.stem != "fontes"}
    gravar("prioridade/fontes.json", {"_governanca": "Uma linha por variável da camada de prioridade (derivado de data/prioridade/*.json).",
                                       "variaveis": linhas_de_fontes(todos)})
    return 0


if __name__ == "__main__":
    sys.exit(main())
