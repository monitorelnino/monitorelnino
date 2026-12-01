#!/usr/bin/env python3
"""
scripts/pistas.py — o ÚNICO ponto de entrada da fila de pistas
==============================================================
Item 1 do `HANDOVER_noite_confiavel_05-10-2026.md`.

O QUE ACONTECEU, E POR QUE ESTE MÓDULO EXISTE
---------------------------------------------
Em 03/10/2026 o esquema da pista passou a valer (`schemas/pista.json`): `url_final`, `tipo`,
`alvo`, `nivel`, `data` e `origem` obrigatórios. `coletores_base.gravar_pista` passou a recusar o
que não cumprisse. Só que **a maioria dos coletores nunca foi migrada para ela** — eles montam o
dicionário e chamam `gravar("pistas_imprensa.json", doc)` direto, por fora de qualquer validação.

O resultado, medido na noite de 04→05/10: **655 pistas novas** sem `url_final`, `tipo`, `alvo` nem
`nivel` (654 de `rede_social_oficial`, 1 de `busca_web`), e a publicação reprovada **oito vezes**
entre 21:23 e 03:57 BRT. O site ficou com dado de 04/10 porque dez — depois seiscentas — sobras de
coletor não migrado paravam o site inteiro.

A causa não é o portão: é haver mais de uma porta. Enquanto cada coletor escreve o arquivo
consolidado por conta própria, a validação é opcional por construção, e "migrar todos" é um estado
que se perde no próximo coletor novo. Então a porta passa a ser uma só, e um portão de PR reprova
quem abrir o arquivo por fora (`scripts/verificar_escritor_de_pista.py`).

O QUE ESTE MÓDULO FAZ
---------------------
`gravar(pista, origem)` recebe o dicionário **como o coletor o monta hoje** — com `url`, `ibge`,
`nivel_confianca`, data em dd/mm/aaaa — e faz, em ordem:

  1. **normaliza** para o esquema: `url_final` (resolvendo o redirecionador), `alvo` (IBGE ou UF),
     `nivel` (de `nivel_confianca`), `data` em AAAA-MM-DD, `origem` canônica;
  2. **classifica `tipo`** pelos sinais do título e do trecho: plano · estrutura · decreto · outro;
  3. **valida** por `coletores_base.validar_pista` — que já traz a deduplicação (url_final + alvo +
     tipo), o teto por município e a regra de que decreto não entra na fila de planos;
  4. **recusa com motivo**, gravando em `data/pistas_rejeitadas.json` a pista, a origem e o campo
     ausente. Recusa registrada é lacuna declarada; recusa silenciosa é dado perdido.

A normalização é **função pura** (`normalizar`), e é por ela que o teste de fixtures passa. A
escrita vive só em `gravar` e em `rejeitar`.

USO
    from scripts.pistas import gravar
    gravou, motivo = gravar(pista, origem="rede_social_oficial")

    python3 scripts/pistas.py --autoteste
"""
from __future__ import annotations

import datetime as dt
import hashlib
import pathlib
import re
import sys

RAIZ = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

FILA_PADRAO = "pistas_imprensa.json"
# O `dias_de_vida` do esquema (schemas/pista.json): o prazo de uma pista na fila.
DIAS_DE_VIDA = 21
ARQUIVO_DE_REJEITADAS = "pistas_rejeitadas.json"

# A origem que o coletor usa não é sempre a do esquema: `rede_social_oficial` é o nome do coletor,
# `rede_social` é o nome do canal em `schemas/pista.json`. Mapear aqui, num lugar, em vez de pedir
# que cada coletor saiba o nome canônico — pedir isso foi o que produziu as 654.
ORIGEM_CANONICA = {
    "rede_social_oficial": "rede_social",
    "seguimento_link_noticia": "imprensa",
    "seguimento_busca_oficial": "busca_web",
    "seguimento_querido_diario": "querido_diario",
    "imprensa_regional": "imprensa",
    "politica_por_inteiro": "descoberta",
    "diarios_municipais": "diario",
    "diarios_consorciados": "diario",
    "coletar_diarios_dosp": "diario",
    "coletar_diarios_famem": "diario",
    "coletar_diarios_agape": "diario",
    "coletar_diarios_io": "diario",
    "coletar_diarios_amunes": "diario",
    "coletar_diarios_dioenet": "diario",
    "coletar_diarios_piaui": "diario",
    # 09/10/2026: as origens que a fila ATIVA realmente tem, medidas pista por pista. Faltavam
    # quatro, e as quatro entravam cruas — `seguimento` sozinho (59), `rebaixamento C10` (12),
    # `agencia_oficial` (1) e a ausência total (10.018). O esquema declara nove origens válidas e
    # NADA conferia isso na gravação: origem fora do esquema entrava calada, e a pista ficava
    # ilegível para quem lê a fila por origem.
    "seguimento": "imprensa",
    "rebaixamento C10": "revisao",
    "rebaixamento": "revisao",
    "agencia_oficial": "descoberta",
    "buscador2": "busca_web",     # 26/10/2026: o seguidor do Buscador 2 (`seguir_pistas.py`)
    "preprint_30-10": "descoberta",   # 30/10/2026: municípios com endereço oficial achados pela busca do preprint
}

# A ausência de origem não se adivinha pela fila em que a pista mora: ela é LACUNA DECLARADA, com
# nome próprio, e quem lê sabe que não sabe. Pista nova nunca recebe este valor — a porta exige
# origem de coletor —, ele existe só para o que entrou antes da porta.
ORIGEM_DESCONHECIDA = "desconhecida"

# 26/10/2026 (Buscador 2): as regras de entrada vivem em `buscador2.py` e a porta as aplica — B1
# (rótulo no campo município), B2 (redirecionador), B3 e B8 (domínio admitido para o ente da pista) e
# B11 (uma pista por URL normalizada). Notícia de veículo não oficial entra como ROTA: o seguidor tira
# dela os links oficiais, e ela nunca vai ao juiz.
STATUS_NA_FILA = "pista — na fila, aguardando busca dirigida e juiz"
STATUS_ROTA = ("rota — notícia de veículo não oficial: o Buscador 2 segue os links oficiais que ela "
               "cita; não vai ao juiz")

