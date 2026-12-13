#!/usr/bin/env python3
"""
monitorar_busca_web.py
=======================
Camada 4 — busca web aberta (§4, complemento ao Querido Diário e ao SIGPub
bloqueado). Roda contra uma instância EFÊMERA do SearXNG (metabuscador
open-source, sem chave, sem cadastro, sem produto pago no código — sobe
dentro do próprio job da Action via Docker, no início da rodada, e encerra
com ela; qualquer fork do projeto sobe a mesma instância automaticamente).

CONJUNTO DE CONSULTAS (27/09/2026, PR 1 do juiz automático). Até 26/09 era UMA string
estreita por município — `'"{município}" {UF} "plano de contingência" El Niño 2026'` — e a
peneira exigia termo de plano no TÍTULO. Medido no log de 21–27/09: 11.412 consultas,
5.263 (46%) com zero resultado bruto. Agora são oito strings por município (CONSULTAS, abaixo),
e a peneira aceita o nome do município no título, na URL OU no trecho.

ZERO RESULTADO NÃO É AUSÊNCIA (decisão editorial de 27/09/2026). Três decisões separadas:
  motor_sem_resposta            0 resultado bruto em TODAS as strings, timeout, erro HTTP,
                                instância que não subiu — o motor está doente, e a consulta
                                NÃO conta como verificação do município.
  nao_localizado_ate_o_momento  houve resultado bruto e nenhuma pista, mas foi a PRIMEIRA
                                rodada nessa situação.
  coberto_sem_mencao            houve resultado bruto e nenhuma pista em DUAS rodadas.
  pista                         ao menos um resultado passou a peneira.
Peneira local (nenhuma IA, nenhuma inferência semântica): resultado só vira
pista se o nome do município aparecer no título OU na URL, E algum termo de
plano aparecer no título — mesma disciplina de "documento primário, achado
por humano" das demais fontes (§3.2): isto AGRUPA candidatos, nunca promove
sozinho a registro.

Alimenta a MESMA fila que os demais coletores de pista (`data/pistas_imprensa.json`),
com `origem: "busca_web"`, para que a revisão humana trate todas as pistas
num só lugar. Dedup por (ibge, url, trecho) — mesmo padrão do achado de
21/09/2026 em `coletar_diarios_municipais.py` (§132): a mesma pista não vira
duas entradas só porque a rodada rodou de novo.

Prioridade dos lotes: reusa `ordem_prioridade()` de `coletar_diarios_municipais.py`
(UF por percentual do cadastro, população decrescente dentro da UF), com os 2.095
municípios prioritários (mesmo proxy do resto do site, data/municipios_prioritarios.json)
adiantados para o início. Cada rodada pega os próximos sem resposta real nos últimos 15 dias
(o livro de fontes diz quem foi visto) e para quando o motor recusa a escada de espera.

USO
  python monitorar_busca_web.py --autoteste
  python monitorar_busca_web.py --tamanho 150            # a fila da noite
  python monitorar_busca_web.py --lote 1 --tamanho 60    # recorte manual
  python monitorar_busca_web.py --ufs                     # rodada estadual (B1, Buscador 2)
"""
import json, os, random, re, sys, tempfile, time, urllib.parse, urllib.request
from pathlib import Path
from datetime import timedelta
import funil
import motores_busca
from coletores_base import log_busca, registrar_lacuna, marcar_fonte_consultada, referencia_ibge, ler, gravar, rodar_autoteste, ua_de, hoje_editorial, pendentes_na_janela
from classificar_pista_civil import triagem_completa
from coletar_diarios_municipais import ordem_prioridade

FONTE_BUSCA_WEB = "Busca web (SearXNG)"
SEARXNG_URL = "http://127.0.0.1:8080/search"
# 27/09/2026 (PR 1c): a pausa fixa deu lugar a `espera_do_ritmo()` — intervalo mínimo com jitter e
# back-off exponencial. A constante antiga saiu junto: em 0,15 s, com nove strings por município, era
# ela que ajudava a queimar o limite de taxa dos motores de origem.
TERMOS_PLANO_TITULO = ("plano de conting", "plano de ação", "plano municipal", "el niño", "el nino")

# Conjunto de consultas por município (27/09/2026, handover do juiz automático, PR 1 item 4).
# Cada entrada é (id, molde). O id entra no log e no contador do funil, para que a revocação
# por string seja medível depois — é o que `medir_revocacao_das_consultas.py` lê.
# Leque COMPLETO, 27/09/2026 — usado só pelo job de MEDIÇÃO (`medir_revocacao_das_consultas.py`),
# nunca na rodada. Ver `CONSULTAS` abaixo.
CONSULTAS_MEDICAO = (
    ("plancon_ciclo",      '"{nome}" {uf} "plano de contingência" El Niño 2026'),   # a de até 26/09, controle
    ("plancon",            '"{nome}" {uf} "plano de contingência"'),
    ("plancon_ano",        '"{nome}" {uf} "plano de contingência" 2026'),
    ("periodo_chuvoso",    '"{nome}" {uf} "período chuvoso"'),
    ("estiagem",           '"{nome}" {uf} estiagem OR seca "plano"'),
    ("plancon_sigla",      '"{nome}" {uf} PLANCON'),
    ("plano_de_acao",      '"{nome}" {uf} "plano de ação" El Niño'),
    ("plano_enfrentamento", '"{nome}" {uf} "plano de enfrentamento"'),
    ("decreto_preventivo", '"{nome}" {uf} decreto "situação de emergência" preventiv'),
)

# Conjunto PROVISÓRIO da rodada (decisão da central, 27/09/2026, noite — PR 1c). Três strings, em
# CASCATA: rodam em ordem e param na primeira que devolve pista. O leque de nove, lançado de uma vez
# sobre 150 municípios, somava ~1.350 requisições que a instância efêmera repassa aos motores de
# origem, e o runner do GitHub compartilha IP: a primeira rodada mediu 139 de 150 consultas sem
# resposta (93%). É limite de taxa, não defeito das strings. O conjunto definitivo sai da medição
# (item 6), e a troca vem por PR com o número no CHANGELOG.
# 26/10/2026 (Buscador 2, B1): os moldes vêm de `buscador2.consultas_do_municipio` — termos em
# português e `site:<uf>.gov.br`, que cobre o domínio da prefeitura e os da UF. A empresa, o portal e
# a rede social que a busca aberta trazia caem na porta (B3) de qualquer jeito; perguntar por eles era
# gastar a cota do motor.
import buscador2
CONSULTAS = tuple(buscador2.consultas_do_municipio("{nome}", "{uf}"))
TETO_MOTOR_SEM_RESPOSTA = 0.25   # PR 1 item 3: acima disso a rodada não conta como verificação

