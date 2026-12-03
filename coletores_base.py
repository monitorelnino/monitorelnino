#!/usr/bin/env python3
"""
coletores_base.py
=================
Disciplina comum dos coletores da Pista A introduzidos na v2.2.4 (documento de
redesenho de 02/09/2026, §3.8, §4): S2iD/DOU, diários oficiais estaduais,
camada declarada nacional (MUNIC/ICM) e diários municipais.

Cinco regras herdadas de `coletar_sinais_risco.py` e da transferência conceitual:
1. **Nada inventado.** Fonte fora do ar, endpoint não confirmado ou parser sem
   correspondência → lacuna declarada (`registrar_lacuna`), nunca valor estimado.
2. **Descoberta ≠ registro.** O que os coletores acham vai para atos de resposta
   (peso zero) ou para filas de pista; promover pista a registro é do juiz
   automático, com documento oficial lido (R7, METODOLOGIA §106).
3. **Log estruturado v2** (§3.1): toda consulta gera entrada com data, canal,
   camada, UF/município quando couber, strings, decisão, executor e hash.
4. **Preservação de evidência** (§3.8): todo documento citado ganha cópia em
   `evidencias/<sha256>.<ext>` (ou só o hash, com tentativa de snapshot no
   Wayback, se > 5 MB) e entrada em `data/evidencias.json`.
5. **Livro de fontes consultadas** (`data/fontes_consultadas.json`): por
   município IBGE, quais fontes foram consultadas, quando e com que resultado.
   É deste livro (mais o log) que `recalcular_mare.py` deriva o nível de
   verificação — os coletores nunca escrevem `verificacao_municipal.json`.
"""
import hashlib, html, http.client, io, json, os, pathlib, re, ssl, sys, time, urllib.error, urllib.parse, urllib.request
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

RAIZ = pathlib.Path(__file__).parent
DATA = RAIZ / "data"
# Boletim nº 1 do ciclo (29/06/2026): marco zero de toda série do ciclo (editoria, 16/11/2026: a saúde também).
INICIO_DO_CICLO = "2026-06-29"
EVID = RAIZ / "evidencias"
LIMITE_EVIDENCIA = 5 * 1024 * 1024  # bytes
UA = "MonitorElNinoBrasil/2.2.4 (+https://monitorelnino.com.br; coletor da Pista A)"


def sessao_sharepoint(link: str, proposito: str):
    """Sessão anônima de um link de compartilhamento do SharePoint: o GET do link entrega os cookies, e
    sem eles a API devolve vazio/401. Cliente identificado; 401/403/429/451 levanta (recusa, sem nova via)."""
    import requests
    s = requests.Session()
    s.headers["User-Agent"] = ua_de(proposito)
    s.get(link, timeout=30).raise_for_status()
    return s


def ua_de(proposito: str = "") -> str:
    """O cliente do projeto, com o PROPÓSITO desta rotina declarado entre colchetes.

    26/09/2026 (§228): uma auditoria contou **vinte e uma strings de User-Agent diferentes** no
    repositório, cada arquivo com a sua. Duas coisas erradas ao mesmo tempo. A primeira é a
    cópia que envelhece, já conhecida do §213 e do §222: mudar o endereço de contato no `UA`
    canônico não mudava nada nos outros vinte. A segunda é pior — **seis dessas strings
    começavam com `Mozilla/5.0`**, duas delas um User-Agent completo de Chrome no Windows. O
    CLAUDE.md diz, sem exceção: *nunca disfarçar o cliente*. Disfarce não fica menos disfarce
    por trazer o nome do projeto entre parênteses, e a razão de alguém escrever `Mozilla/5.0`
    é exatamente passar por filtro que recusa robô — o que é contornar recusa.

    Distinguir uma sonda de um coletor nos registros da fonte é um objetivo legítimo, e é o que
    esta função serve: MESMA identidade, propósito declarado. Quem recebe o pedido continua
    sabendo quem somos, e passa a saber também por que estamos ali.

    A política de robots (§185) depende disto: `can_fetch` é avaliado contra `UA`, e o rastro
    de `data/robots_registro.json` grava o cliente. Módulo que enviava outra string era medido
    contra a regra de um agente e registrado como outro."""
    if not proposito:
        return UA
    # §235 (26/09/2026): o propósito vai para um CABEÇALHO HTTP, e cabeçalho é ASCII (RFC 7230
    # §3.2.4). Quando o §228 unificou o cliente, dezoito chamadas passaram a mandar propósito
    # acentuado — "verificação de links", "população IBGE", "execução das MPs" — e o cabeçalho
    # virou inválido. Medido no mesmo dia: `defesacivil.es.gov.br` responde **HTTP 400 em 0,4 s**
    # ao pedido com acento e **200 com o PDF** ao mesmo pedido sem ele. O conserto do §228 estava
    # certo no princípio e errado no byte.
    #
    # O acento sai por transliteração, e não o propósito: "verificação de links" vira
    # "verificacao de links", que quem lê o log da fonte entende igual.
    plano = _ud.normalize("NFKD", proposito).encode("ascii", "ignore").decode("ascii").strip()
    return f"{UA} [{plano}]" if plano else UA


def texto_tolerante(url, proposito, timeout=30, o_que="a fonte"):
    """GET tolerante: corpo como texto, ou None com aviso (nunca exceção). Um lugar só para os
    quatro monitores que tinham cada um a sua cópia (consolidação, 27/10/2026)."""
    try:
        req = urllib.request.Request(url, headers={"User-Agent": ua_de(proposito)})
        return urllib.request.urlopen(req, timeout=timeout).read().decode("utf-8", "ignore")
    except Exception as e:  # noqa: BLE001 — tolerante por design
        print(f"[aviso] falha ao consultar {o_que}: {e}")
        return None


NIVEIS = ("nao_verificado", "nacional", "estadual", "municipal_completo")
EXECUTOR = "robo" if os.environ.get("GITHUB_ACTIONS") else "claude"


# Vocabulário FECHADO do canal de um ato/registro municipal. Vive aqui, e não dentro do portão,
# pela lição do §213: uma cópia do vocabulário no lugar que CONFERE envelhece quando quem PRODUZ
# inventa um valor novo. Foi o que aconteceu em 25/09/2026 com `DOM-consorciado` — o coletor de
# diários consorciados existia desde 22/09, mas estava bloqueado, e só ao destravá-lo o canal
# novo chegou ao dado e reprovou o portão de consistência.
#
# `DOM` e `DOM-consorciado` são propositalmente DISTINTOS: no primeiro o diário é do próprio
# município; no segundo é um diário de associação, onde a atribuição do município é heurística de
# proximidade no PDF. Mesma origem legal, força probatória diferente — e quem lê o dado precisa
# saber qual dos dois é.
CANAIS_ATO = ("DOM", "DOM-consorciado", "DOU", "S2iD", "repositorio_estadual", "orgao_estadual",
              "site_municipal", "imprensa", "\u2014")


# Fuso da REDAÇÃO. A data de uma edição é compromisso com o leitor brasileiro, e o runner do
# GitHub Actions roda em UTC: a rodada de sábado 22h40 em Brasília já é domingo em UTC, e a edição
# sairia datada de um dia que no Brasil ainda não começou.
#
# 26/09/2026 (§227): isto vivia só em `atualizar.py`, e o portão de cadência também só conferia
# `atualizar.py`. Enquanto isso o `hoje()` DESTE arquivo — o que os dezesseis coletores chamam,
# vinte e nove vezes só nos `coletar_*.py` — devolvia `date.today()`, a data do runner. A função
# certa existia, o portão existia, e a porta por onde todo mundo passava era a errada. Mesmo
# defeito de escopo do §213, do §222 e do §226: a lição aplicada num lugar só.
FUSO_EDITORIAL = ZoneInfo("America/Sao_Paulo")

# 08/11/2026 (PARA A E1): "nada novo na fonte" não é falha. `coletar()` devolve SEM_NOVIDADE (verdadeiro)
# quando a fila está vazia e nada falhou; a saída 79 chega ao invólucro, que grava o status `sem_novidade`.
SEM_NOVIDADE = "sem_novidade"
CODIGO_SEM_NOVIDADE = 79


def codigo_de_saida(resultado) -> int:
    """0 coletou · 79 sem novidade · 1 falhou. Função pura."""
    return CODIGO_SEM_NOVIDADE if resultado == SEM_NOVIDADE else 0 if resultado else 1


def iso_para_br(s: str) -> str:
    try:
        y, m, d = s[:10].split("-"); return f"{d}/{m}/{y}"
    except ValueError:
        return s


def hoje_editorial(agora=None) -> date:
    """Data de hoje no fuso da redação (America/Sao_Paulo), não no do runner.

    `agora` existe para o portão poder provar o caso que importa sem esperar as 22h: um instante
    que já virou o dia em UTC mas não em Brasília. Sem o relógio injetável, um teste só pegaria a
    regressão nas três horas do dia em que os dois fusos discordam."""
    return (agora or datetime.now(FUSO_EDITORIAL)).astimezone(FUSO_EDITORIAL).date()


def desde_de(argv, padrao: str, hoje=None) -> str:
    """O início da leitura incremental: `--desde AAAA-MM-DD`, ou `--ultimos-dias N` (hoje menos N), ou o padrão.

    O workflow não calcula data (cada comando roda sem shell), então a conta mora aqui, uma vez, para todo
    coletor de janela corrida. `--desde` vence: é como se reprocessa à mão um período nomeado. N inválido
    para a rodada, em vez de virar uma janela que ninguém pediu (01/12/2026: unifica a `janela_desde` dos
    consorciados, §276)."""
    if "--desde" in argv:
        return argv[argv.index("--desde") + 1]
    if "--ultimos-dias" in argv:
        try:
            dias = int(argv[argv.index("--ultimos-dias") + 1])
        except (ValueError, IndexError):
            raise SystemExit("✗ --ultimos-dias exige um número inteiro de dias")
        if dias < 1:
            raise SystemExit("✗ --ultimos-dias exige pelo menos 1 dia")
        return ((hoje or hoje_editorial()) - timedelta(days=dias)).isoformat()
    return padrao


MESES_POR_EXTENSO = ("janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto",
                     "setembro", "outubro", "novembro", "dezembro")
MESES_CURTOS = ("jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez")


def semana_intervalo(ano: int, n: int) -> tuple:
    """(domingo, sábado) da semana `n` do `ano`, como `date`. Função pura."""
    base = next(date(ano, 1, d) - timedelta(days=3) for d in range(1, 8)
                if date(ano, 1, d).weekday() == 2)
    ini = base + timedelta(days=7 * (n - 1))
    return ini, ini + timedelta(days=6)


def semana_em_datas(ano: int, n: int) -> list:
    """A semana `n` do `ano` escrita em datas: [por extenso, curta]. Função pura.

    O leitor não vê "semana epidemiológica" nem número de semana (regra do site inteiro, 07/10/2026):
    vê o intervalo. Mesma regra de `assets/semana.js` (Ministério da Saúde): domingo a sábado, e a
    semana 1 é a que tem a quarta-feira entre 1 e 7 de janeiro. É a única cópia em Python: gerador
    e portão importam esta."""
    ini, fim = semana_intervalo(ano, n)
    mi, mf = MESES_POR_EXTENSO[ini.month - 1], MESES_POR_EXTENSO[fim.month - 1]
    if ini.year != fim.year:
        ext = f"{ini.day} de {mi} de {ini.year} a {fim.day} de {mf} de {fim.year}"
    elif ini.month != fim.month:
        ext = f"{ini.day} de {mi} a {fim.day} de {mf} de {ini.year}"
    else:
        ext = f"{ini.day} a {fim.day} de {mi} de {ini.year}"
    ci, cf = MESES_CURTOS[ini.month - 1], MESES_CURTOS[fim.month - 1]
    curta = f"{ini.day}–{fim.day}/{ci}" if ini.month == fim.month else f"{ini.day}/{ci}–{fim.day}/{cf}"
    return [ext, curta]


def semana_do_rotulo(referencia) -> str | None:
    """'2026-38' -> 'de 14 a 20 de setembro de 2026', pronto para 'na semana …'. None se não for semana."""
    m = re.fullmatch(r"(\d{4})-(\d{1,2})", str(referencia or ""))
    return ("de " + semana_em_datas(int(m.group(1)), int(m.group(2)))[0]) if m else None


# Abreviatura de "número" antes do número do ato, em todas as grafias dos diários: Nº, N°, No, N.º, N. º, Nº.
# Fonte única (05/11/2026): o "N.º" do Decreto AM 55.965 escapava a quatro cópias de N[ºo°].
NUM_ATO = r"N\.?\s*[ºo°]?\.?"
RE_DATA_ISO = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b")
RE_DATA_BR = re.compile(r"\b(\d{1,2})/(\d{1,2})/(\d{4})\b")
MESES_PT = {"janeiro": 1, "fevereiro": 2, "marco": 3, "março": 3, "abril": 4, "maio": 5,
            "junho": 6, "julho": 7, "agosto": 8, "setembro": 9, "outubro": 10,
            "novembro": 11, "dezembro": 12}
RE_DATA_EXTENSO = re.compile(
    r"\b(\d{1,2})\s*º?\s*de\s+([A-Za-zçÇãÃéÉ]+)\s+de\s+(\d{4})\b", re.IGNORECASE)


# 30/11/2026 (válvula 46414181168, DiOE, 137 cidades): de 7 "decretos" achados, 5 não eram ato que
# declara nada — revogação de decreto de 2025, portaria que CITA o decreto ("que declarou"), decreto de
# OUTRO município citado, calamidade da Covid. O padrão antigo aceitava "decreto nº X" seguido, em até
# 200 caracteres, de "situação de emergência" em qualquer sentido. Agora só conta o próprio ato: a
# epígrafe "DECRETO Nº X[, DE dd DE mês DE aaaa]" seguida da ementa no presente ("Declara ...").
# Citação no passado, "que declara", revogação, prorrogação e pandemia ficam de fora (na dúvida, não
# classifica). Um padrão só, para os leitores de diário municipal, consorciado e DiOE.
# 01/12/2026 (diário dos municípios do Piauí, Fronteiras, Decreto 025/2026): a camada de texto do OCR parte a
# palavra antes da letra acentuada ("EMERG ÊNCIA"), lê "Nº" como "N .0", quebra a linha entre as palavras e põe
# a cidade e a data na epígrafe ("Fronteiras/PI, 13 de Julho de 2026."). Os termos e a epígrafe aceitam isso;
# o resto do padrão (só o próprio ato, ementa no presente) não muda.
TERMO_EMERGENCIA = r"situa\s?[çc]\s?[ãa]o\s+de\s+emerg\s?[êe]\s?ncia"
TERMO_CALAMIDADE = r"estado\s+de\s+calamidade\s+p\s?[úu]\s?blica"
TERMO_PLANO = r"plano\s+(?:municipal\s+)?de\s+conting\s?[êe]\s?ncia"
_NUMERO_DO_DECRETO = r"decreto\s+(?:municipal\s+)?n\s?(?:[ºo°.]{1,2}(?:0(?=\s))?)?\s*(\d[\d./-]*\d|\d)"
PAD_DECRETO_DECLARATORIO = re.compile(
    _NUMERO_DO_DECRETO +
    r"(?:\s*[-–—]?\s*[a-zç]{2,6}(?:/[a-zç]{2,6}){0,2})?"   # sigla do órgão: "– GAP/PMS", "GAB/PMI" (30/11/2026)
    r"(?:\s*,?\s*(?:de|[^\d\n]{2,40}?/[a-z]{2}\s*,)\s*(\d{1,2})\s*º?\s*de\s+([a-zçãé]+)\s+de\s+(\d{4}))?"
    r"[\s,.:;\-–—\"“”'(]{0,12}(?:declara|decreta)\b[^.]{0,160}?"
    rf"({TERMO_EMERGENCIA}|{TERMO_CALAMIDADE})", re.I)
_NAO_DECLARA = re.compile(r"revog|prorrog|covid|pandemia|coronav|srag", re.I)
# 30/11/2026 (FAMEM): "situação de emergência ECONÔMICA no setor agropecuário" não é ato de defesa civil.
_NAO_DEFESA_CIVIL = re.compile(r"\s*(?:econ[ôo]mica|financeira|administrativa|fiscal)\b", re.I)
# 30/11/2026 (releitura de 148 atos de diário): a citação do próprio decreto, COM a data dele, prova que o
# decreto existe — "o Decreto Municipal nº 1318, de 30 de setembro de 2026, que declarou situação de
# emergência" (Coari). Conta, com a data do decreto citado, só dentro do ciclo. Citação sem data ("o Decreto
# nº 143/2026 declarou ... naquele município") não conta: não se sabe de quem é nem quando foi.
PAD_DECRETO_CITADO = re.compile(
    _NUMERO_DO_DECRETO +
    r"(?:\s*[-–—]?\s*[a-zç]{2,6}(?:/[a-zç]{2,6}){0,2})?"
    r"\s*,?\s*de\s+(\d{1,2})\s*º?\s*de\s+([a-zçãé]+)\s+de\s+(\d{4})"
    r"[^.;]{0,200}?\bque\s*[―\"“']?\s*(?:declarou|declara|decretou|decreta)\b[^;]{0,160}?"
    rf"({TERMO_EMERGENCIA}|{TERMO_CALAMIDADE})", re.I)
_REVOGA_ANTES = re.compile(r"revog", re.I)


def _tipo(termo: str) -> str:
    """A forma canônica do termo que casou: o OCR parte a palavra em qualquer letra ("emergê ncia", 02/12/2026) e
    o ato às vezes vem sem acento; a causa gravada é uma só, ou a deduplicação a conta duas vezes. Função pura."""
    return "situação de emergência" if re.fullmatch(TERMO_EMERGENCIA, " ".join(termo.split()), re.I) \
        else "estado de calamidade pública"


def decretos_declaratorios(texto: str) -> list:
    """[{numero, tipo, data (dd/mm/aaaa ou ""), pos, citado}] dos decretos que declaram situação de emergência
    ou calamidade: o próprio ato, ou a citação dele com a data, dentro do ciclo (`citado: True`). Função pura."""
    saida = []
    for m in PAD_DECRETO_DECLARATORIO.finditer(texto or ""):
        if _NAO_DECLARA.search(texto[m.start():m.end() + 120]) or _NAO_DEFESA_CIVIL.match(texto, m.end()):
            continue
        data = ""
        if m.group(2) and MESES_PT.get(m.group(3).lower()):
            data = f"{int(m.group(2)):02d}/{MESES_PT[m.group(3).lower()]:02d}/{m.group(4)}"
        saida.append({"numero": m.group(1), "tipo": _tipo(m.group(5)), "data": data, "pos": m.start(), "citado": False})
    vistos = {d["numero"] for d in saida}
    for m in PAD_DECRETO_CITADO.finditer(texto or ""):
        mes = MESES_PT.get(m.group(3).lower())
        if not mes or m.group(1) in vistos:
            continue
        iso = f"{m.group(4)}-{mes:02d}-{int(m.group(2)):02d}"
        if iso < INICIO_DO_CICLO or _REVOGA_ANTES.search(texto[max(0, m.start() - 80):m.start()]) \
                or _NAO_DEFESA_CIVIL.match(texto, m.end()) \
                or _NAO_DECLARA.search(texto[m.start():m.end() + 120].replace("prorrog", "")):
            continue
        vistos.add(m.group(1))
        saida.append({"numero": m.group(1), "tipo": _tipo(m.group(5)), "data": f"{int(m.group(2)):02d}/{mes:02d}/{m.group(4)}",
                      "pos": m.start(), "citado": True})
    return saida