# Os sinais do `tipo`. A ordem importa: decreto primeiro, porque um decreto que *menciona* o plano
# continua sendo decreto, e decreto não pontua (METODOLOGIA §12) nem entra na fila de planos.
SINAIS_DE_DECRETO = (
    "decreto", "situacao de emergencia", "situação de emergência", "estado de calamidade",
    "calamidade publica", "calamidade pública", "homologa", "reconhece a situacao",
    "reconhece a situação", "portaria de reconhecimento",
)
SINAIS_DE_PLANO = (
    "plano de contingencia", "plano de contingência", "plano municipal", "plano de resposta",
    "plano diretor de defesa", "plano de acao", "plano de ação", "plancon",
)
SINAIS_DE_ESTRUTURA = (
    "coordenadoria municipal de protecao", "coordenadoria municipal de proteção", "compdec",
    "defesa civil municipal", "sala de situacao", "sala de situação", "nucleo de defesa civil",
    "núcleo de defesa civil", "nudec", "secretaria de protecao e defesa civil",
    "secretaria de proteção e defesa civil", "orgao municipal de defesa civil",
    "órgão municipal de defesa civil",
)


def data_da_pista(p: dict):
    """A data mais confiável de entrada na fila, ou None. Função pura. 17/11/2026: era só do portão
    da fila não humana; os dois prazos (triagem e limpeza) liam só `registrado_em`, e a pista sem ele
    nunca vencia — o portão a reprovava e ninguém a fechava. Uma data para os três."""
    for campo in ("registrado_em", "descoberto_em", "data_publicacao", "data"):
        bruto = str(p.get(campo) or "").strip()
        if not bruto:
            continue
        m = re.match(r"(\d{4})-(\d{2})-(\d{2})", bruto)
        if m:
            return dt.date(int(m[1]), int(m[2]), int(m[3]))
        m = re.match(r"(\d{2})/(\d{2})/(\d{4})", bruto)
        if m:
            return dt.date(int(m[3]), int(m[2]), int(m[1]))
        try:
            return __import__('email.utils').utils.parsedate_to_datetime(bruto).date()
        except Exception:  # noqa: BLE001
            continue
    return None


def dias_na_fila(p: dict, hoje_iso: str):
    """Dias desde a entrada (`data_da_pista`), ou None sem data legível. Função pura."""
    d = data_da_pista(p)
    return None if d is None else (dt.date.fromisoformat(hoje_iso) - d).days


def _sem_acento(s: str) -> str:
    """Minúsculas e sem acento, para casar sinal com texto. Função pura."""
    import unicodedata
    bruto = unicodedata.normalize("NFKD", str(s or "").lower())
    return "".join(c for c in bruto if not unicodedata.combining(c))


def classificar_tipo(pista: dict) -> str:
    """plano | estrutura | decreto | outro, pelos sinais do título e do trecho. Função pura.

    Na dúvida devolve `outro`, e `outro` é recusado com motivo — o classificador que não sabe não
    classifica (regra editorial permanente). Chutar `plano` encheria a fila com o que a busca
    devolveu por acaso, que é exatamente o que produziu as 8.681 de 03/10.
    """
    p = pista or {}
    # `tipo` já declarado pelo coletor é respeitado: ele sabe mais do que o texto.
    declarado = str(p.get("tipo") or "").strip().lower()
    if declarado in ("plano", "estrutura", "decreto", "outro"):
        return declarado
    texto = _sem_acento(" ".join(str(p.get(c) or "") for c in ("titulo", "trecho", "url_final",
                                                               "url", "assunto")))
    for sinal in SINAIS_DE_DECRETO:
        if _sem_acento(sinal) in texto:
            return "decreto"
    for sinal in SINAIS_DE_PLANO:
        if _sem_acento(sinal) in texto:
            return "plano"
    for sinal in SINAIS_DE_ESTRUTURA:
        if _sem_acento(sinal) in texto:
            return "estrutura"
    return "outro"


def resolver_url_final(pista: dict) -> str:
    """O endereço do veículo, já resolvido — ou "" quando só há redirecionador. Função pura.

    Não busca na rede: resolver redirecionador de verdade é trabalho do coletor, que tem a resposta
    HTTP em mão. Aqui só se aproveita o que já veio (`url_final`, ou `url` quando ela não é
    redirecionador) e se recusa o resto com motivo.
    """
    from buscador2 import eh_redirecionador
    from verificar_pista_imprensa import url_dentro_do_segmento
    p = pista or {}
    for campo in ("url_final", "url_veiculo", "url"):
        url = str(p.get(campo) or "").strip()
        if not url:
            continue
        if eh_redirecionador(url):
            url = url_dentro_do_segmento(url) or ""   # formato antigo do Google News: sem rede
            if not url or eh_redirecionador(url):
                continue
        return url
    return ""


def resolver_alvo(pista: dict) -> str:
    """Código IBGE do município, ou sigla da UF. Função pura.

    IBGE antes de UF: a UF é o alvo mais grosso que o esquema aceita, e usá-la quando o município é
    conhecido faria a pista do município virar pista do estado.
    """
    p = pista or {}
    for campo in ("alvo", "ibge", "codigo_ibge", "municipio_ibge"):
        v = str(p.get(campo) or "").strip()
        if v and v.isdigit() and len(v) == 7:
            return v
    for campo in ("alvo", "uf", "sigla_uf"):
        v = str(p.get(campo) or "").strip().upper()
        if len(v) == 2 and v.isalpha():
            return v
    return ""


def resolver_nivel(pista: dict) -> str:
    """A | B | C. Função pura. Sem sinal, C — o nível mais baixo, nunca o mais alto."""
    p = pista or {}
    for campo in ("nivel", "nivel_confianca"):
        v = str(p.get(campo) or "").strip().upper()
        if v in ("A", "B", "C"):
            return v
    return "C"


def resolver_data(pista: dict) -> str:
    """A data do achado em AAAA-MM-DD. Função pura.

    Aceita dd/mm/aaaa, que é o formato que a maioria dos coletores grava, e AAAA-MM-DD, que é o do
    esquema. Data ilegível devolve "" e a pista é recusada: data errada no achado desalinha o corte
    editorial, e corte desalinhado é pior do que pista perdida.
    """
    p = pista or {}
    for campo in ("data", "data_achado", "registrado_em"):
        bruto = str(p.get(campo) or "").strip()
        if not bruto:
            continue
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", bruto[:10]) and len(bruto) >= 10:
            return bruto[:10]
        m = re.fullmatch(r"(\d{2})/(\d{2})/(\d{4})", bruto)
        if m:
            d, mes, a = m.groups()
            try:
                return dt.date(int(a), int(mes), int(d)).isoformat()
            except ValueError:
                continue
    return ""