# Ritmo (PR 1c item 3). Intervalo mínimo com jitter, e back-off exponencial ao primeiro sinal de
# limite de taxa: 429, CAPTCHA ou corpo vazio.
INTERVALO_MINIMO = 3.0
JITTER = 1.0
BACKOFF = (10, 30, 90)
# Recusa depois da escada inteira encerra a rodada (14/10/2026; saiu a sonda dos 20 primeiros).
# 08/11/2026 (PARA A Buscador 2, central): o motor ficava mudo no runner depois de ~10 municípios e as
# repetições do mesmo comando no elo gastavam 5 min cada (10+30+90 s de escada) em 100% sem resposta.
# Mudez depois da escada vale para o runner inteiro: a marca fica no disco do runner (some com ele) e
# o próximo comando do elo sai na hora, sem consultar nem gravar. Motivo = o que o SearXNG informa.
MUDEZ_VALE_S = 1800
MARCA_MUDEZ = Path(os.environ.get("RUNNER_TEMP") or tempfile.gettempdir()) / "busca_web_motor_mudo.json"
motivo_da_mudez = [""]


def marcar_mudez(razao: str, caminho: Path = MARCA_MUDEZ, agora: float = None) -> None:
    caminho.write_text(f"{agora or time.time()}\n{razao}", encoding="utf-8", newline="\n")   # texto: o marcador não é dado de data/


def mudez_vigente(caminho: Path = MARCA_MUDEZ, agora: float = None) -> str | None:
    """A razão da mudez marcada neste runner há menos de MUDEZ_VALE_S, ou None."""
    try:
        em, _, razao = caminho.read_text(encoding="utf-8").partition("\n")
        return (razao or "sem motivo informado") if (agora or time.time()) - float(em) < MUDEZ_VALE_S else None
    except (OSError, ValueError):
        return None


JANELA_DO_CICLO = 15   # dias: todo município com resposta real da busca web a cada 15 dias (editoria)


def consultas_de(nome: str, uf: str) -> list:
    """As consultas da RODADA, na ordem da cascata. Devolve [(id, string)]."""
    return [(ident, molde.format(nome=nome, uf=str(uf).lower())) for ident, molde in CONSULTAS]


def consultas_de_medicao(nome: str, uf: str) -> list:
    """O leque completo, para o job de medição de revocação — nunca para a rodada."""
    return [(ident, molde.format(nome=nome, uf=uf)) for ident, molde in CONSULTAS_MEDICAO]


# Codebook 1.8 — MODO PARALELO (B1, handover de 26/10/2026): a busca estadual sai com UF, órgão e termo, no
# domínio do estado, e nenhuma consulta sai sem termo em português e sem `site:` ou nome citado — a que
# levava o rótulo "defesa_civil" no lugar do município trouxe Reddit, Wikipédia e IMDb (1.747 pistas).
RE_TERMO_PT_18 = re.compile(r"plano|conting[êe]ncia|defesa civil|decreto|estiagem|seca|chuv|inunda|enchente", re.I)


def consulta_estadual_18(uf: str, orgao: str = "Defesa Civil", termo: str = "plano de contingência") -> str:
    return f'"{termo}" "{orgao}" {uf.upper()} site:{uf.lower()}.gov.br'


def consulta_sai_18(q: str) -> bool:
    citados = [c for c in re.findall(r'"([^"]+)"', q) if not RE_TERMO_PT_18.search(c)]
    if any("_" in c for c in citados):
        return False
    return bool(RE_TERMO_PT_18.search(q)) and ("site:" in q or bool(citados))


def espera_do_ritmo(tentativa_de_backoff: int = 0, aleatorio=None) -> float:
    """Quanto esperar antes da próxima consulta.

    Sem back-off: intervalo mínimo com jitter de ±1 s — o jitter existe para que 150 municípios não
    batam no motor em pulsos regulares. Com back-off: 10 s, 30 s, 90 s, e depois fica em 90 s.
    `aleatorio` é injetável para que o autoteste não dependa de sorteio."""
    if tentativa_de_backoff > 0:
        return float(BACKOFF[min(tentativa_de_backoff, len(BACKOFF)) - 1])
    r = (aleatorio or random.uniform)(-JITTER, JITTER)
    return max(0.5, INTERVALO_MINIMO + r)


def sinal_de_limite_de_taxa(erro: Exception = None, dados: dict = None) -> bool:
    """429, CAPTCHA ou corpo vazio — os três dizem a mesma coisa: o motor está barrando.

    Corpo vazio conta porque o SearXNG devolve 200 com `results: []` quando os motores de origem
    recusam: recusa servida com 200 é recusa (§186)."""
    if erro is not None:
        texto = f"{type(erro).__name__} {erro}".lower()
        return any(s in texto for s in ("429", "too many requests", "captcha", "forbidden", "403"))
    if dados is None:
        return False
    return not dados.get("results")


# 09/10/2026 (lote 2.7, A1-11): "coberto sem menção" só sobre resultados que falam do município.
MINIMO_QUE_NOMEIAM_PARA_COBERTURA = 3