def data_br_de(valor) -> "str | None":
    """Toda data que o site exibe sai desta porta, em **dd/mm/aaaa**, ou não sai.

    08/10/2026 (A3-08, A6-02, A6-21). `data/atos_resposta.json` tinha 832 datas em dd/mm/aaaa e
    **97 em ISO** — as do diário consorciado, que gravava `dia.isoformat()`. Não é cosmético:
    quem lê o campo compara string com string (a série semanal, o cartão, o feed), e "2026-07-31"
    nunca casa com "31/07/2026". Normalizar na saída de cada consumidor é a mesma regra copiada N
    vezes; aqui ela tem um dono.

    Aceita ISO, dd/mm/aaaa, d/m/aaaa, `datetime.date` e "31 de julho de 2026". Devolve `None`
    quando não há data reconhecível — ausência é lacuna declarada, nunca data adivinhada.
    """
    if valor is None:
        return None
    if isinstance(valor, (date, datetime)):
        d = valor.date() if isinstance(valor, datetime) else valor
        return f"{d.day:02d}/{d.month:02d}/{d.year:04d}"
    s = str(valor).strip()
    if not s:
        return None
    m = RE_DATA_ISO.search(s)
    if m:
        a, mes, dia = int(m.group(1)), int(m.group(2)), int(m.group(3))
    else:
        m = RE_DATA_BR.search(s)
        if m:
            dia, mes, a = int(m.group(1)), int(m.group(2)), int(m.group(3))
        else:
            m = RE_DATA_EXTENSO.search(s)
            if not m:
                return None
            mes = MESES_PT.get(m.group(2).lower())
            if not mes:
                return None
            dia, a = int(m.group(1)), int(m.group(3))
    try:
        d = date(a, mes, dia)
    except ValueError:
        return None  # 31/02 e companhia: data impossível não é data
    return f"{d.day:02d}/{d.month:02d}/{d.year:04d}"


def data_do_ato_no_trecho(trecho: str, publicado_em: date, ano_minimo: int = 2000) -> "str | None":
    """A data do ATO, lida do trecho do próprio ato, em dd/mm/aaaa — ou `None`.

    O `data` do evento consorciado era a data da EDIÇÃO do diário, não a do decreto. As duas
    costumam diferir por dias, e é a do ato que a metodologia §32.6 manda publicar. Quando o
    trecho não traz data nenhuma, devolve `None` e quem chama fica com `data_publicacao`.
    16/10/2026: data posterior à edição que publica o trecho não é a do ato (Santiago/RS: a
    "Abertura: 21/10/2026" de uma dispensa que cita o decreto virou `data_ato` e barrou a main).
    """
    for regex in (RE_DATA_EXTENSO, RE_DATA_BR, RE_DATA_ISO):
        for m in regex.finditer(trecho or ""):
            br = data_br_de(m.group(0))
            if br and ano_minimo <= int(br[-4:]) and datetime.strptime(br, "%d/%m/%Y").date() <= publicado_em:
                return br
    return None


def data_da_edicao() -> date:
    """A data da última rodada que gravou dados (`atualizado_em` de `data/meta.json`), ou a data
    editorial quando o meta não existe. Determinística: a cadeia de derivados reproduz o arquivo
    byte a byte em qualquer dia. 16/10/2026: estava copiada em dez arquivos, e em dois a reserva
    chamava `datetime._hoje()`, que não existe."""
    try:
        a = json.loads((RAIZ / "data" / "meta.json").read_text(encoding="utf-8")).get("atualizado_em")
        return datetime.strptime(a, "%d/%m/%Y").date()
    except Exception:  # noqa: BLE001
        return hoje_editorial()


def data_do_corte() -> date:
    """A data do RELÓGIO FIXADO da cadeia de derivados, ou a data editorial fora dela.

    §193 (24/09/2026), e de novo em 06/10/2026. `scripts/verificar_derivados.sh` fixa
    `SOURCE_DATE_EPOCH` no corte da edição justamente para a cadeia ser reproduzível. Derivado que
    carimba pelo relógio da parede muda sozinho na virada do dia: o runner regenera com o dia
    seguinte, o portão 12 acusa derivado obsoleto, e a publicação para por uma diferença que não é
    de dado nenhum. Em 05→06/10 isso derrubou NOVE publicações seguidas, das 23:53 às 06:09, pelo
    carimbo do `CODEMAP.md`.

    Esta função existe para a regra ter um dono. Ela estava copiada dentro de
    `gerar_card_municipios.py`, e cópia de regra é regra que o próximo gerador não herda.
    """
    epoch = os.environ.get("SOURCE_DATE_EPOCH")
    if epoch:
        try:
            return datetime.fromtimestamp(int(epoch), tz=timezone.utc).date()
        except (TypeError, ValueError):
            pass
    return hoje_editorial()


def hoje() -> str:
    """Data editorial em ISO. É o que vai a carimbo de arquivo, `consultado_em` e data de registro
    — tudo que o leitor lê como "quando isto foi visto"."""
    return hoje_editorial().isoformat()


def ler(nome, padrao=None):
    p = DATA / nome
    if not p.exists():
        return padrao
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def _indent_de(p) -> int:
    """Reusa a indentação do arquivo existente (diffs limpos nos commits do robô)."""
    try:
        with open(p, encoding="utf-8") as f:
            f.readline(); seg = f.readline()
        n = len(seg) - len(seg.lstrip(" "))
        return n if 0 < n <= 8 else 1
    except FileNotFoundError:
        return 1


# 05/11/2026 (central, 21:00): log que só cresce grava um registro por linha (menos linhas por commit).
UMA_LINHA_POR_REGISTRO = {"saude_pipeline.json": "execucoes"}


def _despejar(f, obj, p, compacto: bool) -> None:
    """Escreve `obj` em `f`; a lista de `UMA_LINHA_POR_REGISTRO` sai com um registro por linha."""
    chave = UMA_LINHA_POR_REGISTRO.get(p.name)
    if compacto or chave not in (obj if isinstance(obj, dict) else {}):
        json.dump(obj, f, ensure_ascii=False, indent=None if compacto else _indent_de(p),
                  **({"separators": (",", ":")} if compacto else {}))
        return
    ind = " " * _indent_de(p)
    corpos = [f'{ind}{json.dumps(k, ensure_ascii=False)}: ' + (
        "[\n" + ",\n".join(ind * 2 + json.dumps(i, ensure_ascii=False) for i in v) + f"\n{ind}]" if v else "[]")
        if k == chave else f'{ind}{json.dumps(k, ensure_ascii=False)}: {json.dumps(v, ensure_ascii=False)}'
        for k, v in obj.items()]
    f.write("{\n" + ",\n".join(corpos) + "\n}")


def gravar(nome, obj, compacto: bool = False):
    """Escrita ATÔMICA (achado real, 21/09/2026): a versão anterior escrevia direto no arquivo
    final — qualquer interrupção no meio (timeout, Action cancelada, OOM) deixava um JSON
    truncado e inválido. Reproduzido de verdade: coletar_declarado_nacional.py rodando sob
    `timeout 200` corrompeu data/fontes_consultadas.json (368.019 → 166.961 linhas, JSON
    inválido). Corrigido: grava num arquivo temporário no mesmo diretório e substitui via
    os.replace(), que em POSIX é atômico — o arquivo final é sempre a versão antiga completa
    ou a nova completa, nunca uma mistura truncada."""
    return gravar_em(DATA / nome, obj, compacto)


# =============================================================================================
# A PORTA DE ENTRADA DA FILA DE PISTAS (item C.3 do handover da corrente noturna, 03/10/2026)
# =============================================================================================
# A fila chegou a 8.681 pistas. O retrato que a central mediu em 03/10/2026 nao e de excesso de
# coleta: e de excesso de pista SEM CONDICAO DE SER JULGADA.
#
#     6.462 sem municipio nem UF identificavel   (busca por termo, sem alvo)
#     6.455 em redirecionamento do Google News   (nao o endereco do veiculo)
#     2.549 URLs repetidas
#     4.455 sobre decreto (resposta), que nao pontua e ja vem de fonte oficial
#
# Filtrar na saida nao da conta: a cada rodada entra mais do mesmo. A regra passa a valer na
# GRAVACAO, aqui, numa porta so — e `schemas/pista.json` e o que ela cobra. Pista fora do esquema
# e recusada com motivo, e o motivo volta para quem chamou, para o coletor registrar a recusa em
# vez de engolir.
TIPOS_DE_PISTA = ("plano", "estrutura", "decreto", "outro")
NIVEIS_DE_PISTA = ("A", "B", "C")
TETO_DE_PISTAS_POR_MUNICIPIO = 5
# Pista que ja teve a sua vez nao ocupa vaga do teto. 15/11/2026, medido: a recusada pelo juiz contava
# como aberta para sempre; 444 das 460 chaves no teto estavam cheias so de recusadas, e 1.294 PDFs em
# dominio oficial (1.050 municipios) foram barrados na porta — entre eles os planos de Mesquita/RJ.
JA_DECIDIDA = ("fechada", "aplicada", "rejeitada", "pista — recusada pelo juiz")


def classe_de_dominio(url: str) -> str:
    """"oficial" quando a URL esta em dominio de ente publico; "outros" no resto. Funcao pura.

    09/10/2026 (A1-18): o teto por municipio passa a valer por CLASSE de dominio. O documento no
    dominio da prefeitura e prova de outra ordem que a noticia de portal, e as duas nao disputam a
    mesma vaga — cinco noticias barravam o PDF do plano.
    """
    import urllib.parse
    host = urllib.parse.urlparse(str(url or "")).netloc.lower()
    return "oficial" if host.endswith((".gov.br", ".leg.br", ".jus.br", ".mp.br")) or _dominio_publico(str(url or "")) else "outros"


def validar_pista(pista: dict, existentes: list = None) -> tuple:
    """(ok, motivo) — a pista pode entrar na fila? FUNCAO PURA.

    As recusas, na ordem em que importam:
      · sem `url_final`, ou com redirecionador nela: nao se julga o que nao se sabe onde esta;
      · sem `alvo`: "noticia sobre municipios" nao e pista de municipio;
      · `tipo` fora do esquema, ou `outro`: covid, escolar, hospitalar privado, assistencia social
        sem defesa civil, noticia generica — descarta com motivo, nao entra na fila;
      · `tipo` igual a `decreto`: vai para a conferencia da base oficial de resposta, nunca para a
        fila de planos;
      · repetida (mesma url_final + alvo + tipo): nao entra de novo;
      · acima do teto de cinco abertas (sem veredito do juiz) para o municipio e o assunto, salvo nivel
        superior ou indicacao de leitor.
    """
    url = str((pista or {}).get("url_final") or "").strip()
    if not url:
        return False, "sem url_final: o redirecionamento tem de ser resolvido antes de gravar"
    if "news.google.com" in url or "/rss/articles/" in url:
        return False, "url_final e redirecionamento, nao o endereco do veiculo"
    if not str(pista.get("alvo") or "").strip():
        return False, "sem alvo: municipio (IBGE) ou UF identificavel e obrigatorio"
    tipo = pista.get("tipo")
    if tipo not in TIPOS_DE_PISTA:
        return False, f"tipo {tipo!r} fora do esquema {list(TIPOS_DE_PISTA)}"
    if tipo == "outro":
        return False, "tipo 'outro' nao entra na fila: descarta com motivo"
    if tipo == "decreto":
        return False, ("pista de decreto nao entra na fila de planos: vai para a conferencia da "
                       "base oficial de resposta")
    if str(pista.get("nivel") or "").upper() not in NIVEIS_DE_PISTA:
        return False, f"nivel {pista.get('nivel')!r} fora de {list(NIVEIS_DE_PISTA)}"
    if not str(pista.get("data") or "").strip():
        return False, "sem data do achado"
    if not str(pista.get("origem") or "").strip():
        return False, "sem origem: qual coletor gravou"

    iguais = [p for p in (existentes or [])
              if str(p.get("url_final") or p.get("url") or "") == url
              and str(p.get("alvo") or "") == str(pista.get("alvo") or "")
              and p.get("tipo") == tipo]
    if iguais:
        return False, "repetida: mesma url_final, alvo e tipo ja na fila"
    # 09/10/2026 (A1-18). O teto contava por alvo e tipo, e nada mais: cinco noticias de portal
    # ocupavam as cinco vagas do municipio, e o PDF do plano no dominio da prefeitura — a melhor
    # prova que existe para este indice — era recusado por teto. Dominio oficial do ente e
    # dominio alheio passam a disputar vagas SEPARADAS: cinco de cada, para o mesmo alvo e o mesmo
    # assunto. Nao e teto maior: e teto que nao deixa a prova forte perder a vaga para a fraca.
    classe = classe_de_dominio(url)
    abertas = [p for p in (existentes or [])
               if str(p.get("alvo") or "") == str(pista.get("alvo") or "")
               and p.get("tipo") == tipo
               and classe_de_dominio(str(p.get("url_final") or p.get("url") or "")) == classe
               and not str(p.get("status") or "").startswith(JA_DECIDIDA)]
    # 15/11/2026: a indicacao do leitor aponta UM documento; nao disputa vaga com o que a busca trouxe.
    if len(abertas) >= TETO_DE_PISTAS_POR_MUNICIPIO and pista.get("origem") != "contribuicao":
        nivel_novo = NIVEIS_DE_PISTA.index(str(pista.get("nivel")).upper())
        piores = [p for p in abertas
                  if str(p.get("nivel") or "C").upper() in NIVEIS_DE_PISTA
                  and NIVEIS_DE_PISTA.index(str(p.get("nivel") or "C").upper()) > nivel_novo]
        if not piores:
            return False, (f"acima do teto de {TETO_DE_PISTAS_POR_MUNICIPIO} pistas abertas para o "
                           f"alvo, o assunto e o dominio {classe}, e nao e de nivel superior")
    return True, ""


def carimbar_atos(atos: dict) -> dict:
    """Devolve `atos_resposta.json` com o carimbo do dia. PURA: não escreve nada.

    02/10/2026 — dois achados numa tacada:

    (1) o portao de frescor da Defesa civil reprovou `atos_resposta.json` na primeira vez que
        rodou: ele e escrito por sete pontos de quatro coletores e nenhum deles punha data. Sem
        carimbo, nao se distingue coleta de ontem de coleta de tres semanas atras.
    (2) a primeira correcao foi um ajudante que CARIMBAVA E GRAVAVA, daqui. Isso furou o
        isolamento do autoteste: `coletar_diarios_consorciados.py --autoteste` troca o `gravar` do
        proprio modulo por um falso, e um ajudante que chama o `gravar` deste modulo passa por
        fora da troca. O autoteste gravou a fixture no arquivo real e levou 907 eventos a 1 — mais
        de 790 atos do ciclo apagados sem aviso. A mesma troca tambem cegou a trava estrutural dos
        coletores, que procura a literal `gravar("atos_resposta.json"` no proprio fonte.

    Dai a forma desta funcao: ela so carimba, e cada coletor continua chamando o SEU `gravar`.
    Carimbo numa definicao so; escrita onde o teste consegue interceptar.
    """
    atos = dict(atos or {})
    atos["atualizado_em"] = hoje_editorial().strftime("%d/%m/%Y")
    # 13/10/2026: o tipo de evento nasce aqui, na porta por onde todo coletor grava. Antes vinha de
    # um script que nenhum workflow chamava, e 98 dos 1.078 atos estavam sem `tipo_evento`.
    from scripts.tipo_de_evento_dos_atos import tipo_ou_sem_informacao
    for e in atos.get("eventos") or []:
        e["tipo_evento"] = tipo_ou_sem_informacao(e)
    return atos


def gravar_em(p, obj, compacto: bool = False):
    """Como `gravar`, mas recebe o CAMINHO já montado.

    26/09/2026 (§229): existe porque uma auditoria encontrou **trinta e três escritas de JSON
    direto no destino** espalhadas pelo projeto, fora desta função — entre elas o `log_buscas.json`
    (o livro-razão de 24 MB), o `municipios.json` (o banco), o `historico_mudancas.json` e o
    `atos_resposta.json`, gravados por `julgar_e_aplicar_descobertas.py`, que roda no ciclo. A
    correção de 21/09 tinha entrado em `gravar()`, e quem montava o caminho por conta própria não
    passava por ela. Pedir o *nome* relativo a `data/` era justamente o atrito que fazia essas
    chamadas ficarem de fora; com o caminho aceito, a migração é local e mecânica."""
    p = pathlib.Path(p)
    # 25/09/2026 (§221): `compacto` para o arquivo que a PÁGINA carrega inteiro. A indentação
    # existe para deixar o diff do robô legível, e vale a pena na maioria dos arquivos; nos que o
    # navegador baixa por completo ela custa 38% do peso. A decisão já tinha sido tomada uma vez,
    # para o clima municipal — só que lá o arquivo era escrito por fora desta função, e por isso
    # ficava sem a escrita atômica e sem a espera do cadeado do Windows. Agora é a mesma porta.
    p.parent.mkdir(parents=True, exist_ok=True)   # 03/12/2026: pasta nova (data/prioridade/) fazia a primeira escrita falhar
    tmp = p.with_name(f"{p.name}.tmp{os.getpid()}")
    # 12/10/2026: um `.tmp<pid>` de 1,5 MB (`pistas_rejeitadas.json.tmp4182`) entrou no commit da
    # descoberta de 04:04: a escrita falhou no meio e o `git add -A` do elo levou o resto. Falha na
    # escrita apaga o temporário; morte do processo fica coberta pelo `.gitignore` (`*.tmp[0-9]*`).
    try:
        with open(tmp, "w", encoding="utf-8", newline="\n") as f:
            _despejar(f, obj, p, compacto)
            f.write("\n")
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise
    # 24/09/2026: no Windows, os.replace() falha com PermissionError (WinError 5) quando OUTRO
    # processo tem o destino aberto — o indexador do sistema e o antivírus abrem os JSON grandes
    # de data/ sozinhos, por um instante. Derrubou o `coletar_s2id` no meio da rodada nacional,
    # em `evidencias.json`. É janela de milissegundos: espera-se e tenta-se de novo. O que NÃO se
    # faz é engolir o erro, porque falta de permissão de verdade tem de aparecer.
    for tentativa in range(6):
        try:
            os.replace(tmp, p)
            return
        except PermissionError:
            if tentativa == 5:
                try:
                    os.unlink(tmp)          # não deixa .tmp órfão ao lado do arquivo bom
                except OSError:
                    pass
                raise
            time.sleep(0.2 * (tentativa + 1))


# ---------------------------------------------------------------------------------
# Detector de página de defeso eleitoral (PR-N0 §1.5, 06/09/2026). Sítios estaduais e
# municipais que respondem com aviso de "período eleitoral" NÃO são "nada localizado":
# são fonte suspensa (defeso). O detector roda dentro de buscar(); a marcação é registrada
# em data/calendario/fontes_suspensas.json e propagada ao log_busca() da mesma URL.
# ---------------------------------------------------------------------------------
import unicodedata as _ud

PADROES_DEFESO = [
    r"periodo eleitoral", r"conduta vedada", r"legislacao eleitoral", r"lei 9\.?504", r"lei n[oº.]* ?9\.?504",
    r"conteudo temporariamente indisponivel(?=[\s\S]{0,400}(eleic|9\.?504))",   # só com contexto eleitoral: manutenção não é defeso
    r"indisponivel[^.]{0,80}eleic", r"defeso eleitoral", r"restricoes eleitorais",
    r"suspens[ao][^.]{0,80}legislacao eleitoral", r"em razao d[ao] (periodo|calendario) eleitoral", r"vedacoes eleitorais",
    r"\(defeso\)", r"edicao (de )?defeso", r"versao (de )?defeso",   # §9 (07/09/2026): painéis em "edição de defeso" (ex.: Painel das Arboviroses do MS)
]
_RE_DEFESO = [re.compile(p) for p in PADROES_DEFESO]
_SUSPENSAS_SESSAO = {}   # url → padrão que casou (nesta execução)