def id_da_pista(p: dict) -> str:
    """O id estável da pista: sha1(ibge|url|trecho)[:10]. A única fórmula; quem precisa do id importa daqui.

    17/11/2026: a pista que já chega no esquema (`alvo`, `url_final`, sem `ibge` nem `url`) recebia o
    sha1 de "||" — o mesmo id para todas (51 na fila: a contribuição de Mesquita/RJ, os planos do painel
    do AM), e `chave_da_pista` as casava como uma só. Os campos do esquema entram onde os antigos faltam;
    o id de quem tem `ibge` e `url` não muda."""
    base = (f"{p.get('ibge') or p.get('alvo') or ''}|{p.get('url') or p.get('url_final') or ''}"
            f"|{(p.get('trecho') or '')[:500]}")
    return hashlib.sha1(base.encode("utf-8")).hexdigest()[:10]


def normalizar(pista: dict, origem: str = "") -> dict:
    """A pista no esquema de `schemas/pista.json`, preservando tudo o que o coletor pôs. Função pura.

    Nada do original se perde: os campos do coletor (`municipio`, `uf`, `trecho`, `sinais`, a
    verificação de fonte) continuam ali. O que esta função faz é **acrescentar** os seis campos que
    o esquema cobra, derivados do que já veio.
    """
    p = dict(pista or {})
    bruta = str(origem or p.get("origem") or p.get("rota") or "").strip()
    p["origem"] = ORIGEM_CANONICA.get(bruta, bruta)
    p["origem_do_coletor"] = bruta
    p.setdefault("id", id_da_pista(p))   # 30/10/2026: o id nasce na porta, não no juiz (31 pistas SC entraram sem)
    p["url_final"] = resolver_url_final(p)
    p["alvo"] = resolver_alvo(p)
    # 15/11/2026: documento em domínio oficial de um município é pista DESSE município, não de quem a busca
    # procurava. A porta recusava como "domínio de outro ente" (2.369 recusas, 1.694 PDFs oficiais).
    from municipio_do_dominio import municipio_de, precisa_corrigir, reatribuir
    dono = municipio_de(p["url_final"], camara=True)
    if precisa_corrigir(p, dono):
        p = reatribuir(p, dono, resolver_data(p) or "")
    p["nivel"] = resolver_nivel(p)
    # Data ilegível vira "" DE PROPÓSITO: manter o original deixaria passar "4 de outubro",
    # e `validar_pista` só recusa o campo vazio. Corte desalinhado é pior que pista perdida.
    p["data"] = resolver_data(p)
    p["tipo"] = classificar_tipo(p)
    from buscador2 import classe_da_pista
    classe, _ = classe_da_pista(p)
    p["entrada"] = classe or ("rota" if p["origem"] == "imprensa" else "")
    # 22/10/2026: o trecho de Diário Oficial traz CPF de terceiros (prefeito, servidor); a pista vai a
    # arquivo publicado. Minimização (LGPD art. 6º, III): redige-se na porta, como nas evidências.
    from coletores_base import redigir_dados_pessoais
    for campo in ("trecho", "titulo"):
        if isinstance(p.get(campo), str):
            p[campo] = redigir_dados_pessoais(p[campo])[0]
    return p


def motivo_de_recusa(pista: dict, existentes: list = None) -> str:
    """"" quando a pista pode entrar, ou o motivo da recusa. Função pura.

    Delega a `coletores_base.validar_pista`, que é onde a regra vive desde 03/10 — duplicar a regra
    aqui criaria duas verdades, que é o defeito que este módulo existe para fechar.
    """
    from coletores_base import validar_pista
    import buscador2
    if buscador2.rotulo_no_lugar_do_municipio(pista.get("municipio")):
        return (f"rótulo de setor no campo município ({pista.get('municipio')!r}): consulta "
                f"estadual vai por UF (B1)")
    if not pista.get("url_final") and buscador2.eh_redirecionador(pista.get("url")):
        return "redirecionamento não resolvido (B2): sem url_final, só o agregador"
    norm = buscador2.url_normalizada(pista.get("url_final"))
    if norm and norm in _indice_de_urls(existentes or []):
        return "repetida: mesma URL normalizada já na fila (B11)"
    ok, motivo = validar_pista(pista, existentes or [])
    if not ok:
        return motivo
    if not pista.get("entrada"):
        classe, por_que = buscador2.classe_da_pista(pista)
        if not classe:
            return f"fora da entrada do Buscador 2 (B3/B8): {por_que}"
    # 09/10/2026 (A1-13). O esquema declara nove origens válidas e NADA conferia isso na gravação.
    # Quatro origens cruas estavam na fila ativa, e a pista com origem fora do esquema fica
    # ilegível para quem lê a fila por origem — e invisível para o portão, que só sabe ler o que o
    # esquema nomeia. A recusa NOMEIA a origem: coletor novo que invente origem descobre no
    # primeiro lote, pelo motivo, em vez de descobrir meses depois numa contagem.
    # 09/10/2026 (A1-07): a regra da rede social em domínio alheio saiu em 26/10/2026 — o B3 acima a
    # contém (rede social também não é entrada: é canal de descoberta, nunca documento).
    origem = str(pista.get("origem") or "")
    if origem and origem not in origens_validas():
        return (f"origem '{origem}' não existe no esquema: use uma de "
                f"{', '.join(sorted(origens_validas()))} ou declare a nova em schemas/pista.json")
    return ""


_ORIGENS = None
_INDICE = {}


def _indice_de_urls(lista: list) -> set:
    """As URLs normalizadas da fila (B11), calculadas uma vez por lista e estendidas quando ela cresce:
    a fila tem 31 mil pistas, e normalizá-las a cada pista nova custaria minutos por rodada."""
    from buscador2 import url_normalizada
    guardada, n, vistos = _INDICE.get("fila", (None, 0, None))
    if guardada is not lista or n > len(lista):
        n, vistos = 0, set()
    for p in lista[n:]:
        u = url_normalizada(p.get("url_final") or p.get("url"))
        if u:
            vistos.add(u)
    _INDICE["fila"] = (lista, len(lista), vistos)   # a referência impede reúso do id da lista
    return vistos


