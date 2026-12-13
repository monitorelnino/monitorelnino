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
MOTIVOS = ("nao_publicado", "nao_se_aplica", "fonte_indisponivel", "sem_lancamento")
PESO = {None: -1, "nao_publicado": 0, "nao_se_aplica": 0, "sem_lancamento": 1, "fonte_indisponivel": 2}   # valor pesa 3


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


def ler_planilha(corpo: bytes, decl: dict) -> dict:
    """{variável: {código: valor}} de uma aba xlsx; coluna que sumiu é erro; vazio e "n.d." são nao_publicado. Pura."""
    import io, openpyxl
    wb = openpyxl.load_workbook(io.BytesIO(corpo), read_only=True, data_only=True)
    linhas = list((wb.worksheets[decl["aba"]] if isinstance(decl["aba"], int) else wb[decl["aba"]]).iter_rows(values_only=True))
    cab = [str(x or "").strip() for x in linhas[decl["cabecalho"]]]   # coluna `opcional` ausente fica de fora; as outras são erro
    k, col = cab.index(decl["chave"]), {var: cab.index(v["coluna"]) for var, v in decl["variaveis"].items() if v["coluna"] in cab or not v.get("opcional")}
    return {var: {str(l[k]).strip(): "nao_publicado" if l[i] in (None, "", "n.d.", "-") else l[i]
                  for l in (tuple(r) + (None,) * len(cab) for r in linhas[decl["cabecalho"] + 1:])
                  if len(c := str(l[k] or "").strip()) == 7 and c.isdigit()} for var, i in col.items()}


def numero(x) -> float:
    """"1.234,56", "1234.56" ou vazio (0: campo vazio não soma). Pura."""
    return float(t.replace(".", "").replace(",", ".") if "," in (t := str(x or "").strip()) else t or 0)


def ler_atlas(corpo: bytes, decl: dict) -> dict:
    """Série do Atlas Digital de Desastres por município: [ano, Cobrade, grupo, registros, *somas], e o ano do primeiro
    registro (S2iD). Ano do evento; sem ele, o do registro. Pura."""
    import csv, io
    soma, primeiro = {}, {}
    for r in csv.DictReader(io.StringIO(corpo.decode(decl["codificacao"])), delimiter=";"):
        if not str(cod := (r.get("Cod_IBGE_Mun") or "").strip()).isdigit():
            continue
        a = soma.setdefault((cod.zfill(7), (r.get("Data_Evento") or r.get("Data_Registro") or "")[-4:], r["Cod_Cobrade"].strip(),
                             r["grupo_de_desastre"].strip()), [0] * (1 + len(decl["somas"])))
        a[:] = [a[0] + 1] + [x + numero(r.get(c)) for x, c in zip(a[1:], decl["somas"])]
        if (ano := (r.get("Data_Registro") or "")[-4:]).isdigit():
            primeiro[cod.zfill(7)] = min(primeiro.get(cod.zfill(7), 9999), int(ano))
    serie = {}
    [serie.setdefault(cod, []).append([*chave, *[round(x, 2) for x in a]]) for (cod, *chave), a in sorted(soma.items())]
    return {"serie": serie, "primeiro_registro": primeiro}


# tipo -> pedidos de uma fonte: [(endereço, leitor do corpo -> {variável: {código: valor}})]
def ler_siconfi(corpo: bytes, decl: dict, consulta: str) -> dict:
    """{variável: valor} do SICONFI num município: sem itens, `nao_publicado`; sem a conta, `sem_lancamento` (nunca zero). Pura."""
    itens = json.loads(corpo).get("items") or []
    achado = lambda v: next((i["valor"] for i in itens if i["conta"].startswith(v["conta"]) and i["coluna"] == v["coluna"]), "sem_lancamento")
    return {n: achado(v) if itens else "nao_publicado" for n, v in decl["variaveis"].items() if consulta in str(v["consulta"]).split()}