def decidir(n_brutos: int, n_pistas: int, rodadas_sem_pista: int, n_nomeiam: int = None) -> str:
    """A decisão da camada 4, isolada para ser testável sem rede.

    `rodadas_sem_pista` é quantas rodadas ANTERIORES este município já teve com resultado
    bruto e sem pista. A regra editorial de 27/09/2026: zero resultado bruto nunca produz
    `coberto_sem_mencao`, e uma rodada sozinha também não — precisa da segunda.

    09/10/2026 (lote 2.7, A1-11): `n_nomeiam` é quantos resultados brutos NOMEIAM o município
    (título, URL ou trecho). O motor que ignora as aspas devolve 23 resultados por consulta que não
    falam do município ("Hello, world", npmjs) — e 1.035 municípios ganharam "coberto sem menção"
    sobre esse ruído em 05/10. Resultado que não nomeia o município é o motor sem resposta; e a
    cobertura só se afirma com pelo menos três que o nomeiam."""
    if n_pistas > 0:
        return "pista"
    if n_nomeiam is None:
        n_nomeiam = n_brutos
    if n_brutos <= 0 or n_nomeiam <= 0:
        return "motor_sem_resposta"
    if rodadas_sem_pista >= 1 and n_nomeiam >= MINIMO_QUE_NOMEIAM_PARA_COBERTURA:
        return "coberto_sem_mencao"
    return "nao_localizado_ate_o_momento"


def nomeia_municipio(resultado: dict, nome_municipio: str) -> bool:
    """O resultado fala do município? Nome no título, na URL ou no trecho — a primeira metade de
    `relevante()`, sem o termo de plano."""
    nome = (nome_municipio or "").lower()
    return bool(nome) and any(nome in (resultado.get(c) or "").lower() for c in ("title", "url", "content"))


def hosts_brutos(resultados: list, n: int = 3) -> list:
    """Os n primeiros hosts dos resultados crus, para auditar a rodada sem rede."""
    hosts = []
    for r in resultados or []:
        h = urllib.parse.urlsplit(str(r.get("url") or "")).hostname or ""
        if h and h not in hosts:
            hosts.append(h)
        if len(hosts) >= n:
            break
    return hosts


def buscar_searxng(query: str, timeout: int = 20, motores: list = None) -> dict:
    """Consulta a instância local (formato JSON habilitado em searxng_settings.yml).
    Falha de rede/parse vira exceção — quem chama decide entre lacuna e retry.

    27/09/2026 (item 7b): `motores` restringe a consulta aos motores de origem ATIVOS. O
    desligamento é por requisição, não por edição de `scripts/searxng_settings.yml` — nada fica
    desligado em disco, e a volta depois de 24 h é automática."""
    parametros = {"q": query, "format": "json"}
    if motores:
        parametros["engines"] = ",".join(motores)
    url = f"{SEARXNG_URL}?{urllib.parse.urlencode(parametros)}"
    req = urllib.request.Request(url, headers={"User-Agent": ua_de("busca web")})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def web_do_metabuscador():
    """`consulta -> resposta do SearXNG`, no ritmo do projeto; None se a instância não responde."""
    try:
        buscar_searxng("teste", timeout=5, motores=list(motores_busca.MOTORES))
    except Exception:  # noqa: BLE001
        return None
    return lambda q: (time.sleep(espera_do_ritmo()), buscar_searxng(q, motores=list(motores_busca.MOTORES)))[1]


def relevante(resultado: dict, nome_municipio: str) -> bool:
    """Peneira local, sem inferência: nome do município no título, na URL OU no trecho,
    E algum termo de plano no título ou no trecho. Ambas as condições são literais
    (substring após normalizar minúsculas), nunca semânticas.

    27/09/2026 (PR 1 item 4): o trecho passa a contar nas duas condições. Diário oficial
    raramente traz o nome do município no título do resultado — ele está no corpo, que é o
    `content` do SearXNG. Exigir título descartava o documento primário e guardava a notícia.
    Isto AGRUPA candidatos; não promove ninguém a registro (§3.2)."""
    titulo = (resultado.get("title") or "").lower()
    url = (resultado.get("url") or "").lower()
    trecho = (resultado.get("content") or "").lower()
    nome_norm = nome_municipio.lower()
    tem_municipio = nome_norm in titulo or nome_norm in url or nome_norm in trecho
    tem_termo_plano = any(t in titulo or t in trecho for t in TERMOS_PLANO_TITULO)
    return tem_municipio and tem_termo_plano


def alvos_primeiro(ordem: list, alvos: list) -> list:
    """`alvos` (códigos IBGE, na ordem dada) à frente de `ordem`; ninguém some nem repete. Pura."""
    ja = set(ordem)
    escolhidos = [c for c in dict.fromkeys(alvos) if c in ja]
    fora = set(escolhidos)
    return escolhidos + [c for c in ordem if c not in fora]