def _plano(t: str) -> str:
    return "".join(c for c in _ud.normalize("NFD", str(t or "").lower()) if _ud.category(c) != "Mn")


def decodificar_pagina(conteudo: bytes) -> tuple:
    """(texto, codificação) de uma página: utf-8, senão latin-1 — sítio municipal antigo ainda serve
    ISO-8859-1, e o utf-8 com `replace` trocava "Tenório" por "Ten\ufffdrio" (12/11/2026). Pura."""
    try:
        return conteudo.decode("utf-8"), "utf-8"
    except UnicodeDecodeError:
        return conteudo.decode("latin-1"), "latin-1"


def copia_arquivada(url: str, buscar=None) -> tuple:
    """(bytes, "AAAA-MM-DD") da captura mais recente do endereço no Internet Archive, sem pedido ao host
    de origem; (None, None) sem captura ou sem resposta (tentativa, nunca ausência). 12/11/2026
    (editoria): site que recusa ou saiu do ar se lê por alternativa antes de desistir."""
    buscar = buscar or buscar_uma_vez
    try:
        s = (json.loads(buscar("https://archive.org/wayback/available?url=" + urllib.parse.quote(url, safe=""), timeout=30))
             .get("archived_snapshots") or {}).get("closest") or {}
        if not s.get("available") or str(s.get("status")) != "200":
            return None, None
        ts = s["timestamp"]
        return buscar(f"https://web.archive.org/web/{ts}id_/{url}", timeout=40), f"{ts[:4]}-{ts[4:6]}-{ts[6:8]}"
    except Exception:  # noqa: BLE001
        return None, None


def texto_declarativo(html: str) -> str:
    """O que a página DIZ ao leitor: texto visível, mais <title> e <meta name="description">.

    §182 (23/09/2026, achado numa rodada real): a detecção de defeso rodava sobre o HTML cru, e
    casava em atributo — `alt="banner periodo eleitoral"` de uma imagem em saude.pi.gov.br marcou o
    portal inteiro como suspenso, embora a página estivesse no ar e servindo conteúdo. Título e
    descrição ficam DENTRO da régua de propósito: os avisos de defeso reais de MA e MG moram
    exatamente ali (`<title>Suspensão Temporária | Período Eleitoral 2026</title>` e
    `<meta name="description" content="em função do período eleitoral, esta página está
    indisponível…">`). Atributo de imagem, classe de CSS e endereço de link ficam fora."""
    if not html:
        return ""
    h = html[:200000]
    partes = []
    for rx in (r"<title[^>]*>(.*?)</title>",
               r"""<meta[^>]+name=["']description["'][^>]*content=["'](.*?)["']""",
               r"""<meta[^>]+content=["'](.*?)["'][^>]*name=["']description["']"""):
        partes += re.findall(rx, h, re.IGNORECASE | re.DOTALL)
    # texto visível: fora de script/style e fora de qualquer tag
    corpo = re.sub(r"(?is)<(script|style|noscript)[^>]*>.*?</\1>", " ", h)
    partes.append(re.sub(r"(?s)<[^>]+>", " ", corpo))
    return " ".join(partes)


# §182 (23/09/2026): o ESCOPO do que o sítio declara suspenso. Medido nas páginas reais de 23/09:
#   · MA  — "Suspensão Temporária | Período Eleitoral 2026" no <title>: o sítio inteiro saiu do ar;
#   · MG  — "em função do período eleitoral, esta página está indisponível": a página saiu do ar;
#   · MT  — "em cumprimento à legislação eleitoral, o governo suspende a exibição das NOTÍCIAS
#            institucionais": o que saiu do ar foi a notícia, não o documento nem o serviço;
#   · SP  — "os conteúdos desta SEÇÃO DE NOTÍCIAS ficarão indisponíveis": idem;
#   · SC  — "banner home - legislação eleitoral - full banner": só o nome de um banner.
# A distinção é material para o índice: a Lei 9.504/97 restringe PUBLICIDADE institucional, e é isso
# que os estados dizem estar suspendendo. Chamar de "fonte suspensa" um sítio que só tirou a seção de
# notícias esconderia que o plano de contingência continua servido — e transformaria uma restrição de
# propaganda em lacuna de transparência que ninguém declarou.
_MARCAS_DE_NOTICIA = ("noticia", "noticias", "publicidade institucional", "propaganda institucional",
                      "secao de noticias", "conteudo institucional", "sala de imprensa", "materias")
_MARCAS_DE_SITIO = ("esta pagina esta indisponivel", "este portal", "deste portal", "conteudo deste",
                    "suspensao temporaria", "conteudo indisponivel", "site esta indisponivel",
                    "portal encontra-se", "pagina indisponivel", "temporariamente indisponivel",
                    "conteudo temporariamente",
                    # A6-30 (12/10/2026): as frases do aviso que `eh_suspensao_defeso` reconhecia.
                    "conteudo suspenso", "temporariamente suspenso", "site suspenso")


def classificar_defeso(texto: str) -> tuple:
    """(padrao, escopo) do que a página declara: escopo "sitio", "noticias" ou None.

    Função pura. Lê só o texto declarativo (texto visível, <title>, <meta description>) — atributo de
    imagem e classe de CSS ficam fora, porque `alt="banner periodo eleitoral"` marcou um portal
    inteiro como suspenso em 23/09/2026 com a página no ar."""
    if not texto:
        return None, None
    t = _plano(texto_declarativo(texto) if "<" in texto[:2000] else texto[:200000])
    for rx in _RE_DEFESO:
        m = rx.search(t)
        if not m:
            continue
        janela = t[max(0, m.start() - 220):m.end() + 220]
        if any(marca in janela for marca in _MARCAS_DE_NOTICIA):
            return m.group(0), "noticias"
        if any(marca in janela for marca in _MARCAS_DE_SITIO):
            return m.group(0), "sitio"
        # padrão que se basta: nomeia o defeso, não só o calendário eleitoral
        if m.group(0) in ("defeso eleitoral", "(defeso)", "restricoes eleitorais", "vedacoes eleitorais"):
            return m.group(0), "sitio"
        return m.group(0), None      # menção sem declaração de indisponibilidade: não é suspensão
    return None, None


def detectar_defeso(texto: str) -> str | None:
    """Padrão que casou (sem acento) ou None, SÓ quando o sítio declara indisponibilidade do próprio
    conteúdo (§182). Notícia institucional suspensa não fecha o canal que o Monitor usa: o documento
    continua servido, e marcar a fonte como suspensa inventaria uma lacuna."""
    padrao, escopo = classificar_defeso(texto)
    return padrao if escopo == "sitio" else None


def _dominio_publico(url: str) -> bool:
    """Sítio estadual/municipal (não API de dados): .gov.br, .leg.br, .jus.br ou domínio brasileiro de prefeitura."""
    h = (urllib.parse.urlparse(url).netloc or "").lower()
    if any(h.startswith(x) or x in h for x in ("api.", "apimsbr", "queridodiario", "dataserver", "geoserver", "gsc.cemaden", "info.dengue", "portaldatransparencia.gov.br", "repositorio.dados.gov.br", "transferegov", "s3.", "amazonaws")):
        return False
    if h.endswith((".gov.br", ".leg.br", ".jus.br", ".def.br", ".mp.br")) or "prefeitura" in h:
        return True
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent / "scripts"))
    from municipio_do_dominio import _host, arquivo_de_portal, diarios_estaduais, municipio_fora_do_gov_br
    # imprensa oficial fora de .gov.br (IOERJ); o sítio oficial do município fora de .gov.br (17/11/2026); e o arquivo
    # que o portal oficial guarda no domínio do fornecedor (26/11/2026)
    return (_host(url) in diarios_estaduais() or municipio_fora_do_gov_br(_host(url)) is not None
            or arquivo_de_portal(url) is not None)


def setor_da_url(url: str) -> str:
    """§9: setor da fonte suspensa pela URL — saude | financiamento | defesa_civil."""
    u = url.lower()
    if any(x in u for x in ("saude", "sus.gov", "arbovir", "dengue", "vigil", "epidem")): return "saude"
    if any(x in u for x in ("transparencia", "transferegov", "tesouro", "orcament")): return "financiamento"
    return "defesa_civil"


def registrar_fonte_suspensa(url: str, corpo: bytes, padrao: str) -> None:
    """Grava a detecção (hash + 500 primeiras letras) e a contagem por UF em data/calendario/fontes_suspensas.json."""
    h = hashlib.sha256(corpo).hexdigest()
    (DATA / "calendario").mkdir(parents=True, exist_ok=True)
    p = DATA / "calendario" / "fontes_suspensas.json"
    d = json.load(open(p, encoding="utf-8")) if p.exists() else {"_governanca": "Fontes oficiais que responderam com página de período eleitoral (detector de PR-N0 §1.5). Nunca 'nada localizado': fonte suspensa (defeso). A reabertura é o flag voltando a false, com data.", "fontes": {}}
    # §227: era `datetime.date.today()`, a data do runner em UTC. `primeira_deteccao` e
    # `ultima_deteccao` dizem ao leitor QUANDO a fonte entrou em defeso; um dia de diferença
    # muda a leitura de um prazo legal.
    agora = hoje()
    f = d["fontes"].setdefault(url, {"primeira_deteccao": agora, "ultima_deteccao": agora, "padrao": padrao, "hash": h, "amostra": corpo[:2000].decode("utf-8", "replace")[:500], "suspensa": True, "setor": setor_da_url(url)})
    f.update({"ultima_deteccao": agora, "padrao": padrao, "hash": h, "suspensa": True, "setor": f.get("setor") or setor_da_url(url)})
    # §227: era `json.dump(open(...))`, escrita direto no destino — a corrupção de 21/09/2026
    # podia acontecer aqui do mesmo jeito, e este arquivo é gravado no meio de uma varredura.
    gravar("calendario/fontes_suspensas.json", d)
    (EVID).mkdir(parents=True, exist_ok=True)
    (EVID / f"defeso_{h[:16]}.txt").write_text(corpo[:20000].decode("utf-8", "replace"), encoding="utf-8", newline="\n")


def descomprimir(corpo: bytes, codificacao: str | None) -> bytes:
    """Corpo em claro, quando o servidor comprimiu. Função pura.

    26/09/2026 (§230, medido): `https://diariooficial.to.gov.br/` responde
    `Content-Encoding: gzip` **mesmo sem o pedido negociar compressão** — `buscar()` devolvia
    2.966 bytes de gzip cru que, descomprimidos, são 16.386 bytes de HTML ("Diário Oficial do
    Estado"). É falha silenciosa e da pior espécie: `detectar_muro_de_robo`, `detectar_defeso` e
    qualquer expressão regular passam a olhar ruído binário, e `preservar_evidencia` gravaria o
    blob comprimido com extensão `.html`. Mesma família do §186 e do §187 — resposta com 200 que
    parece conteúdo e não é —, com o agravante de que aqui o próprio detector fica cego.

    Confere a MARCA além do cabeçalho: servidor que declara gzip e manda texto existe, e
    descomprimir às cegas levantaria erro onde hoje o conteúdo chega bom. Quando a declaração e a
    marca discordam, fica o corpo como veio — a única leitura que não inventa nada."""
    if not corpo or not codificacao:
        return corpo
    cod = codificacao.strip().lower()
    try:
        if cod == "gzip" and corpo[:2] == b"\x1f\x8b":
            import gzip as _gzip
            return _gzip.decompress(corpo)
        if cod == "deflate":
            import zlib as _zlib
            try:
                return _zlib.decompress(corpo)
            except _zlib.error:
                return _zlib.decompress(corpo, -_zlib.MAX_WBITS)   # deflate cru, sem cabeçalho zlib
        if cod == "br":
            import brotli as _brotli                               # dependência opcional
            return _brotli.decompress(corpo)
    except Exception:  # noqa: BLE001 — corpo que não descomprime volta como veio, nunca perdido
        return corpo
    return corpo


def normalizar_nome(s: str) -> str:
    """Maiúsculas sem acento, sem duplo espaço — para casar nome de fonte com a referência IBGE.

    §233 (26/09/2026): nasceu em `coletar_diarios_consorciados` e sobe para cá quando um segundo
    coletor precisou dela. Importar aquele módulo só por esta função traria o Playwright junto, e
    copiá-la seria a cópia que envelhece do §213 — numa função de CASAR NOME, onde divergir
    significa um município deixar de casar num coletor e casar no outro.

    Onde faz falta, e é medido: a rota de condição das capitais do INMET devolve os nomes em
    maiúsculas sem acento — menos "MACEÓ", que vem acentuado. A fonte é inconsistente consigo
    mesma, e só normalizar os dois lados resolve."""
    s = _ud.normalize("NFKD", s or "").encode("ascii", "ignore").decode("ascii")
    return re.sub(r"\s+", " ", s).strip().upper()


def url_ascii(url: str) -> str:
    """IRI → URI (RFC 3987 §3.1): codifica em percent-encoding os caracteres fora do ASCII que
    sobraram no endereço, preservando os escapes já existentes. Achado de 08/09/2026: 69 URLs do
    repositório estadual do ES trazem "Contingência" com o "ê" cru no caminho; http.client só
    envia ASCII e levantava UnicodeEncodeError — a falha era do nosso cliente, não do sítio."""
    return urllib.parse.quote(url, safe=":/?&=%#+~@!$,;'()*[]")


def redigir_dados_pessoais(texto: str) -> tuple:
    """12/09/2026 (achado de auditoria): edições inteiras de Diário Oficial preservadas por
    coletar_diarios_municipais.py às vezes trazem, na mesma edição do plano de contingência que
    motivou a busca, atos completamente não relacionados — despachos tributários, decisões de
    pessoal — citando CPF de terceiros (contribuintes, servidores) que nada têm a ver com o objeto
    do Monitor. A fonte original (o Diário Oficial do município) já é pública por lei; mas
    preservar e publicar o texto INTEIRO, pesquisável e indexado no domínio do projeto, quando só
    o trecho do plano de contingência interessa, viola o princípio de minimização de dados da LGPD
    (art. 6º, III) — facilita achar o que na fonte original exigiria vasculhar a edição inteira.

    Redige (não extrai seletivamente: extrair só o trecho relevante é um problema de NLP separado,
    arriscado de acertar sem falsos negativos) o padrão de CPF (NNN.NNN.NNN-NN) por [CPF REDIGIDO].
    Devolve (texto_redigido, quantidade_redigida) — a contagem vai ao log, para nunca esconder que
    a redação aconteceu."""
    padrao = re.compile(r"\d{3}\.\d{3}\.\d{3}-\d{2}")
    n = len(padrao.findall(texto))
    return padrao.sub("[CPF REDIGIDO]", texto), n


PADROES_DE_SEGREDO = (
    # Atribuição de chave em código ou configuração salvos dentro da página preservada. 18/11/2026: também
    # com a aspa que fecha a chave em JSON (`"access_token":"…"`), escapada ou em entidade HTML, e sem
    # diferença de maiúscula — a ficha do Instagram na página inicial de uma secretaria passava sem redação.
    (re.compile(r"((?:api[_-]?key|apikey|access[_-]?token|client[_-]?secret|secret[_-]?key|"
                r"authorization)(?:\\?[\"']|&quot;|&#0?3[49];)?\s*[:=]\s*(?:\\?[\"']|&quot;|&#0?3[49];)?)"
                r"([A-Za-z0-9_\-\.]{16,})", re.I), r"\1[SEGREDO REDIGIDO]"),
    # Prefixos que identificam a credencial sozinhos, sem precisar do nome do campo.
    (re.compile(r"\b(AKIA[0-9A-Z]{16}|gh[pousr]_[A-Za-z0-9]{20,}|AIza[0-9A-Za-z_\-]{20,}|"
                r"sk-[A-Za-z0-9]{20,}|xox[baprs]-[A-Za-z0-9\-]{10,})"), "[SEGREDO REDIGIDO]"),
)


def redigir_segredos(texto: str) -> tuple:
    """Remove credencial de TERCEIRO que vem dentro da página preservada. Função pura.

    01/10/2026 (alerta do GitHub, "Possible valid secrets detected"): uma página oficial salva como
    evidência trazia, em um dos seus 51 `<script>`, a chave de API do Flickr do próprio sítio. O
    `netlify.toml` publica a raiz do repositório — `publish = "."` —, então a cópia preservada é
    servida pelo nosso domínio, e com ela a chave de um terceiro que não nos autorizou a redistribuí-la.
    A fonte original já publicava a chave; republicá-la indexada no nosso domínio é outra coisa, e é a
    mesma razão de minimização que fundamentou `redigir_dados_pessoais` em 12/09.

    Redige o VALOR, nunca o nome do campo: quem auditar a evidência continua vendo que havia uma
    chave ali, e onde. Devolve (texto_redigido, quantidade) — a contagem vai ao log, para a redação
    nunca ser silenciosa.
    """
    n = 0
    for padrao, troca in PADROES_DE_SEGREDO:
        texto, k = padrao.subn(troca, texto)
        n += k
    return texto, n


EXTENSOES_DE_TEXTO_EM_EVIDENCIA = (".html", ".htm", ".txt", ".json", ".xml", ".csv")


# ---------------------------------------------------------------------------------
# robots.txt: leitura, ritmo e rastro (§185, 23/09/2026 — decisão da editoria).
#
# O QUE O ARQUIVO É. A RFC 9309 diz, em letra de forma: as regras do robots.txt "não são uma forma
# de autorização de acesso" (§ 1.3) e o protocolo "não substitui medidas válidas de segurança"
# (§ 3). É um PEDIDO publicado pelo sítio. No direito brasileiro não há norma nem precedente que o
# torne vinculante; o que é crime (CP, art. 154-A) exige "violação indevida de mecanismo de
# segurança", que o robots.txt não é; ato oficial não tem proteção autoral (Lei 9.610/98, art. 8º,
# IV); e a LAI (art. 8º, § 3º, III) obriga o órgão a possibilitar acesso automatizado ao que publica.
# O Querido Diário, de onde este projeto lê os diários, roda com ROBOTSTXT_OBEY = False e cliente
# identificado. A METODOLOGIA fixou em 10/09/2026 que bloqueio a robô não é evidência de
# indisponibilidade ao cidadão.
#
# O QUE O MONITOR FAZ, então, por decisão da editoria em 23/09/2026:
#   1. LÊ o robots.txt de cada sítio antes do primeiro acesso, e guarda o que ele declara;
#   2. RESPEITA o Crawl-delay pedido (o de defesacivil.mt.gov.br é 30 s) — o pedido de ritmo é
#      barato de honrar e é a parte do robots que protege o servidor de verdade;
#   3. ACESSA documento público mesmo onde o robots pede que robôs não entrem — com o cliente
#      IDENTIFICADO (coletores_base.UA), nunca disfarçado de navegador ou de Googlebot;
#   4. DEIXA RASTRO: todo acesso feito contra o que o robots pediu fica em
#      data/robots_registro.json, com URL, data e origem, publicado como o resto de data/.
#
# O QUE NÃO MUDA: 401, 403, 429 e 451 continuam sendo recusa que se respeita (§170); captcha e
# login não se contornam; dado pessoal segue fora (LGPD, art. 6º, III). robots.txt é pedido;
# aquilo é tranca.
import urllib.robotparser as _robotparser

ROBOTS_REGISTRO = "robots_registro.json"
CRAWL_DELAY_MAXIMO = 60.0            # pedido acima disso vira 60 s: honra o ritmo sem travar a rodada
_ROBOTS_CACHE = {}                    # host -> {"status", "crawl_delay", "rp"}
_ULTIMO_ACESSO = {}                   # host -> time.time() do último pedido