def _entrar(normal: dict, hoje: str) -> None:
    """O que toda pista admitida recebe ao entrar: data de registro e status (rota ou fila)."""
    normal.setdefault("registrado_em", hoje)
    if normal.get("entrada") == "rota":
        normal["status"] = STATUS_ROTA
    else:
        normal.setdefault("status", STATUS_NA_FILA)


def _somar_repeticao(lista: list, normal: dict) -> None:
    """B11: a repetição soma contagem na pista que já está na fila, nunca outra pista."""
    from buscador2 import url_normalizada
    alvo = url_normalizada(normal.get("url_final"))
    for p in lista:
        if url_normalizada(p.get("url_final") or p.get("url")) == alvo:
            p["repeticoes"] = int(p.get("repeticoes") or 0) + 1
            return


def origens_validas() -> set:
    """As origens que `schemas/pista.json` declara. O esquema é a fonte; aqui só se lê."""
    global _ORIGENS
    if _ORIGENS is None:
        import json as _json
        import pathlib as _pathlib
        caminho = _pathlib.Path(__file__).resolve().parents[1] / "schemas" / "pista.json"
        try:
            _ORIGENS = set(_json.loads(caminho.read_text(encoding="utf-8"))["origens_validas"])
        except (OSError, ValueError, KeyError):
            return set(ORIGEM_CANONICA.values()) | {ORIGEM_DESCONHECIDA}
    return _ORIGENS