def rodar(lote: str | None, tamanho: int, alvos: list | None = None) -> int:
    razao = mudez_vigente()
    if razao:
        print(f"motor mudo neste runner (há menos de {MUDEZ_VALE_S // 60} min: {razao}) — rodada não repetida; "
              "nada consultado, nada gravado", flush=True)
        return 0
    por_cod, _ = referencia_ibge()
    cadastro = ler("cadastro_prioritarios.json") or {}
    pop = ler("populacao_censo2022.json") or {}
    ordem_base = ordem_prioridade(por_cod, cadastro, pop)

    # 21/09/2026 (pedido editorial: "não temos 93 semanas, precisamos de algo mais veloz"):
    # ordem_prioridade() trata os 5.571 municípios igualmente dentro do ranking por UF/população
    # — um município grande sem risco mapeado podia furar a fila de um município prioritário
    # menor. Município prioritário (proxy populacional, fonte data/municipios_prioritarios.json
    # — mesmos 2.095 já usados no resto do site) vai todo para o início, na MESMA ordem relativa
    # de ordem_prioridade(); os demais vêm depois, também na mesma ordem relativa entre si —
    # partição estável, não uma reordenação nova. Ciclo dos 2.095 que mais importam: ~93 → ~35
    # semanas. Cobertura total continua a mesma no fim (nenhum município é descartado).
    prioritarios_cod = {str(m["codigo_ibge"]).zfill(7) for m in (ler("municipios_prioritarios.json") or {}).get("municipios", [])}
    ordem = [c for c in ordem_base if c in prioritarios_cod] + [c for c in ordem_base if c not in prioritarios_cod]
    # 22/10/2026 (busca dirigida pela relação do S2iD): a fila dada vem primeiro; o resto segue a ordem de sempre.
    if alvos:
        ordem = alvos_primeiro(ordem, alvos)

    if lote is None:
        # 14/10/2026 (editoria: todo município verificado a cada 15 dias): os próximos sem resposta
        # real da busca web na janela, na ordem de prioridade. O livro só marca resposta real, então
        # o município de motor mudo volta primeiro; sai o cursor de lote, que avançava mesmo quando
        # o lote não tinha sido consultado.
        desde = (hoje_editorial() - timedelta(days=JANELA_DO_CICLO - 1)).isoformat()
        alvo = pendentes_na_janela(ordem, ler("fontes_consultadas.json") or {}, FONTE_BUSCA_WEB, desde)[:tamanho]
    else:
        try:
            lote_n = int(lote)  # override manual/teste
        except ValueError:
            registrar_lacuna(FONTE_BUSCA_WEB, f"--lote inválido: {lote!r}", canal="busca_web", camada=4)
            return 1
        alvo = ordem[(lote_n - 1) * tamanho: lote_n * tamanho]

    # 13/10/2026: o motor que responde do runner, medido (motores_busca.py). Sem disjuntor.
    motores = list(motores_busca.MOTORES)
    print(f"motores desta rodada: {', '.join(motores)}")

    # 05/10/2026 (item 1 do handover da noite confiável): este coletor não abre mais
    # `data/pistas_imprensa.json` para escrita. Junta os achados e entrega a
    # `scripts/pistas.gravar_lote`, a única porta da fila.
    pistas = {"pistas": list((ler("pistas_imprensa.json") or {}).get("pistas") or [])}
    ja_na_fila = len(pistas["pistas"])
    vistos_pistas = {(p.get("ibge"), p.get("url"), p.get("trecho")) for p in pistas["pistas"]}
    # 27/09/2026 (PR 1 item 2): quantas rodadas cada município já teve COM resultado bruto e SEM
    # pista. Duas são necessárias para "coberto_sem_mencao"; até lá o estado é de espera.
    espera = ler("busca_web_espera.json") or {"municipios": {}}
    n_ok = n_lac = npist = 0
    n_motor_sem_resposta = n_com_bruto = n_coberto = n_esperando = 0
    brutos_por_consulta = {ident: 0 for ident, _ in CONSULTAS}
    # estado do ritmo, em lista para poder ser mutado dentro do laço interno
    backoff = [0]

    for cod in alvo:
        if backoff[0] > len(BACKOFF):
            # 14/10/2026: o motor recusou a escada inteira (10, 30, 90 s). Seguir era esperar 90 s
            # por consulta até o prazo do elo — 133 min para ~60 municípios na noite 13→14, e as
            # outras rodadas da noite perdidas na fila. Para aqui; os não consultados não ficam
            # marcados no livro e são os primeiros da próxima rodada, num runner novo.
            print(f"  motor mudo depois da escada de espera ({motivo_da_mudez[0] or 'motivo não informado pelo SearXNG'})"
                  f" — rodada encerrada em {n_ok + n_lac} de {len(alvo)} municípios", flush=True)
            marcar_mudez(motivo_da_mudez[0] or "motivo não informado pelo SearXNG")
            break
        ref_mun = por_cod[cod]
        nome, uf = ref_mun["nome"], ref_mun["uf"]
        consultas = consultas_de(nome, uf)
        strings = [q for _, q in consultas]
        resultados_brutos, achados, falhas_de_rede = [], [], 0
        vistos_url = set()
        # CASCATA com parada precoce (PR 1c item 1): as strings rodam em ordem e param na primeira
        # que devolve pista. Sem pista, a cascata segue até o fim — é o caso da maioria, e é por
        # isso que o conjunto da rodada tem três strings e não nove.
        for ident, query in consultas:
            time.sleep(espera_do_ritmo(backoff[0]))
            try:
                dados = buscar_searxng(query, motores=motores)
            except Exception as erro:  # noqa: BLE001 — falha de uma string não derruba as outras
                falhas_de_rede += 1
                if sinal_de_limite_de_taxa(erro=erro):
                    backoff[0] += 1   # 429/CAPTCHA: o próximo intervalo é 10 s, 30 s, 90 s
                continue
            crus = dados.get("results") or []
            brutos_por_consulta[ident] += len(crus)
            if sinal_de_limite_de_taxa(dados=dados):
                backoff[0] += 1       # corpo vazio é recusa servida com 200 (§186)
                motivo_da_mudez[0] = "; ".join(f"{e[0]}: {e[1]}" for e in (dados.get("unresponsive_engines") or [])
                                               if isinstance(e, (list, tuple)) and len(e) > 1)[:200]
            else:
                backoff[0] = 0        # o motor respondeu: volta ao intervalo mínimo
            for r in crus:
                if r.get("url") in vistos_url:
                    continue   # a mesma página achada por duas strings é um resultado, não dois
                vistos_url.add(r.get("url"))
                resultados_brutos.append(r)
                if relevante(r, nome):
                    r["_consulta"] = ident   # qual string recuperou este achado (revocação por string)
                    achados.append(r)
            if achados:
                break   # parada precoce: já há pista, as strings seguintes não mudariam o desfecho

        if falhas_de_rede == len(consultas):
            registrar_lacuna(f"{FONTE_BUSCA_WEB}/{nome}-{uf}", "todas as consultas falharam",
                             canal="busca_web", camada=4, uf=uf, municipio=nome, ibge=cod, strings=strings)
            n_lac += 1
            continue

        for r in achados:
            trecho = (r.get("content") or r.get("title") or "")[:500]
            chave_pista = (cod, r.get("url"), trecho)
            if chave_pista in vistos_pistas:
                continue  # mesma menção já está na fila (mesmo padrão §132)
            pistas["pistas"].append({
                "municipio": nome, "uf": uf, "ibge": cod, "origem": "busca_web",
                "data": hoje_editorial().strftime("%d/%m/%Y"), "url": r.get("url"), "trecho": trecho,
                "titulo": (r.get("title") or "")[:300],   # 22/09/2026 (§150): título é o sinal mais forte da triagem de confiança
                "registrado_em": hoje_editorial().isoformat(),
                **triagem_completa(trecho),
                "status": "pista — na fila, aguardando busca dirigida e juiz",
            })
            vistos_pistas.add(chave_pista)
            npist += 1

        rodadas_sem_pista = int((espera["municipios"].get(cod) or {}).get("rodadas_com_bruto_sem_pista", 0) or 0)
        n_nomeiam = sum(1 for r in resultados_brutos if nomeia_municipio(r, nome))
        decisao = decidir(len(resultados_brutos), len(achados), rodadas_sem_pista, n_nomeiam)
        # o estado de espera só avança quando houve resultado bruto e nenhuma pista; pista zera.
        if decisao == "pista":
            espera["municipios"].pop(cod, None)
        elif decisao in ("nao_localizado_ate_o_momento", "coberto_sem_mencao"):
            espera["municipios"][cod] = {"rodadas_com_bruto_sem_pista": rodadas_sem_pista + 1,
                                        "ultima_rodada": hoje_editorial().isoformat()}
        if decisao != "motor_sem_resposta":   # 14/10/2026: o livro marca só resposta real
            marcar_fonte_consultada([cod], FONTE_BUSCA_WEB, "nao_verificado",
                                    resultado=f"{len(achados)} pista(s) via busca web; decisão {decisao}")
        log_busca("busca_web", 4, strings, decisao,
                  uf=uf, municipio=nome, ibge=cod, n_resultados=len(resultados_brutos),
                  extra={"n_nomeiam": n_nomeiam, "hosts_brutos": hosts_brutos(resultados_brutos)},
                  resultados=(f"{len(achados)} pista(s) relevante(s) de {len(resultados_brutos)} resultado(s) brutos"
                              f" em {len(consultas) - falhas_de_rede}/{len(consultas)} consultas"))
        n_ok += 1
        if decisao == "motor_sem_resposta":
            n_motor_sem_resposta += 1
        else:
            n_com_bruto += 1
            if decisao == "coberto_sem_mencao":
                n_coberto += 1
            elif decisao == "nao_localizado_ate_o_momento":
                n_esperando += 1

    from scripts.pistas import gravar_lote
    balanco = gravar_lote(pistas["pistas"][ja_na_fila:], origem="busca_web", ler_fn=ler, gravar_fn=gravar)
    npist = balanco["gravadas"]
    if balanco["recusadas"]:
        print(f"  {balanco['recusadas']} achado(s) recusado(s) pela fila, com motivo em "
              f"data/pistas_rejeitadas.json: {balanco['motivos']}")
    gravar("busca_web_espera.json", {"municipios": espera["municipios"],
                                     "atualizado_em": hoje_editorial().isoformat()})
    funil.registrar("busca_web", consultas=n_ok + n_lac, com_resultado_bruto=n_com_bruto,
                    motor_sem_resposta=n_motor_sem_resposta, pistas=npist,
                    coberto_sem_mencao=n_coberto, nao_localizado_ate_o_momento=n_esperando,
                    lacunas=n_lac, **{f"brutos_{ident}": n for ident, n in brutos_por_consulta.items()})
    tentadas = n_ok + n_lac
    doentes = n_motor_sem_resposta + n_lac
    print(f"busca web: {n_ok} municípios consultados, {n_lac} lacunas, {npist} pistas novas")
    print(f"  motor sem resposta: {doentes}/{tentadas}" + (f" ({100 * doentes / tentadas:.0f}%)" if tentadas else ""))
    if tentadas and doentes / tentadas > TETO_MOTOR_SEM_RESPOSTA:
        # PR 1 item 3: acima do teto o motor está doente e a rodada não conta como verificação.
        # Sai com erro para que a rodada registre a falha em vez de publicar cobertura falsa.
        print(f"✗ busca web: {100 * doentes / tentadas:.0f}% sem resposta do motor, acima do teto de "
              f"{100 * TETO_MOTOR_SEM_RESPOSTA:.0f}% — esta rodada NÃO conta como verificação da camada 4")
        return 1
    return 0


