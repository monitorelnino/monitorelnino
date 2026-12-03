#!/usr/bin/env python3
"""Indicadores dos estágios dos planos de saúde, lidos no dado que o Monitor já tem (handover da central
de 03/12/2026). Lê config/gatilhos_planos.json e grava data/saude_desfechos/gatilhos.json: para cada
indicador, a situação no dado público (observada, nao_observada, indeterminada), desde quando, o valor, o
arquivo e a data do dado; sem leitura, o motivo (nao_publicado, sem_coleta, recusa). Não declara estágio,
não soma indicadores e nenhuma página lê o resultado (peso zero).

    python3 gerar_gatilhos.py               # grava
    python3 gerar_gatilhos.py --autoteste   # sem rede, sem escrita
"""
import json
import math
import subprocess
import sys
from datetime import date, timedelta
from pathlib import Path

from coletores_base import ler, gravar, hoje, rodar_autoteste
from desfechos_sus import municipios_com_seca

RAIZ = Path(__file__).resolve().parent
SAIDA = "saude_desfechos/gatilhos.json"
REGIAO = {"1": "Norte", "2": "Nordeste", "3": "Sudeste", "4": "Sul", "5": "Centro-Oeste"}


def fim_da_semana(se: str) -> date:
    """Sábado que fecha a semana "AAAA-SS" (a semana 1 é a que tem quatro ou mais dias de janeiro)."""
    ano, n = (int(x) for x in se.split("-"))
    d4 = date(ano, 1, 4)
    return d4 + timedelta(days=(5 - d4.weekday()) % 7 + 7 * (n - 1))


def ler_decretos_seca(ind, d):
    seca, n = municipios_com_seca(d["decretados"]), len(d["referencia"])
    alvo, datas = math.ceil(ind["fracao"] * n), sorted(seca.values())
    obs = len(seca) >= alvo
    return {"situacao": "observada" if obs else "nao_observada", "desde": datas[alvo - 1] if obs else None,
            "valor": {"municipios_com_seca_reconhecida": len(seca), "municipios": n,
                      "percentual": round(100 * len(seca) / n, 1), "limiar_municipios": alvo},
            "data_do_dado": d["decretados"].get("gerado_em")}


def ler_decretos_seca_regiao(ind, d):
    seca, tot, com = municipios_com_seca(d["decretados"]), {}, {}
    for m in d["referencia"]:
        r = REGIAO[str(m["codigo_ibge"])[0]]
        tot[r] = tot.get(r, 0) + 1
        com[r] = com.get(r, 0) + (str(m["codigo_ibge"]) in seca)
    pct = {r: round(100 * com[r] / tot[r], 1) for r in tot}
    obs = [r for r in pct if pct[r] >= 100 * ind["fracao"]]
    return {"situacao": "observada" if obs else "nao_observada", "valor": {"percentual_de_municipios_por_regiao": pct},
            "data_do_dado": d["decretados"].get("gerado_em"),
            "motivo": "conta municípios; decreto estadual por seca reconhecido não tem série no Monitor"}


def ler_cobertura_municipal(ind, d):
    """Atendimentos por diarreias no SISAB, somados nos municípios com seca reconhecida: meses consolidados do ciclo
    contra os mesmos meses do ano anterior, só nos pares em que os dois meses têm dado (lacuna não é zero)."""
    seca, serie = {c[:6] for c in municipios_com_seca(d["decretados"])}, {}
    for a in d["sisab"]["arquivos"].values():
        for c, meses in (a["contagens"].get("diarreias") or {}).items():
            serie.setdefault(c, {}).update(meses) if c in seca else None
    parciais = set(d["diarreias"].get("parcial") or [])
    pares = {m: [(s[m], s.get(f"{int(m[:4]) - 1}{m[4:]}")) for s in serie.values() if s.get(m) is not None]
             for m in sorted({m for s in serie.values() for m in s}) if m > d["inicio"][:7] and m not in parciais}   # mês inteiro no ciclo
    mes = {m: [sum(a for a, b in p if b is not None), sum(b for a, b in p if b is not None)] for m, p in pares.items()}
    agora, antes = sum(v[0] for v in mes.values()), sum(v[1] for v in mes.values())
    valor = {"municipios_com_seca_reconhecida": len(seca), "com_serie_sisab": len(serie),
             "no_painel_amostral_sinan_sivep": len(seca & {c[:6] for c in d["completude"]["municipios"]}),
             "atendimentos_no_ciclo_e_no_ano_anterior_por_mes": mes}
    if len(serie) < len(seca) or not mes:
        return {"situacao": "indeterminada", "data_do_dado": d["sisab"].get("gerado_em"), "valor": valor}
    return {"situacao": "observada" if agora > antes else "nao_observada", "data_do_dado": d["sisab"].get("gerado_em"),
            "desde": next((m for m, v in mes.items() if v[0] > v[1]), None) if agora > antes else None, "valor": valor}


def ler_avisos(ind, d):
    dias, minimo = d["avisos"].get("dias") or {}, math.ceil(27 * ind.get("fracao_ufs", 0)) or 1
    com = sorted(k for k, v in dias.items() if k >= d["inicio"] and len(v.get(ind["nivel"]) or []) >= minimo)
    return {"situacao": "indeterminada", "desde": None, "data_do_dado": max(dias) if dias else None,
            "valor": {"dias_consultados": len(dias), f"dias_com_aviso_{ind['nivel']}_em_{minimo}_ou_mais_ufs": len(com),
                      "primeiro_dia": com[0] if com else None}}


