#!/usr/bin/env python3
"""Pesquisa Nacional de Saneamento Básico 2024 (IBGE) — o que cada município informou sobre drenagem,
manejo de águas pluviais e resíduos sólidos.

FONTE
-----
A base de dados por município que o IBGE publicou em 25/11/2026, em duas planilhas: `MAP_Municipio.xlsx`
(drenagem e manejo de águas pluviais) e `MRS_Municipio.xlsx` (limpeza urbana e manejo de resíduos sólidos).
Ano de referência 2024; quem responde são os prestadores do serviço, e o município conta uma vez quando ao
menos um prestador informa a atividade (nota do dicionário do IBGE).

O QUE ENTRA
-----------
Só as perguntas de `VARIAVEIS`, com a descrição lida do dicionário da própria planilha — nenhuma variável
construída por nós. Cada resposta guarda um de seis estados, que não se confundem: sim, não, não sabe,
recusa, sem informação e não se aplica (as perguntas de drenagem de quem não executou o serviço em 2024).

PESO ZERO
---------
Camada de contexto. Não escreve em `indice.json`, `estados.json`, `municipios.json`, `saude_uf.json` nem
`monitor_saude.json`, e não pontua: é o que o prestador declarou ao IBGE, não documento lido pelo MARÉ.

CADÊNCIA
--------
A edição é fixa (a anterior é de 2008): roda-se à mão, e só regrava se o hash de alguma planilha mudar.

USO
  python3 coletar_pnsb.py --autoteste
  python3 coletar_pnsb.py
"""
import io
import json
import pathlib
import re
import sys

RAIZ = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ))

BASE = "https://ftp.ibge.gov.br/Indicadores_Sociais/Saneamento_Basico/2024/Base_de_Dados/xlsx/"
PLANILHAS = {"MAP": BASE + "MAP_Municipio.xlsx", "MRS": BASE + "MRS_Municipio.xlsx"}
INSTRUMENTO = "IBGE, Pesquisa Nacional de Saneamento Básico 2024, base de dados por município"
SAIDA = RAIZ / "data" / "pnsb_2024.json"
TOTAL_MUNICIPIOS = 5570
# Contagens que o IBGE divulgou em 25/11/2026 (97,4% dos municípios com serviço de drenagem; coleta seletiva
# em 48,1% dos 5.561 com serviço de resíduos). Trava contra leitura parcial ou coluna trocada.
SIM_ESPERADO = {"drenagem_servico": 5424, "coleta_seletiva": 2675}

# (chave, planilha, coluna do "sim", coluna do "não sabe" ou None). A ordem é a do campo `ordem` da saída.
VARIAVEIS = [
    ("drenagem_servico", "MAP", "MAPCZP01", None),
    ("mapeamento_risco", "MAP", "MAPCZP021", None),
    ("monitoramento_chuva_rios", "MAP", "MAPCZP023", None),
    ("protocolo_contingencia", "MAP", "MAPEDR04", "MAPEDR04_NS"),
    ("estrutura_retencao", "MAP", "MAPEDR01", "MAPEDR01_NS"),
    ("sistema_protecao", "MAP", "MAPSPI01", "MAPSPI01_NS"),
    ("monitoramento_nivel_vazao", "MAP", "MAPMON01", "MAPMON01_NS"),
    ("limpeza_manutencao", "MAP", "MAPMMP01", None),
    ("assoreamento", "MAP", "MAPMMP04", "MAPMMP04_NS"),
    ("ampliacao_4_anos", "MAP", "MAPMMP07", None),
    ("educacao_ambiental", "MAP", "MAPEDU01", None),
    ("residuos_servico", "MRS", "MRSCZP01", None),
    ("coleta_seletiva", "MRS", "MRSSEL01", None),
    ("lixao_no_municipio", "MRS", "MRSVCC09111", None),
    ("lixao_area_alagavel", "MRS", "MRSVCC09112", None),
    ("aterro_sanitario_no_municipio", "MRS", "MRSVCC09119", None),
    ("lixao_em_outro_municipio", "MRS", "MRSVCC09211", None),
    ("aterro_sanitario_em_outro_municipio", "MRS", "MRSVCC09219", None),
]
LEGENDA = {"s": "sim", "n": "não", "d": "não sabe", "r": "recusa", "x": "sem informação",
           "-": "não se aplica: sem serviço executado em 2024"}
# A pergunta que abre cada questionário: quem respondeu "não" a ela não respondeu às demais do tema.
PORTA = {"MAP": "drenagem_servico", "MRS": "residuos_servico"}


