#!/usr/bin/env python3
"""
coletar_diarios_agape.py
========================
Diários oficiais municipais publicados no AgDiario (Ágape Sistemas): `agdiariowebprd.agapesistemas.com.br/publico/<alias>`,
com a API pública `agdiarioapiprd.agapesistemas.com.br/…/agdiario/publico/…` que o próprio portal usa.

POR QUE EXISTE (editoria, 28–30/11/2026): na medição de 29–30/11 (válvula 46396920460), 22 prefeituras (21 em
Sergipe, uma em Alagoas) apontam este sistema no próprio site; nenhum leitor do MARÉ o lia.

COMO LÊ: a lista de cidades é a que as próprias prefeituras apontam (`config/diarios_agape.json`). Antes de ler, o
alias é conferido pelo nome da entidade que a API devolve; se não bater, a cidade vira lacuna. A API lista cada ato
publicado no período com o resumo (a ementa). Ato com "emergência", "calamidade" ou "contingência" no resumo leva
ao PDF da edição daquele dia, que é baixado, preservado e lido: decreto pela regra única (`classificar_trechos`)
entra em `atos_resposta.json`; plano de contingência vira pista pela porta única. A edição é da própria prefeitura:
não há atribuição por proximidade.

O que nunca faz: gravar em municipios.json, estados.json, indice.json ou saude; contornar recusa (tudo passa por
`coletores_base.buscar`, que respeita robots, ritmo e 401/403/429/451 e detecta muro de robô).

USO
  python3 coletar_diarios_agape.py --autoteste
  python3 coletar_diarios_agape.py [--desde 2026-06-29]
"""
import json, re, sys, unicodedata
from datetime import date, timedelta

from coletores_base import desde_de, buscar, rodar_autoteste, normalizar_nome, INICIO_DO_CICLO, RAIZ
import coletar_diarios_dosp as dosp

FONTE = "Diário oficial municipal (AgDiario / Ágape Sistemas)"
API = "https://agdiarioapiprd.agapesistemas.com.br/"
CONFIG = RAIZ / "config" / "diarios_agape.json"
_TERMOS = re.compile(r"emergencia|calamidade|contingencia")


def sem_acento(s: str) -> str:
    return unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()


def alias_confere(resposta: dict, nome_municipio: str) -> bool:
    """O nome da entidade do alias contém o nome do município ("PREFEITURA MUN. DE BOQUIM" ↔ Boquim). Função pura."""
    return normalizar_nome(nome_municipio) in normalizar_nome(resposta.get("agcNome") or "") and bool(resposta.get("agcCodigo"))


def atos_com_termo(lista) -> dict:
    """{data (aaaa-mm-dd): [resumos]} dos atos cujo resumo tem um dos termos. Função pura."""
    dias = {}
    for a in lista if isinstance(lista, list) else []:
        data = str(a.get("dataPublicacao") or "")[:10]
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", data) and _TERMOS.search(sem_acento(a.get("resumo"))):
            dias.setdefault(data, []).append(re.sub(r"\s+", " ", a.get("resumo") or "").strip())
    return dias


def meses(desde: str, ate: str):
    """(início, fim) de cada mês do período, para pedir a lista em pedaços. Função pura."""
    d = date.fromisoformat(desde)
    fim = date.fromisoformat(ate)
    while d <= fim:
        prox = (d.replace(day=1) + timedelta(days=32)).replace(day=1)
        yield d.isoformat(), min(prox - timedelta(days=1), fim).isoformat()
        d = prox


def br(iso: str) -> str:
    a, m, d = iso.split("-"); return f"{d}/{m}/{a}"


def coletar(desde: str = INICIO_DO_CICLO, municipios: list = None, buscar_fn=None, ler_edicao_fn=None,
            ler_fn=None, gravar_fn=None) -> dict:
    """O laço comum (`coletar_diarios_dosp.coletar`); aqui o alias da entidade, que tem de conferir, e os dias com os
    termos no resumo dos atos, mês a mês; a edição é o PDF do dia."""
    get = lambda url: json.loads((buscar_fn or buscar)(url, timeout=60, origem="coletar_diarios_agape").decode("utf-8", "replace"))  # noqa: E731

    def edicoes(m, ref, desde, ate):
        entidade = get(API + f"agdiario/publico/alias/{m['alias']}")
        if not alias_confere(entidade, ref["nome"]):
            raise ValueError(f"alias {m['alias']} é de {entidade.get('agcNome')!r}, não de {ref['nome']}")
        dias = {}
        for ini, fim in meses(desde, ate):
            for d, r in atos_com_termo(get(API + f"{entidade['agcCodigo']}/agdiario/publico/edicoes"
                                                f"?dataInicio={ini}&dataFim={fim}")).items():
                dias.setdefault(d, []).extend(r)
        return [{"url": API + f"{entidade['agcCodigo']}/agdiario/publico/diarios/{d}/pdf", "edicao": None, "data": br(d),
                 "extra": r} for d, r in dias.items()]
    return dosp.coletar(desde, municipios=municipios, ler_edicao_fn=ler_edicao_fn, ler_fn=ler_fn, gravar_fn=gravar_fn,
                        fonte=FONTE, origem="coletar_diarios_agape", termos=("emergência", "calamidade", "contingência"),
                        config=CONFIG, raiz=lambda m: f"https://agdiariowebprd.agapesistemas.com.br/publico/{m['alias']}",
                        edicoes=edicoes, rotulo="AgDiario", onde="(dias) com os termos no resumo")