def ler_mortalidade(ind, d):
    m, achados = d["mortalidade"], []
    for t, meses in m["territorios"].items():
        for mes, v in meses.items():
            if mes >= d["inicio"][:7] and v and not v.get("parcial") and v.get("esperado") \
                    and v["registrados"] >= (1 + ind["fracao"]) * v["esperado"]:
                achados.append([mes, t, v["registrados"], v["esperado"]])
    achados.sort()
    return {"situacao": "observada" if achados else "nao_observada", "desde": achados[0][0] if achados else None,
            "valor": {"meses_territorio_registrados_esperado": achados}, "data_do_dado": m.get("consultado_em")}


def ler_atualizacao(ind, d):
    se = max(v["ultima_se_disponivel"] for v in d["completude"]["municipios"].values())
    atraso = (date.fromisoformat(d["hoje"]) - fim_da_semana(se)).days
    return {"situacao": "observada" if atraso > ind["dias"] else "nao_observada", "data_do_dado": d["completude"].get("gerado_em"),
            "valor": {"ultima_semana_sinan": se, "fim_da_semana": fim_da_semana(se).isoformat(), "dias_ate_a_consulta": atraso,
                      "ultima_competencia_sisab": max(v["periodo"] for v in d["diarreias"]["ultimo"].values())},
            "motivo": "os dois sistemas têm de estar parados; o Sinan basta para dizer que não estão"}


LEITURAS = {"decretos_seca": ler_decretos_seca, "decretos_seca_regiao": ler_decretos_seca_regiao,
            "cobertura_municipal": ler_cobertura_municipal, "avisos": ler_avisos,
            "mortalidade": ler_mortalidade, "atualizacao": ler_atualizacao,
            "registro": lambda ind, d: {"situacao": ind["situacao"], "desde": ind.get("desde"), "valor": ind.get("valor")}}


def dados(ler=ler) -> dict:
    s = "saude_desfechos/"
    return {"decretados": ler("resposta/municipios_decretados.json", {}),
            "referencia": ler("municipios_ibge_referencia.json", []), "sisab": ler(s + "sisab_por_municipio.json", {}),
            "completude": ler(s + "completude.json", {}), "diarreias": ler(s + "diarreias.json", {}),
            "mortalidade": ler(s + "mortalidade_comparada.json", {}), "avisos": ler("alertas/historico_avisos.json", {}),
            "hoje": hoje()}


def montar(cfg: dict, d: dict) -> dict:
    d = {**d, "inicio": cfg["inicio_do_ciclo"]}
    planos = {}
    for pid, p in cfg["planos"].items():
        ind = {}
        for i, x in p["indicadores"].items():
            base = {k: x[k] for k in ("estagio", "texto", "arquivo", "motivo", "fonte") if k in x}
            ind[i] = {**base, "situacao": x["ausente"]} if "ausente" in x else {**base, **LEITURAS[x["regra"]](x, d)}
        planos[pid] = {**{k: p[k] for k in ("plano", "url", "quadro", "estagios")}, "indicadores": ind}
    return {"_governanca": cfg["_governanca"], "gerado_em": d["hoje"], "inicio_do_ciclo": cfg["inicio_do_ciclo"], "planos": planos}


def _autoteste() -> int:
    cfg = json.load(open(RAIZ / "config/gatilhos_planos.json", encoding="utf-8"))
    def no_commit(nome, padrao):   # o dado de 03/12 (commit 4d0e46e), para o teste não mudar com a coleta
        t = subprocess.run(["git", "show", f"4d0e46e:data/{nome}"], cwd=RAIZ, capture_output=True, text=True).stdout
        return json.loads(t) if t else padrao
    g = montar(cfg, dados(no_commit))["planos"]["ms_plano_seca_2026"]["indicadores"]
    e4, cob = g["e4"]["valor"], g["m6"]["valor"]
    casos = {
        "os 22 indicadores do Quadro 5": len(g) == 22,
        "e4 no dado de 03/12: 701 municípios, 12,6%": (e4["municipios_com_seca_reconhecida"], e4["percentual"]) == (701, 12.6),
        "e4: o 446º reconhecimento (8%) é de 26/09/2026": (e4["limiar_municipios"], g["e4"]["desde"]) == (446, "2026-09-26"),
        "m6: 13 dos 701 com série do SISAB, 46 no painel amostral": (cob["com_serie_sisab"], cob["no_painel_amostral_sinan_sivep"]) == (13, 46),
        "c1 por região: Nordeste 26,5%, Norte 16,2%": (g["c1"]["valor"]["percentual_de_municipios_por_regiao"]["Nordeste"],
                                                         g["c1"]["valor"]["percentual_de_municipios_por_regiao"]["Norte"]) == (26.5, 16.2),
        "ausência tem nome, nunca zero": all(v["situacao"] in ("observada", "nao_observada", "indeterminada", "nao_publicado", "sem_coleta", "recusa")
                                             for v in g.values()),
        "a semana 2026-47 fecha em 28/11/2026": fim_da_semana("2026-47") == date(2026, 11, 28),
    }
    return rodar_autoteste({k: (lambda v=v: v) for k, v in casos.items()})


if __name__ == "__main__":
    if "--autoteste" in sys.argv:
        sys.exit(_autoteste())
    saida = montar(json.load(open(RAIZ / "config/gatilhos_planos.json", encoding="utf-8")), dados())
    gravar(SAIDA, saida)
    print(f"{SAIDA}: " + ", ".join(f"{i} {v['situacao']}" for i, v in saida["planos"]["ms_plano_seca_2026"]["indicadores"].items()))