def _autoteste() -> int:
    falhas = []
    # O total era um literal e envelhecia calado: dizia cobrir mais casos do que
    # cobre, ou menos. Agora e contado.
    _casos_contados = []

    from _casos import ok_de
    ok = ok_de(falhas, _casos_contados)

    # ---- fixtures: as formas reais que os coletores gravam hoje ----
    REDE = {"municipio": "Bonito", "uf": "MS", "origem": "rede_social_oficial",
            "url": "https://bonito.ms.gov.br/noticia/plano-de-contingencia",
            "titulo": "Prefeitura apresenta Plano de Contingência para a estiagem",
            "trecho": "O documento foi assinado nesta segunda", "data": "04/10/2026",
            "ibge": "5002209"}
    BUSCA = {"municipio": "Tocantínia", "uf": "TO", "ibge": "1721109", "origem": "busca_web",
             "data": "04/10/2026", "url": "https://x.to.gov.br/plano-municipal",
             "titulo": "Plano municipal de contingência", "nivel_confianca": "B"}

    n = normalizar(REDE)
    ok("a origem do coletor vira a origem canônica do esquema", n["origem"] == "rede_social")
    ok("a origem do coletor fica registrada", n["origem_do_coletor"] == "rede_social_oficial")
    ok("a origem do preprint (30/10) vira descoberta e a porta a aceita",
       normalizar(BUSCA, "preprint_30-10")["origem"] == "descoberta" and "descoberta" in origens_validas())
    ok("url_final sai da url quando ela não é redirecionador",
       n["url_final"] == REDE["url"])
    ok("o alvo sai do código IBGE", n["alvo"] == "5002209")
    ok("sem sinal de nível, o nível é C", n["nivel"] == "C")
    ok("nivel_confianca vira nivel", normalizar(BUSCA)["nivel"] == "B")
    ok("a data dd/mm/aaaa vira AAAA-MM-DD", n["data"] == "2026-10-04")
    ok("o tipo sai dos sinais do título", n["tipo"] == "plano")
    ok("nada do que o coletor pôs se perde", n["municipio"] == "Bonito" and n["uf"] == "MS")
    ok("CPF no trecho é redigido na porta",
       "[CPF REDIGIDO]" in normalizar(dict(REDE, trecho="Prefeito. CPF: 123.456.789-09. RG 1"))["trecho"]
       and "123.456" not in normalizar(dict(REDE, trecho="CPF 123.456.789-09"))["trecho"])
    ok("a fixture de rede social passa a valer no esquema", motivo_de_recusa(n) == "")
    ok("a fixture de busca web passa a valer no esquema",
       motivo_de_recusa(normalizar(BUSCA)) == "")

    # ---- classificação ----
    ok("decreto é reconhecido",
       classificar_tipo({"titulo": "Decreto declara situação de emergência"}) == "decreto")
    ok("decreto vence plano no mesmo texto",
       classificar_tipo({"titulo": "Decreto de emergência cita o plano de contingência"})
       == "decreto")
    ok("estrutura é reconhecida",
       classificar_tipo({"titulo": "Município cria a COMPDEC"}) == "estrutura")
    ok("sem sinal nenhum o tipo é 'outro' — o classificador que não sabe não classifica",
       classificar_tipo({"titulo": "Prefeitura inaugura creche"}) == "outro")
    ok("o tipo que o coletor declarou é respeitado",
       classificar_tipo({"tipo": "estrutura", "titulo": "Plano de contingência"}) == "estrutura")
    ok("o acento não muda a classificação",
       classificar_tipo({"titulo": "PLANO DE CONTINGÊNCIA"}) == "plano")

    # ---- recusas, cada uma com motivo ----
    ok("sem url_final recusa",
       "url_final" in motivo_de_recusa(normalizar(dict(REDE, url=None))))
    ok("redirecionador do Google News não serve de url_final",
       "url_final" in motivo_de_recusa(normalizar(
           dict(REDE, url="https://news.google.com/rss/articles/CBMi"))))
    ok("sem alvo recusa",
       "alvo" in motivo_de_recusa(normalizar(dict(REDE, ibge=None, uf=None))))
    ok("tipo 'outro' é recusado com motivo",
       "outro" in motivo_de_recusa(normalizar(
           dict(REDE, titulo="Prefeitura inaugura creche", trecho=""))))
    ok("pista de decreto não entra na fila de planos",
       "base oficial" in motivo_de_recusa(normalizar(
           dict(REDE, titulo="Decreto declara situação de emergência"))))
    ok("data ilegível recusa",
       "data" in motivo_de_recusa(normalizar(
           {k: v for k, v in dict(REDE, data="4 de outubro").items()
            if k != "registrado_em"})))
    ok("repetida recusa", "repetida" in motivo_de_recusa(n, [n]))
    # URLs distintas: com a mesma, a recusa que chega primeiro é a de repetida, não a do teto.
    cheias = [dict(n, url_final=f"https://bonito.ms.gov.br/n/{i}", nivel="A") for i in range(5)]
    ok("acima do teto recusa", "teto" in motivo_de_recusa(n, cheias))
    # 09/10/2026 (A1-18): o teto vale por CLASSE de domínio. Cinco notícias de portal não barram
    # mais o documento no domínio da prefeitura, que é a prova forte deste índice.
    from coletores_base import classe_de_dominio
    ok("domínio de ente é classe oficial",
       classe_de_dominio("https://taio.sc.gov.br/a.pdf") == "oficial")
    ok("portal de notícia é classe outros",
       classe_de_dominio("https://g1.globo.com/x") == "outros")
    cheias_alheias = [dict(n, url_final=f"https://portal.exemplo.com/n/{i}", nivel="A")
                      for i in range(5)]
    ok("cinco pistas em domínio alheio não barram a do domínio oficial",
       motivo_de_recusa(dict(n, url_final="https://bonito.ms.gov.br/plano.pdf",
                             url="https://bonito.ms.gov.br/plano.pdf"), cheias_alheias) == "")
    cheias_oficiais = [dict(n, url_final=f"https://bonito.ms.gov.br/n/{i}", nivel="A")
                       for i in range(5)]
    ok("cinco pistas no domínio oficial ainda barram a sexta oficial",
       "teto" in motivo_de_recusa(dict(n, url_final="https://bonito.ms.gov.br/plano.pdf",
                                       url="https://bonito.ms.gov.br/plano.pdf"),
                                  cheias_oficiais))
    recusadas = [dict(x, status="pista — recusada pelo juiz: citacao_incompleta") for x in cheias_oficiais]
    ok("pista que o juiz já recusou não ocupa vaga do teto (Mesquita/RJ, 15/11/2026)",
       motivo_de_recusa(dict(n, url_final="https://bonito.ms.gov.br/plano.pdf",
                             url="https://bonito.ms.gov.br/plano.pdf"), recusadas) == "")
    ok("indicação de leitor não disputa vaga do teto",
       motivo_de_recusa(dict(n, origem="contribuicao", url_final="https://bonito.ms.gov.br/plano.pdf",
                             url="https://bonito.ms.gov.br/plano.pdf"), cheias_oficiais) == "")
    ok("reposição: PDF em domínio oficial barrado por teto (por endereço e alvo) ou por ser de outro município (por endereço)",
       [x["url_final"] for x in barradas_por_engano([
           {"url": "https://a.rj.gov.br/p.pdf", "alvo": "1", "tipo": "plano", "rejeitada_em": "2026-10-21",
            "origem": "busca_web", "motivo": "acima do teto de 5 pistas abertas para o alvo, o assunto e o dominio oficial, e nao"},
           {"url": "https://a.rj.gov.br/p.pdf", "alvo": "1", "motivo": "acima do teto ... dominio oficial"},
           {"url": "https://a.rj.gov.br/noticia/", "alvo": "1", "motivo": "acima do teto ... dominio oficial"},
           {"url": "https://g1.com/p.pdf", "alvo": "1", "motivo": "acima do teto ... dominio outros"},
           {"url": "https://b.rj.gov.br/q.pdf", "alvo": "2", "motivo": "tipo 'outro' nao entra na fila"},
           {"url": "https://c.rj.gov.br/r.pdf", "alvo": "3", "motivo": "fora da entrada do Buscador 2 (B3/B8): domínio de outro ente (C/RJ: c.rj.gov.br)"},
           {"url": "https://c.rj.gov.br/r.pdf", "alvo": "4", "motivo": "fora da entrada do Buscador 2 (B3/B8): domínio de outra UF (RJ: c.rj.gov.br)"}])]
       == ["https://a.rj.gov.br/p.pdf", "https://c.rj.gov.br/r.pdf"])
    ok("o motivo do teto diz de que domínio se fala",
       "oficial" in motivo_de_recusa(dict(n, url_final="https://bonito.ms.gov.br/plano.pdf",
                                          url="https://bonito.ms.gov.br/plano.pdf"),
                                     cheias_oficiais))
    ok("a UF serve de alvo quando o município não é conhecido",
       normalizar(dict(REDE, ibge=None))["alvo"] == "MS")

    # ---- a chave da pista ----
    ok("a chave usa o id quando ele existe", chave_da_pista({"id": "a1"}) == "id:a1")
    ok("a porta dá o id estável à pista que chega sem ele e preserva o que veio",
       normalizar({"ibge": "4217303", "url": "https://x.gov.br/a", "trecho": "t"}, "busca_web")["id"] == id_da_pista(
           {"ibge": "4217303", "url": "https://x.gov.br/a", "trecho": "t"})
       and normalizar({"id": "a1", "url": "u"}, "busca_web")["id"] == "a1")
    ok("pista no esquema (alvo, url_final) ganha id próprio, não o de \"||\"",
       len({normalizar({"alvo": a, "url_final": u, "tipo": "plano"}, "descoberta")["id"]
            for a, u in (("1300201", "https://x.am.gov.br/1.pdf"), ("1300607", "https://x.am.gov.br/2.pdf"))}) == 2
       and id_da_pista({"alvo": "1", "url_final": "u"}) == id_da_pista({"ibge": "1", "url": "u"}))
    ok("sem id, a chave é url_final + alvo",
       chave_da_pista({"url_final": "https://x/1", "alvo": "9"}) == "url:https://x/1|9")
    ok("sem id, a url crua serve de chave",
       chave_da_pista({"url": "https://x/1", "ibge": "9"}) == "url:https://x/1|9")
    ok("pistas iguais têm a mesma chave",
       chave_da_pista(dict(n)) == chave_da_pista(dict(n)))

    # ---- gravar_lote e sincronizar, com disco de mentira ----
    import tempfile, json as _json
    import coletores_base as cb
    with tempfile.TemporaryDirectory() as t:
        falso = {}

        def ler_falso(nome, padrao=None):
            return _json.loads(_json.dumps(falso.get(nome))) if nome in falso else padrao

        def gravar_falso(nome, obj, compacto=False):
            falso[nome] = _json.loads(_json.dumps(obj))

        real_ler, real_gravar = cb.ler, cb.gravar
        cb.ler, cb.gravar = ler_falso, gravar_falso
        try:
            b = gravar_lote([REDE, BUSCA], origem="")
            ok("gravar_lote grava as duas boas", b["gravadas"] == 2)
            ok("gravar_lote não recusa o que é válido", b["recusadas"] == 0)
            ok("a fila no disco tem as duas", len(falso[FILA_PADRAO]["pistas"]) == 2)
            ok("a pista gravada está no esquema",
               all(p.get("url_final") and p.get("tipo") and p.get("alvo") and p.get("nivel")
                   for p in falso[FILA_PADRAO]["pistas"]))

            b2 = gravar_lote([REDE], origem="")
            ok("gravar_lote não duplica: a repetida incrementa repeticoes",
               b2["gravadas"] == 0 and len(falso[FILA_PADRAO]["pistas"]) == 2)
            ok("o contador de repetições subiu",
               any(p.get("repeticoes") == 1 for p in falso[FILA_PADRAO]["pistas"]))

            ruim_sem_alvo = dict(REDE, url="https://y.ms.gov.br/z", ibge=None, uf=None)
            b3 = gravar_lote([ruim_sem_alvo], origem="rede_social_oficial")
            ok("gravar_lote recusa a pista sem alvo", b3["gravadas"] == 0 and b3["recusadas"] == 1)
            ok("a recusa fica registrada com origem e motivo",
               falso[ARQUIVO_DE_REJEITADAS]["rejeitadas"][0]["origem"] == "rede_social_oficial"
               and "alvo" in falso[ARQUIVO_DE_REJEITADAS]["rejeitadas"][0]["motivo"])
            ok("as rejeitadas trazem o total", falso[ARQUIVO_DE_REJEITADAS]["total"] == 1)

            # sincronizar: salvamento parcial de varredura longa
            memoria = {"pistas": list(falso[FILA_PADRAO]["pistas"])}
            memoria["pistas"].append(dict(REDE, url="https://w.ms.gov.br/plano-municipal",
                                          id="novo1"))
            s1 = sincronizar(FILA_PADRAO, memoria, origem="diarios_municipais")
            ok("sincronizar acrescenta só o que é novo",
               s1["gravadas"] == 1 and s1["mescladas"] == 2)
            ok("sincronizar é idempotente: a segunda passada não grava nada",
               sincronizar(FILA_PADRAO, memoria, origem="diarios_municipais")["gravadas"] == 0)
            ok("sincronizar não perde o que está só no disco",
               len(falso[FILA_PADRAO]["pistas"]) == 3)
            ok("sincronizar mescla o estado que a memória tocou",
               (memoria["pistas"][0].__setitem__("triagem", "automatica"),
                sincronizar(FILA_PADRAO, memoria),
                falso[FILA_PADRAO]["pistas"][0].get("triagem") == "automatica")[2])
            ok("sincronizar deixa a memória igual ao disco",
               memoria["pistas"] is falso[FILA_PADRAO]["pistas"]
               or len(memoria["pistas"]) == len(falso[FILA_PADRAO]["pistas"]))
            falso[FILA_PADRAO]["pistas"][:] = [dict(REDE, id="mesmo", alvo="C/AC"), dict(REDE, id="mesmo", alvo="C/AM")]
            toc = {"pistas": [dict(p, buscador2_em="2026-11-02") for p in falso[FILA_PADRAO]["pistas"]]}
            sincronizar(FILA_PADRAO, toc)
            ok("sincronizar atualiza cada pista de mesmo id e alvos diferentes",
               all(p.get("buscador2_em") for p in falso[FILA_PADRAO]["pistas"]) and len(falso[FILA_PADRAO]["pistas"]) == 2)
            ok("sincronizar em fila vazia não quebra",
               sincronizar("pistas_vazia.json", {"pistas": []})["gravadas"] == 0)
        finally:
            cb.ler, cb.gravar = real_ler, real_gravar

    # ---- travas estruturais ----
    import dis
    puras = ("classificar_tipo", "resolver_url_final", "resolver_alvo", "resolver_nivel",
             "resolver_data", "normalizar", "motivo_de_recusa", "_sem_acento")
    nomes = set()
    for nome_obj in puras:
        codigo = getattr(globals()[nome_obj], "__code__", None)
        if codigo is not None:
            nomes |= {i.argval for i in dis.get_instructions(codigo) if isinstance(i.argval, str)}
    # 09/10/2026 (A1-07, A1-13): a porta confere a ORIGEM e, na rede social, o DOMÍNIO.
    _rede = {"municipio": "Taió", "uf": "SC", "tipo": "plano", "nivel": "A",
             "data": "2026-10-09", "alvo": "Taió/SC", "origem": "rede_social"}
    ok("rede social em domínio alheio é recusada, com o host no motivo",
       "reddit.com" in motivo_de_recusa(dict(_rede, url="https://www.reddit.com/r/x",
                                             url_final="https://www.reddit.com/r/x")))
    ok("rede social não é entrada (B3): canal de descoberta, nunca documento",
       "B3" in motivo_de_recusa(dict(_rede, url="https://www.instagram.com/p/abc",
                                     url_final="https://www.instagram.com/p/abc")))
    ok("B1: rótulo de setor no campo município é recusado",
       "B1" in motivo_de_recusa(normalizar(dict(REDE, municipio="defesa_civil"))))
    ok("B11: a mesma URL com www e utm é repetida, para qualquer alvo",
       "B11" in motivo_de_recusa(normalizar(dict(REDE, ibge="5002209",
           url="http://www.bonito.ms.gov.br/noticia/plano-de-contingencia/?utm_source=x")), [n]))
    ok("B3: domínio de empresa cai na porta com o motivo do Buscador 2",
       "cristalconsult" in motivo_de_recusa(normalizar(dict(BUSCA,
           url="https://www.cristalconsult.com.br/plano-municipal.pdf"))))
    _not = normalizar(dict(REDE, origem="imprensa_regional", url="https://jornal.com.br/plano"))
    ok("notícia de veículo não oficial entra como rota, não vai ao juiz",
       _not["entrada"] == "rota" and motivo_de_recusa(_not) == "")
    ok("rede social em domínio oficial passa",
       motivo_de_recusa(dict(_rede, url="https://taio.sc.gov.br/post",
                             url_final="https://taio.sc.gov.br/post")) == "")
    ok("domínio alheio em OUTRA origem não é assunto desta regra",
       "domínio alheio" not in motivo_de_recusa(
           dict(_rede, origem="imprensa", url="https://www.reddit.com/r/x",
                url_final="https://www.reddit.com/r/x")))
    ok("origem fora do esquema é recusada e nomeada",
       "origem_inventada" in motivo_de_recusa(
           dict(_rede, origem="origem_inventada", url="https://taio.sc.gov.br/a",
                url_final="https://taio.sc.gov.br/a")))
    ok("as origens válidas saem do esquema, não de literal",
       "desconhecida" in origens_validas() and len(origens_validas()) >= 9)
    ok("trava estrutural: as funções puras não escrevem",
       not ({"gravar", "gravar_em", "write_text", "write_bytes", "rejeitar"} & nomes))
    ok("trava estrutural: as funções puras não vão à rede",
       not ({"buscar", "urlopen", "buscar_searxng"} & nomes))

    print(("✗ AUTOTESTE: " + str(len(falhas)) + " falha(s)") if falhas
          else f"✓ AUTOTESTE OK — {len(_casos_contados)} casos, sem rede e sem escrita.")
    return 1 if falhas else 0