def ler_planilha(corpo: bytes) -> tuple:
    """({ibge de 7 dígitos: {coluna: valor}}, {coluna: descrição do dicionário}). Função pura."""
    import openpyxl
    wb = openpyxl.load_workbook(io.BytesIO(corpo), read_only=True)
    dic, dados = wb.worksheets[0], wb.worksheets[1]
    descricao = {str(r[0]).strip(): " ".join(str(r[1]).split()) for r in dic.iter_rows(values_only=True)
                 if r and r[0] and r[1] and str(r[0]).strip().isascii() and " " not in str(r[0]).strip()}
    linhas = dados.iter_rows(values_only=True)
    cab = [str(c).strip() for c in next(linhas)]
    municipios = {}
    for r in linhas:
        if r and r[0] is not None:
            municipios[f"{str(r[0]).strip():0>2}{str(r[1]).strip():0>5}"] = dict(zip(cab, r))
    return municipios, descricao


def estado(linha: dict, sim: str, nao_sabe: str = None) -> str:
    """Uma das letras de `LEGENDA` (menos o "não se aplica", que depende da porta). Função pura."""
    v = str(linha.get(sim)).strip()
    if v == "1":
        return "s"
    if v == "Recusa":
        return "r"
    if v != "0":
        return "x"
    return "d" if nao_sabe and str(linha.get(nao_sabe)).strip() == "1" else "n"


def respostas(planilhas: dict) -> dict:
    """{ibge: "sn-d…"}, uma letra por variável, na ordem de `VARIAVEIS`. Função pura."""
    saida = {}
    for ibge in sorted(set().union(*(p.keys() for p in planilhas.values()))):
        por_chave = {chave: estado(planilhas[aba].get(ibge) or {}, sim, ns) for chave, aba, sim, ns in VARIAVEIS}
        saida[ibge] = "".join(
            "-" if chave != PORTA[aba] and por_chave[PORTA[aba]] == "n" else por_chave[chave]
            for chave, aba, _, _ in VARIAVEIS)
    return saida


def problemas(municipios: dict) -> list:
    """Motivos para não gravar. Função pura."""
    ruins = []
    if len(municipios) != TOTAL_MUNICIPIOS:
        ruins.append(f"{len(municipios)} municípios lidos, {TOTAL_MUNICIPIOS} esperados")
    ordem = [v[0] for v in VARIAVEIS]
    for chave, esperado in SIM_ESPERADO.items():
        lido = sum(1 for letras in municipios.values() if letras[ordem.index(chave)] == "s")
        if lido != esperado:
            ruins.append(f"{chave}: {lido} respostas \"sim\", {esperado} esperadas (divulgação do IBGE)")
    return ruins


def montar(planilhas: dict, descricoes: dict, hashes: dict, hoje: str) -> dict:
    """O arquivo de saída. Função pura."""
    return {
        "_governanca": ("Pesquisa Nacional de Saneamento Básico 2024 (IBGE): camada de CONTEXTO, PESO ZERO. "
                        "É o que o prestador do serviço informou ao IBGE sobre 2024; não é documento lido "
                        "pelo MARÉ, não pontua e não entra no índice."),
        "fonte": {"instrumento": INSTRUMENTO, "ano_de_referencia": 2024, "divulgado_em": "2026-11-25",
                  "consultado_em": hoje,
                  "planilhas": {aba: {"url": PLANILHAS[aba], "hash": hashes[aba]} for aba in PLANILHAS}},
        "legenda": LEGENDA,
        "ordem": [v[0] for v in VARIAVEIS],
        "variaveis": {chave: {"planilha": aba, "codigo": sim, "codigo_nao_sabe": ns,
                              "descricao": descricoes[aba].get(sim, "")} for chave, aba, sim, ns in VARIAVEIS},
        "municipios": respostas(planilhas),
    }


def _planilha_de_teste(prefixo: str, colunas: list, linhas: list) -> bytes:
    import openpyxl
    wb = openpyxl.Workbook()
    dic = wb.active
    dic.append(["VARIÁVEL", "DESCRIÇÃO"])
    for c in colunas:
        dic.append([c, f"DESCRIÇÃO   DE {c}"])
    dados = wb.create_sheet("dados")
    dados.append([f"{prefixo}IDM01", f"{prefixo}IDM02", f"{prefixo}IDM03"] + colunas)
    for uf, cod, valores in linhas:
        dados.append([uf, cod, "x"] + valores)
    b = io.BytesIO()
    wb.save(b)
    return b.getvalue()