# (endereço, leitor, consulta, o que a falha quer dizer); por município (SICONFI): uma consulta, o hash de cada resposta.
LEITORES = {"sidra": lambda d, _m: [(u := url_sidra(v, d["referencia"]), lambda c, var=var: {var: ler_sidra(c)}, u, {}) for var, v in d["variaveis"].items()],
            "planilha": lambda d, _m: [(d["url"], lambda c: ler_planilha(c, d), d["url"], {})],
            "atlas": lambda d, _m: [(d["url"], lambda c: ler_atlas(c, d), d["url"], {})],
            "siconfi": lambda d, m: [(u.format(ibge=c), lambda b, c=c, k=k: {v: {c: x} for v, x in ler_siconfi(b, d, k).items()}, u,
                                      {v: {c: "fonte_indisponivel"} for v, x in d["variaveis"].items() if k in x["consulta"].split()})
                                     for k, u in d["consultas"].items() for c in m]}


def montar(nome: str, decl: dict, lidos: dict, consultas: list, codigos: list, hoje: str) -> dict:
    """O arquivo da fonte: valores por município, motivo de cada nulo e a proveniência. Pura."""
    vals = {c: {v: lidos.get(v, {}).get(c, d.get("ausente", "nao_publicado") if v in lidos else "fonte_indisponivel")
                for v, d in decl["variaveis"].items()} for c in codigos}   # `ausente`: o que a falta quer dizer numa base completa
    municipios = {c: {v: None if x in MOTIVOS else x for v, x in d.items()} for c, d in vals.items()}
    motivos = {c: m for c, d in vals.items() if (m := {v: x for v, x in d.items() if x in MOTIVOS})}
    return {"_governanca": "Camada de dado do índice de prioridade (D1–D4): peso zero, nenhuma página lê; nulo traz motivo em `motivos`.",
            **{k: decl[k] for k in ("fonte", "eixo", "licenca", "referencia")}, "coletado_em": hoje, "consultas": consultas, "municipios": municipios,
            "variaveis": {v: {k: d[k] for k in ("nome", "unidade")} for v, d in decl["variaveis"].items()}, "motivos": motivos}


def linhas_de_fontes(arquivos: dict) -> list:
    """Uma linha por variável para `fontes.json`: nome, eixo, fonte, unidade, referência, cobertura, licença, consulta. Pura."""
    return [{"variavel": f"{n}.{v}", **m, **{k: a[k] for k in ("eixo", "fonte", "referencia", "coletado_em", "licenca")},
             "cobertura": sum(1 for x in a["municipios"].values() if x.get(v) is not None), "de": len(a["municipios"]),
             "consulta": next((c["endpoint"] for c in a["consultas"] if v in c["variaveis"]), None)}
            for n, a in sorted(arquivos.items()) for v, m in a["variaveis"].items()]


def coletar(nome: str, decl: dict, hoje: str, codigos: list) -> dict:
    """Uma fonte inteira; falha de uma variável é `fonte_indisponivel` nela, nunca a queda das outras."""
    from concurrent.futures import ThreadPoolExecutor
    def um(pedido):
        try:
            return pedido, (corpo := buscar(pedido[0], timeout=300, origem="coletar_prioridade")), pedido[1](corpo), None
        except Exception as e:  # noqa: BLE001 — a variável fica nula com motivo; a consulta falha fica registrada
            return pedido, None, pedido[3], f"{type(e).__name__}: {str(e)[:160]}"
    lidos, consultas = {}, {}
    with ThreadPoolExecutor(4) as ex:
        for (url, _l, chave, _f), corpo, novo, erro in ex.map(um, LEITORES[decl["tipo"]](decl, codigos)):
            c = consultas.setdefault(chave, {"endpoint": chave, "parametros": {}, "data": hoje, "variaveis": []})
            for v, m in novo.items():   # duas consultas (RREO e Simplificado): fica o valor, senão o motivo mais forte
                lidos.setdefault(v, {}).update({c: x for c, x in m.items() if PESO.get(x, 3) >= PESO.get(lidos[v].get(c), 3)})
            if erro:
                c.update(erro=erro) if url == chave else c.setdefault("erros", {}).update({url.rsplit("=", 1)[1]: erro})
                continue
            c.update(variaveis=sorted(set(c["variaveis"]) | set(novo)), fonte=decl["fonte"], versao=decl["referencia"])
            c.update(hash_resposta=sha256(corpo), bytes=len(corpo)) if url == chave else c.setdefault("respostas", {}).update({url.rsplit("=", 1)[1]: sha256(corpo)})
    return montar(nome, decl, lidos, list(consultas.values()), codigos, hoje)