def rejeitar(pista: dict, origem: str, motivo: str, ler_fn=None, gravar_fn=None) -> None:
    """Registra a recusa em `data/pistas_rejeitadas.json`. ESCREVE.

    Recusa sem registro é dado perdido sem rastro: pela regra editoriall de ausência, o que não
    entrou tem de ficar contável, com origem e campo ausente, para que "a fila encolheu" se
    distinga de "o coletor parou de achar".
    """
    rejeitar_lote([(pista, origem, motivo)], ler_fn=ler_fn, gravar_fn=gravar_fn)


def rejeitar_lote(itens: list, ler_fn=None, gravar_fn=None) -> None:
    """[(pista, origem, motivo)] numa leitura e numa escrita (o arquivo passa de 7 MB). ESCREVE."""
    if not itens:
        return
    from coletores_base import ler as ler_base, gravar as gravar_base, hoje_editorial
    ler, gravar = (ler_fn or ler_base), (gravar_fn or gravar_base)
    doc = ler(ARQUIVO_DE_REJEITADAS) or {"rejeitadas": []}
    lista = doc.setdefault("rejeitadas", [])
    for pista, origem, motivo in itens:
        lista.append({
            "origem": origem, "origem_canonica": (pista or {}).get("origem"),
            "motivo": motivo,
            "url": str((pista or {}).get("url_final") or (pista or {}).get("url") or "")[:400],
            "alvo": (pista or {}).get("alvo"), "tipo": (pista or {}).get("tipo"),
            "municipio": (pista or {}).get("municipio"), "uf": (pista or {}).get("uf"),
            "rejeitada_em": hoje_editorial().isoformat(),
        })
    doc["atualizado_em"] = hoje_editorial().isoformat()
    doc["total"] = len(lista)
    gravar(ARQUIVO_DE_REJEITADAS, doc)