def _ler_robots_bruto(host: str, timeout: int = 15):
    """(status_http, texto) do robots.txt, sem passar por buscar() — evita recursão e defeso."""
    req = urllib.request.Request(f"https://{host}/robots.txt", headers={"User-Agent": UA, "Accept": "text/plain,*/*"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read(200000).decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, ""
    except Exception:  # noqa: BLE001 — DNS, TLS, timeout: indeterminado
        return None, ""


def robots_de(host: str, ler_fn=_ler_robots_bruto) -> dict:
    """O que o sítio declara em robots.txt, lido uma vez por host por execução.

    status: "permite" | "proibe" (o grupo que nos alcança nega a raiz) | "sem_robots" (4xx) |
    "indeterminado" (servidor não respondeu). Segue a RFC 9309 § 2.3.1: 4xx = sem restrição."""
    if host in _ROBOTS_CACHE:
        return _ROBOTS_CACHE[host]
    codigo, texto = ler_fn(host)
    reg = {"status": "indeterminado", "crawl_delay": None, "rp": None}
    # §232 (26/09/2026): o próprio `/robots.txt` pode vir com o desafio do muro de robô. Medido em
    # paraiba.pb.gov.br: 51 kB de JavaScript do F5/Shape com HTTP 200 — e o leitor concluiu
    # **"permite"**, tirando permissão de uma recusa. Muro no lugar do robots é "indeterminado": o
    # sítio não declarou regra nenhuma, ele não nos deixou ler a declaração.
    if codigo == 200 and detectar_muro_de_robo(texto.encode("utf-8", "replace")):
        _ROBOTS_CACHE[host] = reg
        return reg
    if codigo == 200 and texto.strip():
        rp = _robotparser.RobotFileParser()
        rp.parse(texto.splitlines())
        cd = rp.crawl_delay(UA) or rp.crawl_delay("*")
        reg = {"status": "permite" if rp.can_fetch(UA, f"https://{host}/") else "proibe",
               "crawl_delay": min(float(cd), CRAWL_DELAY_MAXIMO) if cd else None, "rp": rp}
    elif codigo is not None and 400 <= codigo < 500:
        reg = {"status": "sem_robots", "crawl_delay": None, "rp": None}
    _ROBOTS_CACHE[host] = reg
    return reg


def robots_permite(host: str, url: str) -> bool | None:
    """True/False pelo robots do sítio para o NOSSO cliente; None quando não há robots ou não deu
    para ler. Só informa — a decisão de acessar é da editoria (§185), não desta função."""
    reg = robots_de(host)
    if reg["rp"] is None:
        return None
    return bool(reg["rp"].can_fetch(UA, url))


def _respeitar_ritmo(host: str, crawl_delay, dormir=None):
    """Espera o que o sítio pediu entre dois acessos ao mesmo host. Sem pedido, não espera
    (o ritmo de 2 s por domínio continua sendo responsabilidade de quem chama, como sempre)."""
    import time as _t
    dormir = dormir or _t.sleep
    if not crawl_delay:
        _ULTIMO_ACESSO[host] = _t.time()
        return
    passado = _t.time() - _ULTIMO_ACESSO.get(host, 0.0)
    if passado < crawl_delay:
        dormir(crawl_delay - passado)
    _ULTIMO_ACESSO[host] = _t.time()


def registrar_acesso_contra_robots(host: str, url: str, origem: str = None) -> None:
    """Rastro público (§185): cada acesso feito onde o robots pediu que robôs não entrassem.
    Guarda os 200 últimos por host e a contagem total — nunca apaga o fato de ter acessado."""
    import datetime as _dt
    reg = ler(ROBOTS_REGISTRO, {"_governanca": "Rastro dos acessos feitos contra o pedido do robots.txt "
                                                 "(§185, decisão da editoria de 23/09/2026): o Monitor lê "
                                                 "documento público com cliente identificado e Crawl-delay "
                                                 "respeitado, e registra aqui cada acesso desse tipo. "
                                                 "Nunca lido pelo cálculo da nota.", "hosts": {}}) or {}
    hosts = reg.setdefault("hosts", {})
    h = hosts.setdefault(host, {"status_robots": None, "crawl_delay": None, "primeiro_acesso": hoje(),
                                "total_acessos": 0, "acessos": []})
    r = _ROBOTS_CACHE.get(host) or {}
    h["status_robots"] = r.get("status"); h["crawl_delay"] = r.get("crawl_delay")
    h["ultimo_acesso"] = hoje(); h["total_acessos"] = int(h.get("total_acessos", 0)) + 1
    h["acessos"].append({"url": url, "quando": _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                         "origem": origem or EXECUTOR, "cliente": UA.split(" ")[0]})
    h["acessos"] = h["acessos"][-200:]
    gravar(ROBOTS_REGISTRO, reg)


# ---------------------------------------------------------------------------------
# Muro de robô: a recusa que vem com HTTP 200 (§186, 23/09/2026).
#
# ACHADO REAL. Na releitura de SP, `defesacivil.sp.gov.br` respondeu 200 e 107 kB de HTML na
# primeira leitura e, depois de alguns pedidos, passou a devolver **200 com a página "Pardon Our
# Interruption"** — o muro do Imperva. Um 403 o projeto já sabia tratar (§170: o servidor respondeu
# não). Um muro com 200 é pior, porque *parece* conteúdo: sem este detector, ele entraria no índice
# de evidências como documento preservado, e uma página de bloqueio de 6 kB ficaria registrada como
# se fosse o plano do estado. Seria prova falsa — o defeito mais grave que este projeto pode ter.
#
# A LEITURA CORRETA é a do §170: isto é recusa, e recusa se respeita. Não se disfarça cliente, não
# se troca de rota, não se tenta de novo em loop. Vira lacuna declarada com o motivo escrito.
class MuroDeRobo(Exception):
    """A resposta veio com 200, mas é página de bloqueio de robô, não o documento pedido."""

    def __init__(self, url: str, marca: str):
        super().__init__(f"muro de robô em {url}: {marca!r} — recusa com HTTP 200 (§186); não se contorna")
        self.url = url
        self.marca = marca


# Marcas de muro, no texto declarativo da página. Cada uma é assinatura de um produto conhecido, e a
# lista é fechada de propósito: heurística larga ("acesso negado") confundiria página institucional
# que fala de negativa de acesso à informação com bloqueio técnico.
MARCAS_DE_MURO = (
    "pardon our interruption",              # Imperva/Incapsula
    "attention required! | cloudflare",     # Cloudflare
    "checking your browser before accessing",
    "just a moment...",                     # Cloudflare challenge
    "enable javascript and cookies to continue",
    "request unsuccessful. incapsula incident",
    "access denied | akamai",
    "you have been blocked",
    "sorry, you have been blocked",
    "bot detection",
    "verificando seu navegador",
    # 17/10/2026 (A3): a LexML (SRU e busca) serve ao executor, com HTTP 200, o desafio de robô do Senado.
    "verificação de segurança — senado federal",
    "verificação de segurança - senado federal",
    # §187: geobloqueio de WAF, servido com HTTP 200. ACHADO REAL: portal.saude.sp.gov.br devolveu
    # esta página no lugar do robots.txt (captura de 29/04/2026), e a rodada de 10/09 registrou no
    # banco que o host "recusa acesso automatizado por robots.txt" — diagnóstico errado que virou
    # regra de abstenção por treze dias. Não é muro de robô no sentido estrito: é muro de país. A
    # classe é a mesma, e é isso que importa — o servidor respondeu não, e a resposta parece conteúdo.
    "connection denied by geolocation",
    # §232 (26/09/2026): desafio JavaScript do F5/Shape (BIG-IP ASM). Este é DIFERENTE dos de cima e
    # foi por isso que passou: a página não tem NENHUMA frase declarativa — é só JavaScript
    # ofuscado. Nada de "pardon our interruption", nada de "you have been blocked". O detector do
    # §186 devolvia None e o muro entrava como conteúdo.
    #
    # Medido em 26/09/2026 em paraiba.pb.gov.br: `/`, a pasta de vigilância em saúde e **até o
    # `/robots.txt`** devolvem a MESMA página de 47 a 51 kB com HTTP 200. A carga hexadecimal dela
    # decodifica para "Oops....something went wrong....your support id is:
    # %DOSL7.challenge.support_id%". O código do coletor de boletins da PB chamava isso de "página
    # de espera do Plone" e de "interstício (cookie)" — nome errado para uma recusa, que é
    # exatamente o erro que custou treze dias de abstenção indevida no §187.
    #
    # As marcas são identificadores do próprio produto, não texto de página, e é o que existe para
    # casar: `window["bobcmn"]` é a variável do desafio, e `/TSPD/` e `TSPD_101` são o cookie e a
    # rota que ele usa. O desafio NÃO se resolve: é recusa, e recusa se respeita.
)

# Marcas que vivem no CÓDIGO da página, não no texto que ela mostra — e por isso precisam de uma
# família própria, casada no corpo cru.
#
# §232 (26/09/2026): o desafio JavaScript do F5/Shape (BIG-IP ASM) passou pelo detector do §186
# porque a página **não diz nada**. Não há "pardon our interruption", não há "you have been
# blocked": é só JavaScript ofuscado. E `detectar_muro_de_robo` varre o TEXTO DECLARATIVO, por uma
# razão boa e conquistada no §182 — casar em atributo de HTML marcou um portal inteiro como suspenso
# por causa de um `alt="banner periodo eleitoral"`. As duas coisas são verdadeiras ao mesmo tempo,
# e a saída é distinguir as famílias em vez de afrouxar a régua de uma delas.
#
# Medido em paraiba.pb.gov.br: `/`, a pasta de vigilância em saúde e **até o `/robots.txt`**
# devolvem a MESMA página de 47 a 51 kB com HTTP 200. A carga hexadecimal decodifica para
# "Oops....something went wrong....your support id is: %DOSL7.challenge.support_id%". O coletor da
# PB chamava isso de "página de espera do Plone" e de "interstício (cookie)" — nome errado para uma
# recusa, o mesmo erro que custou treze dias de abstenção indevida no §187.
#
# Estas marcas são identificadores do produto, não palavras de língua: `window["bobcmn"]` é a
# variável do desafio, `/TSPD/` e `TSPD_101` são o cookie e a rota dele. Nenhum documento público
# brasileiro contém essas cadeias, e é isso que autoriza casá-las no corpo cru sem repetir o §182.
# O desafio NÃO se resolve: é recusa, e recusa se respeita.
MARCAS_DE_MURO_NO_CODIGO = (
    'window["bobcmn"]',
    "/tspd/",
    'window["failureconfig"]',
    "tspd_101",
)


def detectar_muro_de_robo(corpo: bytes, tamanho_maximo: int = 60000) -> str | None:
    """Marca do muro, ou None. PDF nunca é muro; acima de `tamanho_maximo` só página HTML é lida
    (A6-10), e `texto_declarativo` olha título e texto visível, não o documento citado. Função pura."""
    if not corpo or corpo[:5] == b"%PDF-":
        return None
    # A6-10 (12/10/2026): o teto de 60 kB deixava passar o muro do Cloudflare com JavaScript inline
    # (61 kB medido). Acima do teto, só HTML é lido — documento grande que não é página não é muro.
    if len(corpo) > tamanho_maximo:
        cabeca = corpo[:2048].lstrip().lower()
        if not (cabeca.startswith(b"<!doctype") or b"<html" in cabeca):
            return None
    try:
        cru = corpo.decode("utf-8", "replace")
        texto = _plano(texto_declarativo(cru))
    except Exception:  # noqa: BLE001
        return None
    for marca in MARCAS_DE_MURO:
        if _plano(marca) in texto:
            return marca
    # §232: a família que vive no código da página. Casada no corpo CRU, porque o desafio do
    # F5/Shape não tem texto declarativo nenhum — e só com identificadores de produto, que nenhum
    # documento público contém, para não repetir o falso positivo de atributo do §182.
    cru_plano = _plano(cru)
    for marca in MARCAS_DE_MURO_NO_CODIGO:
        if marca in cru_plano:
            return f"desafio de robô no código da página ({marca})"
    return None


def contexto_tls():
    """Contexto TLS verificado contra o pacote de CAs do `certifi`, quando ele existe.

    24/09/2026 (§208): três fontes oficiais falhavam aqui com CERTIFICATE_VERIFY_FAILED —
    `gsc.cemaden.gov.br`, `ftp.ibge.gov.br` e a listagem da MUNIC — porque a loja de
    certificados da máquina Windows não completa a cadeia delas. No runner Linux passavam, e por
    isso o defeito se disfarçava de "fonte fora do ar no ambiente de edição": a sonda da MUNIC
    chegou a documentar a causa errada (403 de host) e ficou marcada como não executável
    localmente. Nomear a recusa errado é exatamente o que o CLAUDE.md proíbe.

    Isto NÃO afrouxa verificação: continua validando o certificado, contra um conjunto de raízes
    mais completo e igual em qualquer máquina. Fonte que recusa de verdade continua recusando, e
    `certifi` está declarado e travado em requirements.txt. Sem o pacote, devolve None e o
    comportamento é o de antes."""
    try:
        import certifi
        ctx = ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        return None
    ctx.verify_flags &= ~ssl.VERIFY_X509_PARTIAL_CHAIN   # intermediário só ajuda a montar a cadeia; âncora é raiz do certifi
    ctx.load_verify_locations(cadata=INTERMEDIARIOS_QUE_O_SERVIDOR_NAO_ENVIA + "".join(_INTERMEDIARIOS_APRENDIDOS.values()))
    return ctx


# 03/11/2026 (A3, runs 41696031430 e 41699447143): o DOE-MG (jornalminasgerais.mg.gov.br) envia, depois
# da folha, o intermediário errado (Valid Certificadora) e não o que a assinou, Sectigo Public Server
# Authentication CA DV R36 — o servidor monta mal a cadeia, e nenhum conjunto de raízes a fecha
# (CERTIFICATE_VERIFY_FAILED em 92 datas). Este é o intermediário PÚBLICO, baixado do endereço "CA Issuers"
# da própria folha (sha256 8c54c334…22e0, válido até 21/03/2036). Intermediário carregado como cadeia
# adicional NÃO é âncora de confiança: a cadeia segue tendo de chegar a uma raiz do `certifi` (Sectigo
# Root R46), e a validação do nome e da data continua plena. Prova no runner: validação completa ok, HTTP 200.
INTERMEDIARIOS_QUE_O_SERVIDOR_NAO_ENVIA = """-----BEGIN CERTIFICATE-----
MIIGTDCCBDSgAwIBAgIQOXpmzCdWNi4NqofKbqvjsTANBgkqhkiG9w0BAQwFADBf
MQswCQYDVQQGEwJHQjEYMBYGA1UEChMPU2VjdGlnbyBMaW1pdGVkMTYwNAYDVQQD
Ey1TZWN0aWdvIFB1YmxpYyBTZXJ2ZXIgQXV0aGVudGljYXRpb24gUm9vdCBSNDYw
HhcNMjEwMzIyMDAwMDAwWhcNMzYwMzIxMjM1OTU5WjBgMQswCQYDVQQGEwJHQjEY
MBYGA1UEChMPU2VjdGlnbyBMaW1pdGVkMTcwNQYDVQQDEy5TZWN0aWdvIFB1Ymxp
YyBTZXJ2ZXIgQXV0aGVudGljYXRpb24gQ0EgRFYgUjM2MIIBojANBgkqhkiG9w0B
AQEFAAOCAY8AMIIBigKCAYEAljZf2HIz7+SPUPQCQObZYcrxLTHYdf1ZtMRe7Yeq
RPSwygz16qJ9cAWtWNTcuICc++p8Dct7zNGxCpqmEtqifO7NvuB5dEVexXn9RFFH
12Hm+NtPRQgXIFjx6MSJcNWuVO3XGE57L1mHlcQYj+g4hny90aFh2SCZCDEVkAja
EMMfYPKuCjHuuF+bzHFb/9gV8P9+ekcHENF2nR1efGWSKwnfG5RawlkaQDpRtZTm
M64TIsv/r7cyFO4nSjs1jLdXYdz5q3a4L0NoabZfbdxVb+CUEHfB0bpulZQtH1Rv
38e/lIdP7OTTIlZh6OYL6NhxP8So0/sht/4J9mqIGxRFc0/pC8suja+wcIUna0HB
pXKfXTKpzgis+zmXDL06ASJf5E4A2/m+Hp6b84sfPAwQ766rI65mh50S0Di9E3Pn
2WcaJc+PILsBmYpgtmgWTR9eV9otfKRUBfzHUHcVgarub/XluEpRlTtZudU5xbFN
xx/DgMrXLUAPaI60fZ6wA+PTAgMBAAGjggGBMIIBfTAfBgNVHSMEGDAWgBRWc1hk
lfmSGrASKgRieaFAFYghSTAdBgNVHQ4EFgQUaMASFhgOr872h6YyV6NGUV3LBycw
DgYDVR0PAQH/BAQDAgGGMBIGA1UdEwEB/wQIMAYBAf8CAQAwHQYDVR0lBBYwFAYI
KwYBBQUHAwEGCCsGAQUFBwMCMBsGA1UdIAQUMBIwBgYEVR0gADAIBgZngQwBAgEw
VAYDVR0fBE0wSzBJoEegRYZDaHR0cDovL2NybC5zZWN0aWdvLmNvbS9TZWN0aWdv
UHVibGljU2VydmVyQXV0aGVudGljYXRpb25Sb290UjQ2LmNybDCBhAYIKwYBBQUH
AQEEeDB2ME8GCCsGAQUFBzAChkNodHRwOi8vY3J0LnNlY3RpZ28uY29tL1NlY3Rp
Z29QdWJsaWNTZXJ2ZXJBdXRoZW50aWNhdGlvblJvb3RSNDYucDdjMCMGCCsGAQUF
BzABhhdodHRwOi8vb2NzcC5zZWN0aWdvLmNvbTANBgkqhkiG9w0BAQwFAAOCAgEA
YtOC9Fy+TqECFw40IospI92kLGgoSZGPOSQXMBqmsGWZUQ7rux7cj1du6d9rD6C8
ze1B2eQjkrGkIL/OF1s7vSmgYVafsRoZd/IHUrkoQvX8FZwUsmPu7amgBfaY3g+d
q1x0jNGKb6I6Bzdl6LgMD9qxp+3i7GQOnd9J8LFSietY6Z4jUBzVoOoz8iAU84OF
h2HhAuiPw1ai0VnY38RTI+8kepGWVfGxfBWzwH9uIjeooIeaosVFvE8cmYUB4TSH
5dUyD0jHct2+8ceKEtIoFU/FfHq/mDaVnvcDCZXtIgitdMFQdMZaVehmObyhRdDD
4NQCs0gaI9AAgFj4L9QtkARzhQLNyRf87Kln+YU0lgCGr9HLg3rGO8q+Y4ppLsOd
unQZ6ZxPNGIfOApbPVf5hCe58EZwiWdHIMn9lPP6+F404y8NNugbQixBber+x536
WrZhFZLjEkhp7fFXf9r32rNPfb74X/U90Bdy4lzp3+X1ukh1BuMxA/EEhDoTOS3l
7ABvc7BYSQubQ2490OcdkIzUh3ZwDrakMVrbaTxUM2p24N6dB+ns2zptWCva6jzW
r8IWKIMxzxLPv5Kt3ePKcUdvkBU/smqujSczTzzSjIoR5QqQA6lN1ZRSnuHIWCvh
JEltkYnTAH41QJ6SAWO66GrrUESwN/cgZzL4JLEqz1Y=
-----END CERTIFICATE-----
"""

# 18/11/2026: o caso do DOE-MG não era um só. Medido de fora do país (runs 44287718891 e 44289866701): ce.gov.br,
# srh.ce.gov.br, casacivil.ac.gov.br, legis.ac.gov.br, cagepa.pb.gov.br, pmsg.rj.gov.br e mogimirim.sp.gov.br enviam
# a folha sem o intermediário que a assinou ("unable to get local issuer certificate"). O navegador fecha a cadeia
# buscando o emissor no endereço "CA Issuers" que a própria folha declara; o robô passa a fazer o mesmo, uma vez por
# emissor e por processo. Nada afrouxa: o que se aprende é só cadeia adicional (certificado autoassinado nunca entra,
# e `contexto_tls` desliga a cadeia parcial), e o pedido se repete com a verificação plena de cadeia, nome e validade.
_INTERMEDIARIOS_APRENDIDOS = {}   # endereço "CA Issuers" -> PEM
_OID_CA_ISSUERS = bytes.fromhex("06082b06010505073002")
CADEIA_INCOMPLETA = (2, 20, 21)   # códigos do OpenSSL para "falta o certificado do emissor"


def _tlv(der: bytes, i: int) -> tuple:
    """(etiqueta, início do valor, fim do valor) do elemento DER que começa em `i`. Função pura."""
    n = der[i + 1]
    if n < 0x80:
        return der[i], i + 2, i + 2 + n
    q = n & 0x7F
    return der[i], i + 2 + q, i + 2 + q + int.from_bytes(der[i + 2:i + 2 + q], "big")


def emissor_e_titular(der: bytes) -> tuple:
    """(emissor, titular) de um certificado DER, em bytes; iguais, é autoassinado. Função pura."""
    _, i, _ = _tlv(der, 0)                     # Certificate
    etiqueta, i, _ = _tlv(der, i)              # tbsCertificate
    if etiqueta != 0x30:
        raise ValueError("não é certificado X.509")
    campos = []
    while len(campos) < 5:                     # série, algoritmo, EMISSOR, validade, TITULAR
        etiqueta, _, fim = _tlv(der, i)
        if etiqueta != 0xA0:                   # [0] versão, opcional
            campos.append(der[i:fim])
        i = fim
    return campos[2], campos[4]


def emissores_no_certificado(der: bytes) -> list:
    """Endereços http "CA Issuers" que o certificado DER declara (RFC 5280, 4.2.2.1). Função pura."""
    urls, i = [], der.find(_OID_CA_ISSUERS)
    while i != -1:
        j = i + len(_OID_CA_ISSUERS)
        if der[j:j + 1] == b"\x86":            # uniformResourceIdentifier
            _, a, b = _tlv(der, j)
            urls.append(der[a:b].decode("ascii", "replace"))
        i = der.find(_OID_CA_ISSUERS, j)
    return [u for u in urls if re.match(r"http://[A-Za-z0-9.-]+\.[A-Za-z]{2,}(:\d+)?/", u)]


def _folha_apresentada(host: str, porta: int, timeout: int) -> bytes:
    """O certificado que o servidor apresenta, em DER. Este aperto de mão não verifica e nenhum pedido passa por
    ele: serve só para ler, na folha, o endereço do emissor."""
    import socket
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.check_hostname, ctx.verify_mode = False, ssl.CERT_NONE
    with socket.create_connection((host, porta), timeout=timeout) as s, ctx.wrap_socket(s, server_hostname=host) as t:
        return t.getpeercert(binary_form=True)


def completar_cadeia(netloc: str, timeout: int = 20, folha_fn=None, baixar_fn=None) -> bool:
    """Aprende o(s) intermediário(s) que o servidor de `netloc` não envia. True se aprendeu algum."""
    host, _, porta = netloc.partition(":")
    antes = len(_INTERMEDIARIOS_APRENDIDOS)
    try:
        der = (folha_fn or _folha_apresentada)(host, int(porta or 443), min(timeout, 20))
        for _ in range(3):
            url = next(iter(emissores_no_certificado(der)), None)
            if not url or url in _INTERMEDIARIOS_APRENDIDOS:
                break
            der = (baixar_fn or buscar_uma_vez)(url, timeout=min(timeout, 20))
            if der.lstrip().startswith(b"-----BEGIN"):
                der = ssl.PEM_cert_to_DER_cert(der.decode("ascii", "ignore"))
            emissor, titular = emissor_e_titular(der)
            if emissor == titular:
                break                          # raiz não se aprende da rede: âncora é só a do `certifi`
            pem = ssl.DER_cert_to_PEM_cert(der)
            ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT).load_verify_locations(cadata=pem)   # não carrega: levanta, e nada se aprende
            _INTERMEDIARIOS_APRENDIDOS[url] = pem
    except Exception:  # noqa: BLE001 — sem o intermediário, a verificação segue recusando como antes
        pass
    return len(_INTERMEDIARIOS_APRENDIDOS) > antes


def _abrir(req, timeout: int):
    """`urlopen` com o contexto TLS do projeto. Cadeia incompleta é completada e o pedido se repete uma vez."""
    try:
        return urllib.request.urlopen(req, timeout=timeout, context=contexto_tls())
    except urllib.error.URLError as e:
        r = getattr(e, "reason", None)
        if not (isinstance(r, ssl.SSLCertVerificationError) and r.verify_code in CADEIA_INCOMPLETA
                and completar_cadeia(urllib.parse.urlparse(req.full_url).netloc, timeout)):
            raise
        return urllib.request.urlopen(req, timeout=timeout, context=contexto_tls())


# Os arquivos do banco: nenhum coletor ou gerador de camada de contexto escreve neles, e o autoteste de
# cada um lê o PRÓPRIO código-fonte para conferir que não ganhou essa escrita numa edição futura.
# Lista única do projeto (era copiada em oito arquivos, em duas versões — cinco e seis nomes).
BANCO_PROIBIDO = ("estados.json", "saude_uf.json", "municipios.json", "indice.json",
                  "monitor_saude.json")


def fonte_do_coletor(arquivo: str) -> str:
    """O código OPERACIONAL do coletor `arquivo` (passe `__file__`), como texto: tudo o que vem antes do
    `def autoteste`. O corte importa: sem ele os nomes proibidos que o teste procura aparecem no texto
    procurado e o teste reprova por se encontrar."""
    texto = pathlib.Path(arquivo).read_text(encoding="utf-8")
    corte = texto.find("def autoteste")
    return texto[:corte] if corte > 0 else texto


def grava_no_banco(fonte: str) -> bool:
    """Há `gravar("<arquivo do banco>` no texto? Trava estrutural dos autotestes."""
    return any(f'gravar("{b}' in fonte for b in BANCO_PROIBIDO)


def buscar_uma_vez(url: str, timeout: int = 40, origem: str = None) -> bytes:
    """GET simples com User-Agent do projeto, UMA tentativa (ver `buscar`, que repete). Levanta a exceção — quem chama decide
    se vira lacuna declarada (regra 1) ou aborta. Em sítio público (não API), testa o corpo
    contra os padrões de página de defeso e registra a fonte como suspensa (PR-N0 §1.5).

    §185: antes do pedido, lê o robots.txt do sítio (uma vez por host) e respeita o Crawl-delay
    que ele declara; depois do pedido, se o robots pedia que robôs não entrassem ali, registra o
    acesso em data/robots_registro.json. O acesso acontece — decisão da editoria —, mas nunca
    sem rastro e nunca disfarçado."""
    host = (urllib.parse.urlparse(url).netloc or "").lower()
    robots = robots_de(host) if host else {"status": "indeterminado", "crawl_delay": None, "rp": None}
    _respeitar_ritmo(host, robots.get("crawl_delay"))
    req = urllib.request.Request(url_ascii(url), headers={"User-Agent": UA, "Accept": "*/*"})
    with _abrir(req, timeout) as r:
        corpo = exigir_corpo(url, getattr(r, "status", None), r.read())
        ct = (r.headers.get("Content-Type") or "").lower()
        corpo = descomprimir(corpo, r.headers.get("Content-Encoding"))
    if robots.get("rp") is not None and not robots["rp"].can_fetch(UA, url_ascii(url)):
        try:
            registrar_acesso_contra_robots(host, url, origem)
        except Exception:  # noqa: BLE001 — o rastro nunca derruba a coleta; a falha aparece no log
            pass
    # §186: muro de robô com HTTP 200 é recusa, não conteúdo. Levanta antes de qualquer preservação,
    # para que uma página de bloqueio não entre no índice de evidências como se fosse o documento.
    marca = detectar_muro_de_robo(corpo)
    if marca:
        raise MuroDeRobo(url, marca)
    if _dominio_publico(url) and ("html" in ct or "text" in ct or corpo[:200].lstrip().lower().startswith(b"<!doctype") or b"<html" in corpo[:2000].lower()):
        pad = detectar_defeso(corpo[:200000].decode("utf-8", "replace")) or ("defeso" if "defeso" in url.lower() else None)
        if pad:
            _SUSPENSAS_SESSAO[url] = pad
            try:
                registrar_fonte_suspensa(url, corpo, pad)
            except Exception:  # noqa: BLE001
                pass
    return corpo


class OrcamentoDeRequisicoes:
    """Teto compartilhado de páginas por noite — seção G2 do handover de 29/09/2026.

    A editoria exigiu que o verificador de imprensa rodasse junto da coleta **sem provocar recusa
    das fontes**. O limitador é um só, e vale para quem o usar: busca web, busca dirigida do juiz e
    verificador. Ele não substitui `_respeitar_ritmo` (que respeita o `Crawl-delay` do robots): ele
    acrescenta o que o robots não diz — **quantas páginas por host e por noite**.

    Os tetos são os da decisão: 40 páginas por host de imprensa, 600 no total, e o host sai por 24 h
    quando passa de 25% de recusa. Nada disso acelera se sobrar orçamento: o que não couber espera a
    noite seguinte, e é registrado como `nao_lido_esta_noite` — que **não** é recusa da fonte nem
    ausência de pista.
    """

    def __init__(self, teto_por_host: int = 40, teto_global: int = 600,
                 fracao_de_recusa: float = 0.25, minimo_para_desligar: int = 8):
        self.teto_por_host = teto_por_host
        self.teto_global = teto_global
        self.fracao_de_recusa = fracao_de_recusa
        self.minimo_para_desligar = minimo_para_desligar
        self.lidas = {}
        self.recusas = {}
        self.desligados = set()
        self.total = 0

    def host_de(self, url: str) -> str:
        return (urllib.parse.urlparse(str(url or "")).netloc or "").lower().removeprefix("www.")

    def pode_ler(self, url: str) -> tuple:
        """(pode, motivo). Motivo vazio quando pode — quem chama registra o motivo tal e qual."""
        if self.total >= self.teto_global:
            return False, "teto_global_da_noite"
        h = self.host_de(url)
        if not h:
            return False, "url_sem_host"
        if h in self.desligados:
            return False, "host_desligado_pelo_disjuntor"
        if self.lidas.get(h, 0) >= self.teto_por_host:
            return False, "teto_do_host_na_noite"
        return True, ""

    def registrar(self, url: str, recusada: bool = False) -> None:
        """Conta a leitura e, se for o caso, desliga o host.

        O piso de tentativas existe para não desligar um host por causa de um 403 isolado: uma
        recusa em uma leitura é 100% de recusa, e desligar por isso seria desligar por ruído."""
        h = self.host_de(url)
        self.lidas[h] = self.lidas.get(h, 0) + 1
        self.total += 1
        if recusada:
            self.recusas[h] = self.recusas.get(h, 0) + 1
        n, r = self.lidas[h], self.recusas.get(h, 0)
        if n >= self.minimo_para_desligar and r / n > self.fracao_de_recusa:
            self.desligados.add(h)

    def encerrar_a_rodada(self) -> bool:
        """True quando a noite inteira passou do teto de recusa — a rodada para, e o que sobrou
        fica `nao_lido_esta_noite`. Insistir seria pedir para ser bloqueado."""
        if self.total < self.minimo_para_desligar:
            return False
        return sum(self.recusas.values()) / self.total > self.fracao_de_recusa

    def contadores(self) -> dict:
        return {"paginas_lidas": self.total, "por_host": dict(self.lidas),
                "recusas_por_host": dict(self.recusas),
                "hosts_desligados": sorted(self.desligados),
                "teto_por_host": self.teto_por_host, "teto_global": self.teto_global}


PAINEL_COLETORES = "saude_desfechos/coletores_painel.json"


def registrar_tentativa_coletor(coletor: str, dados: dict, arquivo: str = PAINEL_COLETORES,
                                agora: str = None, escrever: bool = True) -> dict:
    """Acrescenta ao painel de saude dos coletores o resultado desta tentativa.

    02/10/2026 (item 5 do contrato de layout): a coleta de desfecho em saude falhava e ninguem
    via — a serie ficava parada e a pagina continuava igual, o que e pior do que a falha, porque
    nao se distingue de dado que nao mudou. O painel e append-only: uma linha por tentativa, com
    o que foi lido, o que foi republicado do ultimo agregado bom e o motivo de cada falha.

    `escrever=False` existe para autoteste: ele confere o conteudo da linha sem tocar `data/`.
    """
    caminho = DATA / arquivo
    atual = {}
    if caminho.exists():
        try:
            atual = json.loads(caminho.read_text(encoding="utf-8"))
        except ValueError:
            atual = {}
    atual.setdefault("_governanca", (
        "Painel de saúde dos coletores de desfecho em saúde. Append-only: uma linha por tentativa, "
        "com o que foi lido, o que foi republicado do último agregado bom e o motivo de cada "
        "falha. Serve para que falha de coleta apareça, em vez de virar série parada."))
    linhas = atual.setdefault("tentativas", [])
    linha = {"coletor": coletor, "em": agora or hoje_editorial().isoformat()}
    linha.update(dados or {})
    linhas.append(linha)
    atual["tentativas"] = linhas[-500:]
    if escrever:
        gravar_em(caminho, atual)
    return atual


class FluxoIncompleto(Exception):
    """O corpo chegou menor do que a fonte declarou em Content-Length.

    02/10/2026 (item 5 do contrato de layout): o banco anual do SIVEP-Gripe tem centenas de
    megabytes, e conexao cortada no meio entregava um CSV truncado que o agregador lia sem
    reclamar — meia serie publicada como serie inteira. Arquivo incompleto e falha, nao dado.
    """


def buscar_em_fluxo_confiavel(url: str, timeout: int = 180, origem: str = None,
                              pedaco: int = 1 << 20, tentativas: int = 3,
                              dormir=None, abrir=None):
    """`buscar_em_fluxo` com retomada por Range, espera crescente e integridade no fim.

    Tres mudancas estruturais sobre o fluxo simples, cada uma por uma falha medida:

    1. **Retomada.** Quando a conexao cai no meio, pede-se o RESTO com `Range: bytes=N-`, em vez
       de baixar os 247 MB outra vez. Fonte que nao aceita Range responde 200 com o arquivo
       inteiro: nesse caso o que ja foi entregue ao chamador e inutil, e a funcao levanta em vez
       de emendar pedaco velho com arquivo novo.
    2. **Espera crescente.** Entre tentativas, 5 s, 15 s, 45 s. Indisponibilidade temporaria e a
       fonte dizendo "tente mais tarde".
    3. **Integridade.** Se a fonte declarou `Content-Length`, confere-se o total recebido ao fim e
       levanta-se `FluxoIncompleto` quando falta byte. Bloqueio de acesso real (401/403/429/451)
       e muro de robo NAO se repetem: recusa se respeita.

    Os parametros `dormir` e `abrir` existem para o autoteste: ele troca a espera e a abertura de
    conexao por funcoes suas, e assim prova a retomada sem rede.
    """
    abrir = abrir or _abrir_fluxo
    dormir = dormir or time.sleep
    recebidos, total_declarado, ultimo_erro = 0, None, None
    for tentativa in range(tentativas):
        try:
            with abrir(url, timeout, origem, recebidos) as r:
                cabecas = getattr(r, "headers", {}) or {}
                decl = cabecas.get("Content-Length")
                faixa = cabecas.get("Content-Range")
                codigo = getattr(r, "status", 200) or 200
                if recebidos and codigo != 206 and not faixa:
                    # a fonte ignorou o Range: emendar seria inventar arquivo
                    raise FluxoIncompleto(
                        f"{url}: retomada pedida de {recebidos} bytes e a fonte respondeu o arquivo "
                        "inteiro; o que já foi lido não pode ser emendado")
                if decl is not None:
                    try:
                        total_declarado = int(decl) + (recebidos if (codigo == 206 or faixa) else 0)
                    except (TypeError, ValueError):
                        total_declarado = None
                primeiro = recebidos == 0
                while True:
                    bloco = r.read(pedaco)
                    if not bloco:
                        break
                    if primeiro:
                        marca = detectar_muro_de_robo(bloco)
                        if marca:
                            raise MuroDeRobo(url, marca)
                        primeiro = False
                    recebidos += len(bloco)
                    yield bloco
            if total_declarado is not None and recebidos < total_declarado:
                raise FluxoIncompleto(f"{url}: {recebidos} de {total_declarado} bytes")
            return
        except MuroDeRobo:
            raise
        except urllib.error.HTTPError as e:
            if e.code in (401, 403, 429, 451):
                raise
            ultimo_erro = e
        except Exception as e:  # noqa: BLE001
            ultimo_erro = e
        if tentativa < tentativas - 1:
            dormir(5 * (3 ** tentativa))
    raise ultimo_erro if ultimo_erro else FluxoIncompleto(url)


def _abrir_fluxo(url: str, timeout: int, origem, desde: int = 0):
    """Abre a conexao com as travas do projeto, pedindo o RESTO quando `desde` > 0."""
    host = (urllib.parse.urlparse(url).netloc or "").lower()
    robots = robots_de(host) if host else {"status": "indeterminado", "crawl_delay": None, "rp": None}
    _respeitar_ritmo(host, robots.get("crawl_delay"))
    cabecas = {"User-Agent": UA, "Accept": "*/*"}
    if desde:
        cabecas["Range"] = f"bytes={desde}-"
    req = urllib.request.Request(url_ascii(url), headers=cabecas)
    if robots.get("rp") is not None and not robots["rp"].can_fetch(UA, url_ascii(url)):
        try:
            registrar_acesso_contra_robots(host, url, origem)
        except Exception:  # noqa: BLE001
            pass
    return _abrir(req, timeout)


# Quanto esperar antes de repetir, por status HTTP. Nasceu local em coletar_diarios_municipais.py
# em 25/09/2026, depois de uma medição na varredura nacional: **63 dos 505 primeiros municípios**
# viraram lacuna por `HTTP 503 Service Unavailable` — 12 %, e nenhum deles bloqueio de acesso.
# Indisponibilidade temporária é a fonte dizendo "tente mais tarde", e a resposta certa a isso é
# tentar mais tarde.
#
# 26/09/2026 (§226): a política sobe para cá porque a lição valia para os dezesseis coletores e
# estava aplicada em UM. Os outros quinze chamavam `buscar()` direto e desistiam na primeira
# tentativa — mesmo defeito de escopo do §213 e do §222, agora numa regra de rede em vez de num
# vocabulário. Quem faz o pedido é quem tem de saber esperar, e o pedido é feito aqui.
ESPERAS_429 = (30,)        # limite de taxa: a fonte manda esperar, e esperar é a resposta certa
ESPERAS_5XX = (5, 15)      # indisponibilidade temporária: "tente mais tarde", crescendo
# Conexão que nem chegou a virar conversa HTTP — reset, handshake TLS incompleto, DNS mudo,
# timeout. UMA repetição curta, e não duas como no 5xx, por uma razão de custo medida: host
# realmente fora do ar paga esta espera em CADA url de uma varredura, e uma varredura tem
# milhares. Cinco segundos por url morta é aceitável; vinte, não.
#
# Que uma repetição basta veio de medição: em 24/09/2026, **105 leituras de PDF** falharam com
# `URLError` num único dia, nos sítios de defesa civil de SE e AM. Testados em 26/09 sem
# nenhuma mudança de código, os três documentos que a amostra apontava responderam na hora, com
# 5,8 MB, 642 kB e 7,7 MB de PDF válido. Não era fonte fora do ar: era uma tarde ruim de rede
# tratada como ausência de documento.
ESPERAS_CONEXAO = (5,)


def esperas_para(codigo: int) -> tuple:
    """Sequência de esperas, em segundos, antes de repetir um pedido que devolveu `codigo`.
    Vazia quando repetir não ajuda. Função pura.

    4xx (fora 429) não repete: consulta errada não melhora com repetição, e repetir só dobraria a
    carga sobre APIs públicas mantidas por projetos sem fins lucrativos. 429 repete UMA vez, depois
    da espera que a fonte pede — respeitar um limite de taxa é honrar a espera, não desistir na
    hora nem insistir sem parar."""
    if codigo == 429:
        return ESPERAS_429
    if codigo >= 500:
        return ESPERAS_5XX
    return ()


# A6-25 (10/10/2026): `Retry-After` em 429/503 é a fonte dizendo QUANTO esperar. Respeita-se o
# valor em segundos, com teto, para que um pedido de horas não trave a rodada. Data HTTP no
# lugar dos segundos fica com a espera da tabela.
RETRY_AFTER_TETO = 120


def retry_after_segundos(erro) -> int:
    """Segundos pedidos no `Retry-After` de um HTTPError 429/503, já com o teto; None sem
    cabeçalho legível. Função pura."""
    if getattr(erro, "code", None) not in (429, 503):
        return None
    cab = getattr(erro, "headers", None)
    valor = (cab.get("Retry-After") if cab is not None else None) or ""
    valor = str(valor).strip()
    if not valor.isdigit():
        return None
    return min(int(valor), RETRY_AFTER_TETO)


class CorpoVazio(urllib.error.URLError):
    """A6-25: HTTP 200 com corpo vazio não é conteúdo. Subclasse de URLError de propósito: é a
    resposta que não chegou, e a espera trata como conexão (uma repetição curta)."""
    def __init__(self, url):
        super().__init__(f"corpo vazio com HTTP 200: {url}")
        self.url = url


def exigir_corpo(url: str, status, corpo: bytes) -> bytes:
    """Devolve `corpo`, ou levanta CorpoVazio quando o 200 veio sem nada. Função pura."""
    if status == 200 and not corpo:
        raise CorpoVazio(url)
    return corpo


def motivo_com_codigo_http(motivo: str, erro) -> str:
    """A6-14: "HTTPError" sozinho no motivo de uma lacuna perde o código. Quando `erro` é um
    HTTPError e o código não está no texto, ele entra logo depois do nome ("HTTPError 503").
    Função pura."""
    codigo = getattr(erro, "code", None)
    texto = str(motivo)
    if (not isinstance(erro, urllib.error.HTTPError) or codigo is None
            or "HTTPError" not in texto or str(codigo) in texto):
        return motivo
    return texto.replace("HTTPError", f"HTTPError {codigo}", 1)


def enviar_uma_vez(url: str, dados: dict, timeout: int = 40, origem: str = None) -> bytes:
    """POST de formulário, com as MESMAS travas do GET, UMA tentativa (ver `enviar`).

    Existe porque três diários estaduais só entregam busca por POST — o DODF por uma rota JSON que
    o seu próprio JS chama. Não é atalho: repete, linha a linha, o que o `buscar_uma_vez` faz, e
    pela mesma razão. Cliente identificado (§ do CLAUDE.md: nunca disfarçar), `Crawl-delay` do
    robots respeitado, acesso contra robots registrado, muro de robô servido com 200 levantado
    antes de qualquer preservação (§186) e padrão de defeso registrado."""
    host = (urllib.parse.urlparse(url).netloc or "").lower()
    robots = robots_de(host) if host else {"status": "indeterminado", "crawl_delay": None, "rp": None}
    _respeitar_ritmo(host, robots.get("crawl_delay"))
    corpo_enviado = urllib.parse.urlencode(dados or {}).encode("utf-8")
    req = urllib.request.Request(
        url_ascii(url), data=corpo_enviado, method="POST",
        headers={"User-Agent": UA, "Accept": "*/*",
                 "Content-Type": "application/x-www-form-urlencoded",
                 "X-Requested-With": "XMLHttpRequest"})
    with _abrir(req, timeout) as r:
        corpo = exigir_corpo(url, getattr(r, "status", None), r.read())
        ct = (r.headers.get("Content-Type") or "").lower()
        corpo = descomprimir(corpo, r.headers.get("Content-Encoding"))
    if robots.get("rp") is not None and not robots["rp"].can_fetch(UA, url_ascii(url)):
        try:
            registrar_acesso_contra_robots(host, url, origem)
        except Exception:  # noqa: BLE001 — o rastro nunca derruba a coleta
            pass
    marca = detectar_muro_de_robo(corpo)
    if marca:
        raise MuroDeRobo(url, marca)
    # A MESMA condição do GET, incluindo o reconhecimento por corpo e a reserva pelo endereço:
    # a trava prometida no docstring tem de ser a trava escrita, e uma versão mais fraca aqui
    # deixaria passar aviso de defeso servido sem Content-Type de texto.
    if _dominio_publico(url) and ("html" in ct or "text" in ct
                                 or corpo[:200].lstrip().lower().startswith(b"<!doctype")
                                 or b"<html" in corpo[:2000].lower()):
        pad = (detectar_defeso(corpo[:200000].decode("utf-8", "replace"))
               or ("defeso" if "defeso" in url.lower() else None))
        if pad:
            _SUSPENSAS_SESSAO[url] = pad
            try:
                registrar_fonte_suspensa(url, corpo, pad)
            except Exception:  # noqa: BLE001
                pass
    return corpo


def enviar(url: str, dados: dict, timeout: int = 40, origem: str = None, enviar_fn=None,
           dormir=None, sem_resposta: dict = None) -> bytes:
    """`enviar_uma_vez` com a espera do §226 e a conta da rodada — as mesmas do `buscar`, pela mesma função.
    26/11/2026: sem a conta, o POST da listagem do DOE-PI esgotava o tempo data a data e comia os 80 min do
    canal 2 (run 45523709725), e MS e RO, atrás dele na fila, ficaram sem edição lida desde 12/11."""
    def uma_vez():
        if enviar_fn is not None:
            return enviar_fn(url, dados, timeout=timeout)
        return enviar_uma_vez(url, dados, timeout=timeout, origem=origem)

    if sem_resposta is None:
        sem_resposta = _SEM_RESPOSTA if enviar_fn is None else {}
    return _na_rodada(url, uma_vez, sem_resposta, dormir)


def _na_rodada(url: str, uma_vez, sem_resposta: dict, dormir=None) -> bytes:
    """A espera do §226 com a conta dos sites fora da rodada (18/11/2026): tempo esgotado ao conectar, já com a
    repetição, tira o site do resto da rodada; falha imediata, na segunda seguida; resposta HTTP zera a conta."""
    host = (urllib.parse.urlparse(url).netloc or "").lower()
    try:
        if sem_resposta.get(host, 0) >= 2:
            raise urllib.error.URLError(f"{host} sem resposta nesta rodada")
        corpo = com_espera(uma_vez, dormir=dormir)
    except urllib.error.HTTPError:
        sem_resposta.pop(host, None)
        raise
    except urllib.error.URLError as e:
        if host and type(e) is urllib.error.URLError:   # a conexão nem começou; corpo cortado e 200 vazio são resposta
            sem_resposta[host] = sem_resposta.get(host, 0) + (2 if isinstance(e.reason, TimeoutError) else 1)
        raise
    sem_resposta.pop(host, None)
    return corpo


def buscar(url: str, timeout: int = 40, origem: str = None, buscar_fn=None, dormir=None,
           sem_resposta: dict = None) -> bytes:
    """`buscar_uma_vez` com a espera do §226: repete quando a fonte pede tempo (429 e 5xx) ou
    quando a conexão nem virou conversa HTTP (reset, TLS, DNS, timeout), e sobe na hora quando
    repetir não ajudaria — 4xx e muro de robô, que são recusa e não indisponibilidade.

    É a porta por onde todo coletor pede rede, e a correção entra aqui de propósito: dezesseis
    coletores passam a esperar sem mudar uma linha de chamada em nenhum deles. Quem mocka `buscar`
    num autoteste continua funcionando — o mock substitui a função inteira, repetição incluída.

    `buscar_fn` e `dormir` existem para o autoteste, que precisa provar a espera sem rede e sem
    esperar de verdade; `sem_resposta` é a conta dos sites fora da rodada (o autoteste que troca o
    transporte não herda a de ninguém)."""
    def uma_vez():
        if buscar_fn is not None:
            return buscar_fn(url, timeout=timeout)
        return buscar_uma_vez(url, timeout=timeout, origem=origem)

    if sem_resposta is None:
        sem_resposta = _SEM_RESPOSTA if buscar_fn is None else {}
    try:
        return _na_rodada(url, uma_vez, sem_resposta, dormir)
    except (urllib.error.URLError, TimeoutError, ConnectionError, http.client.IncompleteRead) as e:
        # 15/11/2026 (editoria): o servidor público que não responde ao robô de fora do Brasil
        # (to.gov.br, saude.ap.gov.br, saude.rn.gov.br) é lido pela ponte no Brasil, cliente identificado.
        copia = pela_ponte(url, e, origem, pedir=buscar_fn is None)   # o autoteste não pede
        if copia is None:
            raise
        return copia


def sem_conversa_http(e) -> bool:
    """A conexão nem virou conversa HTTP (tempo esgotado, reset, rede inalcançável, TLS), e o nome existe: é o
    caso da ponte no Brasil. Recusa (HTTPError, muro) e nome que não resolve não são. Função pura."""
    import socket
    if isinstance(e, urllib.error.HTTPError) or isinstance(e, MuroDeRobo):
        return False
    r = getattr(e, "reason", None)
    return isinstance(e, (urllib.error.URLError, TimeoutError, ConnectionError, http.client.IncompleteRead)) \
        and not isinstance(r, socket.gaierror)


def so_de_fora(e) -> bool:
    """A falha que o robô de fora do país não sabe nomear: conexão sem conversa HTTP, ou 403 sem muro (26/11/2026,
    editoria: de 100 sites de prefeitura de SP com 403, 88 abriram do Brasil com o cliente identificado). Quem
    decide é a sonda da ponte, que para na recusa; 401, 429, 451 e muro são recusa aqui mesmo. Função pura."""
    # 27/11/2026: 502 e 504 de portão (o DOU respondeu 502 ao runner por dias) não são recusa; a ponte tenta do Brasil.
    return sem_conversa_http(e) or (isinstance(e, urllib.error.HTTPError) and e.code in (403, 502, 504))


def pela_ponte(url: str, e, origem: str = None, pedir: bool = True):
    """A cópia que a ponte no Brasil trouxe deste endereço, ou None; sem cópia, o endereço vira pedido a ela."""
    if not so_de_fora(e):
        return None
    copia = copia_da_ponte(url)[0]
    if copia is None and pedir:
        pedir_a_ponte(url, origem)
    return copia


def pedir_a_ponte(url: str, origem: str = None) -> None:
    """O endereço vira pedido à ponte no Brasil, gravado uma vez no fim do processo (`ponte_pedidos.json`)."""
    _PEDIDOS_DA_PONTE[url] = origem or ""


# 18/11/2026: site que não responde ao robô custava a espera inteira em CADA endereço da rodada (juiz da noite de
# 17→18, run 44250436643: 26 de 190 leituras esgotaram o tempo, perto de metade dos 75 min do elo). Tempo esgotado
# ao conectar, já com a repetição, tira o site do resto da rodada; falha imediata (conexão recusada, DNS, TLS) tira
# na segunda busca seguida. Fora da rodada, o endereço vai direto à cópia da ponte ou vira pedido; resposta HTTP zera.
_SEM_RESPOSTA = {}   # host -> peso das buscas seguidas sem conversa HTTP, neste processo
PONTE = "ponte_brasil.json"
PEDIDOS_DA_PONTE = "ponte_pedidos.json"
RAMOS_CRUS = f"https://raw.githubusercontent.com/{os.environ.get('GITHUB_REPOSITORY') or 'monitorelnino/monitorelnino'}/refs/heads"
# 16/11/2026: a tarefa semanal da ponte lê `scripts/ponte_brasil.py --pedidos`, que não existia; nenhum
# endereço chegava a ela e o DOE-RS ficou 20 datas sem leitura por conexão recusada ao robô. Todo
# endereço que falha na rede sem cópia vira pedido, gravado uma vez, no fim do processo.
_PEDIDOS_DA_PONTE = {}


def _gravar_pedidos_da_ponte():
    if not _PEDIDOS_DA_PONTE:
        return
    hoje = hoje_editorial().isoformat()
    doc = ler(PEDIDOS_DA_PONTE, {}) or {}
    doc.setdefault("_governanca", "Endereços que falharam na rede, sem cópia da ponte no Brasil: um pedido por "
                                  "falha, nunca reescrito. `scripts/ponte_brasil.py --pedidos` lê esta fila.")
    doc["pedidos"] = list(doc.get("pedidos") or []) + [{"url": u, "origem": o, "em": hoje}
                                                       for u, o in _PEDIDOS_DA_PONTE.items()]
    gravar(PEDIDOS_DA_PONTE, doc)
    _PEDIDOS_DA_PONTE.clear()


import atexit as _atexit  # noqa: E402
_atexit.register(_gravar_pedidos_da_ponte)


def copia_da_ponte(url: str, buscar_fn=None) -> tuple:
    """(bytes, "AAAA-MM-DD") da cópia que a ponte no Brasil trouxe deste mesmo endereço, conferida pelo
    sha256; (None, None) sem cópia. Só cobre conexão que não virou conversa HTTP: recusa não chega aqui.
    18/11/2026: documento trazido em lote fica no ramo do lote (`ramo`), que já o guarda; lê-se de lá."""
    c = ((ler(PONTE, {}) or {}).get("copias") or {}).get(url) or {}
    try:
        corpo = ((buscar_fn or buscar_uma_vez)(f"{RAMOS_CRUS}/{c['ramo']}/{c['ramo']}/{c['sha256']}", timeout=120)
                 if c.get("ramo") else (RAIZ / c["arquivo"]).read_bytes())
    except Exception:  # noqa: BLE001 — sem registro, sem arquivo ou sem rede: não há cópia
        return None, None
    return (corpo, c.get("obtido_em")) if sha256(corpo) == c.get("sha256") else (None, None)


def muro_no_erro(e) -> str | None:
    """Marca do muro no CORPO de um HTTPError, ou None (A6-09). Lê no máximo 60 kB do corpo; erro
    de leitura não é muro. O corpo lido fica guardado no próprio erro, para quem o ler depois."""
    corpo = getattr(e, "_corpo_lido", None)
    if corpo is None:
        try:
            corpo = e.read(60001) if getattr(e, "fp", None) is not None else b""
        except Exception:  # noqa: BLE001 — corpo ilegível não é muro
            corpo = b""
        try:
            e._corpo_lido = corpo
        except Exception:  # noqa: BLE001
            pass
    return detectar_muro_de_robo(corpo or b"")


def com_espera(uma_vez, dormir=None):
    """A espera do §226 em volta de UMA tentativa qualquer. Função de ordem superior.

    Saiu de dentro do `buscar` quando o POST passou a existir (`enviar`): a regra de quando
    repetir — 429 e 5xx e conexão que nem virou conversa HTTP sim; 4xx e muro de robô não — é da
    ESPERA, não do método HTTP. Duas cópias dela divergiriam, e a que divergisse repetiria uma
    recusa."""
    _dormir = dormir or time.sleep
    restantes = None
    while True:
        try:
            return uma_vez()
        except urllib.error.HTTPError as e:
            # HTTPError é subclasse de URLError: tem de vir ANTES, senão todo status viraria
            # "erro de conexão" e perderia a distinção entre recusa e indisponibilidade.
            # A6-09 (12/10/2026): muro de robô servido com 403/503 também é muro — nomeado, sem
            # repetir. Antes, um 503 do Cloudflare era "indisponibilidade" e ganhava espera.
            marca = muro_no_erro(e)
            if marca:
                raise MuroDeRobo(getattr(e, "url", None) or getattr(e, "filename", "") or "",
                                 marca) from e
            if restantes is None:
                restantes = list(esperas_para(e.code))
            if not restantes:
                raise
            espera = restantes.pop(0)
            pedida = retry_after_segundos(e)
            _dormir(espera if pedida is None else pedida)
        except (urllib.error.URLError, TimeoutError, ConnectionError, http.client.IncompleteRead):
            # A6-08: reset no meio da leitura (ConnectionError) e corpo cortado (IncompleteRead)
            # são a conexão que não completou, como URLError e timeout — mesma espera.
            if restantes is None:
                restantes = list(ESPERAS_CONEXAO)
            if not restantes:
                raise
            _dormir(restantes.pop(0))


# Códigos em que o servidor NÃO falhou: ele respondeu, e a resposta foi "não". Cair na
# reserva do Wayback nesses casos seria contornar bloqueio de acesso de fonte, que o
# CLAUDE.md proíbe. A reserva existe para o caso oposto — a conexão que nem chega a virar
# conversa HTTP (reset, handshake TLS incompleto, DNS mudo), em que não há recusa a
# respeitar porque não houve resposta.
RECUSAS_EXPLICITAS = {401, 402, 403, 429, 451}


def buscar_com_procedencia(url: str, timeout: int = 40, buscar_fn=None) -> tuple:
    """Como buscar_com_reserva_wayback, mas DIZ por qual caminho o conteúdo veio:
    devolve (bytes, procedencia) com procedencia em {"fonte direta", "captura do Wayback"}.

    A distinção não é cosmética. Um plano lido no sítio do órgão e um plano lido numa
    captura de arquivo provam coisas diferentes: o primeiro é o documento como está hoje,
    o segundo é como estava quando alguém o arquivou. Registrar qual dos dois foi é a
    mesma disciplina que separa `declarado` de `documentado` no resto do projeto — e sem
    o campo, as duas viravam a mesma coisa no banco."""
    _buscar = buscar_fn or buscar
    try:
        return _buscar(url, timeout=timeout), "fonte direta"
    except urllib.error.HTTPError as e:
        if e.code in RECUSAS_EXPLICITAS:
            raise                       # a fonte disse não; não se dá a volta por fora
        e_direto = e
    except MuroDeRobo:
        # §235 (26/09/2026): **muro de robô é recusa, e recusa não se contorna pela reserva.**
        # Medido nesta data, sem rede: um `MuroDeRobo` caía no `except Exception` abaixo e a função
        # devolvia "captura do Wayback" — dava a volta por fora num "não" explícito. Pior: antes de
        # ler a captura, ela PEDIA ao archive.org para salvar a URL, empurrando o endereço do host
        # a um terceiro logo depois de ser recusada por ele.
        #
        # O comentário de `RECUSAS_EXPLICITAS` já dizia a regra: a reserva existe para a conexão que
        # nem chega a virar conversa HTTP, "em que não há recusa a respeitar porque não houve
        # resposta". Muro É resposta e É recusa (§186) — faltava a linha que faz valer.
        raise
    except Exception as e:  # noqa: BLE001
        e_direto = e

    # 12/09/2026: a mensagem antiga só repetia o erro direto — sem dizer se foi o PEDIDO de
    # captura que falhou (arquivo.org pode demorar mais que nosso timeout num sítio lento)
    # ou a LEITURA dela. Timeout maior para o Wayback e mensagem que preserva os dois passos.
    erro_salvar = erro_ler = None
    try:
        _buscar("https://web.archive.org/save/" + url, timeout=max(timeout, 90))
    except Exception as e:  # noqa: BLE001
        erro_salvar = e
    try:
        return (_buscar(f"https://web.archive.org/web/20301231000000/{url}",
                        timeout=max(timeout, 60)),
                "captura do Wayback")
    except Exception as e:  # noqa: BLE001
        erro_ler = e
    raise RuntimeError(f"direto: {type(e_direto).__name__}: {e_direto} | wayback/save: "
                       f"{type(erro_salvar).__name__ if erro_salvar else 'ok'} | wayback/ler: "
                       f"{type(erro_ler).__name__}: {erro_ler}") from e_direto


def buscar_com_reserva_wayback(url: str, timeout: int = 40) -> bytes:
    """12/09/2026: reserva para fontes que o runner não alcança diretamente (medido: alguns portais estaduais
    pequenos não completam handshake TLS/conexão com o runner do Actions, enquanto web.archive.org — um CDN
    global — responde em ~1s no mesmo runner). Tenta buscar() direto primeiro; se falhar, pede ao archive.org
    para capturar a página AGORA (rede própria dele, não passa pelo runner) e lê a captura mais recente
    (timestamp bem no futuro é o truque para pegar a mais nova, não a mais antiga disponível). Se o pedido de
    captura falhar ou for limitado, ainda tenta ler uma captura já existente antes de desistir — pode não ser
    da mesma hora, mas é melhor que lacuna para fonte semanal."""
    return buscar_com_procedencia(url, timeout=timeout)[0]


def fonte_esta_suspensa(urls) -> bool:
    """True se alguma URL desta execução casou o detector de defeso."""
    return any(u in _SUSPENSAS_SESSAO for u in (urls or []))


def sha256(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


import functools as _functools
import threading as _threading
_ESCRITA_COMPARTILHADA = _threading.RLock()


def _uma_escrita_por_vez(fn):
    """Índice e livro de fontes são lidos, alterados e regravados: com coletores em paralelo
    (22/10/2026, descobrir_planos §6.2) duas threads perderiam linhas. A trava é a mesma para todos."""
    @_functools.wraps(fn)
    def _com_trava(*a, **k):
        with _ESCRITA_COMPARTILHADA:
            return fn(*a, **k)
    return _com_trava


@_uma_escrita_por_vez
def preservar_evidencia(conteudo: bytes, url: str, ext: str, origem: str) -> str:
    """Guarda cópia da evidência e indexa em data/evidencias.json. Retorna o hash.
    Acima de 5 MB: só o hash + pedido de snapshot ao Wayback (best effort).

    03/10/2026: em arquivo de TEXTO (html, txt, json, xml, csv) a credencial de terceiro é redigida
    ANTES do hash, como o CPF já era em `gravar_texto`. O hash é, por definição do portão de
    evidências, o hash do que está em disco; redigir depois o quebraria. O índice guarda
    `segredos_redigidos` e `hash_antes_da_redacao`, para a cópia nunca se dizer byte a byte quando
    não é. Binário (PDF) não passa por aqui: não se edita PDF preservado."""
    redigidos = 0
    cpfs = 0
    hash_bruto = None
    if ext.lstrip(".").lower() in tuple(e.lstrip(".") for e in EXTENSOES_DE_TEXTO_EM_EVIDENCIA):
        # A6-11 (12/10/2026): página em latin-1 (comum em sítio municipal) passava SEM redação,
        # porque a decodificação estrita falhava e o texto ficava None; e o CPF não era redigido
        # aqui, só em `gravar_texto`. Agora: utf-8, senão latin-1 (re-codificado no mesmo
        # encoding), e CPF redigido junto com a credencial.
        texto, codificacao = decodificar_pagina(conteudo)
        limpo, redigidos = redigir_segredos(texto)
        limpo, cpfs = redigir_dados_pessoais(limpo)
        if redigidos or cpfs:
            hash_bruto = sha256(conteudo)
            conteudo = limpo.encode(codificacao)
            if redigidos:
                print(f"  [redação] {redigidos} credencial(is) de terceiro removida(s) antes de preservar")
            if cpfs:
                print(f"  [redação] {cpfs} CPF(s) removido(s) antes de preservar")
    h = sha256(conteudo)
    idx = ler("evidencias.json", {"_governanca": "Índice de evidências preservadas (§3.8, v2.2.4). "
                                   "Chave = sha256 do documento; nunca lido pelo cálculo do índice.",
                                   "itens": {}})
    # 18/11/2026: "tem `texto_arquivo`" dava por provado o PDF escaneado cujo texto tem 0 caractere; o documento em
    # mãos nunca chegava ao OCR e 13 planos do RS promovidos pelo juiz ficaram fora do banco. Vale a régua do portão 26.
    from verificar_evidencias import prova_preservada
    if h in idx["itens"] and (len(conteudo) <= LIMITE_EVIDENCIA or prova_preservada(idx["itens"][h])):
        return h
    item = idx["itens"].get(h) or {"url": url, "origem": origem, "preservado_em": hoje(), "tamanho": len(conteudo),
                                   "arquivo": None, "wayback": None}
    if redigidos:
        item["segredos_redigidos"] = redigidos
    if cpfs:
        item["cpfs_redigidos"] = cpfs
    if redigidos or cpfs:
        item["hash_antes_da_redacao"] = hash_bruto
    if len(conteudo) <= LIMITE_EVIDENCIA:
        EVID.mkdir(exist_ok=True)
        destino = EVID / f"{h}.{ext.lstrip('.')}"
        if not destino.exists():
            destino.write_bytes(conteudo)
        item["arquivo"] = destino.relative_to(RAIZ).as_posix()
    else:
        if not item.get("wayback"):
            try:
                buscar("https://web.archive.org/save/" + url, timeout=60)
                item["wayback"] = "https://web.archive.org/web/*/" + url
            except Exception as e:  # noqa: BLE001
                item["wayback"] = f"tentativa falhou ({type(e).__name__})"
        # 17/11/2026: acima do limite só ficava o pedido ao Wayback, que não lê pasta privada (o OneDrive da
        # Casa Militar/RS); 40 promoções do juiz ficaram fora do banco por falta de prova (portão 26). A camada
        # de texto do documento, com segredo e CPF redigidos, é cópia legível com hash próprio (§10.1).
        item.update(_texto_de_evidencia(conteudo, url, h))
    idx["itens"][h] = item
    gravar("evidencias.json", idx)
    return h


def _texto_de_evidencia(conteudo: bytes, url: str, h: str) -> dict:
    """Os campos `texto_arquivo`, `texto_hash` e `caracteres` da camada de texto do documento, gravada em
    `evidencias/<hash>.txt`; vazio quando o documento não dá texto."""
    from julgar_e_aplicar_descobertas import LETRAS_SEM_OCR, texto_do_documento, texto_por_ocr
    campo, sufixo = "texto", "txt"
    try:
        texto = texto_do_documento(conteudo, url) or ""
        # 17/11/2026: o PDF grande quase sempre é escaneado; sem camada de texto, a prova é o OCR, que o portão 26
        # aceita em campo próprio (`ocr_*`, §177) para não virar insumo de classificação.
        if conteudo[:5] == b"%PDF-" and len(re.findall(r"[A-Za-zÀ-ú]", texto)) < LETRAS_SEM_OCR:
            texto, campo, sufixo = texto_por_ocr(conteudo) or "", "ocr", "ocr.txt"
    except Exception:  # noqa: BLE001 — documento que não dá texto fica sem esta cópia
        texto = ""
    texto, _ = redigir_segredos(texto)
    texto, _ = redigir_dados_pessoais(texto)
    if not texto.strip():
        return {}
    EVID.mkdir(exist_ok=True)
    destino = EVID / f"{h}.{sufixo}"
    destino.write_text(texto, encoding="utf-8", newline="\n")
    return {f"{campo}_arquivo": destino.relative_to(RAIZ).as_posix(), f"{campo}_hash": sha256(destino.read_bytes()),
            "caracteres" if campo == "texto" else "ocr_caracteres": len(texto)}


def _indexar_texto_integral(h: str, destino, origem=None) -> str:
    """Indexa o texto integral preservado — e o HASH do arquivo (§176, 23/09/2026).

    Sem o hash, o portão 6 não tem com o que comparar o arquivo publicado: 148 itens ficaram
    assim, e quatro apontavam para um `.txt` que não estava em disco sem que nada acusasse (o
    campo foi gravado em 12/09 e o arquivo nunca entrou no commit da rodada). Chamado também
    quando o arquivo JÁ existe, para curar o índice de quem foi preservado antes desta regra —
    daí `origem=None`, que preserva a data e a origem da preservação original.
    """
    caminho = destino.relative_to(RAIZ).as_posix()
    idx = ler("evidencias.json", {"itens": {}})
    item = (idx.get("itens") or {}).get(h)
    if item is None:
        return caminho
    antes = dict(item)
    item["texto_integral"] = caminho
    item["texto_integral_hash"] = sha256(destino.read_bytes())
    if origem is not None:
        item["texto_integral_em"] = hoje()
        item["texto_integral_origem"] = origem
    if item != antes:
        gravar("evidencias.json", idx)
    return caminho


def normalizar_quebras(texto: str) -> str:
    """Toda quebra de linha vira LF. Função pura.

    §177: cópia preservada em CRLF é cópia que depende da máquina que a produziu. A regra nasceu
    do OCR (o Tesseract do Windows devolve CRLF) e vale igual para o documento de origem, que
    também pode trazer CRLF solto — e aí o modo de escrita não resolve, porque ele só traduz a
    quebra que nós escrevemos."""
    return texto.replace("\r\n", "\n").replace("\r", "\n")


def preservar_texto_integral(h: str, gazettes, origem: str):
    """Baixa o texto integral (txt_url) das edições cuja resposta da API já foi preservada
    sob o hash h, gravando em evidencias/<h>.txt (decisão editorial de 10/09/2026: o excerto
    localiza a menção, mas quem julga precisa do documento inteiro, legível offline — a coleta
    é o único momento garantidamente sem bloqueio de acesso). Idempotente e best-effort:
    falha de rede não derruba a coleta; a pista continua valendo com o excerto (regra 1)."""
    destino = EVID / f"{h}.txt"
    if destino.exists():
        return _indexar_texto_integral(h, destino)   # §176: sela o hash de quem já está em disco
    partes, total = [], 0
    for g in (gazettes or []):
        u = g.get("txt_url") or ""
        if not u:
            continue
        try:
            corpo = buscar(u, timeout=60)
        except Exception as e:  # noqa: BLE001 — best effort; a falha fica declarada no arquivo
            partes.append(f"=== {g.get('date', '')} · {u} ===\n[texto integral indisponível nesta coleta: {type(e).__name__}]")
            continue
        # 25/09/2026 (§177, achado na varredura nacional): o documento de ORIGEM pode trazer
        # CRLF solto — dois diários municipais vieram com 8 e 16 quebras CRLF entre mais de cem
        # mil LF. A cópia preservada é transcrição, não arquivo byte a byte (já redigimos CPF dela),
        # e a regra do projeto é que ela não dependa da máquina. A normalização tem de ser AQUI, na
        # entrada: o `newline` da escrita traduz a quebra que NÓS escrevemos, e não a que já veio
        # dentro do texto.
        texto = normalizar_quebras(corpo.decode("utf-8", errors="replace"))
        total += len(corpo)
        if total > LIMITE_EVIDENCIA:
            corte = max(0, len(texto) - (total - LIMITE_EVIDENCIA))
            partes.append(f"=== {g.get('date', '')} · {u} ===\n{texto[:corte]}\n[truncado no limite de evidência de {LIMITE_EVIDENCIA} bytes]")
            break
        partes.append(f"=== {g.get('date', '')} · {u} ===\n{texto}")
    if not partes:
        return None
    texto_final = "\n\n".join(partes) + "\n"
    # 12/09/2026 (achado de auditoria): a edição INTEIRA do diário vem junto, e diários oficiais
    # brasileiros publicam dezenas de atos não relacionados na mesma edição — inclusive CPF de
    # contribuintes e servidores em despachos tributários e de pessoal que nada têm a ver com o
    # objeto do Monitor. Ver redigir_dados_pessoais() para a fundamentação (LGPD art. 6º, III).
    texto_final, n_cpfs = redigir_dados_pessoais(texto_final)
    EVID.mkdir(exist_ok=True)
    destino.write_text(texto_final, encoding="utf-8", newline="\n")
    if n_cpfs:
        # 19/09/2026 (ensaio da rodada antecipada, portão bloqueante vermelho): este registro
        # documenta uma REDAÇÃO de dados pessoais num documento preservado — não é uma busca
        # territorial, e não tem município/UF estruturados no ponto da chamada. O valor
        # "municipal" que estava aqui nunca existiu no vocabulário controlado de
        # verificar_consistencia.py (_NIVEIS = {None, "nacional", "estadual",
        # "municipal_completo"}), então toda vez que um diário com CPF era preservado o
        # portão obrigatório caía com "nivel inválido: municipal" e a rodada inteira parava
        # antes do commit. Bug latente desde 12/09/2026: só dispara quando há CPF a redigir.
        # nivel=None é o valor honesto (sem nível territorial declarado) e já aceito; não usar
        # "municipal_completo", que tem sentido próprio no §2.1 (bateria municipal completa) e
        # exige municipio e uf estruturados.
        log_busca("site_estadual", 2, [destino.relative_to(RAIZ).as_posix()], "registro", nivel=None,
                  resultados=f"redação de dados pessoais: {n_cpfs} CPF(s) removido(s) do texto integral preservado ({origem})")
    return _indexar_texto_integral(h, destino, origem)


# ---------------------------------------------------------------------------------
# LOTE DO LOG (24/09/2026, §209) — para varredura nacional
#
# `log_busca` lê E grava `log_buscas.json` (hoje 16 MB) a CADA chamada. Isso é correto para
# coletores de dezenas de municípios, e inviável numa varredura dos 5.570: seriam 5.570 leituras
# e 5.570 gravações de 16 MB, cerca de 180 GB de E/S — e, pior, cada gravação é uma janela em que
# uma interrupção deixa o arquivo pela metade. É a mesma armadilha que `marcar_fato_municipal`
# criou em `coletar_declarado_nacional.py` em 21/09, quando corrompeu `fontes_consultadas.json`.
#
# A saída aqui é a mesma, mas no lugar certo: um lote OPCIONAL. Sem abrir lote, nada muda para
# nenhum coletor existente. Com lote aberto, as execuções ficam em memória e são descarregadas de
# 250 em 250 — teto que limita tanto a E/S quanto o que se perderia numa interrupção.
_LOTE_LOG = None
_LOTE_LOG_TETO = 250


def abrir_lote_log():
    """Começa a acumular execuções em memória em vez de gravar a cada chamada."""
    global _LOTE_LOG
    if _LOTE_LOG is None:
        _LOTE_LOG = []


def descarregar_lote_log():
    """Grava o que está acumulado, numa leitura e uma gravação. Idempotente."""
    global _LOTE_LOG
    if not _LOTE_LOG:
        return 0
    pendentes, _LOTE_LOG = _LOTE_LOG, []
    acrescentar_ao_log(pendentes)
    _LOTE_LOG = []
    return len(pendentes)


def fechar_lote_log():
    """Descarrega o que resta e volta ao comportamento de gravar a cada chamada."""
    global _LOTE_LOG
    n = descarregar_lote_log()
    _LOTE_LOG = None
    return n


# Vocabulário FECHADO das decisões do log. Era uma tupla anônima dentro do `assert`, e por isso
# ninguém percebeu quando o §194 (24/09/2026) criou a decisão `sem_edicao_no_periodo` no coletor
# dos diários municipais e não a acrescentou aqui: a varredura passou a morrer com AssertionError
# no primeiro município indexado sem edição na janela — e morrer é melhor do que gravar errado,
# mas a varredura ficou parada sem que isso aparecesse como problema de vocabulário. Nomear a
# lista é o que permite que o coletor que INVENTA uma decisão prove, no autoteste dele, que ela
# cabe aqui.
# --- LOG EM JSONL MENSAL (item 4 do handover de desacoplamento, 28/09/2026) ---------------------
# O `log_buscas.json` chegou a 30,8 MB num único JSON, lido E REGRAVADO inteiro a cada chamada de
# `log_busca` por vários scripts a cada rodada. Duas consequências medidas: a rodada gastava tempo
# reescrevendo 30 MB, e um erro de escrita no meio punha em risco o arquivo TODO — foi o que corrompeu
# `fontes_consultadas.json` em 21/09 (368.019 para 166.961 linhas) e motivou a escrita atômica.
#
# Agora cada execução é UMA LINHA acrescentada em `data/log_buscas/AAAA-MM.jsonl`. Append puro: o
# arquivo do mês cresce no fim e nada antes é reescrito. Quem lê usa `ler_log()`, que concatena os
# meses (e o monólito antigo, enquanto existir) e devolve a MESMA forma de antes — nenhum leitor
# precisa saber que o formato mudou.
PASTA_LOG = "log_buscas"
LOG_MONOLITO = "log_buscas.json"


def _caminho_do_mes(data_iso: str) -> "pathlib.Path":
    """`data/log_buscas/AAAA-MM.jsonl` para uma data `AAAA-MM-DD`. Data estranha vai para `sem-data`."""
    mes = str(data_iso or "")[:7]
    if len(mes) != 7 or mes[4] != "-":
        mes = "sem-data"
    return DATA / PASTA_LOG / f"{mes}.jsonl"


def acrescentar_ao_log(execucoes: list) -> int:
    """Acrescenta execuções ao arquivo do mês. APPEND PURO — nada antes é reescrito.

    Devolve quantas linhas foram escritas. Agrupa por mês para abrir cada arquivo uma vez só."""
    if not execucoes:
        return 0
    por_mes = {}
    for e in execucoes:
        por_mes.setdefault(_caminho_do_mes(e.get("data")), []).append(e)
    escritas = 0
    for caminho, linhas in por_mes.items():
        caminho.parent.mkdir(parents=True, exist_ok=True)
        with io.open(caminho, "a", encoding="utf-8", newline="\n") as fh:
            for e in linhas:
                fh.write(json.dumps(e, ensure_ascii=False) + "\n")
                escritas += 1
    return escritas


def ler_log() -> dict:
    """O log inteiro, na forma de sempre: {formato_versao, formato, execucoes: [...]}.

    Concatena os meses em ordem e, ANTES deles, o monólito antigo — a ordem cronológica importa para
    quem procura a última execução de um canal. Linha inválida é ignorada e contada, nunca estoura: um
    JSONL truncado por interrupção perde a última linha, não o arquivo."""
    doc = ler(LOG_MONOLITO) or {}
    execucoes = list(doc.get("execucoes") or [])
    invalidas = 0
    pasta = DATA / PASTA_LOG
    if pasta.exists():
        for caminho in sorted(pasta.glob("*.jsonl")):
            for linha in io.open(caminho, encoding="utf-8"):
                linha = linha.strip()
                if not linha:
                    continue
                try:
                    execucoes.append(json.loads(linha))
                except json.JSONDecodeError:
                    invalidas += 1
    return {"formato_versao": doc.get("formato_versao", 2),
            "formato": doc.get("formato", "v2"),
            "execucoes": execucoes,
            "linhas_invalidas": invalidas}


DECISOES_LOG = ("registro", "pista", "nada", "consultado", "fonte", "erro", "acesso",
                "sem_cobertura_qd", "sem_edicao_no_periodo", "coberto_sem_mencao", "com_excerto",
                # 27/09/2026 (decisão editorial, PR 1 do juiz automático): zero resultado bruto
                # não é ausência. "motor_sem_resposta" é o motor doente (0 resultados brutos,
                # timeout, erro HTTP, instância que não subiu) — a consulta NÃO conta como
                # verificação do município. "nao_localizado_ate_o_momento" é o estado de espera:
                # houve resultado bruto e nenhuma pista, mas ainda não houve a segunda rodada que
                # autoriza "coberto_sem_mencao".
                "motor_sem_resposta", "nao_localizado_ate_o_momento")


@_uma_escrita_por_vez
def log_busca(canal: str, camada: int, strings: list, decisao: str, resultados: str = "",
              uf=None, municipio=None, ibge=None, nivel=None, n_resultados=None,
              fonte_suspensa_defeso: bool = False, hash_evidencia=None, extra: dict = None):
    """Acrescenta uma execução ao log v2. `decisao` no vocabulário fechado:
    registro | pista | nada localizado | consultado sem achado | fonte suspensa (defeso) | erro.

    §184 (23/09/2026): "consultado sem achado" existe porque "nada localizado" **não podia ser
    reusado**. Aquele valor é da bateria municipal completa: `recalcular_mare.py` o lê para elevar o
    nível de verificação do município, `verificar_consistencia.py` reprova se ele aparecer sem
    `nivel="municipal_completo"`, e o assert abaixo o exige. Uma sonda de UF que consultou o portal
    e não achou painel precisa registrar isso — o silêncio foi o pior defeito do §181 —, mas não pode
    entrar pela porta da verificação municipal."""
    assert decisao.split(" ")[0] in DECISOES_LOG, decisao
    if decisao.startswith("nada localizado"):
        assert nivel == "municipal_completo", "regra §2.1: 'nada localizado' exige bateria municipal completa"
    execucao = {
        "data": hoje(), "canal": canal, "camada": camada, "uf": uf, "municipio": municipio,
        "ibge": ibge, "nivel": nivel, "strings": strings, "n_resultados": n_resultados,
        "resultados": resultados[:600], "decisao": decisao,
        "fonte_suspensa_defeso": bool(fonte_suspensa_defeso) or fonte_esta_suspensa(strings), "executor": EXECUTOR,
        "hash_evidencia": hash_evidencia}
    # 09/10/2026 (lote 2.7, A1-11): campos próprios de um canal (ex.: a busca web grava quantos
    # resultados nomeiam o município e os três primeiros hosts brutos, para auditar sem rede).
    # Nunca sobrescrevem os campos do log v2.
    for k, v in (extra or {}).items():
        execucao.setdefault(k, v)
    # Com lote aberto, acumula e descarrega de 250 em 250 (ver LOTE DO LOG acima). Sem lote, o
    # comportamento é o de sempre: uma leitura e uma gravação por execução.
    if _LOTE_LOG is not None:
        _LOTE_LOG.append(execucao)
        if len(_LOTE_LOG) >= _LOTE_LOG_TETO:
            descarregar_lote_log()
        return
    # item 4 (28/09/2026): uma linha acrescentada no arquivo do mês. Antes, cada chamada lia e
    # regravava o JSON inteiro — 30,8 MB por execução registrada.
    acrescentar_ao_log([execucao])


# ── página de consulta do DOU (compartilhada por coletar_s2id e coletar_espin) ──
# 24/09/2026: a busca do DOU trocou o transporte do resultado. Ele vinha num
# <input ... value="{json}"> e passou a vir num <script type="application/json">. Os dois
# coletores tinham, cada um, a cópia do regex do <input> — e devolviam LISTA VAZIA para
# qualquer consulta, calados: a guarda do s2id testava `"jsonArray" in texto`, e essa
# string continua na página (está no script e no JS ao lado), de modo que a guarda passava
# e o zero virava "consultamos e não há". Medido em 24/09: a consulta de reconhecimentos
# tinha 132 resultados reais no ciclo, e o coletor lia 0. Agora o leitor é UM, e a ausência
# do elemento LEVANTA — nunca devolve lista vazia.

class FormatoDoDOUMudou(Exception):
    """A página de consulta não trouxe o elemento de resultados. É lacuna, não ausência."""


_ID_BUSCA_DOU = "_br_com_seatecnologia_in_buscadou_BuscaDouPortlet_params"
# A data VAI em dd-mm-aaaa. Com aaaa-mm-dd a página responde 200 e devolve outra janela
# (medido em 24/09: 132 resultados contra 3) — formato errado aqui não dá erro, dá número menor.
BUSCA_DOU = ("https://www.in.gov.br/consulta/-/buscar/dou?q={q}&s={secao}&exactDate=personalizado"
             "&sortType=0&publishFrom={de}&publishTo={ate}&delta=50")
TETO_PAGINA_DOU = 50      # medido: delta=50 devolve 50; delta=100 volta a 20, e `start` é ignorado


def _sem_marcacao(s: str) -> str:
    """Tira a marcação do trecho devolvido pela busca (o termo vem embrulhado em
    <span class='highlight'>) e normaliza o espaço. Função pura."""
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", s or ""))).strip()


def parse_busca_dou(texto: str) -> list:
    """Resultados da página de consulta do DOU: [{titulo, url, data, trecho}]. Função pura.

    `trecho` é EXCERTO (≈235 caracteres com reticências), não o ato: quem precisa do texto
    inteiro tem de abrir `url`. Levanta FormatoDoDOUMudou quando o elemento de resultados
    não está na página — ausência de estrutura é lacuna, e lista vazia mentiria."""
    m = (re.search(r'<script[^>]*id="' + _ID_BUSCA_DOU + r'"[^>]*>(.*?)</script>', texto, re.S)
         or re.search(r'id="' + _ID_BUSCA_DOU + r'"[^>]*value="([^"]*)"', texto))
    if not m:
        raise FormatoDoDOUMudou("elemento de resultados ausente na página de consulta")
    try:
        dados = json.loads(html.unescape(m.group(1)).strip())
    except json.JSONDecodeError as e:
        raise FormatoDoDOUMudou(f"elemento de resultados ilegível: {e}") from e
    if not isinstance(dados, dict) or "jsonArray" not in dados:
        raise FormatoDoDOUMudou("elemento de resultados sem a chave jsonArray")
    return [{"titulo": _sem_marcacao(it.get("title")),
             "url": "https://www.in.gov.br/web/dou/-/" + (it.get("urlTitle") or ""),
             "data": it.get("pubDate", ""),
             # `orgao` é a hierarquia que a PRÓPRIA busca declara ("Ministério da Saúde/Gabinete
             # do Ministro"). Vale mais do que adivinhar o órgão pelo título: é a fonte dizendo
             # de quem é o ato, e é por ele que um coletor decide quais atos vale a pena abrir.
             "orgao": _sem_marcacao(it.get("hierarchyStr")),
             "trecho": _sem_marcacao(it.get("content"))}
            for it in (dados.get("jsonArray") or [])]


def total_declarado_dou(texto: str):
    """Quantos resultados a PÁGINA diz ter ("132 resultados"), ou None. Função pura.
    Serve para saber se a leitura foi completa — ler 50 de 132 e não dizer nada seria
    apresentar recorte como varredura."""
    m = re.search(r"([\d.]+)\s*resultados?\b", texto, re.I)
    return int(m.group(1).replace(".", "")) if m else None


def varrer_busca_dou(q: str, de, ate, secao: str = "do1", buscar_fn=None, pausa: float = 2.0,
                     _prof: int = 0, _relogio=None) -> tuple:
    """Varre a consulta do DOU numa janela de datas e devolve (itens, janelas_incompletas).

    A página entrega no máximo 50 por consulta e não pagina (`start` é ignorado): o jeito de
    ler tudo é ESTREITAR a janela. Quando o total declarado passa do que veio, a janela é
    partida ao meio e as metades são lidas — recursivamente, até o dia. Dia único que ainda
    estoure entra em `janelas_incompletas`, que o coletor declara; nunca se apresenta recorte
    como varredura. `buscar_fn(url) -> bytes` é injetável (autoteste offline, preservação de
    evidência no chamador)."""
    buscar_fn = buscar_fn or buscar
    dormir = _relogio or time.sleep
    url = BUSCA_DOU.format(q=urllib.parse.quote(q), secao=secao,
                           de=de.strftime("%d-%m-%Y"), ate=ate.strftime("%d-%m-%Y"))
    # §11: no máximo uma requisição a cada 2 s por domínio. Aqui isso importa duas vezes, porque
    # estreitar a janela multiplica as chamadas ao MESMO host — quem varre tem de ir mais devagar,
    # não mais rápido. A primeira consulta de cada varredura não espera; as seguintes, sim.
    if _prof and pausa:
        dormir(pausa)
    texto = buscar_fn(url).decode("utf-8", "replace")
    itens = parse_busca_dou(texto)
    total = total_declarado_dou(texto)
    if total is None and len(itens) >= TETO_PAGINA_DOU:
        # A página veio cheia e não declarou o total (a contagem mudou de forma?). Não dá para
        # afirmar que é tudo — trata-se como janela que não coube, e estreita-se do mesmo jeito.
        total = len(itens) + 1
    if total is None or total <= len(itens):
        return itens, []
    if de >= ate:                                   # um dia só, e ainda não coube
        return itens, [{"de": de.isoformat(), "ate": ate.isoformat(), "lidos": len(itens), "total": total}]
    meio = de + (ate - de) / 2
    a, fa = varrer_busca_dou(q, de, meio, secao, buscar_fn, pausa, _prof + 1, _relogio)
    b, fb = varrer_busca_dou(q, meio + timedelta(days=1), ate, secao, buscar_fn, pausa, _prof + 1, _relogio)
    vistos, saida = set(), []
    for it in a + b:                                # janelas vizinhas não se sobrepõem, mas o
        if it["url"] in vistos:                     # DOU republica o mesmo ato em retificação
            continue
        vistos.add(it["url"]); saida.append(it)
    return saida, fa + fb


def eh_suspensao_defeso(html: str) -> bool:
    """Aviso de defeso eleitoral que suspende o PRÓPRIO sítio. Só rotula; nunca infere conteúdo.

    A6-30 (12/10/2026): era substring ("lei 9.504", "período eleitoral"…), e qualquer ato do DOU
    que citasse a lei eleitoral marcava a fonte inteira como suspensa. Agora é o mesmo classificador
    do §182 que `buscar` usa — uma regra só, que distingue sítio suspenso de notícia suspensa."""
    return detectar_defeso(html or "") is not None


def registrar_lacuna(fonte: str, motivo: str, canal: str, camada: int, strings=None, **kw):
    """Fonte não coletada → entrada de log com decisão 'erro' (ou 'fonte suspensa (defeso)')."""
    dec = "fonte suspensa (defeso)" if kw.pop("suspensa", False) else "erro"
    motivo = motivo_com_codigo_http(motivo, sys.exc_info()[1])   # A6-14: chamado dentro do except
    log_busca(canal, camada, strings or [fonte], dec, resultados=f"{fonte}: {motivo}",
              fonte_suspensa_defeso=(dec.startswith("fonte")), **kw)
    print(f"  [lacuna declarada] {fonte}: {motivo}")


# ── livro de fontes consultadas (por município) ─────────────────────────────

def referencia_ibge():
    ref = ler("municipios_ibge_referencia.json")
    por_cod = {str(r["codigo_ibge"]).zfill(7): r for r in ref}
    por_nome = {(r["nome"], r["uf"]): str(r["codigo_ibge"]).zfill(7) for r in ref}
    return por_cod, por_nome


# 25/09/2026: o mesmo problema do log, no livro de fontes. `marcar_fonte_consultada` e
# `marcar_fato_municipal` leem e regravam `fontes_consultadas.json` — 12 MB — a CADA município.
# Na varredura dos diários municipais são 2.965 municípios: cerca de 71 GB de entrada e saída, e
# 2.965 janelas em que uma interrupção deixa o arquivo pela metade. É literalmente o arquivo que
# foi corrompido assim em 21/09. A saída é a mesma do log: um lote OPCIONAL. Sem abrir lote, nada
# muda para nenhum coletor existente.
_LOTE_LIVRO = None          # o livro inteiro, em memória, enquanto o lote está aberto
_LOTE_LIVRO_PENDENTES = 0
_LOTE_LIVRO_TETO = 250


def abrir_lote_livro():
    """Carrega o livro de fontes uma vez e passa a mutá-lo em memória."""
    global _LOTE_LIVRO, _LOTE_LIVRO_PENDENTES
    if _LOTE_LIVRO is None:
        _LOTE_LIVRO = _livro_de_fontes()
        _LOTE_LIVRO_PENDENTES = 0


def descarregar_lote_livro():
    """Grava o livro se houver mutação pendente. Idempotente."""
    global _LOTE_LIVRO_PENDENTES
    if _LOTE_LIVRO is None or not _LOTE_LIVRO_PENDENTES:
        return 0
    n, _LOTE_LIVRO_PENDENTES = _LOTE_LIVRO_PENDENTES, 0
    gravar("fontes_consultadas.json", _LOTE_LIVRO)
    return n


def fechar_lote_livro():
    """Descarrega o que resta e volta a gravar a cada chamada."""
    global _LOTE_LIVRO
    n = descarregar_lote_livro()
    _LOTE_LIVRO = None
    return n


def _livro_de_fontes():
    return ler("fontes_consultadas.json", {"_governanca": "Livro de fontes consultadas por município "
                                           "(v2.2.4). Insumo do nível de verificação derivado por "
                                           "recalcular_mare.py; nunca lido pelo cálculo da nota.",
                                           "municipios": {}})


def _gravar_livro(livro):
    """Grava agora, ou deixa para o lote — e o lote tem teto, para limitar o que uma
    interrupção levaria embora."""
    global _LOTE_LIVRO_PENDENTES
    if _LOTE_LIVRO is None:
        gravar("fontes_consultadas.json", livro)
        return
    _LOTE_LIVRO_PENDENTES += 1
    if _LOTE_LIVRO_PENDENTES >= _LOTE_LIVRO_TETO:
        descarregar_lote_livro()


JANELA_FONTES = 12      # quantas consultas DISTINTAS cada município guarda no livro


def janela_de_fontes(entradas) -> list:
    """As últimas `JANELA_FONTES` consultas DISTINTAS (fonte, dia), mais a última de cada fonte.
    Função pura.

    25/09/2026, medido: a janela era das últimas 12 ENTRADAS, e 38.434 delas eram repetição da
    mesma fonte no mesmo dia — cada município guardava 12 registros para apenas 5 ou 6 consultas
    distintas. `coletar_s2id` marca os 5.571 municípios a cada rodada, e roda mais de uma vez por
    dia; quatro entradas idênticas empurravam para fora do arquivo a consulta ao diário municipal.
    Foi o que fez 1.896 municípios voltarem a aparecer como pendentes depois de consultados.

    Isto NÃO contradiz a regra de nunca deduplicar o log: são arquivos com perguntas diferentes.
    O log responde "quantas tentativas houve" — e duas tentativas iguais em dias diferentes são
    duas tentativas, que contam. Este livro responde "que fontes foram consultadas, e quando" —
    e a mesma fonte no mesmo dia, repetida, não acrescenta resposta nenhuma. A entrada que fica
    é a ÚLTIMA de cada par, porque é ela que traz o resultado mais recente."""
    por_chave = {}
    for e in entradas or []:
        por_chave[(e.get("fonte"), e.get("data"))] = e      # a última de cada par vence
    distintas = list(por_chave.values())
    distintas.sort(key=lambda e: e.get("data") or "")        # estável: empate mantém a ordem
    # A6-05 (12/10/2026): o teto de 12 vale para a REPETIÇÃO de fonte, nunca para a fonte. Com a
    # marca diária do DOU, doze dias bastavam para expulsar a última consulta ao Querido Diário, e
    # o município voltava a "não consultado". A última consulta de cada fonte fica sempre.
    janela = distintas[-JANELA_FONTES:]
    ultima_de_cada = {}
    for e in distintas:
        ultima_de_cada[e.get("fonte")] = e
    fica = {id(e) for e in janela} | {id(e) for e in ultima_de_cada.values()}
    return [e for e in distintas if id(e) in fica]


def marcar_fonte_consultada(ibges, fonte: str, nivel: str, resultado: str = "consultada"):
    """Registra que `fonte` foi consultada para cada município em `ibges`, com o nível
    que essa fonte confere (§2.2). Nunca rebaixa um nível já alcançado.

    A6-16 (12/10/2026): lista vazia não grava nada. O diário consorciado chamava com `[]` por dia
    e por fonte — 144 regravações de 12 MB por noite sem um município marcado."""
    assert nivel in NIVEIS
    ibges = list(ibges or [])
    if not ibges:
        return
    livro = _LOTE_LIVRO if _LOTE_LIVRO is not None else _livro_de_fontes()
    ordem = {n: i for i, n in enumerate(NIVEIS)}
    for cod in ibges:
        cod = str(cod).zfill(7)
        m = livro["municipios"].setdefault(cod, {"nivel_verificacao": "nao_verificado",
                                                  "ultima_verificacao": None, "fontes": []})
        m["fontes"].append({"fonte": fonte, "data": hoje(), "resultado": resultado})
        m["fontes"] = janela_de_fontes(m["fontes"])
        if ordem[nivel] > ordem[m["nivel_verificacao"]]:
            m["nivel_verificacao"] = nivel
        m["ultima_verificacao"] = hoje()
    _gravar_livro(livro)


BACKOFF_DIAS = (1, 3, 7)
TENTATIVAS_ATE_PERSISTENTE = 5


def proxima_tentativa(n_feitas: int, hoje):
    """A data da próxima tentativa técnica depois de `n_feitas`, ou None quando esgotou. Função pura.

    1, 3 e depois 7 dias; na quinta tentativa não há próxima. Nasceu na fila do juiz (pista cujo
    documento não se lê); serve a toda fila que tenta de novo uma fonte fora do alcance."""
    if n_feitas >= TENTATIVAS_ATE_PERSISTENTE:
        return None
    return hoje + timedelta(days=BACKOFF_DIAS[min(max(n_feitas, 1) - 1, len(BACKOFF_DIAS) - 1)])


def pendentes_na_janela(ordem: list, livro: dict, fonte: str, desde: str) -> list:
    """Municípios, na ordem dada, SEM resposta real de `fonte` no livro datada >= `desde`. Função pura.

    Quem a fonte não respondeu volta primeiro; quem ela já viu na janela sai da vez — sem cursor nem
    rotação. A marca de motor mudo gravada antes de 14/10/2026 fica no livro e não conta (F69).
    Nasceu no canal dos diários municipais (03/09/2026) e serve a todo canal que roda em fila."""
    mun = (livro or {}).get("municipios", {})
    def consultado(cod):
        return any(f.get("fonte") == fonte and (f.get("data") or "") >= desde
                   and "motor_sem_resposta" not in (f.get("resultado") or "")
                   for f in mun.get(str(cod).zfill(7), {}).get("fontes", []))
    return [c for c in ordem if not consultado(c)]


def marcar_fato_municipal(ibge, campo: str, valor):
    """Fatos binários por município (§3.3): decreto_reconhecido, decreto_homologado,
    plano_declarado_munic, plano_declarado_icm."""
    assert campo in ("decreto_reconhecido", "decreto_homologado", "plano_declarado_munic", "plano_declarado_icm")
    livro = _LOTE_LIVRO if _LOTE_LIVRO is not None else _livro_de_fontes()
    m = livro["municipios"].setdefault(str(ibge).zfill(7), {"nivel_verificacao": "nao_verificado",
                                                             "ultima_verificacao": None, "fontes": []})
    m[campo] = valor
    _gravar_livro(livro)


# ── autoteste ────────────────────────────────────────────────────────────────

def levanta(fn, excecao) -> bool:
    """True quando `fn` levanta `excecao`. Existe para o caso negativo do autoteste não virar
    try/except solto dentro de um lambda, onde ele não cabe."""
    try:
        fn()
    except excecao:
        return True
    except Exception:  # noqa: BLE001
        return False
    return False


def rodar_autoteste(testes: dict) -> int:
    """`testes` = {nome: callable→bool}. Imprime ✓/✗ e devolve o código de saída."""
    falhas = 0
    for nome, fn in testes.items():
        try:
            ok = bool(fn())
        except Exception as e:  # noqa: BLE001
            ok = False
            print(f"    ({type(e).__name__}: {e})")
        print(("  ✓ " if ok else "  ✗ ") + nome)
        falhas += (not ok)
    print("✓ AUTOTESTE OK" if not falhas else f"✗ AUTOTESTE: {falhas} falha(s)")
    return 1 if falhas else 0