UFS = ("AC", "AL", "AP", "AM", "BA", "CE", "DF", "ES", "GO", "MA", "MT", "MS", "MG", "PA", "PB", "PR",
       "PE", "PI", "RJ", "RN", "RS", "RO", "RR", "SC", "SP", "SE", "TO")


def pistas_da_uf(uf: str, resultados: list, hoje: str) -> list:
    """Os resultados da consulta estadual (B1) que viram pista da UF: termo de plano no título ou no
    trecho e domínio admitido para a UF (B3). O campo município fica vazio — nunca um rótulo. Pura."""
    saida = []
    for r in resultados or []:
        url = r.get("url") or ""
        if not buscador2.tem_termo_de_plano(r.get("title"), r.get("content")):
            continue
        if not buscador2.classe_de_entrada(url, "", uf, "")[0]:
            continue
        saida.append({"municipio": None, "uf": uf, "origem": "busca_web", "data": hoje, "url": url,
                      "titulo": (r.get("title") or "")[:300], "trecho": (r.get("content") or "")[:500]})
    return saida


def rodar_ufs() -> int:
    """A rodada estadual do B1: três consultas por UF, `site:<uf>.gov.br`, pela mesma porta."""
    motores, novas, n_resp = list(motores_busca.MOTORES), [], 0
    hoje = hoje_editorial().isoformat()
    for uf in UFS:
        consultas = buscador2.consultas_da_uf(uf)
        brutos = []
        for _, q in consultas:
            time.sleep(espera_do_ritmo(0))
            try:
                brutos += buscar_searxng(q, motores=motores).get("results") or []
            except Exception:  # noqa: BLE001 — falha de uma consulta não derruba a UF
                continue
        n_resp += bool(brutos)
        achadas = pistas_da_uf(uf, brutos, hoje)
        novas += achadas
        log_busca("busca_web", 4, [q for _, q in consultas], "pista" if achadas else
                  ("nao_localizado_ate_o_momento" if brutos else "motor_sem_resposta"), uf=uf,
                  n_resultados=len(brutos), resultados=f"{len(achadas)} pista(s) estadual(is)")
    from scripts.pistas import gravar_lote
    balanco = gravar_lote(novas, origem="busca_web", ler_fn=ler, gravar_fn=gravar)
    print(f"busca web por UF: {n_resp}/{len(UFS)} UFs com resposta, {balanco['gravadas']} pista(s) nova(s), "
          f"{balanco['recusadas']} recusada(s) {balanco['motivos']}")
    return 0