def gravar(pista: dict, origem: str = "", nome_da_fila: str = FILA_PADRAO) -> tuple:
    """A ÚNICA porta da fila de pistas. Devolve (gravada, motivo). ESCREVE.

    Nenhum coletor abre `data/pistas_*.json` para escrita: quem tenta é reprovado por
    `scripts/verificar_escritor_de_pista.py` no PR.
    """
    from coletores_base import ler, gravar as gravar_arquivo, hoje_editorial
    normal = normalizar(pista, origem)
    doc = ler(nome_da_fila) or {"pistas": []}
    lista = doc.get("pistas") if isinstance(doc.get("pistas"), list) else doc.setdefault("pistas", [])
    motivo = motivo_de_recusa(normal, lista)
    if motivo:
        if motivo.startswith("repetida"):
            _somar_repeticao(lista, normal)
            gravar_arquivo(nome_da_fila, doc)
        else:
            rejeitar(normal, origem or normal.get("origem_do_coletor") or "", motivo)
        return False, motivo
    _entrar(normal, hoje_editorial().isoformat())
    lista.append(normal)
    gravar_arquivo(nome_da_fila, doc)
    return True, ""


def gravar_lote(novas: list, origem: str = "", nome_da_fila: str = FILA_PADRAO,
                ler_fn=None, gravar_fn=None) -> dict:
    """Grava várias pistas numa leitura e numa escrita. Devolve {gravadas, recusadas, motivos}.

    Existe porque `data/pistas_imprensa.json` tem 25 MB: chamar `gravar()` por pista faria uma
    leitura e uma escrita do arquivo inteiro para cada achado — centenas de vezes por rodada. O
    coletor junta os achados da rodada e entrega aqui, e a validação é a mesma, pista por pista,
    inclusive a deduplicação contra o que a PRÓPRIA rodada acabou de acrescentar.
    """
    # `ler_fn`/`gravar_fn`: a mesma lição de isolamento descrita em `sincronizar`.
    from coletores_base import ler as ler_base, gravar as gravar_base, hoje_editorial
    ler = ler_fn or ler_base
    gravar_arquivo = gravar_fn or gravar_base
    doc = ler(nome_da_fila) or {"pistas": []}
    lista = doc.get("pistas") if isinstance(doc.get("pistas"), list) else doc.setdefault("pistas", [])
    hoje = hoje_editorial().isoformat()
    recusadas, motivos = [], {}
    gravadas = 0
    for bruta in novas or []:
        normal = normalizar(bruta, origem)
        motivo = motivo_de_recusa(normal, lista)
        if motivo:
            if motivo.startswith("repetida"):
                _somar_repeticao(lista, normal)
            else:
                recusadas.append((normal, motivo))
            motivos[motivo.split(":")[0]] = motivos.get(motivo.split(":")[0], 0) + 1
            continue
        _entrar(normal, hoje)
        lista.append(normal)
        gravadas += 1
    gravar_arquivo(nome_da_fila, doc)
    rejeitar_lote([(normal, origem or normal.get("origem_do_coletor") or "", motivo)
                   for normal, motivo in recusadas], ler_fn=ler_fn, gravar_fn=gravar_fn)
    return {"gravadas": gravadas, "recusadas": len(recusadas), "motivos": motivos}


def chave_da_pista(pista: dict) -> str:
    """A identidade da pista, para casar memória com disco. Função pura.

    `id` quando o coletor o calcula (a maioria calcula), senão url_final + alvo — que é a mesma
    chave da deduplicação do esquema.
    """
    p = pista or {}
    ident = str(p.get("id") or "").strip()
    if ident:
        return "id:" + ident
    url = str(p.get("url_final") or p.get("url") or "").strip()
    return "url:" + url + "|" + str(p.get("alvo") or p.get("ibge") or p.get("uf") or "")