def autoteste() -> int:
    corpo = json.dumps([{"D1C": "Município (Código)", "V": "Valor"}, {"D1C": "1100015", "V": "10"}, {"D1C": "1100015", "V": "5"},
                        {"D1C": "1100023", "V": "-"}, {"D1C": "1100031", "V": "..."}]).encode()
    lido = ler_sidra(corpo)
    decl = {"fonte": "F", "eixo": "social", "licenca": "L", "referencia": "2022",
            "variaveis": {"a": {"nome": "A", "unidade": "u", "tabela": 1, "v": 2, "c": {"287": [3, 4]}}, "b": {"nome": "B", "unidade": "u"}}}
    arq = montar("x", decl, {"a": lido}, [{"variaveis": ["a"], "endpoint": "e"}], ["1100015", "1100023", "1100031", "1100049"], "2026-12-03")
    atlas = ler_atlas("Cod_IBGE_Mun;Data_Registro;Data_Evento;Cod_Cobrade;grupo_de_desastre;DH_MORTOS\n1100015;03/02/2020;01/02/2019;14110;Seca;1\n"
                      "1100015;04/02/2021;;14110;Seca;\n;1;1;1;1;1\n".encode("latin-1"), {"codificacao": "latin-1", "somas": ["DH_MORTOS"]})
    sic = {"variaveis": {"d17": {"consulta": "dca", "conta": "17 - ", "coluna": "Despesas Liquidadas"}, "r": {"consulta": "rreo"}}}
    return rodar_autoteste({
        "endereço do SIDRA com categorias somadas": lambda: url_sidra(decl["variaveis"]["a"], "2022") == f"{SIDRA}/t/1/n6/all/v/2/p/2022/c287/3,4",
        "categorias somam; '-' é zero; '...' é nulo com motivo": lambda: lido == {"1100015": 15, "1100023": 0, "1100031": "nao_publicado"},
        "fora da resposta é nao_publicado; variável sem consulta é fonte_indisponivel": lambda: (
            arq["municipios"]["1100049"] == {"a": None, "b": None} and arq["motivos"]["1100049"] == {"a": "nao_publicado", "b": "fonte_indisponivel"}
            and arq["municipios"]["1100023"]["a"] == 0 and arq["motivos"]["1100023"] == {"b": "fonte_indisponivel"}),
        "fontes.json: cobertura conta só valor, nulo não": lambda: linhas_de_fontes({"x": arq})[0]["cobertura"] == 2,
        "Atlas: ano do evento (sem ele, o do registro), vazio não soma, sem código fica fora; primeiro registro": lambda: atlas == {
            "serie": {"1100015": [["2019", "14110", "Seca", 1, 1.0], ["2021", "14110", "Seca", 1, 0.0]]}, "primeiro_registro": {"1100015": 2020}},
        "planilha: cabeçalho na linha dada, chave de 7 dígitos, 'n.d.' é nulo com motivo": lambda: ler_planilha(_xlsx(
            [["título"], ["Código", "CAPAG"], [1100015, "A"], [1100023, "n.d."], ["Total", "x"]]), {"aba": "a", "cabecalho": 1, "chave": "Código",
            "variaveis": {"capag": {"coluna": "CAPAG"}}}) == {"capag": {"1100015": "A", "1100023": "nao_publicado"}},
        "número em formato brasileiro": lambda: (numero("1.234,56"), numero("12.5"), numero("")) == (1234.56, 12.5, 0),
        "SICONFI: sem itens é nao_publicado; entregou sem a conta é sem_lancamento, nunca zero": lambda: (
            ler_siconfi(b'{"items": []}', sic, "dca") == {"d17": "nao_publicado"} and ler_siconfi(json.dumps({"items": [
                {"conta": "17 - Saneamento", "coluna": "Despesas Liquidadas", "valor": 5.5}]}).encode(), sic, "dca") == {"d17": 5.5}
            and ler_siconfi(b'{"items": [{"conta": "04 - x", "coluna": "Despesas Liquidadas", "valor": 1}]}', sic, "dca") == {"d17": "sem_lancamento"}),
    })


def _xlsx(linhas: list) -> bytes:
    import io, openpyxl
    wb, b = openpyxl.Workbook(), io.BytesIO(); wb.active.title = "a"; [wb.active.append(l) for l in linhas]; wb.save(b); return b.getvalue()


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