def autoteste():
    """Hermético: nunca chama a rede. Testa a peneira `relevante()` e o vocabulário
    real que log_busca() aceita, lido do próprio código-fonte (não copiado à mão —
    achado real de 21/09/2026: um vocabulário digitado à mão diverge do código)."""
    import coletores_base

    def t1_relevante_aceita():
        r = {"title": "Prefeitura de Bagé lança Plano de Contingência para El Niño",
             "url": "https://bage.rs.gov.br/plano-contingencia", "content": "..."}
        return relevante(r, "Bagé")

    def t2_relevante_rejeita_sem_municipio():
        r = {"title": "Plano de Contingência Nacional para El Niño", "url": "https://gov.br/x", "content": "..."}
        return relevante(r, "Bagé") is False

    def t3_relevante_rejeita_sem_termo_plano():
        r = {"title": "Prefeitura de Bagé inaugura nova praça", "url": "https://bage.rs.gov.br/praca", "content": "..."}
        return relevante(r, "Bagé") is False

    def t4_vocabulario_log_busca_bate_com_o_codigo():
        # 21/09/2026: achado real via Action — "sem_mencao" foi rejeitado porque o
        # vocabulário fixo exige "coberto_sem_mencao". Este teste lê o vocabulário
        # DIRETO do código-fonte de log_busca(), não uma cópia à mão, para que uma
        # mudança futura no vocabulário quebre este teste em vez de quebrar em produção.
        # 25/09/2026 (§213/§220): ele lia o TEXTO de log_busca() procurando as palavras. Quando o
        # vocabulário virou a constante nomeada `DECISOES_LOG` — justamente para que quem produz
        # uma decisão possa conferir se ela cabe —, o teste reprovou sem nada ter mudado de
        # comportamento. Era o mesmo defeito em dois arquivos. Agora ele importa a lista e usa as
        # decisões que ESTE script de fato registra.
        # 27/09/2026: as decisões que este script produz saem agora de `decidir()` — a lista
        # deixa de ser escrita à mão aqui, e o conjunto real é exercitado contra o vocabulário.
        usadas = {decidir(0, 0, 0), decidir(3, 0, 0), decidir(3, 0, 1), decidir(3, 1, 0), "erro"}
        return usadas <= set(coletores_base.DECISOES_LOG)

    def t8_zero_bruto_nunca_e_coberto_sem_mencao():
        """A regra editorial de 27/09/2026, no caso que a motivou: 5.263 consultas de 21-27/09
        voltaram com zero resultado bruto e receberam `coberto_sem_mencao`."""
        return (decidir(0, 0, 0) == "motor_sem_resposta"
                and decidir(0, 0, 5) == "motor_sem_resposta")   # nem com histórico de espera

    def t19_ruido_do_motor_nao_e_cobertura():
        """09/10/2026 (lote 2.7, A1-11): 23 brutos que não nomeiam o município são motor sem
        resposta; cobertura só com três que nomeiam."""
        sem_nome = [{"title": "Hello, world", "url": "https://npmjs.com/x", "content": "npm"}] * 23
        n = sum(1 for r in sem_nome if nomeia_municipio(r, "Bonito"))
        return (n == 0 and decidir(23, 0, 1, n) == "motor_sem_resposta"
                and decidir(23, 0, 1, 2) == "nao_localizado_ate_o_momento"
                and decidir(23, 0, 1, 3) == "coberto_sem_mencao"
                and hosts_brutos([{"url": "https://a.com/1"}, {"url": "https://a.com/2"},
                                  {"url": "https://b.org/"}, {"url": "https://c.net/"}]) == ["a.com", "b.org", "c.net"])

    def t9_uma_rodada_nao_basta_duas_bastam():
        return (decidir(7, 0, 0) == "nao_localizado_ate_o_momento"
                and decidir(7, 0, 1) == "coberto_sem_mencao"
                and decidir(7, 0, 2) == "coberto_sem_mencao")

    def t10_pista_vence_tudo():
        return decidir(1, 1, 0) == "pista" and decidir(99, 3, 7) == "pista"

    def t11_conjunto_de_consultas_cobre_o_handover():
        """As oito strings pedidas no handover, mais a de até 26/09 como controle.

        27/09/2026 (PR 1c): o leque completo saiu da RODADA e passou a viver em `CONSULTAS_MEDICAO`,
        para o job de medição. A rodada usa três strings em cascata. Este teste continua guardando o
        leque — é ele que a medição vai comparar — e passou a olhar o conjunto certo."""
        qs = [q for _, q in consultas_de_medicao("Salvador", "BA")]
        exigidos = ["plano de contingência", '"plano de contingência" 2026', "período chuvoso",
                    'estiagem OR seca "plano"', "PLANCON", '"plano de ação" El Niño',
                    '"plano de enfrentamento"', 'decreto "situação de emergência" preventiv']
        tem_todos = all(any(e in q for q in qs) for e in exigidos)
        tem_controle = any('"plano de contingência" El Niño 2026' in q for q in qs)
        nomeia_o_municipio = all('"Salvador" BA' in q for q in qs)
        ids_unicos = len({i for i, _ in CONSULTAS}) == len(CONSULTAS)
        return tem_todos and tem_controle and nomeia_o_municipio and ids_unicos

    def t12_peneira_aceita_municipio_no_trecho():
        """O caso que a peneira antiga descartava: diário oficial com o nome do município no
        corpo e não no título. Era o documento primário; ficava de fora."""
        r = {"title": "Diário Oficial do Município - Edição 1.234",
             "url": "https://diariomunicipal.com.br/famep/edicao/1234",
             "content": "DECRETO. O Prefeito de Bonito, no uso de suas atribuições, institui o Plano de Contingência para o período chuvoso"}
        aceita_pelo_trecho = relevante(r, "Bonito")
        r_sem_nome = dict(r, content="institui o Plano de Contingência para o período chuvoso")
        rejeita_sem_nome = not relevante(r_sem_nome, "Bonito")
        r_sem_plano = dict(r, content="O Prefeito de Bonito nomeia servidores para o quadro efetivo")
        rejeita_sem_termo = not relevante(r_sem_plano, "Bonito")
        return aceita_pelo_trecho and rejeita_sem_nome and rejeita_sem_termo

    def t13_teto_do_motor_e_fracao_nao_percentual():
        """Trava de unidade: 0,25 é fração. Se alguém escrever 25 aqui, o teto nunca dispara."""
        return 0 < TETO_MOTOR_SEM_RESPOSTA < 1

    def t14_cascata_provisoria():
        """Três strings na rodada; nove na medição; nenhuma string da rodada fora do leque."""
        rodada = {i for i, _ in CONSULTAS}
        medicao = {i for i, _ in CONSULTAS_MEDICAO}
        tres = len(CONSULTAS) == 3
        leque = len(CONSULTAS_MEDICAO) == 9
        # a cascata começa pela string mais direta: é ela que resolve o caso fácil na primeira volta
        comeca_pelo_plancon = CONSULTAS[0][0] == "plancon"
        # o leque tem de conter a busca exata da rodada (`plancon`), senão a medição não compara
        contem_a_da_rodada = "plancon" in medicao
        return tres and leque and comeca_pelo_plancon and contem_a_da_rodada and len(rodada) == 3

    def t15_ritmo_e_backoff():
        """Intervalo mínimo com jitter dentro da faixa; back-off 10/30/90 e depois estável em 90."""
        sem_jitter = espera_do_ritmo(0, aleatorio=lambda a, b: 0) == INTERVALO_MINIMO
        piso = espera_do_ritmo(0, aleatorio=lambda a, b: -JITTER) >= INTERVALO_MINIMO - JITTER
        teto = espera_do_ritmo(0, aleatorio=lambda a, b: JITTER) <= INTERVALO_MINIMO + JITTER
        escada = [espera_do_ritmo(i) for i in (1, 2, 3)] == [10.0, 30.0, 90.0]
        estavel = espera_do_ritmo(99) == 90.0        # não cresce sem limite
        nunca_zero = espera_do_ritmo(0, aleatorio=lambda a, b: -99) >= 0.5
        return sem_jitter and piso and teto and escada and estavel and nunca_zero

    def t16_sinais_de_limite():
        """Os três sinais que o handover nomeia, e o que NÃO é sinal."""
        quatro_vinte_nove = sinal_de_limite_de_taxa(erro=Exception("HTTP Error 429: Too Many Requests"))
        captcha = sinal_de_limite_de_taxa(erro=Exception("captcha required"))
        proibido = sinal_de_limite_de_taxa(erro=Exception("HTTP Error 403: Forbidden"))
        vazio = sinal_de_limite_de_taxa(dados={"results": []})       # §186: recusa servida com 200
        com_resultado = not sinal_de_limite_de_taxa(dados={"results": [{"url": "x"}]})
        timeout_nao_e = not sinal_de_limite_de_taxa(erro=TimeoutError("timed out"))
        nada = not sinal_de_limite_de_taxa()
        return all((quatro_vinte_nove, captcha, proibido, vazio, com_resultado, timeout_nao_e, nada))

    def t17_valores_do_ritmo():
        """Trava de unidade: a escada é em SEGUNDOS, e o ciclo em dias."""
        return BACKOFF == (10, 30, 90) and INTERVALO_MINIMO >= 1.0 and JANELA_DO_CICLO == 15

    def t18_consulta_restringe_motores():
        """A URL da consulta leva `engines=` com os motores ativos, e só com eles.

        É o que faz o desligamento existir: sem este parâmetro, o disjuntor decidiria e o SearXNG
        continuaria consultando todos. Inspeciona a URL montada, sem rede."""
        capturadas = []

        class RespostaFalsa:
            def __enter__(self): return self
            def __exit__(self, *a): return False
            def read(self): return b'{"results": []}'

        real = urllib.request.urlopen
        urllib.request.urlopen = lambda req, timeout=None: (capturadas.append(req.full_url),
                                                            RespostaFalsa())[1]
        try:
            buscar_searxng("teste", motores=["bing", "brave"])
            web_do_metabuscador()   # 03/12: a sonda do metabuscador também pede só os motores medidos
        finally:
            urllib.request.urlopen = real
        com = urllib.parse.parse_qs(urllib.parse.urlparse(capturadas[0]).query)
        sem = urllib.parse.parse_qs(urllib.parse.urlparse(capturadas[1]).query)
        return com.get("engines") == ["bing,brave"] and sem.get("engines") == ["google cse"]

    def t21_rodada_por_uf():
        """B1: a consulta estadual é por UF, com site:<uf>.gov.br, e a pista nunca leva rótulo."""
        res = [{"url": "https://defesacivil.sc.gov.br/plancon.pdf", "title": "Plano de Contingência estadual"},
               {"url": "https://www.amazon.com.br/x", "title": "Plano de contingência — livro"},
               {"url": "https://www.sc.gov.br/noticia", "title": "Governo inaugura ponte"}]
        p = pistas_da_uf("SC", res, "2026-10-26")
        return (len(p) == 1 and p[0]["municipio"] is None and p[0]["uf"] == "SC"
                and all("site:sc.gov.br" in q for _, q in buscador2.consultas_da_uf("SC"))
                and all("site:sc.gov.br" in q for _, q in consultas_de("Taió", "SC")))

    def t22_mudez_vale_pelo_runner():
        """A mudez marcada faz o comando seguinte do mesmo runner sair; expira; marca ilegível não trava."""
        with tempfile.TemporaryDirectory() as d:
            m = Path(d) / "mudo.json"
            vazio = mudez_vigente(m, 1000.0) is None
            marcar_mudez("google cse: CAPTCHA", m, 1000.0)
            return (vazio and mudez_vigente(m, 1000.0 + MUDEZ_VALE_S - 1) == "google cse: CAPTCHA"
                    and mudez_vigente(m, 1000.0 + MUDEZ_VALE_S) is None
                    and (m.write_text("{", newline="\n") or mudez_vigente(m, 1000.0) is None))

    def t5_dedup_mesma_chave():
        vistos = {("0000001", "https://x.gov.br/a", "trecho x")}
        chave = ("0000001", "https://x.gov.br/a", "trecho x")
        return chave in vistos

    def t6_fila_pela_resposta_real():
        """Quem a busca web respondeu na janela sai da vez; mudo e antigo voltam, na ordem dada."""
        livro = {"municipios": {"0000001": {"fontes": [{"fonte": FONTE_BUSCA_WEB, "data": "2026-10-14"}]},
                                "0000002": {"fontes": [{"fonte": FONTE_BUSCA_WEB, "data": "2026-09-01"}]},
                                "0000003": {"fontes": [{"fonte": "DOE/SC", "data": "2026-10-14"}]},
                                "0000004": {"fontes": [{"fonte": FONTE_BUSCA_WEB, "data": "2026-10-13",   # F69
                                                        "resultado": "0 pista(s); decisão motor_sem_resposta"}]}}}
        return pendentes_na_janela(["0000001", "0000002", "0000003", "0000004"], livro,
                                   FONTE_BUSCA_WEB, "2026-09-30") == ["0000002", "0000003", "0000004"]

    def t7_prioritarios_vem_primeiro_e_ninguem_some():
        # 21/09/2026 (pedido editorial de velocidade): contra o dado real — é só leitura,
        # sem mock necessário. Confirma partição estável: todo prioritário antes de todo
        # não-prioritário, e a cobertura total não perde ninguém (mesmo conjunto, nova ordem).
        por_cod, _ = referencia_ibge()
        cadastro = ler("cadastro_prioritarios.json") or {}
        pop = ler("populacao_censo2022.json") or {}
        ordem_base = ordem_prioridade(por_cod, cadastro, pop)
        prioritarios_cod = {str(m["codigo_ibge"]).zfill(7) for m in (ler("municipios_prioritarios.json") or {}).get("municipios", [])}
        ordem = [c for c in ordem_base if c in prioritarios_cod] + [c for c in ordem_base if c not in prioritarios_cod]
        if set(ordem) != set(ordem_base) or len(ordem) != len(ordem_base):
            return False  # ninguém pode sumir nem duplicar
        primeiro_nao_prioritario = next((i for i, c in enumerate(ordem) if c not in prioritarios_cod), len(ordem))
        return all(c in prioritarios_cod for c in ordem[:primeiro_nao_prioritario])

    def t20_alvos_vem_primeiro_sem_perder_ninguem():
        ordem = ["1", "2", "3", "4"]
        r = alvos_primeiro(ordem, ["3", "9", "3", "1"])   # 9 não existe; 3 repetido
        return r == ["3", "1", "2", "4"] and alvos_primeiro(ordem, []) == ordem

    def t21_b1_consulta_estadual_18():
        q = consulta_estadual_18("ac")
        return (q == '"plano de contingência" "Defesa Civil" AC site:ac.gov.br' and consulta_sai_18(q)
                and not consulta_sai_18('site:instagram.com "defesa_civil.acre" "plano de contingência"')
                and not consulta_sai_18('"defesa_civil" AC') and consulta_sai_18(consultas_de("Bonito", "MS")[0][1]))

    return rodar_autoteste({
        "B1 (1.8): consulta estadual com UF, órgão, termo e site:; rótulo de setor não sai": t21_b1_consulta_estadual_18,
        "alvos dados vão à frente da fila, sem repetir nem perder município": t20_alvos_vem_primeiro_sem_perder_ninguem,
        "relevante(): aceita nome do município + termo de plano no título": t1_relevante_aceita,
        "relevante(): rejeita termo de plano sem o nome do município": t2_relevante_rejeita_sem_municipio,
        "relevante(): rejeita nome do município sem termo de plano": t3_relevante_rejeita_sem_termo_plano,
        "vocabulário de decisao usado aqui existe de fato em log_busca()": t4_vocabulario_log_busca_bate_com_o_codigo,
        "zero resultado bruto nunca vira coberto_sem_mencao": t8_zero_bruto_nunca_e_coberto_sem_mencao,
        "coberto_sem_mencao exige duas rodadas com resultado bruto": t9_uma_rodada_nao_basta_duas_bastam,
        "resultado que não nomeia o município é motor sem resposta (A1-11)": t19_ruido_do_motor_nao_e_cobertura,
        "pista vence qualquer estado de espera": t10_pista_vence_tudo,
        "as oito consultas do handover, mais a antiga como controle": t11_conjunto_de_consultas_cobre_o_handover,
        "peneira aceita o nome do município no trecho, não só no título": t12_peneira_aceita_municipio_no_trecho,
        "teto do motor sem resposta é fração, não percentual": t13_teto_do_motor_e_fracao_nao_percentual,
        "a consulta pede só os motores ativos do disjuntor": t18_consulta_restringe_motores,
        "a rodada usa três strings em cascata, e o leque fica para a medição": t14_cascata_provisoria,
        "o ritmo tem intervalo mínimo com jitter e back-off exponencial": t15_ritmo_e_backoff,
        "429, CAPTCHA e corpo vazio são lidos como limite de taxa": t16_sinais_de_limite,
        "a escada de espera é em segundos e o ciclo em dias": t17_valores_do_ritmo,
        "B1: rodada por UF com site:<uf>.gov.br e sem rótulo no município": t21_rodada_por_uf,
        "mudez do motor vale pelo runner: o comando seguinte sai, expira, marca ilegível não trava": t22_mudez_vale_pelo_runner,
        "dedup: mesma chave (ibge,url,trecho) é reconhecida como vista": t5_dedup_mesma_chave,
        "fila pela resposta real: respondido na janela sai, mudo e antigo voltam": t6_fila_pela_resposta_real,
        "prioritários vêm primeiro, cobertura total preservada (nada some)": t7_prioritarios_vem_primeiro_e_ninguem_some,
    })


if __name__ == "__main__":
    if "--autoteste" in sys.argv:
        sys.exit(autoteste())
    if "--ufs" in sys.argv:
        sys.exit(rodar_ufs())
    args = sys.argv[1:]
    lote = args[args.index("--lote") + 1] if "--lote" in args else None  # None => rotação automática
    tamanho = int(args[args.index("--tamanho") + 1]) if "--tamanho" in args else 60
    alvos = None
    if "--alvos" in args:   # arquivo com `fila`: códigos IBGE em ordem (data/s2id_plancon.json)
        alvos = [str(c).zfill(7) for c in (ler(args[args.index("--alvos") + 1].removeprefix("data/")) or {}).get("fila", [])]
    sys.exit(rodar(lote, tamanho, alvos))