def _chave_com_alvo(pista: dict) -> str:
    """`chave_da_pista` mais o alvo: o par que distingue duas pistas de mesma URL e alvos diferentes."""
    return chave_da_pista(pista) + "#" + str((pista or {}).get("alvo") or "")


def sincronizar(nome_da_fila: str, fila_em_memoria: dict, origem: str = "",
                ler_fn=None, gravar_fn=None) -> dict:
    """Leva ao disco a fila que o coletor montou em memória, pela porta. ESCREVE.

    Existe para os coletores que varrem por horas e fazem **salvamento parcial** — diários
    municipais e consorciados, Diário Oficial estadual, descoberta. Eles leem a fila, acrescentam
    ao longo da varredura e gravam várias vezes; chamar `gravar_lote` com "o que é novo" exigiria
    que cada um soubesse onde parou, e a conta errada perderia ou duplicaria trabalho.

    Aqui a conta é feita no único lugar: o que está em memória e não está no disco é **pista nova**
    e passa pela validação; o que está nos dois tem os campos da memória **mesclados** sobre o do
    disco (é como o estado de `seguimento`, `triagem` e contadores volta ao arquivo); o que está só
    no disco **fica** — outro elo pode tê-lo acrescentado em paralelo, e descartá-lo seria a perda
    silenciosa que o log append-only proíbe.

    `ler_fn`/`gravar_fn` existem por uma lição que este projeto já pagou (ver `carimbar_atos` em
    `coletores_base.py`): o autoteste do coletor troca o `ler` e o `gravar` DO PRÓPRIO MÓDULO por
    falsos, e um ajudante que chamasse `coletores_base.gravar` passaria por fora da troca e gravaria
    a fixture no arquivo real. Já aconteceu, e levou 907 atos a 1. Cada coletor passa o seu par —
    `ler_fn=ler, gravar_fn=gravar` — e a escrita volta a acontecer onde o teste a intercepta.

    Devolve {gravadas, recusadas, mescladas, motivos}.
    """
    from coletores_base import ler as ler_base, gravar as gravar_base, hoje_editorial
    ler = ler_fn or ler_base
    gravar_arquivo = gravar_fn or gravar_base
    em_disco = ler(nome_da_fila) or {"pistas": []}
    chave_lista = "pistas" if em_disco.get("pistas") is not None else (
        "itens" if em_disco.get("itens") is not None else "pistas")
    no_disco = em_disco.get(chave_lista)
    if not isinstance(no_disco, list):
        no_disco = []
        em_disco[chave_lista] = no_disco
    # A mesma URL vira uma pista por alvo (mesmo `id`, alvos diferentes): casar só pelo `id` juntava
    # todas numa e deixava as outras sem o estado que a memória tocou (599 links nunca saíam da fila).
    por_chave = {_chave_com_alvo(p): p for p in no_disco}

    da_memoria = (fila_em_memoria or {}).get("pistas")
    if not isinstance(da_memoria, list):
        da_memoria = (fila_em_memoria or {}).get("itens") or []

    hoje = hoje_editorial().isoformat()
    recusadas, motivos = [], {}
    gravadas = mescladas = 0
    for bruta in da_memoria:
        k = _chave_com_alvo(bruta)
        antiga = por_chave.get(k)
        if antiga is not None:
            # Mescla: a memória tem o estado mais novo dos campos que ela tocou. Nada se apaga —
            # campo que só existe no disco permanece.
            for campo, valor in (bruta or {}).items():
                if valor not in (None, "", [], {}):
                    antiga[campo] = valor
            mescladas += 1
            continue
        normal = normalizar(bruta, origem)
        motivo = motivo_de_recusa(normal, no_disco)
        if motivo:
            chave_motivo = motivo.split(":")[0]
            motivos[chave_motivo] = motivos.get(chave_motivo, 0) + 1
            if not motivo.startswith("repetida"):
                recusadas.append((normal, motivo))
            continue
        _entrar(normal, hoje)
        no_disco.append(normal)
        por_chave[k] = normal
        gravadas += 1
    gravar_arquivo(nome_da_fila, em_disco)
    rejeitar_lote([(normal, origem or normal.get("origem_do_coletor") or "", motivo)
                   for normal, motivo in recusadas], ler_fn=ler_fn, gravar_fn=gravar_fn)
    # A memória passa a refletir o disco, para que o próximo salvamento parcial da mesma rodada
    # não reapresente o que já entrou nem perca o que outro elo acrescentou.
    if isinstance((fila_em_memoria or {}).get("pistas"), list):
        fila_em_memoria["pistas"] = no_disco
    elif isinstance((fila_em_memoria or {}).get("itens"), list):
        fila_em_memoria["itens"] = no_disco
    return {"gravadas": gravadas, "recusadas": len(recusadas), "mescladas": mescladas,
            "motivos": motivos}


def barradas_por_engano(rejeitadas: list) -> list:
    """Os PDFs em domínio oficial que a porta barrou por regra já corrigida, um por endereço, como pista
    para voltar à porta. Função pura. 15/11/2026: o teto contava a recusada pelo juiz como aberta, e o
    documento em domínio de outro município era recusado em vez de ir para o dono do domínio."""
    vistos, fora = set(), []
    for r in rejeitadas or []:
        url, motivo = str(r.get("url") or ""), str(r.get("motivo"))
        teto = "acima do teto" in motivo and "dominio oficial" in motivo
        dono = "domínio de outro ente" in motivo or "domínio de outra UF" in motivo
        chave = (url, "" if dono else str(r.get("alvo") or ""))
        if (teto or dono) and url.lower().split("?")[0].endswith(".pdf") and chave not in vistos:
            vistos.add(chave)
            fora.append({"url_final": url, "tipo": r.get("tipo"), "alvo": r.get("alvo"), "nivel": "C",
                         "data": r.get("rejeitada_em"), "origem": r.get("origem_canonica") or r.get("origem")})
    return fora


def main() -> int:
    if "--autoteste" in sys.argv[1:]:
        return _autoteste()
    if "--repor-barradas" in sys.argv[1:]:
        from coletores_base import ler
        r = gravar_lote(barradas_por_engano((ler(ARQUIVO_DE_REJEITADAS) or {}).get("rejeitadas")))
        print(f"reposição das barradas: {r['gravadas']} gravada(s), {r['recusadas']} recusada(s) · {r['motivos']}")
        return 0
    print(__doc__.strip().splitlines()[1])
    return 0


if __name__ == "__main__":
    sys.exit(main())