def autoteste() -> int:
    LISTA = [{"codigo": 1, "dataPublicacao": "2026-09-10", "resumo": "PORTARIA Nº673/2026 - Comissão de restos a pagar."},
             {"codigo": 2, "dataPublicacao": "2026-09-12", "resumo": "DECRETO Nº 120/2026 - Declara Situação de "
                                                                    "Emergência nas áreas afetadas pela estiagem."},
             {"codigo": 3, "dataPublicacao": "2026-09-12", "resumo": "Aprova o Plano de Contingência municipal."},
             {"codigo": 4, "dataPublicacao": "sem data", "resumo": "emergência"}]

    def t1():  # o resumo filtra os dias, sem acento nem caixa
        d = atos_com_termo(LISTA)
        return list(d) == ["2026-09-12"] and len(d["2026-09-12"]) == 2 and atos_com_termo({"erro": 1}) == {}
    def t2():  # o alias só vale se a entidade for do município
        return (alias_confere({"agcNome": "PREFEITURA MUN. DE BOQUIM", "agcCodigo": "378"}, "Boquim")
                and not alias_confere({"agcNome": "PREFEITURA MUN. DE CEDRO", "agcCodigo": "9"}, "Boquim"))
    def t3():  # o período vira um pedido por mês
        return list(meses("2026-06-29", "2026-08-03")) == [("2026-06-29", "2026-06-30"), ("2026-07-01", "2026-07-31"),
                                                           ("2026-08-01", "2026-08-03")]
    def t4():  # rodada falsa: alias errado vira lacuna; decreto ao ato com a data dele; plano à porta; nada em data/
        g = vars(dosp)   # o laço vive em coletar_diarios_dosp
        salvos = {k: g[k] for k in ("preservar_evidencia", "marcar_fonte_consultada", "log_busca", "registrar_lacuna")}
        g["preservar_evidencia"] = lambda *a, **k: "h"
        g["marcar_fonte_consultada"] = g["log_busca"] = g["registrar_lacuna"] = lambda *a, **k: None
        mem = {"atos_resposta.json": {"eventos": []}, "pistas_imprensa.json": {"pistas": []}}
        def falso(url, **kw):
            if "/alias/pmboquim" in url:
                return json.dumps({"agcNome": "PREFEITURA MUN. DE BOQUIM", "agcCodigo": "378"}).encode()
            if "/alias/" in url:
                return json.dumps({"agcNome": "PREFEITURA MUN. DE OUTRA", "agcCodigo": "1"}).encode()
            return json.dumps(LISTA if "2026-09-01" in url else []).encode()
        texto = ("x " * 200 + "DECRETO Nº 120/2026, DE 11 DE SETEMBRO DE 2026 - Declara Situação de Emergência nas áreas "
                 "afetadas pela estiagem. " + "y " * 200 + "Aprova o Plano de Contingência municipal de defesa civil.")
        try:
            b = coletar(municipios=[{"ibge": "2800670", "alias": "pmboquim"}, {"ibge": "2801603", "alias": "pmerrado"}],
                        buscar_fn=falso, ler_edicao_fn=lambda url: (b"%PDF", texto),
                        ler_fn=lambda n, p=None: mem.get(n, p), gravar_fn=lambda n, d: mem.__setitem__(n, d))
        finally:
            g.update(salvos)
        ev = mem["atos_resposta.json"]["eventos"]
        return (b["lacunas"] == 1 and b["edicoes"] == 1 and len(ev) == 1 and ev[0]["nome"] == "Boquim"
                and ev[0]["data"] == "11/09/2026" and ev[0]["data_publicacao"] == "12/09/2026" and b["pistas"] >= 1
                and b["porta"]["gravadas"] >= 1)
    def t5():  # trava estrutural: nunca escreve nos bancos do índice
        fonte = (RAIZ / "coletar_diarios_agape.py").read_text(encoding="utf-8").split("def autoteste")[0]
        return not re.search(r"gravar\w*\(\s*[\"'](municipios|estados|indice|saude_uf|monitor_saude)\.json", fonte)
    return rodar_autoteste({"resumo filtra os dias": t1, "alias conferido pelo nome": t2, "um pedido por mês": t3,
                            "rodada falsa: alias errado é lacuna, decreto ao ato, plano à porta": t4,
                            "não escreve nos bancos do índice": t5})


if __name__ == "__main__":
    if "--autoteste" in sys.argv:
        sys.exit(autoteste())
    desde = desde_de(sys.argv, INICIO_DO_CICLO)   # --desde AAAA-MM-DD ou --ultimos-dias N (elo da noite)
    coletar(desde)