def autoteste() -> int:
    from coletores_base import rodar_autoteste
    cm = [v[2] for v in VARIAVEIS if v[1] == "MAP"] + [v[3] for v in VARIAVEIS if v[1] == "MAP" and v[3]]
    cr = [v[2] for v in VARIAVEIS if v[1] == "MRS"]
    um = lambda cols, **k: [k.get(c, "0") for c in cols]
    mapa = _planilha_de_teste("MAP", cm, [
        ("11", "00015", um(cm, MAPCZP01="1", MAPEDR04="1", MAPEDR01_NS="1", MAPMON01="1", MAPMON01_NS="1")),
        ("11", "00023", um(cm)),
        ("35", "50308", ["Recusa"] * len(cm)),
        ("29", "00207", ["Sem informação"] * len(cm))])
    mrs = _planilha_de_teste("MRS", cr, [
        ("11", "00015", um(cr, MRSCZP01="1", MRSSEL01="1")),
        ("11", "00023", um(cr, MRSCZP01="1")),
        ("35", "50308", um(cr, MRSCZP01="1", MRSVCC09111="1")),
        ("29", "00207", um(cr, MRSCZP01="1"))])
    pm, dm = ler_planilha(mapa)
    pr, dr = ler_planilha(mrs)
    r = respostas({"MAP": pm, "MRS": pr})
    ordem = [v[0] for v in VARIAVEIS]
    de = lambda ibge, chave: r[ibge][ordem.index(chave)]
    saida = montar({"MAP": pm, "MRS": pr}, {"MAP": dm, "MRS": dr}, {"MAP": "h1", "MRS": "h2"}, "2026-12-02")
    fonte = pathlib.Path(__file__).read_text(encoding="utf-8")
    return rodar_autoteste({
        "código IBGE de 7 dígitos, UF + município": lambda: set(r) == {"1100015", "1100023", "3550308", "2900207"},
        "uma letra por variável": lambda: all(len(v) == len(VARIAVEIS) for v in r.values()),
        "sim": lambda: de("1100015", "drenagem_servico") == "s" and de("1100015", "protocolo_contingencia") == "s",
        "não sabe não é não": lambda: de("1100015", "estrutura_retencao") == "d" and de("1100015", "sistema_protecao") == "n",
        "um prestador diz sim e outro não sabe: sim": lambda: de("1100015", "monitoramento_nivel_vazao") == "s",
        "sem serviço de drenagem, as demais perguntas do tema não se aplicam":
            lambda: de("1100023", "drenagem_servico") == "n" and de("1100023", "limpeza_manutencao") == "-"
            and de("1100023", "coleta_seletiva") == "n",
        "recusa e sem informação ficam distintas": lambda: de("3550308", "mapeamento_risco") == "r"
            and de("2900207", "mapeamento_risco") == "x",
        "resíduos lidos da outra planilha": lambda: de("1100015", "coleta_seletiva") == "s"
            and de("3550308", "lixao_no_municipio") == "s",
        "descrição vem do dicionário, sem espaço dobrado":
            lambda: saida["variaveis"]["drenagem_servico"]["descricao"] == "DESCRIÇÃO DE MAPCZP01",
        "contagem diferente da divulgada reprova": lambda: len(problemas(r)) == 3,
        "só escreve no próprio arquivo": lambda: SAIDA.name == "pnsb_2024.json"
            and set(re.findall(r"gravar\w*\((\w+)", fonte)) == {"SAIDA"},
    })


def main() -> int:
    if "--autoteste" in sys.argv:
        return autoteste()
    from coletores_base import buscar, gravar_em, hoje_editorial, sha256
    corpos = {aba: buscar(url, timeout=300, origem="coletar_pnsb") for aba, url in PLANILHAS.items()}
    hashes = {aba: sha256(c) for aba, c in corpos.items()}
    anterior = json.loads(SAIDA.read_text(encoding="utf-8")) if SAIDA.exists() else {}
    antes = {aba: p.get("hash") for aba, p in ((anterior.get("fonte") or {}).get("planilhas") or {}).items()}
    if antes == hashes and "--forcar" not in sys.argv:
        print("planilhas iguais às já lidas: nada a regravar. `--forcar` ignora.")
        return 0
    planilhas, descricoes = {}, {}
    for aba, corpo in corpos.items():
        planilhas[aba], descricoes[aba] = ler_planilha(corpo)
    saida = montar(planilhas, descricoes, hashes, hoje_editorial().isoformat())
    ruins = problemas(saida["municipios"])
    if ruins:
        print("X VALIDAÇÃO — nada foi gravado:")
        for p in ruins:
            print("   -", p)
        return 1
    gravar_em(SAIDA, saida)
    print(f"{SAIDA.relative_to(RAIZ)} gravado · {len(saida['municipios'])} municípios · {len(VARIAVEIS)} variáveis")
    return 0


if __name__ == "__main__":
    sys.exit(main())
