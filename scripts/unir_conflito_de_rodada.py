#!/usr/bin/env python3
"""Resolve o conflito de rebase da rodada de atualização — só onde a resolução é conhecida.

POR QUE ESTE ARQUIVO EXISTE (27/09/2026, §246)
==============================================
O passo de commit da rodada tenta `git rebase` seis vezes e desiste. Medido nas rodadas de
24 e 25/09: seis tentativas, seis conflitos idênticos, nestes arquivos —

    data/log_buscas.json  data/fontes_consultadas.json  data/pistas_imprensa.json
    data/pistas_revisao.json  docs/FILA_PISTAS.md  docs/MANIFEST_SHA256.txt

A causa estrutural: `data/log_buscas.json` tem 20,7 MB em UMA ÚNICA LINHA. Qualquer mudança
dos dois lados é conflito textual garantido, porque não existe linha para o git casar. E
`busca_web_cadencia.yml` commita esse arquivo a cada 2 horas, enquanto a rodada leva mais que
isso. O laço aborta e repete com o mesmo conteúdo: repetir só resolve *push recusado*, nunca
conflito.

O QUE ESTE SCRIPT RESOLVE, E O QUE ELE RECUSA
=============================================
Ele resolve DUAS classes, e recusa todo o resto. Recusar é o comportamento correto: arbitrar
uma mesclagem que ninguém decidiu é como se apagam evidências sem aviso. Em 23/09/2026 uma
união por CONTEÚDO produziu um log menor que cada um dos lados — quase 3.000 execuções
sumiram caladas. A regra do projeto nasceu daí: une-se pela BASE COMUM, nunca por conteúdo.

1. LOG QUE SÓ CRESCE (`data/log_buscas.json`, `data/historico_mudancas.json`)
   Formato: escalares no topo mais UMA lista que só recebe itens no fim.
   Resolução: `base + nossos_novos + deles_novos`, onde "novos" é o que vem depois dos
   `n` itens da base. Antes de unir, confere que os dois lados realmente COMEÇAM com a base
   item a item; se não começarem, o arquivo não se comportou como append-only nesta ocasião
   e o script RECUSA em vez de adivinhar. Depois de unir, confere que o total é maior ou
   igual a cada lado — a trava que faltava em 23/09.

2. ARQUIVO REGENERÁVEL (`docs/MANIFEST_SHA256.txt`, `docs/FILA_PISTAS.md`,
   `data/pistas_revisao.json`)
   São função de outros dados, não fonte. Casar linha a linha não faz sentido: resolve-se
   com a versão de cima (a `main`) e a cadeia canônica regenera depois. O script os NOMEIA na
   saída, em `REGENERAR=`, para que quem chamou saiba que precisa regenerar.

Tudo o mais é recusado com o nome do arquivo e o motivo. (As filas de pista e o livro de fontes,
recusados aqui até 05/10 e 15/10, unem-se hoje pela política dos seus produtores — ver abaixo.)

ESTÁGIOS DO GIT, E A ARMADILHA QUE NÃO SE APLICA AQUI
=====================================================
Num conflito, `git show :1:arquivo` é a BASE comum, `:2:` é "nosso" e `:3:` é "deles".
Durante um REBASE os dois últimos vêm invertidos em relação à intuição: "nosso" é o upstream
em que se está reaplicando, e "deles" é o commit da rodada sendo reaplicado. Para a classe 1
isso não importa — a união é simétrica. Para a classe 2 importa, e o script toma o `:2:`
justamente porque o derivado será regenerado de todo modo.

Uso:
    python3 scripts/unir_conflito_de_rodada.py            # resolve o que sabe, recusa o resto
    python3 scripts/unir_conflito_de_rodada.py --autoteste # prova, sem rede e sem tocar no repo

Saída: 0 se TODOS os caminhos em conflito foram resolvidos; 2 se algum foi recusado.
"""
import json
import os
import pathlib
import subprocess
import sys
import tempfile

RAIZ = pathlib.Path(__file__).resolve().parent.parent

# Chave da lista que só cresce, por arquivo. Só entra aqui o que a regra do projeto declara
# append-only — nada de inferir pelo formato, porque "tem uma lista" não é "só cresce".
LOGS_QUE_SO_CRESCEM = {
    "data/log_buscas.json": "execucoes",
    "data/historico_mudancas.json": "eventos",
    "data/saude_pipeline.json": "execucoes",
    "data/painel_da_noite.json": "noites",
    "data/pistas_rejeitadas.json": "rejeitadas",   # a mesma pista recusada de novo é outra linha
    "data/ponte_pedidos.json": "pedidos",
    "data/promocoes_automaticas.json": "decisoes",
    "data/saude_desfechos/coletores_painel.json": "tentativas",   # registrar_tentativa_coletor
}



def gravar_no_formato_do_produtor(caminho, doc) -> None:
    """Escreve a união pela mesma porta que os produtores (`coletores_base.gravar_em`).

    13/10/2026: a união gravava estes logs compactos e os produtores, indentados; cada commit da
    noite reescrevia o arquivo inteiro de um formato para o outro (`saude_pipeline.json`,
    `painel_da_noite.json`: 0 ↔ 5–7 mil linhas), inflando o histórico e os conflitos."""
    sys.path.insert(0, str(RAIZ))
    from coletores_base import gravar_em
    gravar_em(caminho, doc)

# JSONL que só cresce: uma linha por registro, união pela base comum nas LINHAS.
PREFIXOS_JSONL_QUE_SO_CRESCEM = ("data/log_buscas/",)

# CONTADORES que só sobem (`funil.registrar` soma): `base + (nosso − base) + (deles − base)`;
# lado menor que a base é decremento e se recusa.
PREFIXOS_CONTADORES_QUE_SO_CRESCEM = ("data/funil/",)

# Função de outros dados: a cadeia canônica (`scripts/verificar_derivados.sh`) os reescreve do zero,
# e o elo a roda depois do rebase. Resolve-se com a versão de cima. A lista é a MEDIDA, não a memória:
# `verificar_idempotencia_dos_derivados.py` reprova o PR quando a cadeia escreve, sob o que o elo
# commita, um arquivo que se refaz do zero e não está aqui.
REGENERAVEIS = (
    "docs/MANIFEST_SHA256.txt", "docs/FILA_PISTAS.md", "data/pistas_revisao.json",
    "data/blog/posts.json", "data/cadencia_publicacao.json", "data/citacao_incompleta.json",
    "data/cobertura_declarada_uf.json", "data/enquadramento_card.json",
    "data/financiamento/contadores_uf.json", "data/financiamento/semana.json", "data/imprensa/semana.json", "data/indice.json",
    "data/log_buscas_resumo.json", "data/monitor_saude.json", "data/municipios_card.json",
    "data/municipios_prioritarios.json", "data/paralelo_v32.json", "data/resposta/municipios.json",
    "data/resposta/municipios_decretados.json", "data/resposta/por_uf.json",
    "data/resposta/serie_semanal.json", "data/robustez_mc.json", "data/saude_desfechos/topo_saude.json", "data/snapshot_feed.json",
    "data/verificacao_municipal.json", "data/verificacao_resumo.json",
    "MARE_Indice_Documentacao.pdf", "METODOLOGIA.pdf",   # 07/11/2026: binários da cadeia (gerar_pdf_*.py)
    "indice-de-conteudo.html",   # 09/11/2026: gerado do catálogo (gerar_indice_de_conteudo.py); dois PRs de texto conflitavam nele
    "CODEMAP.md",                # 25/11/2026: o publicador o regenera depois de cada merge (selo, D3)
    "mudancas.html",             # 10/11/2026: gerado do CHANGELOG (gerar_mudancas.py, na cadeia); todo PR com entrada conflitava nele
)

# Arquivo que o próprio elo refaz inteiro a cada noite: vence o lado de cima.
REFEITOS_PELO_ELO = ("data/emergencias_estaduais.json",)

# RETRATO: refeito inteiro a cada coleta, vale o mais recente. POR_SECAO: regra da pista um nível
# acima (seção de um lado entra; dos dois, desce um nível; valor diferente recusa; carimbo: o mais recente).
RETRATOS = ("data/alertas/vigentes.json", "data/sinais_risco.json", "data/sinais_risco_consultas.json")
POR_SECAO = ("data/saude_sinais.json", "data/calendario/fontes_suspensas.json")
# Registro de observação (fonte suspensa): o detector o refaz inteiro a cada visita; vence o lado
# cuja observação é a mais recente em todos os carimbos, com o `hash` da página que ele viu.
OBSERVACAO = ("ultima_deteccao", "reavaliada_em")


def _mais_recente(n, d):
    """Lado cuja observação domina em todos os carimbos de OBSERVACAO; None se nenhum domina."""
    if not all(isinstance(x, dict) and "ultima_deteccao" in x for x in (n, d)):
        return None
    c = lambda x: [str(x.get(k) or "") for k in OBSERVACAO]
    ganha = [x for x, y in ((n, d), (d, n)) if all(a >= b for a, b in zip(c(x), c(y)))]
    return ganha[0] if len(ganha) == 1 else None


def unir_secoes(base, nosso, deles, _nivel: int = 0):
    """União de três vias por chave, até dois níveis. Função pura; levanta `Recusa` no conflito real."""
    fora = {}
    for k in list(dict.fromkeys([*deles, *nosso])):
        b, n, d = (base or {}).get(k, _AUSENTE), nosso.get(k, _AUSENTE), deles.get(k, _AUSENTE)
        if n == d or d == b:
            v = n
        elif n == b:
            v = d
        elif k in CARIMBOS:
            v = max(str(n), str(d))
        elif _mais_recente(n, d) is not None:
            v = _mais_recente(n, d)
        elif isinstance(n, dict) and isinstance(d, dict) and _nivel < 2:
            v = unir_secoes(b if isinstance(b, dict) else {}, n, d, _nivel + 1)
        else:
            raise Recusa(f"`{k}` mudou dos dois lados para valores diferentes")
        if v is not _AUSENTE:
            fora[k] = v
    return fora


# Derivados fora da cadeia canônica (§273), com gerador próprio: regeram-se aqui da fonte já unida.
DERIVADOS_COM_GERADOR = {
    "docs/SAUDE_PIPELINE.md": ("data/saude_pipeline.json", ("scripts/gerar_saude_pipeline.py",)),
}

# §252: prefixos declarados derivados em `.claude/hooks/bloquear_derivados.py`; versão de cima,
# a cadeia regenera. Prefixo, não nome, porque o conjunto cresce com o dado.
PREFIXOS_REGENERAVEIS = ("dados-abertos/", "feeds/", "selos/")

# Filas de pista: a política de `scripts/pistas.py` aplicada ao rebase — pista nova entra, campos
# mesclam, pista de um lado só fica; o MESMO campo mudado para valores diferentes recusa.
FILAS_DE_PISTA = (
    "data/pistas_imprensa.json",
    "data/pistas_descobertas.json",
    "data/pistas_doe.json",
    "data/pistas_sinais.json",
    "data/pistas_imprensa_saude.json",
)
# Fila de saúde: a mesma URL por alvo, consulta e dia; a identidade é a linha inteira, e a repetição conta.
IDENTIDADE_PROPRIA = {"data/pistas_imprensa_saude.json": ("url", "alvo", "consulta", "registrado_em")}


# Decisão da central (25/10/2026, item 7): quando os dois lados mudaram o MESMO campo para valores
# diferentes, a regra é por campo, e nenhum campo é escolhido ao acaso.
#   juiz, status, proxima_tentativa_em  o veredito é uma unidade e vem de UM lado (`_lado_do_veredito`).
#   juiz_historico  união dos dois lados (nada se perde).
#   rejeitada_em    vence a data mais antiga (a primeira rejeição).
#   buscador2_em, busca_veiculo_em  vence a data mais nova: o seguidor regrava a data a cada passada,
#                   então o campo é a ÚLTIMA passada, e `restantes` só a reconhece se for a de hoje (A1, 24/11).
#   seguimento      vence a recusa da fonte; senão a data mais nova; no mesmo dia, a leitura que abriu (A1, 22/11).
#   repeticoes      contador (`pistas.gravar_lote` soma 1): base + (nosso − base) + (deles − base) (A1, 23/11).
#   julgamento_automatico  APLICADA vence ABSTENCAO; duas ABSTENCAO: a `data` mais nova, no mesmo dia a da
#                   `main`; o resto deixa a pista como na `main` e a união segue (D2, central, 23/11/2026).
#   busca_web_espera e cursor*  vence o lado da `main` (estado de fila, não registro).
# Campos derivados do arquivo (`caracteres`, `sha256`) são recalculados do arquivo, nunca escolhidos:
# nesta função não há o arquivo, então recusam e o resolvedor deixa o caso para a recalculagem.
_CAMPOS_DO_ARQUIVO = ("caracteres", "sha256")


# Campos da pista que são registro de tentativas: só crescem, e cada tentativa conta (mesmo idêntica).
CAMPOS_QUE_SO_CRESCEM = ("busca_dirigida", "juiz_tentativas")

# O veredito vem inteiro de um lado (28/11/2026, robo-registro#483: duas rodadas julgaram a mesma pista
# no mesmo dia). Veredito novo vence adiamento técnico; dois vereditos, o `julgado_em` mais recente; no
# mesmo dia, se os dois recusam, o da `main` (o outro vai para `juiz_historico`); com promoção, recusa;
# dois adiamentos, a `proxima_tentativa_em` mais tardia.
CAMPOS_DO_VEREDITO = ("juiz", "status", "proxima_tentativa_em")


def _lado_do_veredito(b: dict, nossa: dict, delas: dict, perdidos: list) -> dict:
    nj, dj, bj = nossa.get("juiz"), delas.get("juiz"), b.get("juiz")
    novo_n, novo_d = isinstance(nj, dict) and nj != bj, isinstance(dj, dict) and dj != bj
    if novo_n != novo_d:
        return nossa if novo_n else delas
    if not novo_n:
        return max((nossa, delas), key=lambda p: str(p.get("proxima_tentativa_em") or ""))
    n_em, d_em = str(nj.get("julgado_em") or ""), str(dj.get("julgado_em") or "")
    if n_em == d_em and nj != dj and (nj.get("promove") or dj.get("promove")):
        raise Recusa("veredito do juiz diferente nos dois lados com a mesma data de julgamento")
    vence, perde = (delas, nj) if d_em > n_em else (nossa, dj)
    if nj != dj:
        perdidos.append(perde)
    return vence


def _politica_do_campo(campo, nosso_v, deles_v, perdidos: list, base_v=None):
    """Valor vencedor do campo mudado nos dois lados. `perdidos` recebe o veredito que perdeu."""
    if campo in CAMPOS_QUE_SO_CRESCEM and isinstance(nosso_v, list) and isinstance(deles_v, list):
        return _multiconjunto(base_v if isinstance(base_v, list) else [], nosso_v, deles_v)
    if campo == "repeticoes" and all(type(v) is int for v in (nosso_v, deles_v, base_v or 0)):
        b = base_v or 0
        if min(nosso_v, deles_v) < b:
            raise Recusa(f"repeticoes desceu abaixo da base ({b}): não é acréscimo")
        return nosso_v + deles_v - b
    if campo == "juiz_historico" and isinstance(nosso_v, list) and isinstance(deles_v, list):
        return _unir_listas(nosso_v, deles_v)
    if campo == "rejeitada_em" and isinstance(nosso_v, str) and isinstance(deles_v, str):
        return min(nosso_v, deles_v)     # ISO: a menor data é a primeira rejeição
    if campo in ("buscador2_em", "busca_veiculo_em") and isinstance(nosso_v, str) and isinstance(deles_v, str):
        return max(nosso_v, deles_v)     # ISO: a maior data é a última passada (F100)
    if campo == "fechada_em" and isinstance(nosso_v, str) and isinstance(deles_v, str):
        return min(nosso_v, deles_v)     # ISO: o primeiro fechamento (seguir_pistas.fechar); 26/11, lote 45840832005
    if campo == "busca_web_espera" or campo.startswith("cursor"):
        return nosso_v                   # lado da `main`: estado de fila
    if campo == "wayback":               # 07/11/2026: dois lotes preservaram o mesmo documento no mesmo dia;
        for v in (nosso_v, deles_v):     # a cópia que o Wayback aceitou existe — vence a tentativa que falhou
            if str(v).startswith("https://web.archive.org/"):
                return v
        return nosso_v                   # duas falhas: o nome da exceção não é dado
    if campo == "seguimento" and isinstance(nosso_v, dict) and isinstance(deles_v, dict):
        return _seguimento_que_vence(nosso_v, deles_v)
    if campo == "julgamento_automatico":
        return _julgamento_que_vence(nosso_v, deles_v)
    if campo in _CAMPOS_DO_ARQUIVO:
        raise Recusa(f"campo derivado do arquivo {campo!r} muda nos dois lados: recalcular do arquivo")
    raise Recusa(f"os dois lados mudaram o campo {campo!r} da mesma pista para valores "
                 f"diferentes — qual vence é política, e este script não adivinha")


def _dia(s: dict) -> str:
    """`data` dd/mm/aaaa de um registro como aaaammdd, para comparar."""
    return "".join(reversed(str((s if isinstance(s, dict) else {}).get("data") or "").split("/")))


def _julgamento_que_vence(main, outro) -> dict:
    """D2 (central, 23/11/2026): `main` é o lado de cima (`nosso`)."""
    dec = lambda j: j.get("decisao") if isinstance(j, dict) else None
    par = {dec(main), dec(outro)}
    if par == {"APLICADA", "ABSTENCAO"}:
        return main if dec(main) == "APLICADA" else outro
    if par == {"ABSTENCAO"}:
        return outro if _dia(outro) > _dia(main) else main
    raise FicaComoNaMain(f"julgamento_automatico {dec(main)} na main e {dec(outro)} do outro lado")


def _seguimento_que_vence(a: dict, b: dict) -> dict:
    """A1, 22/11/2026: dois lotes seguiram a mesma página. Vence a recusa da fonte (nunca se retenta);
    senão a data mais nova; no mesmo dia, a leitura que abriu a página; duas falhas somam-se."""
    from seguir_pistas import RECUSAS_DA_PAGINA
    recusou = [s for s in (a, b) if any(r in str(f) for f in s.get("falhas") or [] for r in RECUSAS_DA_PAGINA)]
    if len(recusou) == 1:
        return recusou[0]
    if _dia(a) != _dia(b):
        return max(a, b, key=_dia)
    if bool(a.get("falhas")) != bool(b.get("falhas")):
        return b if a.get("falhas") else a
    if a.get("falhas"):
        return {**a, "falhas": _unir_listas(a["falhas"], b["falhas"]),
                "tentativas": max(int(a.get("tentativas") or 1), int(b.get("tentativas") or 1))}
    raise Recusa("duas leituras da mesma página no mesmo dia com resultados diferentes")


def _unir_listas(a: list, b: list) -> list:
    vistos, out = set(), []
    for x in (*a, *b):
        k = json.dumps(x, sort_keys=True, ensure_ascii=False)
        if k not in vistos:
            vistos.add(k)
            out.append(x)
    return out


def _mesclar_pista(base: dict, nossa: dict, delas: dict) -> dict:
    """A pista com os campos dos dois lados. Levanta `Recusa` só onde a regra de rodada não decide.

    A regra: parte-se da base e aplica-se o que cada lado MUDOU em relação a ela. Campo que só um
    lado tocou entra. Campo que os dois tocaram para o MESMO valor entra. Campo que os dois tocaram
    para valores DIFERENTES segue `_politica_do_campo` (decisão da central, 25/10/2026).
    """
    b, nossa, delas = dict(base or {}), dict(nossa or {}), dict(delas or {})
    fora = dict(b)
    perdidos = []
    vs = lambda p, c: p.get(c, _AUSENTE)
    conflita = lambda c: vs(nossa, c) != vs(b, c) != vs(delas, c) != vs(nossa, c)
    veredito = (_lado_do_veredito(b, nossa, delas, perdidos)
                if any(map(conflita, CAMPOS_DO_VEREDITO)) and (conflita("proxima_tentativa_em") or any(
                    isinstance(p.get("juiz"), dict) and p["juiz"] != b.get("juiz") for p in (nossa, delas)))
                else None)
    for campo in sorted(set(nossa) | set(delas)):
        na_base = b.get(campo, _AUSENTE)
        nosso_v = nossa.get(campo, _AUSENTE)
        deles_v = delas.get(campo, _AUSENTE)
        nos_mudou = nosso_v != na_base
        eles_mudou = deles_v != na_base
        if veredito is not None and campo in CAMPOS_DO_VEREDITO:
            escolhido = veredito.get(campo, _AUSENTE)
        elif nos_mudou and eles_mudou and nosso_v != deles_v:
            if _AUSENTE in (nosso_v, deles_v):
                raise (FicaComoNaMain if campo == "julgamento_automatico" else Recusa)(f"o campo {campo!r} foi removido de um lado e mudado no outro")
            escolhido = _politica_do_campo(campo, nosso_v, deles_v, perdidos,
                                           None if na_base is _AUSENTE else na_base)
        else:
            escolhido = nosso_v if nos_mudou else (deles_v if eles_mudou else na_base)
        if escolhido is _AUSENTE:
            fora.pop(campo, None)
        else:
            fora[campo] = escolhido
    if perdidos:
        fora["juiz_historico"] = _unir_listas(fora.get("juiz_historico") or [], perdidos)
    return fora


def unir_fila_de_pistas(caminho, base_txt, nosso_txt, deles_txt):
    """Une a fila pela base comum, com a política da porta única. Devolve (doc, n_nosso, n_deles,
    n_uniao, n_mescladas).

    Nada se perde: pista que só um lado tem FICA, e a união nunca é menor que o maior dos lados —
    a mesma trava de 23/09, pelo mesmo motivo.
    """
    if nosso_txt is None or deles_txt is None:
        raise Recusa("um dos lados não tem o arquivo; isto não é acréscimo dos dois lados")
    nosso, deles = json.loads(nosso_txt), json.loads(deles_txt)
    base = json.loads(base_txt) if base_txt is not None else {}

    chave = None
    for candidata in ("pistas", "itens", "rejeitadas"):
        if isinstance(nosso.get(candidata), list) and isinstance(deles.get(candidata), list):
            chave = candidata
            break
    if chave is None:
        raise Recusa("os dois lados não trazem a mesma lista de pistas no formato esperado")

    if str(RAIZ) not in sys.path:
        sys.path.insert(0, str(RAIZ))
    from scripts.pistas import chave_da_pista  # a identidade é UMA só, salvo a fila com identidade própria
    lb = base.get(chave) if isinstance(base.get(chave), list) else []
    ln, ld = nosso[chave], deles[chave]
    campos = IDENTIDADE_PROPRIA.get(caminho)

    def por_chave(lista):
        if not campos:
            return {chave_da_pista(p): p for p in lista}
        fora, vistas = {}, {}
        for p in lista:
            k = tuple(str(p.get(c)) for c in campos)
            vistas[k] = vistas.get(k, 0) + 1
            fora[k + (vistas[k],)] = p
        return fora

    por_chave_base, por_chave_nosso, por_chave_deles = por_chave(lb), por_chave(ln), por_chave(ld)

    # A ORDEM é a da base, depois os acréscimos nossos, depois os deles. Ordem estável mantém o
    # diff legível e faz a união ser a mesma qualquer que seja o lado em que o rebase corre.
    # Cada chave entra UMA vez: a identidade da pista é a chave.
    ordem = list(dict.fromkeys((*por_chave_base, *por_chave_nosso, *por_chave_deles)))

    uniao, mescladas = [], 0
    for k in ordem:
        na_base = por_chave_base.get(k)
        nossa = por_chave_nosso.get(k)
        delas = por_chave_deles.get(k)
        if na_base is not None and nossa is not None and delas is not None:
            try:
                uniao.append(_mesclar_pista(na_base, nossa, delas))
            except FicaComoNaMain as e:
                uniao.append(nossa)
                print(f"::warning::{caminho}: pista {k} fica como na main ({e})")
            if nossa != delas:
                mescladas += 1
        else:
            uniao.append(nossa if nossa is not None else (delas if delas is not None else na_base))

    maior_lado = max(len(por_chave_nosso), len(por_chave_deles))
    if len(uniao) < maior_lado:
        raise Recusa(f"a união deu {len(uniao)} pistas, menos que um dos lados ({maior_lado}) — "
                     f"recusado")

    fundido = dict(deles)
    for k, v in nosso.items():
        if k != chave and k not in fundido:
            fundido[k] = v
    fundido[chave] = uniao
    return fundido, len(ln), len(ld), len(uniao), mescladas


# Índices por chave: entrada de um lado entra; a mesma entrada mudada nos dois lados segue a regra
# da pista. Robots: acessos pela base comum (multiconjunto, teto 200), total soma os acréscimos.
# Livro de fontes: regra de `coletores_base.marcar_fonte_consultada` (nível nunca rebaixa).
INDICES_POR_CHAVE = {"data/evidencias.json": "itens", "data/robots_registro.json": "hosts",
                     "data/fontes_consultadas.json": "municipios",
                     "data/doe_ocorrencias.json": "ufs",
                     "data/s2id_busca_dirigida.json": "municipios",
                     "data/ponte_brasil.json": "copias"}


def _unir_municipio_do_livro(base: dict, nosso: dict, deles: dict) -> dict:
    if str(RAIZ) not in sys.path:
        sys.path.insert(0, str(RAIZ))
    from coletores_base import NIVEIS, janela_de_fontes
    proprios = ("fontes", "nivel_verificacao", "ultima_verificacao")
    resto = [{k: v for k, v in (x or {}).items() if k not in proprios} for x in (base, nosso, deles)]
    datas = [x["ultima_verificacao"] for x in (nosso, deles) if x.get("ultima_verificacao")]
    return {**_mesclar_pista(*resto),
            "nivel_verificacao": max((x.get("nivel_verificacao") or NIVEIS[0] for x in (nosso, deles)),
                                     key=NIVEIS.index),
            "ultima_verificacao": max(datas) if datas else None,
            "fontes": janela_de_fontes([f for x in (base, nosso, deles) for f in (x or {}).get("fontes") or []])}


def _unir_host(base: dict, nosso: dict, deles: dict) -> dict:
    b = base or {}
    acessos = _multiconjunto(b.get("acessos") or [], nosso.get("acessos") or [], deles.get("acessos") or [])
    t0 = int(b.get("total_acessos") or 0)
    return {**deles, **nosso, "acessos": acessos[-200:],
            "total_acessos": int(nosso.get("total_acessos") or 0) + int(deles.get("total_acessos") or 0) - t0,
            "ultimo_acesso": max(str(nosso.get("ultimo_acesso") or ""), str(deles.get("ultimo_acesso") or "")) or None,
            "primeiro_acesso": min(x for x in (nosso.get("primeiro_acesso"), deles.get("primeiro_acesso")) if x)
            if (nosso.get("primeiro_acesso") or deles.get("primeiro_acesso")) else None}


# 27/10/2026: `data/planos_busca/<UF>.json` é `{gerado_em, municipios: {cod: {fonte: leitura}}}`;
# válvulas diferentes leem fontes diferentes do mesmo município, e cada fonte é um "campo" da regra
# da pista (um lado só tocou entra; os dois para valores diferentes recusa).
# 07/11/2026: `data/doe_edicoes/<UF>.json` é `{edicoes: {data: decisao}, canal2, atualizado_em}`;
# válvulas de datas diferentes da mesma UF (a união de 07/11 caiu no PB.json). Cada data é uma
# entrada; `canal2` e o carimbo vêm do lado mais recente.
INDICES_POR_PREFIXO = {"data/planos_busca/": "municipios", "data/doe_edicoes/": "edicoes"}


def _unir_edicao(base: dict, nosso: dict, deles: dict) -> dict:
    """O registro guarda a última leitura da data (o produtor sobrescreve): vence a mais recente;
    a mesma data lida no mesmo dia segue a regra da pista."""
    def quando(e):
        d = str((e or {}).get("em") or "")          # dd/mm/aaaa
        return d[6:10] + d[3:5] + d[0:2]
    if quando(nosso) == quando(deles):
        return _mesclar_pista(base, nosso, deles)
    return max((deles, nosso), key=quando)


def chave_do_indice(caminho: str):
    """A chave do índice `{chave: {id: entrada}}` neste caminho, ou None. Função pura."""
    if caminho in INDICES_POR_CHAVE:
        return INDICES_POR_CHAVE[caminho]
    return next((c for p, c in INDICES_POR_PREFIXO.items()
                 if caminho.startswith(p) and caminho.endswith(".json")), None)


def unir_indice(caminho, base_txt, nosso_txt, deles_txt):
    """(doc, n_nosso, n_deles, n_uniao) do índice `{chave: {id: entrada}}`, pela base comum."""
    chave = chave_do_indice(caminho)
    if nosso_txt is None or deles_txt is None:
        raise Recusa("um dos lados não tem o arquivo; isto não é acréscimo dos dois lados")
    nosso, deles = json.loads(nosso_txt), json.loads(deles_txt)
    base = (json.loads(base_txt) if base_txt is not None else {}).get(chave) or {}
    a, b = nosso.get(chave) or {}, deles.get(chave) or {}
    mesclar = {"data/robots_registro.json": _unir_host, "data/fontes_consultadas.json": _unir_municipio_do_livro,
               "data/doe_edicoes/": _unir_edicao}.get(caminho if caminho in INDICES_POR_CHAVE else caminho[:len("data/doe_edicoes/")],
                                                       _mesclar_pista)
    uniao = dict(a)
    for k, v in b.items():
        if k not in a or a[k] == v:
            uniao[k] = v
        elif v != base.get(k):
            uniao[k] = v if a[k] == base.get(k) else mesclar(base.get(k), a[k], v)
    recente = max((deles, nosso), key=lambda d: str(d.get("atualizado_em") or d.get("gerado_em") or ""))
    extra = {k: recente[k] for k in ("gerado_em", "canal2", "atualizado_em") if k in recente}
    return {**deles, **nosso, **extra, chave: uniao}, len(a), len(b), len(uniao)


# 30/11/2026 (editoria: "estabeleça uma regra de mesclagem"): `data/atos_resposta.json` é
# `{…, eventos: [ato]}` e recebe atos de vários coletores e válvulas no mesmo dia (#2240 e #2241 conflitaram).
# O ato é identificado por (nome, uf, data, causa, decreto, canal). Ato novo de qualquer lado entra; ato que só
# um lado mudou entra com a mudança; os dois mudaram o mesmo campo para valores diferentes, recusa (a regra da
# pista, `_mesclar_pista`); ato removido de um lado e intocado do outro sai; removido de um lado e mudado do
# outro, recusa. Identidade repetida num lado é recusa: o arquivo não se comportou como registro de atos.
ATOS = "data/atos_resposta.json"
_CHAVE_DO_ATO = ("nome", "uf", "data", "causa", "decreto", "canal")


def _por_ato(eventos, lado: str) -> dict:
    saida = {}
    for e in eventos or []:
        k = tuple(str((e or {}).get(c) or "") for c in _CHAVE_DO_ATO)
        if k in saida:
            raise Recusa(f"o ato {k[0]}/{k[1]} de {k[2]} ({k[4] or 'sem número'}) aparece duas vezes do lado {lado}")
        saida[k] = e
    return saida


def unir_atos(base_txt, nosso_txt, deles_txt):
    """(doc, n_nosso, n_deles, n_uniao) de `data/atos_resposta.json`, pela base comum. Levanta `Recusa`."""
    if nosso_txt is None or deles_txt is None:
        raise Recusa("um dos lados não tem o arquivo; isto não é acréscimo dos dois lados")
    nosso, deles = json.loads(nosso_txt), json.loads(deles_txt)
    base = _por_ato((json.loads(base_txt) if base_txt is not None else {}).get("eventos"), "da base")
    a, b = _por_ato(nosso.get("eventos"), "de cima"), _por_ato(deles.get("eventos"), "de baixo")
    uniao = []
    for k, ev in list(a.items()) + [(k, v) for k, v in b.items() if k not in a]:
        if k in a and k in b:
            x, y = a[k], b[k]
            uniao.append(x if x == y else y if x == base.get(k) else x if y == base.get(k)
                         else _mesclar_pista(base.get(k), x, y))
        elif k in base:                      # um lado removeu
            if ev != base[k]:
                raise Recusa(f"o ato {k[0]}/{k[1]} de {k[2]} foi removido de um lado e mudado no outro")
        else:
            uniao.append(ev)                 # ato novo de um lado só
    recente = max((deles, nosso), key=lambda d: str(d.get("atualizado_em") or d.get("gerado_em") or ""))
    extra = {c: recente[c] for c in ("atualizado_em", "gerado_em") if c in recente}
    return {**deles, **nosso, **extra, "eventos": uniao}, len(a), len(b), len(uniao)


class _Ausente:
    """O campo não existe neste lado — distinto de existir com valor nulo."""
    def __repr__(self):
        return "<ausente>"


_AUSENTE = _Ausente()


def e_regeneravel(caminho: str) -> bool:
    """O caminho é função de outros dados, e portanto resolve com a versão de cima?"""
    return caminho in REGENERAVEIS or caminho.startswith(PREFIXOS_REGENERAVEIS)


# Campos que são CARIMBO de tempo, não dado: unem-se pelo maior. Nenhum deles é conteúdo que se
# possa perder — são a hora em que o arquivo foi escrito.
CARIMBOS = ("atualizado_em", "gerado_em", "atualizado", "gravado_em", "corte", "data_do_corte")


class Recusa(Exception):
    """O script não sabe resolver este caminho, e adivinhar apagaria dado."""


class FicaComoNaMain(Recusa):
    """D2 (central, 23/11/2026): o caso que a regra não decide deixa a PISTA como está na `main`; a fila une."""


def git(*args, repo=None, binario=False):
    """Roda o git no repositório e devolve a saída; levanta se o git reprovar."""
    r = subprocess.run(["git", *args], cwd=str(repo or RAIZ), capture_output=True)
    if r.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)}: {r.stderr.decode('utf-8', 'replace').strip()}")
    return r.stdout if binario else r.stdout.decode("utf-8")


def em_conflito(repo=None):
    """Os caminhos que o git deixou sem resolver."""
    saida = git("diff", "--name-only", "--diff-filter=U", repo=repo)
    return [l.strip() for l in saida.splitlines() if l.strip()]


def estagio(caminho, n, repo=None):
    """O conteúdo do estágio n (1=base, 2=nosso, 3=deles), ou None se o estágio não existe."""
    try:
        bruto = git("show", f":{n}:{caminho}", repo=repo, binario=True)
    except RuntimeError:
        return None
    try:
        return bruto.decode("utf-8")
    except UnicodeDecodeError:   # binário (PDF da cadeia): fica em bytes, e só a política de derivado o aceita
        return bruto


def e_contador_que_so_cresce(caminho: str) -> bool:
    """O caminho é um arquivo de contadores somados por rodada? Função pura."""
    return (str(caminho).startswith(PREFIXOS_CONTADORES_QUE_SO_CRESCEM)
            and str(caminho).endswith(".json"))


def unir_contadores(caminho, base_txt, nosso_txt, deles_txt):
    """União pela base comum em NÚMEROS: base + (nosso − base) + (deles − base). Função pura.

    `etapas` é um dicionário de etapa → {contagem: inteiro}, e cada rodada soma. Somar os dois
    acréscimos preserva o trabalho dos dois lados; escolher um lado jogaria fora o do outro, que é
    a perda que este arquivo inteiro existe para impedir.

    Campo fora de `etapas` que divirja é recusado: `data` e `formato_versao` não são contagem, e
    diferença neles quer dizer que os dois lados falam de coisas diferentes.
    """
    if nosso_txt is None or deles_txt is None:
        raise Recusa("um dos lados não tem o arquivo; isto não é acréscimo dos dois lados")
    nosso, deles = json.loads(nosso_txt), json.loads(deles_txt)
    base = json.loads(base_txt) if base_txt is not None else {}
    for nome, d in (("nosso", nosso), ("deles", deles)):
        if not isinstance(d, dict) or not isinstance(d.get("etapas"), dict):
            raise Recusa(f"o lado {nome} não tem 'etapas' no formato esperado")

    fora_de_etapas, fundidas = set(), {}
    for chave in set(nosso) | set(deles):
        if chave == "etapas" or chave == "atualizado_em":
            continue
        n, d, b = nosso.get(chave), deles.get(chave), base.get(chave)
        if n == d:
            continue
        # Seção-retrato de uma execução (`verificador_imprensa`): não soma, a última grava por cima.
        # Lado que não a mudou cede ao que mudou; os dois mudaram: vence o `gravado_em` mais novo.
        if isinstance(n or d, dict) and (n == b or d == b):
            fundidas[chave] = d if n == b else n
        elif isinstance(n, dict) and isinstance(d, dict) and n.get("gravado_em") and d.get("gravado_em"):
            fundidas[chave] = max((n, d), key=lambda x: x["gravado_em"])
        else:
            fora_de_etapas.add(chave)
    if fora_de_etapas:
        raise Recusa("os campos fora de 'etapas' divergem: " + ", ".join(sorted(fora_de_etapas)))

    eb = (base.get("etapas") or {}) if isinstance(base, dict) else {}
    etapas, somados = {}, 0
    for etapa in sorted(set(nosso["etapas"]) | set(deles["etapas"])):
        b = eb.get(etapa) or {}
        n = nosso["etapas"].get(etapa) or {}
        d = deles["etapas"].get(etapa) or {}
        junto = {}
        for chave in sorted(set(b) | set(n) | set(d)):
            vb, vn, vd = b.get(chave, 0), n.get(chave, 0), d.get(chave, 0)
            for nome, v in (("nosso", vn), ("deles", vd), ("base", vb)):
                if not isinstance(v, int) or isinstance(v, bool):
                    raise Recusa(f"{etapa}.{chave}: o lado {nome} não é inteiro")
            for nome, v in (("nosso", vn), ("deles", vd)):
                if v < vb:
                    raise Recusa(f"{etapa}.{chave}: o lado {nome} ({v}) é menor que a base "
                                 f"({vb}) — houve decremento, e isto não é acréscimo")
            junto[chave] = vb + (vn - vb) + (vd - vb)
            somados += 1
        etapas[etapa] = junto

    fundido = {**nosso, **fundidas}
    fundido["etapas"] = etapas
    carimbos = [x for x in (nosso.get("atualizado_em"), deles.get("atualizado_em")) if x]
    if carimbos:
        fundido["atualizado_em"] = max(carimbos)
    return fundido, len(nosso["etapas"]), len(deles["etapas"]), somados


def e_jsonl_que_so_cresce(caminho: str) -> bool:
    """O caminho é um JSONL append-only declarado? Função pura."""
    return (str(caminho).startswith(PREFIXOS_JSONL_QUE_SO_CRESCEM)
            and str(caminho).endswith(".jsonl"))


def _multiconjunto(base, nosso, deles) -> list:
    """base + o que cada lado tem A MAIS que a base, contando repetição (F50, 13/10/2026).

    Era "os dois lados começam com a base, item a item". Um ramo que já tinha unido a `main` uma
    vez deixava de começar com a base da segunda união (as linhas da `main` ficavam depois das
    dele) e era recusado; o dado de coleta de dia tinha de ser unido à mão. Por multiconjunto a
    ordem não importa, repetição continua contando (duas execuções idênticas são duas) e linha que
    um lado perdeu volta pela base: o resultado nunca é menor que nenhum lado."""
    if str(RAIZ / "scripts") not in sys.path:
        sys.path.insert(0, str(RAIZ / "scripts"))
    from painel_da_noite import unir_paineis
    try:
        return unir_paineis(nosso, deles, base=base)
    except ValueError as e:
        raise Recusa(str(e))


def unir_jsonl(caminho, base_txt, nosso_txt, deles_txt):
    """União pela base comum em LINHAS, por multiconjunto (`_multiconjunto`). Função pura.

    Mesma regra do log em JSON, no formato em que o volume da busca passou a ser gravado. Nunca
    deduplica por conteúdo: foi assim que uma união apagou quase 3.000 execuções em 23/09/2026.
    """
    if nosso_txt is None or deles_txt is None:
        raise Recusa("um dos lados não tem o arquivo; isto não é acréscimo dos dois lados")

    def linhas(txt):
        return [x for x in str(txt).splitlines() if x.strip()]

    lb = linhas(base_txt) if base_txt is not None else []
    ln, ld = linhas(nosso_txt), linhas(deles_txt)
    fundido = _multiconjunto(lb, ln, ld)
    return "\n".join(fundido) + "\n", len(ln), len(ld), len(fundido)


def unir_log(caminho, chave, base_txt, nosso_txt, deles_txt):
    """Une pela base comum, por multiconjunto. Recusa mudança de formato fora da lista."""
    if nosso_txt is None or deles_txt is None:
        raise Recusa("um dos lados não tem o arquivo; isto não é acréscimo dos dois lados")

    nosso, deles = json.loads(nosso_txt), json.loads(deles_txt)
    base = json.loads(base_txt) if base_txt is not None else {chave: []}
    for nome, d in (("nosso", nosso), ("deles", deles), ("base", base)):
        if not isinstance(d, dict) or not isinstance(d.get(chave), list):
            raise Recusa(f"o lado {nome} não tem a lista '{chave}' no formato esperado")

    lb, ln, ld = base[chave], nosso[chave], deles[chave]
    uniao = _multiconjunto(lb, ln, ld)

    # Os escalares do topo: vêm do lado de quem reaplica (deles), que é a rodada.
    # Carimbo de tempo une pelo MAIOR; divergência nos demais escalares é mudança de formato: recusa.
    escalares_n = {k: v for k, v in nosso.items() if k != chave}
    escalares_d = {k: v for k, v in deles.items() if k != chave}
    carimbos = {}
    if "total" in escalares_n and "total" in escalares_d:      # contagem da própria lista: recalcula
        carimbos["total"] = len(uniao)
        escalares_n.pop("total")
        escalares_d.pop("total")
    for k in list(escalares_n):
        if k in CARIMBOS and k in escalares_d and escalares_n[k] != escalares_d[k]:
            carimbos[k] = max(str(escalares_n[k]), str(escalares_d[k]))
            escalares_n.pop(k)
            escalares_d.pop(k)
    if escalares_n != escalares_d:
        divergentes = sorted(set(escalares_n) ^ set(escalares_d)) or sorted(
            k for k in escalares_n if escalares_n.get(k) != escalares_d.get(k))
        raise Recusa(f"os campos fora de '{chave}' divergem entre os lados "
                     f"({divergentes}) — mudança de formato")

    fundido = dict(deles)
    fundido.update(carimbos)
    fundido[chave] = uniao
    return fundido, len(ln), len(ld), len(uniao)


def _escrever(destino, texto) -> None:
    pathlib.Path(destino).write_text(texto, encoding="utf-8", newline="\n")


def _json_indentado(doc) -> str:
    # Indentado, como `coletores_base.gravar` grava fila e contador: o diff do robô continua legível.
    return json.dumps(doc, ensure_ascii=False, indent=1) + "\n"


def unir_changelog(base_txt, nosso_txt, deles_txt) -> tuple:
    """(texto, n_nosso, n_deles) do `CHANGELOG.md`: cabeçalho + entradas `## ` novas dos dois lados (as de
    cima primeiro) e depois as da base que os dois lados mantêm, na ordem dela. Função pura.

    07/11/2026: cada PR do dia conflitou aqui (oito vezes), e a resolução à mão era sempre a mesma —
    os dois lados entram. Entrada é o bloco de `## ` até o próximo; a identidade é a linha de título
    inteira (duas entradas podem partilhar data e número de PR). Entrada da base que um lado tirou e
    o outro não mexeu sai; mudada nos dois lados para textos diferentes, recusa."""
    def partes(txt):
        linhas = (txt or "").split("\n")
        i = next((k for k, l in enumerate(linhas) if l.startswith("## ")), len(linhas))
        cab, corpo = "\n".join(linhas[:i]), linhas[i:]
        blocos, atual = [], []
        for l in corpo:
            if l.startswith("## ") and atual:
                blocos.append(atual)
                atual = []
            atual.append(l)
        if atual:
            blocos.append(atual)
        return cab, {b[0]: "\n".join(b).rstrip("\n") for b in blocos}, [b[0] for b in blocos]
    cab_b, ent_b, ord_b = partes(base_txt)
    cab_n, ent_n, ord_n = partes(nosso_txt)
    cab_d, ent_d, ord_d = partes(deles_txt)
    if cab_n != cab_d and cab_n != cab_b and cab_d != cab_b:
        raise Recusa("o cabeçalho do CHANGELOG mudou nos dois lados")
    novas_n = [t for t in ord_n if t not in ent_b]
    novas_d = [t for t in ord_d if t not in ent_b and t not in ent_n]
    mantidas = []
    for t in ord_b:
        if t not in ent_n or t not in ent_d:
            continue
        if ent_n[t] != ent_d[t] and ent_n[t] != ent_b[t] and ent_d[t] != ent_b[t]:
            raise Recusa(f"a entrada {t[:60]!r} foi editada nos dois lados")
        mantidas.append(ent_n[t] if ent_n[t] != ent_b[t] else ent_d[t])
    cab = cab_n if cab_n != cab_b else cab_d
    corpo = [ent_n[t] for t in novas_n] + [ent_d[t] for t in novas_d] + mantidas
    return cab.rstrip("\n") + "\n\n" + "\n\n".join(corpo) + "\n", len(novas_n), len(novas_d)


def unir_e_gravar(norm, base_txt, nosso_txt, deles_txt, destino) -> str:
    """Une `norm` pela base comum e grava em `destino`; devolve o que fez. Levanta `Recusa`.

    15/10/2026: a MESMA união serve ao conflito de rebase (`resolver`) e à reaplicação da coleta
    perdida (`scripts/reaplicar_noite.py`, base = a do elo, nosso = árvore, deles = artefato)."""
    if any(isinstance(x, bytes) for x in (base_txt, nosso_txt, deles_txt)):
        # Binário só se aceita como derivado regenerável; o resto é recusa.
        if not e_regeneravel(norm):
            raise Recusa("arquivo binário sem política de mesclagem")
        if nosso_txt is None:
            raise Recusa("o lado de cima não tem o arquivo")
        pathlib.Path(destino).write_bytes(nosso_txt if isinstance(nosso_txt, bytes) else nosso_txt.encode("utf-8"))
        return "versão de cima (binário derivado, será regenerado)"
    if norm == "CHANGELOG.md":
        texto_, a, b = unir_changelog(base_txt, nosso_txt, deles_txt)
        _escrever(destino, texto_)
        return f"{a} entrada(s) de cima + {b} de baixo, sobre a base (união pela base comum)"
    if norm in LOGS_QUE_SO_CRESCEM:
        doc, a, b, t = unir_log(norm, LOGS_QUE_SO_CRESCEM[norm], base_txt, nosso_txt, deles_txt)
        gravar_no_formato_do_produtor(destino, doc)
        return f"{a} + {b} → {t} (união pela base comum)"
    if e_contador_que_so_cresce(norm):
        doc, a, b, t = unir_contadores(norm, base_txt, nosso_txt, deles_txt)
        _escrever(destino, _json_indentado(doc))
        return f"{a} + {b} etapa(s), {t} contagem(ns) somada(s) (união pela base comum)"
    if e_jsonl_que_so_cresce(norm):
        texto, a, b, t = unir_jsonl(norm, base_txt, nosso_txt, deles_txt)
        _escrever(destino, texto)
        return f"{a} + {b} → {t} linha(s) (união pela base comum)"
    if norm in FILAS_DE_PISTA:
        doc, a, b, t, m = unir_fila_de_pistas(norm, base_txt, nosso_txt, deles_txt)
        _escrever(destino, _json_indentado(doc))
        return (f"{a} + {b} → {t} pista(s), {m} mesclada(s) "
                f"(união pela base comum, política de scripts/pistas.py)")
    if norm == ATOS:
        doc, a, b, t = unir_atos(base_txt, nosso_txt, deles_txt)
        gravar_no_formato_do_produtor(destino, doc)
        return f"{a} + {b} → {t} ato(s) (união pela base comum, ato por ato)"
    if chave_do_indice(norm):
        doc, a, b, t = unir_indice(norm, base_txt, nosso_txt, deles_txt)
        gravar_no_formato_do_produtor(destino, doc)
        return f"{a} + {b} → {t} entrada(s) (união pela base comum)"
    if e_regeneravel(norm):
        if nosso_txt is None:
            raise Recusa("o lado de cima não tem o arquivo")
        _escrever(destino, nosso_txt)
        return "versão de cima (derivado, será regenerado)"
    if norm in RETRATOS:
        if nosso_txt is None or deles_txt is None:
            raise Recusa("um dos lados não tem o arquivo")
        quando = lambda t: str(json.loads(t).get("gerado_em") or "")
        # empate (carimbo só com a data): vale o do elo, que acabou de coletar
        _escrever(destino, nosso_txt if quando(nosso_txt) > quando(deles_txt) else deles_txt)
        return "retrato mais recente (o arquivo é refeito inteiro a cada coleta)"
    if norm in POR_SECAO:
        doc = unir_secoes(json.loads(base_txt) if base_txt is not None else {}, json.loads(nosso_txt), json.loads(deles_txt))
        gravar_no_formato_do_produtor(destino, doc)
        return "seção a seção, pela base comum"
    if norm in REFEITOS_PELO_ELO:
        if nosso_txt is None:
            raise Recusa("o lado de cima não tem o arquivo")
        _escrever(destino, nosso_txt)
        return "versão de cima (o elo refaz na noite seguinte)"
    if norm.endswith("_cursor.json"):
        # Cursor é estado de fila, não registro: vence o lado da `main` (central, 25/10/2026).
        if nosso_txt is None:
            raise Recusa("o lado de cima não tem o arquivo")
        _escrever(destino, nosso_txt)
        return "versão de cima (cursor: estado de fila)"
    raise Recusa("caminho sem resolução conhecida; a política de mesclagem dele não está decidida")


def resolver(repo=None):
    """Resolve o que sabe. Devolve (resolvidos, regenerar, recusados)."""
    raiz = pathlib.Path(repo or RAIZ)
    resolvidos, regenerar, recusados, adiados = [], [], [], []

    for caminho in em_conflito(repo=repo):
        norm = caminho.replace("\\", "/")
        if norm in DERIVADOS_COM_GERADOR:
            adiados.append(norm)
            continue
        try:
            feito = unir_e_gravar(norm, *(estagio(norm, n, repo=repo) for n in (1, 2, 3)),
                                  raiz / norm)
        except Recusa as e:
            recusados.append(f"{norm}: {e}")
            continue
        except (json.JSONDecodeError, RuntimeError) as e:
            recusados.append(f"{norm}: {type(e).__name__}: {e}")
            continue
        git("add", "--", norm, repo=repo)
        resolvidos.append(f"{norm}: {feito}")
        if e_regeneravel(norm):
            regenerar.append(norm)

    # Os derivados com gerador próprio vêm por último: a fonte deles já está unida acima.
    for norm in adiados:
        fonte, gerador = DERIVADOS_COM_GERADOR[norm]
        if any(f"{fonte}:" in r for r in recusados) or fonte in em_conflito(repo=repo):
            recusados.append(f"{norm}: a fonte {fonte} não foi unida; o derivado não se regera")
            continue
        r = subprocess.run([sys.executable, *gerador], cwd=raiz, capture_output=True, text=True)
        if r.returncode != 0:
            recusados.append(f"{norm}: o gerador {gerador[0]} falhou (rc={r.returncode})")
            continue
        git("add", "--", norm, repo=repo)
        resolvidos.append(f"{norm}: regerado de {fonte} já unido ({gerador[0]})")
    return resolvidos, regenerar, recusados


# ─────────────────────────── autoteste, sem rede e fora do repositório ───────────────────────

def _repo_com_conflito(tmp, caminho, base, nosso, deles):
    """Monta um repositório de verdade e provoca um conflito de verdade no caminho pedido."""
    r = pathlib.Path(tmp)
    amb = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t",
           "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t",
           # sem gc/manutenção em segundo plano: ela escrevia em `.git` durante o rmtree do tempdir
           "GIT_CONFIG_COUNT": "2", "GIT_CONFIG_KEY_0": "gc.auto", "GIT_CONFIG_VALUE_0": "0",
           "GIT_CONFIG_KEY_1": "maintenance.auto", "GIT_CONFIG_VALUE_1": "false"}

    def g(*a, ok_falhar=False):
        p = subprocess.run(["git", *a], cwd=str(r), capture_output=True, env=amb)
        if p.returncode != 0 and not ok_falhar:
            raise RuntimeError(f"git {' '.join(a)}: {p.stderr.decode('utf-8','replace')}")
        return p.returncode

    def escrever(texto):
        alvo = r / caminho
        alvo.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(texto, bytes):
            alvo.write_bytes(texto)
        else:
            alvo.write_text(texto, encoding="utf-8", newline="")

    g("init", "-q", "-b", "principal")
    if base is not None:
        escrever(base)
        g("add", "-A"); g("commit", "-qm", "base")
    else:
        (r / "semente.txt").write_text("x", encoding="utf-8", newline="\n")
        g("add", "-A"); g("commit", "-qm", "base")

    g("checkout", "-qb", "lado")
    escrever(deles)
    g("add", "-A"); g("commit", "-qm", "deles")

    g("checkout", "-q", "principal")
    escrever(nosso)
    g("add", "-A"); g("commit", "-qm", "nosso")

    # merge (não rebase) porque os estágios 1/2/3 são os mesmos e o teste fica legível
    g("merge", "lado", "-m", "colisao", ok_falhar=True)
    return r


def _log(chave, itens, **escalares):
    d = dict(escalares)
    d[chave] = itens
    return json.dumps(d, ensure_ascii=False, separators=(",", ":"))


def autoteste() -> int:
    falhas = []

    def checar(nome, cond):
        print(("  ✓ " if cond else "  ✗ ") + nome)
        if not cond:
            falhas.append(nome)

    E = {"formato_versao": 2, "formato": "v2"}
    P = "data/log_buscas.json"

    # 0. 16/11/2026: as duas recusas que derrubaram o PR de dado da válvula
    _b = [{"em": "2026-11-10"}]
    checar("repeticoes: os acréscimos dos dois lados somam pela base (2→4 e 2→3 dá 5); sem base, de 0",
           _mesclar_pista({"repeticoes": 2}, {"repeticoes": 4}, {"repeticoes": 3})["repeticoes"] == 5
           and _mesclar_pista({}, {"repeticoes": 1}, {"repeticoes": 2})["repeticoes"] == 3)
    checar("busca_dirigida: tentativas dos dois lados somam pela base",
           len(_mesclar_pista({"busca_dirigida": _b}, {"busca_dirigida": _b + [{"em": "2026-11-16", "a": 1}]},
                              {"busca_dirigida": _b + [{"em": "2026-11-16", "a": 2}]})["busca_dirigida"]) == 3)
    checar("promocoes_automaticas.json é log que só cresce", LOGS_QUE_SO_CRESCEM.get("data/promocoes_automaticas.json") == "decisoes")
    _g, _t = {"_governanca": "g"}, lambda *c: [{"coletor": x, "em": "2026-11-29"} for x in c]
    checar("painel dos coletores: tentativas dos dois lados somam pela base",
           unir_log("data/saude_desfechos/coletores_painel.json", LOGS_QUE_SO_CRESCEM["data/saude_desfechos/coletores_painel.json"],
                    json.dumps({**_g, "tentativas": _t("a")}), json.dumps({**_g, "tentativas": _t("a", "b")}),
                    json.dumps({**_g, "tentativas": _t("a", "c")}))[3] == 3)

    # 0b. 30/11/2026: atos_resposta, ato por ato
    _at = lambda n, **x: {"nome": n, "uf": "BA", "data": "01/10/2026", "causa": "situação de emergência",
                          "decreto": f"Decreto nº {n}", "canal": "DOM", **x}
    _doc = lambda *ev, **x: json.dumps({"_governanca": "g", **x, "eventos": list(ev)})
    _u = unir_atos(_doc(_at("A"), _at("B")), _doc(_at("A"), _at("B"), _at("C")), _doc(_at("A"), _at("B"), _at("D")))
    checar("atos: novos dos dois lados entram, nenhum some (2 + C + D = 4)",
           _u[3] == 4 and [e["nome"] for e in _u[0]["eventos"]] == ["A", "B", "C", "D"])
    _u = unir_atos(_doc(_at("A")), _doc(_at("A", declaracao="II")), _doc(_at("A"), _at("E")))
    checar("atos: campo que só um lado mudou entra (declaração do DOU) junto do ato novo do outro",
           _u[0]["eventos"][0].get("declaracao") == "II" and _u[3] == 2)
    _u = unir_atos(_doc(_at("A"), _at("B")), _doc(_at("A")), _doc(_at("A"), _at("B"), _at("F")))
    checar("atos: removido de um lado e intocado do outro sai", [e["nome"] for e in _u[0]["eventos"]] == ["A", "F"])
    for _nome, _args in (("mesmo campo mudado para valores diferentes",
                          (_doc(_at("A")), _doc(_at("A", declaracao="II")), _doc(_at("A", declaracao="III")))),
                         ("removido de um lado e mudado do outro",
                          (_doc(_at("A")), _doc(), _doc(_at("A", declaracao="II")))),
                         ("ato repetido num lado", (_doc(_at("A")), _doc(_at("A"), _at("A")), _doc(_at("A"))))):
        try:
            unir_atos(*_args); _ok = False
        except Recusa:
            _ok = True
        checar(f"atos: {_nome} é recusa", _ok)

    # 1. o caso que acontece toda rodada: os dois lados acrescentaram
    with tempfile.TemporaryDirectory() as t:
        r = _repo_com_conflito(
            t, P,
            _log("execucoes", [{"i": 1}, {"i": 2}], **E),
            _log("execucoes", [{"i": 1}, {"i": 2}, {"i": 3}], **E),          # nosso: +1
            _log("execucoes", [{"i": 1}, {"i": 2}, {"i": 4}, {"i": 5}], **E))  # deles: +2
        res, reg, rec = resolver(repo=r)
        checar("conflito de acréscimo mútuo é resolvido", not rec and len(res) == 1)
        d = json.loads((r / P).read_text(encoding="utf-8"))
        checar("a união é base + nossos_novos + deles_novos, na ordem",
               [x["i"] for x in d["execucoes"]] == [1, 2, 3, 4, 5])
        checar("o total é maior ou igual a cada lado", len(d["execucoes"]) >= 4)
        checar("os escalares do topo sobrevivem",
               d.get("formato_versao") == 2 and d.get("formato") == "v2")
        checar("o caminho resolvido foi adicionado ao índice",
               not em_conflito(repo=r))

    # 1-b. Carimbos diferentes nos dois lados (cada elo grava a hora em que rodou) unem pelo maior.
    with tempfile.TemporaryDirectory() as t2:
        S = "data/saude_pipeline.json"
        r = _repo_com_conflito(
            t2, S,
            _log("execucoes", [{"i": 1}, {"i": 2}], formato_versao=2,
                 atualizado_em="2026-10-07T23:00:00"),
            _log("execucoes", [{"i": 1}, {"i": 2}, {"i": 3}], formato_versao=2,
                 atualizado_em="2026-10-08T01:13:00"),
            _log("execucoes", [{"i": 1}, {"i": 2}, {"i": 4}], formato_versao=2,
                 atualizado_em="2026-10-08T02:40:00"))
        res, reg, rec = resolver(repo=r)
        checar("dois lados com `atualizado_em` diferentes UNEM", not rec and len(res) == 1)
        d = json.loads((r / S).read_text(encoding="utf-8"))
        checar("a união do carimbo vence pelo maior",
               d.get("atualizado_em") == "2026-10-08T02:40:00")
        checar("nenhuma execução se perdeu na união",
               [x["i"] for x in d["execucoes"]] == [1, 2, 3, 4])
        checar("a união grava no formato do produtor (indentado), não compacto",
               (r / S).read_text(encoding="utf-8").startswith('{\n "'))

    # 1-c. Divergência que NÃO é carimbo continua sendo recusa: ali é mudança de formato.
    with tempfile.TemporaryDirectory() as t3:
        r = _repo_com_conflito(
            t3, P,
            _log("execucoes", [{"i": 1}], formato_versao=2),
            _log("execucoes", [{"i": 1}, {"i": 2}], formato_versao=2),
            _log("execucoes", [{"i": 1}, {"i": 3}], formato_versao=3))
        res, reg, rec = resolver(repo=r)
        checar("mudança de formato continua recusada", bool(rec) and not res)

    # 2. Um lado ENCURTOU a lista (o estrago de 23/09): a base devolve o que ele perdeu (F50)
    with tempfile.TemporaryDirectory() as t:
        r = _repo_com_conflito(
            t, P,
            _log("execucoes", [{"i": 1}, {"i": 2}, {"i": 3}], **E),
            _log("execucoes", [{"i": 1}], **E),                       # nosso: PERDEU dois
            _log("execucoes", [{"i": 1}, {"i": 2}, {"i": 3}, {"i": 9}], **E))
        res, reg, rec = resolver(repo=r)
        checar("lado que encurtou a lista não apaga nada: a base devolve o que ele perdeu",
               not rec and [x["i"] for x in json.loads((r / P).read_text(encoding="utf-8"))["execucoes"]]
               == [1, 2, 3, 9])

    # 3. Um lado reescreveu item da base: o original fica (a base) e o reescrito também (F50)
    with tempfile.TemporaryDirectory() as t:
        r = _repo_com_conflito(
            t, P,
            _log("execucoes", [{"i": 1}, {"i": 2}], **E),
            _log("execucoes", [{"i": 1}, {"i": 99}, {"i": 3}], **E),   # reescreveu o 2
            _log("execucoes", [{"i": 1}, {"i": 2}, {"i": 4}], **E))
        res, reg, rec = resolver(repo=r)
        checar("item reescrito não apaga o original: os dois ficam",
               not rec and [x["i"] for x in json.loads((r / P).read_text(encoding="utf-8"))["execucoes"]]
               == [1, 2, 99, 3, 4])

    # 4. NEGATIVO: caminho sem política decidida NÃO é adivinhado
    with tempfile.TemporaryDirectory() as t:
        r = _repo_com_conflito(t, "data/municipios.json",
                               '{"municipios":[{"a":1}]}', '{"municipios":[{"a":2}]}',
                               '{"municipios":[{"a":3}]}')
        res, reg, rec = resolver(repo=r)
        checar("caminho sem resolução conhecida é RECUSADO",
               not res and len(rec) == 1 and "não está decidida" in rec[0])

    # 4b. FILA DE PISTA (05/10/2026): a classe nova. Cada lado acrescentou uma pista; nada se perde.
    def _fila(*pistas):
        return json.dumps({"pistas": list(pistas), "atualizado_em": "2026-10-05"},
                          ensure_ascii=False)

    A = {"id": "a1", "url_final": "https://x/a", "alvo": "1", "tipo": "plano", "nivel": "A",
         "data": "2026-10-04", "origem": "busca_web", "status": "pista"}
    B = {"id": "b1", "url_final": "https://x/b", "alvo": "2", "tipo": "plano", "nivel": "B",
         "data": "2026-10-05", "origem": "imprensa", "status": "pista"}
    C = {"id": "c1", "url_final": "https://x/c", "alvo": "3", "tipo": "estrutura", "nivel": "C",
         "data": "2026-10-05", "origem": "diario", "status": "pista"}

    with tempfile.TemporaryDirectory() as t:
        r = _repo_com_conflito(t, "data/pistas_imprensa.json",
                               _fila(A), _fila(A, B), _fila(A, C))
        res, reg, rec = resolver(repo=r)
        checar("fila de pista: os acréscimos dos DOIS lados entram",
               not rec and len(res) == 1 and "3 pista(s)" in res[0])
        doc = json.loads((pathlib.Path(r) / "data/pistas_imprensa.json").read_text(encoding="utf-8"))
        checar("fila de pista: a união tem as três, na ordem base → nossas → delas",
               [x["id"] for x in doc["pistas"]] == ["a1", "b1", "c1"])

    with tempfile.TemporaryDirectory() as t:
        # Cada lado tocou um CAMPO DIFERENTE da mesma pista: é o caso comum da noite — a triagem
        # escreve `triagem`, o seguimento escreve `seguimento`. Os dois entram.
        r = _repo_com_conflito(t, "data/pistas_imprensa.json",
                               _fila(A),
                               _fila(dict(A, triagem="automatica")),
                               _fila(dict(A, seguimento={"data": "05/10/2026"})))
        res, reg, rec = resolver(repo=r)
        doc = json.loads((pathlib.Path(r) / "data/pistas_imprensa.json").read_text(encoding="utf-8"))
        checar("fila de pista: campos diferentes da mesma pista se MESCLAM",
               not rec and doc["pistas"][0].get("triagem") == "automatica"
               and doc["pistas"][0].get("seguimento", {}).get("data") == "05/10/2026")
        checar("fila de pista: a mescla é contada na saída", "1 mesclada(s)" in res[0])

    with tempfile.TemporaryDirectory() as t:
        # O MESMO campo, valores diferentes: a pergunta é real, e o script não a responde.
        r = _repo_com_conflito(t, "data/pistas_imprensa.json",
                               _fila(A),
                               _fila(dict(A, status="fechada — sem documento")),
                               _fila(dict(A, status="aplicada")))
        res, reg, rec = resolver(repo=r)
        checar("fila de pista: o MESMO campo com valores diferentes é RECUSADO",
               not res and len(rec) == 1 and "qual vence é política" in rec[0])

    with tempfile.TemporaryDirectory() as t:
        # Sem base comum (arquivo nasceu nos dois lados): a união é nossas + delas.
        r = _repo_com_conflito(t, "data/pistas_doe.json", None, _fila(A, B), _fila(A, C))
        res, reg, rec = resolver(repo=r)
        doc = json.loads((pathlib.Path(r) / "data/pistas_doe.json").read_text(encoding="utf-8"))
        checar("fila de pista sem base comum: nada se perde",
               not rec and sorted(x["id"] for x in doc["pistas"]) == ["a1", "b1", "c1"])

    with tempfile.TemporaryDirectory() as t:
        # A trava de 23/09, aplicada à fila: a união nunca é menor que o maior dos lados.
        r = _repo_com_conflito(t, "data/pistas_imprensa.json",
                               _fila(A), _fila(A, B), _fila(A, B, C))
        res, reg, rec = resolver(repo=r)
        doc = json.loads((pathlib.Path(r) / "data/pistas_imprensa.json").read_text(encoding="utf-8"))
        checar("fila de pista: a união nunca é menor que o maior dos lados",
               not rec and len(doc["pistas"]) == 3)

    # 22/10/2026: chave repetida na base não se replica na união; a pista fica uma vez.
    with tempfile.TemporaryDirectory() as t:
        r = _repo_com_conflito(t, "data/pistas_imprensa.json", _fila(A, A), _fila(A, A, C), _fila(A, A, B))
        res, reg, rec = resolver(repo=r)
        doc = json.loads((pathlib.Path(r) / "data/pistas_imprensa.json").read_text(encoding="utf-8"))
        checar("fila de pista: chave repetida na base sai uma vez, sem replicar",
               not rec and [x["id"] for x in doc["pistas"]] == ["a1", "c1", "b1"])

    # 05/10/2026 - as cinco classes que faltavam, e que pararam a triagem das 18:58.
    checar("JSONL do log de buscas tem classe", e_jsonl_que_so_cresce("data/log_buscas/2026-10.jsonl"))
    checar("JSON solto na mesma pasta NAO e tratado como JSONL",
           not e_jsonl_que_so_cresce("data/log_buscas/2026-10.json"))
    checar("JSONL de outra pasta nao entra por engano",
           not e_jsonl_que_so_cresce("data/outro/2026-10.jsonl"))
    _u = unir_jsonl("x.jsonl", "a\nb\n", "a\nb\nc\n", "a\nb\nd\n")
    checar("JSONL une pela base comum", _u[0] == "a\nb\nc\nd\n" and _u[3] == 4)
    checar("JSONL unido nunca e menor que um lado", _u[3] >= max(_u[1], _u[2]))
    checar("JSONL com remocao nao apaga: a base devolve a linha",
           unir_jsonl("x.jsonl", "a\nb\n", "a\n", "a\nb\nd\n")[0] == "a\nb\nd\n")
    checar("F50: ramo que ja uniu a main uma vez une de novo (ordem nao importa)",
           unir_jsonl("x.jsonl", "a\nm1\n", "a\nn1\nm1\n", "a\nm1\nm2\n")[0] == "a\nm1\nn1\nm2\n")
    checar("o funil do dia tem classe", e_contador_que_so_cresce("data/funil/2026-10-05.json"))
    checar("outro json nao entra como contador", not e_contador_que_so_cresce("data/meta.json"))
    _b = '{"data":"2026-10-05","formato_versao":1,"etapas":{"juiz":{"recebidas":10}}}'
    _n = '{"data":"2026-10-05","formato_versao":1,"etapas":{"juiz":{"recebidas":14}}}'
    _d = '{"data":"2026-10-05","formato_versao":1,"etapas":{"juiz":{"recebidas":13},"doe":{"x":2}}}'
    _f = unir_contadores("data/funil/x.json", _b, _n, _d)
    checar("contagem soma os dois acrescimos sobre a base",
           _f[0]["etapas"]["juiz"]["recebidas"] == 17)
    checar("etapa que so um lado tem entra inteira", _f[0]["etapas"]["doe"]["x"] == 2)
    checar("a uniao de contadores nunca fica menor que um lado",
           _f[0]["etapas"]["juiz"]["recebidas"] >= 14)
    try:
        unir_contadores("data/funil/x.json", _b,
                        '{"data":"2026-10-05","formato_versao":1,"etapas":{"juiz":{"recebidas":9}}}',
                        _d)
        checar("decremento e RECUSADO", False)
    except Recusa:
        checar("decremento e RECUSADO", True)
    try:
        unir_contadores("data/funil/x.json", _b, _n,
                        '{"data":"2026-10-04","formato_versao":1,"etapas":{"juiz":{"recebidas":13}}}')
        checar("campo fora de etapas divergente e RECUSADO", False)
    except Recusa:
        checar("campo fora de etapas divergente e RECUSADO", True)
    _v1, _v2 = {"na_fila": 1, "gravado_em": "2026-10-05T07:00:00"}, {"na_fila": 2, "gravado_em": "2026-10-05T08:00:00"}
    _fv = lambda v: json.dumps({"data": "2026-10-05", "formato_versao": 1, "etapas": {}, **({"verificador_imprensa": v} if v else {})})
    checar("secao-retrato: so um lado mudou, vence o que mudou",
           unir_contadores("data/funil/x.json", _fv(None), _fv(_v1), _fv(None))[0]["verificador_imprensa"] == _v1)
    checar("secao-retrato: os dois mudaram, vence o gravado_em mais novo",
           unir_contadores("data/funil/x.json", _fv(None), _fv(_v2), _fv(_v1))[0]["verificador_imprensa"] == _v2)
    checar("o painel da noite e log que so cresce, pela chave `noites`",
           LOGS_QUE_SO_CRESCEM.get("data/painel_da_noite.json") == "noites")
    # F44: os dois lados podaram a cabeça da base (o corte de 400): une, e a base não se perde.
    with tempfile.TemporaryDirectory() as t:
        _l = lambda e, n, i: {"elo": e, "noite": n, "inicio": i}
        _base = [_l("a", "2026-10-11", "01:00"), _l("b", "2026-10-11", "01:10")]
        r = _repo_com_conflito(
            t, "data/painel_da_noite.json",
            json.dumps({"noites": _base}),
            json.dumps({"noites": _base[1:] + [_l("c", "2026-10-12", "01:05")]}),
            json.dumps({"noites": _base[1:] + [_l("d", "2026-10-12", "01:44")]}))
        res, reg, rec = resolver(repo=r)
        _f = json.loads((r / "data/painel_da_noite.json").read_text(encoding="utf-8"))["noites"]
        checar("F44: painel com cabeça podada nos dois lados é UNIDO, não recusado",
               not rec and [x["elo"] for x in _f] == ["a", "b", "c", "d"])
    checar("o resumo do log e o card de municipios sao regeneraveis",
           e_regeneravel("data/log_buscas_resumo.json") and e_regeneravel("data/municipios_card.json"))

    checar("data/pistas_revisao.json segue DERIVADO, não fila (ele é função da fila)",
           "data/pistas_revisao.json" in REGENERAVEIS
           and "data/pistas_revisao.json" not in FILAS_DE_PISTA)

    # 5. NEGATIVO: mudança de formato no meio do conflito não passa
    with tempfile.TemporaryDirectory() as t:
        r = _repo_com_conflito(
            t, P,
            _log("execucoes", [{"i": 1}], formato_versao=2, formato="v2"),
            _log("execucoes", [{"i": 1}, {"i": 2}], formato_versao=2, formato="v2"),
            _log("execucoes", [{"i": 1}, {"i": 3}], formato_versao=3, formato="v3"))
        res, reg, rec = resolver(repo=r)
        checar("divergência nos campos fora da lista é RECUSADA",
               not res and len(rec) == 1 and "mudança de formato" in rec[0])

    # 6. derivado resolve com a versão de cima e é NOMEADO para regeneração
    with tempfile.TemporaryDirectory() as t:
        r = _repo_com_conflito(t, "docs/MANIFEST_SHA256.txt",
                               "a\nb\n", "a\nDE_CIMA\n", "a\nDA_RODADA\n")
        res, reg, rec = resolver(repo=r)
        checar("derivado é resolvido com a versão de cima",
               not rec and (r / "docs/MANIFEST_SHA256.txt").read_text(encoding="utf-8")
               == "a\nDE_CIMA\n")
        checar("derivado é nomeado para regeneração",
               reg == ["docs/MANIFEST_SHA256.txt"])

    # 6b. derivado com gerador próprio (11/10/2026): regera a partir da fonte já unida
    with tempfile.TemporaryDirectory() as t:
        r = _repo_com_conflito(t, "docs/SAUDE_PIPELINE.md", "a\n", "a\nNOSSO\n", "a\nDELES\n")
        (r / "scripts").mkdir(exist_ok=True)
        (r / "scripts" / "gerar_saude_pipeline.py").write_text(
            "import pathlib\npathlib.Path('docs/SAUDE_PIPELINE.md').write_text('REGERADO\\n', "
            "encoding='utf-8', newline='\\n')\n", encoding="utf-8", newline="\n")
        res, reg, rec = resolver(repo=r)
        checar("painel de saúde é REGERADO, não escolhido de um lado",
               not rec and (r / "docs/SAUDE_PIPELINE.md").read_text(encoding="utf-8") == "REGERADO\n"
               and not em_conflito(repo=r))
    with tempfile.TemporaryDirectory() as t:
        r = _repo_com_conflito(t, "docs/SAUDE_PIPELINE.md", "a\n", "a\nNOSSO\n", "a\nDELES\n")
        (r / "scripts").mkdir(exist_ok=True)
        (r / "scripts" / "gerar_saude_pipeline.py").write_text(
            "raise SystemExit(3)\n", encoding="utf-8", newline="\n")
        res, reg, rec = resolver(repo=r)
        checar("gerador que falha RECUSA o derivado (não adivinha)",
               len(rec) == 1 and "falhou" in rec[0])

    # 7. a base pode não existir (arquivo criado dos dois lados) e ainda assim unir
    with tempfile.TemporaryDirectory() as t:
        r = _repo_com_conflito(
            t, P, None,
            _log("execucoes", [{"i": 1}], **E),
            _log("execucoes", [{"i": 2}], **E))
        res, reg, rec = resolver(repo=r)
        d = json.loads((r / P).read_text(encoding="utf-8")) if not rec else {}
        checar("sem base comum, a união é nosso + deles",
               not rec and [x["i"] for x in d["execucoes"]] == [1, 2])

    # 9. §252: derivado sob prefixo declarado resolve, em vez de ser recusado. O caso real da
    #    rodada de 27/09 às 08h29, que recusou dados-abertos/verificacao_municipal.csv.
    with tempfile.TemporaryDirectory() as t:
        r = _repo_com_conflito(t, "dados-abertos/verificacao_municipal.csv",
                               "a\nb\n", "a\nDE_CIMA\n", "a\nDA_RODADA\n")
        res, reg, rec = resolver(repo=r)
        checar("derivado sob dados-abertos/ é RESOLVIDO, não recusado",
               not rec and reg == ["dados-abertos/verificacao_municipal.csv"])
        checar("e resolve com a versão de cima",
               (r / "dados-abertos/verificacao_municipal.csv").read_text(encoding="utf-8")
               == "a\nDE_CIMA\n")

    # 29/10/2026: recusa repetida da MESMA pista são linhas distintas; a união não colapsa e
    #    recalcula `total`.
    with tempfile.TemporaryDirectory() as t:
        rep = {"url": "https://x.gov.br/a", "alvo": "1", "motivo": "m"}
        _rj = lambda lst: json.dumps({"rejeitadas": lst, "total": len(lst), "atualizado_em": "2026-10-29"})
        r = _repo_com_conflito(t, "data/pistas_rejeitadas.json", _rj([dict(rep), dict(rep)]),
                               _rj([dict(rep), dict(rep), {"url": "n"}]), _rj([dict(rep), dict(rep), {"url": "d"}]))
        res, reg, rec = resolver(repo=r)
        d = json.loads((r / "data/pistas_rejeitadas.json").read_text(encoding="utf-8")) if not rec else {}
        checar("pistas_rejeitadas: repetidas contam, nada colapsa, total recalculado",
               not rec and len(d.get("rejeitadas", [])) == 4 and d["total"] == 4)

    # 10. NEGATIVO: caminho que NÃO é derivado nem log declarado segue recusado. O prefixo novo
    #     não pode ter virado uma porta larga.
    with tempfile.TemporaryDirectory() as t:
        r = _repo_com_conflito(t, "data/municipios.json", '[]', '[1]', '[2]')
        res, reg, rec = resolver(repo=r)
        checar("data/municipios.json segue RECUSADO (política não decidida)",
               not res and len(rec) == 1 and "não está decidida" in rec[0])

    # 8. Execuções IDÊNTICAS são tentativas distintas e CONTAM (união pela base, nunca por conteúdo).
    #    Cada lado traz também uma execução só sua, senão o git mescla limpo e não há conflito.
    with tempfile.TemporaryDirectory() as t:
        igual = {"municipio": "Recife", "consulta": "plano de contingência", "achou": 0}
        r = _repo_com_conflito(
            t, P,
            _log("execucoes", [], **E),
            _log("execucoes", [dict(igual), {"i": "nosso"}], **E),
            _log("execucoes", [dict(igual), {"i": "deles"}], **E))
        res, reg, rec = resolver(repo=r)
        d = json.loads((r / P).read_text(encoding="utf-8")) if not rec else {"execucoes": []}
        iguais = sum(1 for x in d["execucoes"] if x.get("municipio") == "Recife")
        checar("duas execuções idênticas são DUAS tentativas, não uma "
               "(nunca deduzir por conteúdo)", len(d["execucoes"]) == 4 and iguais == 2)

    # F55: os dois índices que todo elo escreve se unem; nada de um lado se perde.
    def _doc(chave, d):
        return json.dumps({"_governanca": "x", chave: d})
    with tempfile.TemporaryDirectory() as t:
        EV = "data/evidencias.json"
        r = _repo_com_conflito(t, EV, _doc("itens", {"a": {"ocr": 0}}),
                               _doc("itens", {"a": {"ocr": 1}, "b": {"x": 1}}),
                               _doc("itens", {"a": {"ocr": 0}, "c": {"x": 2}}))
        res, reg, rec = resolver(repo=r)
        d = json.loads((r / EV).read_text(encoding="utf-8")) if not rec else {"itens": {}}
        checar("F55: índice de evidências une as entradas novas e a mudança de um lado só",
               not rec and d["itens"] == {"a": {"ocr": 1}, "b": {"x": 1}, "c": {"x": 2}})
    with tempfile.TemporaryDirectory() as t:
        CL = "CHANGELOG.md"
        cab = "# Changelog\n\nintro.\n\n"
        e1, e2 = "## 2026-11-06 · A · texto a", "## 2026-11-05 · B · texto b"
        r = _repo_com_conflito(t, CL, cab + e1 + "\n\n" + e2 + "\n",
                               cab + "## 2026-11-07 · N · nossa\n\n" + e1 + "\n\n" + e2 + "\n",
                               cab + "## 2026-11-07 · D · deles\n\n" + e1 + "\n\n" + e2 + " (corrigida)\n")
        res, reg, rec = resolver(repo=r)
        texto_cl = (r / CL).read_text(encoding="utf-8") if not rec else ""
        checar("CHANGELOG: as entradas novas dos dois lados entram, as de cima primeiro (a reescrita de um "
               "título conta como nova), e a base que os dois mantêm segue",
               not rec and texto_cl == cab + "## 2026-11-07 · N · nossa\n\n## 2026-11-07 · D · deles\n\n"
               + e2 + " (corrigida)\n\n" + e1 + "\n")
        pathlib.Path(t, "c").mkdir()
        r2 = _repo_com_conflito(t + "/c", CL, cab + e1 + "\n\ncorpo\n", cab + e1 + "\n\ncorpo x\n", cab + e1 + "\n\ncorpo y\n")
        res, reg, rec = resolver(repo=r2)
        checar("CHANGELOG: a mesma entrada editada nos dois lados é recusada", bool(rec) and "editada" in rec[0])
    with tempfile.TemporaryDirectory() as t:
        W = "https://web.archive.org/web/*/https://x.gov.br/p.pdf"
        r = _repo_com_conflito(t, EV, _doc("itens", {"a": {"wayback": None}}),
                               _doc("itens", {"a": {"wayback": "tentativa falhou (HTTPError)"}}),
                               _doc("itens", {"a": {"wayback": W}}))
        res, reg, rec = resolver(repo=r)
        d = json.loads((r / EV).read_text(encoding="utf-8")) if not rec else {"itens": {}}
        checar("evidências: o mesmo documento preservado por dois lotes — a cópia aceita pelo Wayback vence a tentativa falhada",
               not rec and d["itens"]["a"]["wayback"] == W)
    ok_ = {"data": "21/11/2026", "via": "B4", "falhas": []}
    f403, frst = ({"data": "21/11/2026", "via": "", "falhas": [f"pagina: {e}"], "tentativas": 1}
                  for e in ("HTTPError 403", "ConnectionResetError"))
    checar("seguimento: a recusa da fonte vence; no mesmo dia, a leitura que abriu vence a falha; duas falhas somam",
           _seguimento_que_vence(ok_, f403) is f403 and _seguimento_que_vence(frst, ok_) is ok_
           and _seguimento_que_vence({**ok_, "data": "22/11/2026"}, f403) is f403
           and _seguimento_que_vence({**frst, "data": "20/11/2026"}, ok_) is ok_
           and len(_seguimento_que_vence(frst, {**frst, "falhas": ["pagina: URLError"]})["falhas"]) == 2)
    with tempfile.TemporaryDirectory() as t:
        PB = "data/planos_busca/DF.json"
        pl = lambda g, m: json.dumps({"gerado_em": g, "municipios": m})
        s0 = {"consultado_em": "2026-10-26", "situacao": "erro"}
        r = _repo_com_conflito(t, PB, pl("2026-10-26", {"5300108": {"S16": s0}}),
                               pl("2026-10-27", {"5300108": {"S16": s0, "S20": {"situacao": "erro"}}}),
                               pl("2026-10-26", {"5300108": {"S16": {**s0, "situacao": "lido"}, "S22": {"situacao": "lido"}}}))
        res, reg, rec = resolver(repo=r)
        d = json.loads((r / PB).read_text(encoding="utf-8")) if not rec else {"municipios": {}}
        m = d["municipios"].get("5300108") or {}
        checar("planos_busca: une município×fonte pela base comum, sem perder fonte de nenhum lado",
               not rec and sorted(m) == ["S16", "S20", "S22"] and m["S16"]["situacao"] == "lido"
               and d.get("gerado_em") == "2026-10-27")
    with tempfile.TemporaryDirectory() as t:
        r = _repo_com_conflito(t, PB, pl("a", {"1": {"S16": s0}}),
                               pl("a", {"1": {"S16": {**s0, "situacao": "x"}}}),
                               pl("a", {"1": {"S16": {**s0, "situacao": "y"}}}))
        res, reg, rec = resolver(repo=r)
        checar("planos_busca: a mesma fonte lida diferente nos dois lados é recusada", bool(rec))
    with tempfile.TemporaryDirectory() as t:
        S2 = "data/s2id_busca_dirigida.json"
        s2 = lambda g, m: json.dumps({"gerado_em": g, "municipios": m})
        a = {"consultado_em": "2026-11-07", "situacao": "lido", "candidatos": 5}
        r = _repo_com_conflito(t, S2, s2("2026-11-06", {"1": a}),
                               s2("2026-11-07", {"1": a, "2": {**a, "situacao": "nao_verificado"}}),
                               s2("2026-11-07", {"1": a, "3": a}))
        res, reg, rec = resolver(repo=r)
        d = json.loads((r / S2).read_text(encoding="utf-8")) if not rec else {"municipios": {}}
        checar("s2id_busca_dirigida: lotes paralelos do cadastro unem os municípios de cada lado",
               not rec and sorted(d["municipios"]) == ["1", "2", "3"] and d["gerado_em"] == "2026-11-07")
    with tempfile.TemporaryDirectory() as t:
        PDF = "MARE_Indice_Documentacao.pdf"
        r = _repo_com_conflito(t, PDF, b"%PDF-1.4 \x93base", b"%PDF-1.4 \x93nosso", b"%PDF-1.4 \x93deles")
        res, reg, rec = resolver(repo=r)
        checar("binário derivado (PDF da cadeia): versão de cima e regenerar, sem derrubar o resolvedor",
               not rec and (r / PDF).read_bytes() == b"%PDF-1.4 \x93nosso" and PDF in reg)
        pathlib.Path(t, "b").mkdir()
        r2 = _repo_com_conflito(t + "/b", "data/x.bin", b"\x93a", b"\x93b", b"\x93c")
        res, reg, rec = resolver(repo=r2)
        checar("binário sem política é recusado, não adivinhado", bool(rec) and "binário" in rec[0])
    with tempfile.TemporaryDirectory() as t:
        DE = "data/doe_edicoes/PB.json"
        ed = lambda em, e, c: json.dumps({"edicoes": e, "canal2": {"situacao": c}, "atualizado_em": em})
        d1 = {"decisao": "vazio", "em": "05/11/2026", "motivo": "timeout"}
        r = _repo_com_conflito(t, DE, ed("2026-11-05", {"2026-11-03": d1}, "aberto"),
                               ed("2026-11-07", {"2026-11-03": {**d1, "em": "07/11/2026"}, "2026-11-06": {"decisao": "lida"}}, "aberto"),
                               ed("2026-11-06", {"2026-11-03": {"decisao": "lida", "em": "06/11/2026"},
                                                 "2026-11-04": {"decisao": "sem_edicao_na_data"}}, "sondando"))
        res, reg, rec = resolver(repo=r)
        d = json.loads((r / DE).read_text(encoding="utf-8")) if not rec else {"edicoes": {}}
        checar("doe_edicoes: une as datas dos dois lados; a mesma data relida vence pela leitura mais "
               "recente; canal2 e carimbo vêm do lado mais recente",
               not rec and sorted(d["edicoes"]) == ["2026-11-03", "2026-11-04", "2026-11-06"]
               and d["edicoes"]["2026-11-03"]["em"] == "07/11/2026"
               and d["atualizado_em"] == "2026-11-07" and d["canal2"] == {"situacao": "aberto"})
    with tempfile.TemporaryDirectory() as t:
        DO = "data/doe_ocorrencias.json"
        r = _repo_com_conflito(t, DO, _doc("ufs", {"PE": {"2026-10-01": {"achados": []}}}),
                               _doc("ufs", {"PE": {"2026-10-01": {"achados": []}}, "SE": {}}),
                               _doc("ufs", {"PE": {"2026-10-01": {"achados": []}, "2026-10-02": {"achados": [1]}}}))
        res, reg, rec = resolver(repo=r)
        d = json.loads((r / DO).read_text(encoding="utf-8")) if not rec else {"ufs": {}}
        checar("doe_ocorrencias: une UF nova de um lado e edição nova do outro, pela base comum",
               not rec and "SE" in d["ufs"] and sorted(d["ufs"]["PE"]) == ["2026-10-01", "2026-10-02"])
    with tempfile.TemporaryDirectory() as t:
        RB = "data/robots_registro.json"
        ac = lambda u: {"url": u, "quando": u}
        h0 = {"total_acessos": 1, "acessos": [ac("0")], "ultimo_acesso": "2026-10-13", "primeiro_acesso": "2026-09-28"}
        r = _repo_com_conflito(t, RB, _doc("hosts", {"x.br": h0}),
                               _doc("hosts", {"x.br": {**h0, "total_acessos": 2, "acessos": [ac("0"), ac("1")], "ultimo_acesso": "2026-10-14"}}),
                               _doc("hosts", {"x.br": {**h0, "total_acessos": 3, "acessos": [ac("0"), ac("2"), ac("3")]}, "y.br": h0}))
        res, reg, rec = resolver(repo=r)
        d = json.loads((r / RB).read_text(encoding="utf-8")) if not rec else {"hosts": {}}
        x = d["hosts"].get("x.br") or {}
        checar("F55: registro de robots soma os acessos dos dois lados, sem perder host",
               not rec and x.get("total_acessos") == 4 and len(x.get("acessos") or []) == 4
               and x.get("ultimo_acesso") == "2026-10-14" and "y.br" in d["hosts"])
    with tempfile.TemporaryDirectory() as t:
        LV = "data/fontes_consultadas.json"
        f = lambda fonte, dia: {"fonte": fonte, "data": dia, "resultado": "r"}
        m0 = {"nivel_verificacao": "nacional", "ultima_verificacao": "2026-10-13", "fontes": [f("DOU", "2026-10-13")]}
        r = _repo_com_conflito(t, LV, _doc("municipios", {"1": m0}),
                               _doc("municipios", {"1": {**m0, "ultima_verificacao": "2026-10-15",
                                                         "fontes": m0["fontes"] + [f("QD", "2026-10-15")]}}),
                               _doc("municipios", {"1": {**m0, "nivel_verificacao": "estadual", "ultima_verificacao": "2026-10-14",
                                                         "fontes": m0["fontes"] + [f("Busca web", "2026-10-14")]}}))
        res, reg, rec = resolver(repo=r)
        m = json.loads((r / LV).read_text(encoding="utf-8"))["municipios"]["1"] if not rec else {}
        checar("F58: livro de fontes une as consultas dos dois lados; nível não rebaixa",
               [x["fonte"] for x in m.get("fontes", [])] == ["DOU", "Busca web", "QD"]
               and m.get("nivel_verificacao") == "estadual" and m.get("ultima_verificacao") == "2026-10-15")

    # 25/10/2026 (decisão da central, item 7): a regra por campo, caso a caso.
    base = {"id": 1, "juiz": None, "busca_web_espera": "a", "rejeitada_em": "2026-10-10"}
    nos = dict(base, juiz={"promove": False, "julgado_em": "2026-10-20"}, rejeitada_em="2026-10-12",
               busca_web_espera="a2")
    dele = dict(base, juiz={"promove": True, "julgado_em": "2026-10-24"}, rejeitada_em="2026-10-11",
                busca_web_espera="b")
    m = _mesclar_pista(base, nos, dele)
    checar("regra 7: juiz vence o veredito de julgado_em mais recente", m["juiz"]["promove"] is True)
    checar("regra 7: o veredito que perdeu vai para juiz_historico (nada se perde)",
           m.get("juiz_historico") == [{"promove": False, "julgado_em": "2026-10-20"}])
    checar("regra 7: rejeitada_em vence a data mais antiga", m["rejeitada_em"] == "2026-10-11")
    checar("F100: buscador2_em e busca_veiculo_em vencem a data mais nova (última passada)",
           _mesclar_pista({"id": 1}, {"id": 1, "buscador2_em": "2026-11-24", "busca_veiculo_em": "2026-11-20"},
                          {"id": 1, "buscador2_em": "2026-11-23", "busca_veiculo_em": "2026-11-24"})
           == {"id": 1, "buscador2_em": "2026-11-24", "busca_veiculo_em": "2026-11-24"})
    checar("F101: fechada_em (fechamento pelo seguidor) vence o primeiro fechamento",
           _mesclar_pista({"id": 1}, {"id": 1, "fechada_em": "2026-11-26"}, {"id": 1, "fechada_em": "2026-11-25"})
           == {"id": 1, "fechada_em": "2026-11-25"})
    checar("regra 7: busca_web_espera (estado de fila) vence o lado da main", m["busca_web_espera"] == "a2")
    try:
        _mesclar_pista(base, dict(base, juiz={"x": 1, "julgado_em": "2026-10-24"}),
                       dict(base, juiz={"x": 2, "promove": True, "julgado_em": "2026-10-24"}))
        recusou = False
    except Recusa:
        recusou = True
    checar("regra 7: promoção e recusa na mesma data são recusadas, não adivinhadas", recusou)
    # robo-registro#483 (27/11): duas rodadas no mesmo dia; o veredito vem inteiro de um lado.
    _t = lambda m: [{"em": "2026-11-04", "motivo": "documento_inacessivel"}] + ([{"em": "2026-11-27", "motivo": m}] if m else [])
    _b = {"id": 1, "status": "na fila", "proxima_tentativa_em": "2026-11-25", "juiz_tentativas": _t(None)}
    _v = lambda m: dict(_b, juiz={"promove": False, "motivo": m, "julgado_em": "2026-11-27"},
                        status="recusada: " + m, juiz_tentativas=_t(m))
    _adia = dict(_b, proxima_tentativa_em="2026-12-04", juiz_tentativas=_t("documento_inacessivel"))
    m = _mesclar_pista(_b, _v("uf_do_dominio_diverge"), {k: v for k, v in _v("citacao_incompleta").items()
                                                         if k != "proxima_tentativa_em"})
    checar("#483: duas recusas no mesmo dia, vence a da main inteira; a outra vai para juiz_historico; "
           "as duas tentativas ficam", m["juiz"]["motivo"] == m["status"][10:] == "uf_do_dominio_diverge"
           and m["juiz_historico"][0]["motivo"] == "citacao_incompleta" and len(m["juiz_tentativas"]) == 3)
    m = _mesclar_pista(_b, _adia, {k: v for k, v in _v("citacao_incompleta").items() if k != "proxima_tentativa_em"})
    checar("#483: veredito vence adiamento técnico, sem proxima_tentativa_em",
           m["juiz"]["motivo"] == "citacao_incompleta" and "proxima_tentativa_em" not in m
           and len(m["juiz_tentativas"]) == 3)

    # D2 (central, 23/11/2026): `julgamento_automatico`, uma checagem por linha da regra.
    _j = lambda d, dt: {"decisao": d, "data": dt, "motivo": d}
    _jm = lambda n, d: _mesclar_pista({"id": 1}, dict(id=1, julgamento_automatico=n),
                                      dict(id=1, julgamento_automatico=d))["julgamento_automatico"]
    checar("D2: APLICADA vence ABSTENCAO, dos dois lados",
           _jm(_j("ABSTENCAO", "22/11/2026"), _j("APLICADA", "01/11/2026"))["decisao"] == "APLICADA"
           and _jm(_j("APLICADA", "01/11/2026"), _j("ABSTENCAO", "22/11/2026"))["decisao"] == "APLICADA")
    checar("D2: duas ABSTENCAO, vence a data mais nova (dd/mm/aaaa, não texto)",
           _jm(_j("ABSTENCAO", "09/12/2026"), _j("ABSTENCAO", "10/11/2026"))["data"] == "09/12/2026")
    checar("D2: duas ABSTENCAO no mesmo dia, vale a da main",
           _jm(dict(_j("ABSTENCAO", "22/11/2026"), motivo="m"), _j("ABSTENCAO", "22/11/2026"))["motivo"] == "m")
    _fj = lambda *js: json.dumps({"pistas": [dict(url=f"https://x.gov.br/{i}", alvo="PA", **j) for i, j in enumerate(js)]})
    _a, _b2 = {"julgamento_automatico": _j("APLICADA", "20/11/2026")}, {"julgamento_automatico": _j("APLICADA", "22/11/2026")}
    _u = unir_fila_de_pistas("data/pistas_imprensa.json", _fj({}, {}), _fj(dict(_a, x="main"), {}),
                             _fj(dict(_b2, x="elo"), {"y": 1}, {"z": 2}))[0]["pistas"]
    checar("D2: duas APLICADA diferentes deixam a pista como na main, e o resto da fila une",
           _u[0] == dict(url="https://x.gov.br/0", alvo="PA", x="main", **_a) and _u[1].get("y") == 1 and len(_u) == 3)
    _u = unir_fila_de_pistas("data/pistas_imprensa.json", _fj(_a), _fj({}), _fj(_b2))[0]["pistas"]
    checar("D2: caso que a regra não cobre (removido de um lado) deixa a pista como na main", "julgamento_automatico" not in _u[0])

    b = {"gerado_em": "2026-11-14", "fontes": {"a": {"status": "coletado", "em": "13"}, "b": {"status": "lacuna"}}, "espin": {"n": 1}}
    n = {"gerado_em": "2026-11-15", "fontes": {"a": {"status": "coletado", "em": "15"}, "b": {"status": "lacuna"}}, "espin": {"n": 1}}
    d = {"gerado_em": "2026-11-14", "fontes": {"a": {"status": "coletado", "em": "13"}, "b": {"status": "coletado"},
                                              "c": {"status": "lacuna"}}, "espin": {"n": 2}}
    u = unir_secoes(b, n, d)
    checar("por seção: cada lado entra com o que tocou, entrada nova fica e o carimbo é o mais recente",
           u == {"gerado_em": "2026-11-15", "fontes": {"a": {"status": "coletado", "em": "15"}, "b": {"status": "coletado"},
                                                        "c": {"status": "lacuna"}}, "espin": {"n": 2}})
    try:
        unir_secoes(b, dict(n, espin={"n": 3}), d)
        recusou = False
    except Recusa:
        recusou = True
    checar("por seção: o mesmo campo com valores diferentes dos dois lados é recusado", recusou)
    _o = lambda u, r, h: {"ultima_deteccao": u, "reavaliada_em": r, "hash": h}
    checar("fonte suspensa: vence a observação mais recente, com o hash que ela viu",
           unir_secoes({"f": {"x": _o("24", "26", "a")}}, {"f": {"x": _o("26", "26", "b")}},
                       {"f": {"x": _o("27", "27", "c")}}) == {"f": {"x": _o("27", "27", "c")}})
    try:
        unir_secoes({"x": _o("24", "24", "a")}, {"x": _o("27", "25", "b")}, {"x": _o("25", "27", "c")})
        recusou = False
    except Recusa:
        recusou = True
    checar("fonte suspensa: observação que não domina nos dois carimbos é recusada", recusou)
    with tempfile.TemporaryDirectory() as _t:
        _d = pathlib.Path(_t) / "r.json"
        _r = lambda g, x: json.dumps({"gerado_em": g, "x": x})
        unir_e_gravar(RETRATOS[0], _r("2026-11-15 06:00", 0), _r("2026-11-15 08:00", "main"), _r("2026-11-15 07:00", "elo"), _d)
        mais_novo = json.loads(_d.read_text())["x"]
        unir_e_gravar(RETRATOS[1], _r("2026-11-14", 0), _r("2026-11-15", "main"), _r("2026-11-15", "elo"), _d)
        checar("retrato: vale o de carimbo mais recente; no empate, o do elo que acabou de coletar",
               (mais_novo, json.loads(_d.read_text())["x"]) == ("main", "elo"))
    _chamadas = []
    _falso = lambda args, entrada=None: (_chamadas.append(args), type("R", (), {"returncode": 0, "stdout": '[{"title": "Mesclagem recusada: data/a.json", "number": 7}]'})())[1]
    _ps = lambda *c: {"url": "https://x.gov.br/p", "alvo": c[0], "consulta": c[1], "registrado_em": c[2]}
    _fs = lambda *ps: json.dumps({"pistas": list(ps)})
    _b = [_ps("funil-saude/CE", "plancon", "01/10/2026"), _ps("funil-saude/CE", "doe_saude", "13/10/2026")]
    _u = unir_fila_de_pistas("data/pistas_imprensa_saude.json", _fs(*_b), _fs(*_b, _ps("funil-saude/PA", "plancon", "15/11/2026")),
                             _fs(*_b, _ps("funil-saude/CE", "plancon", "15/11/2026")))
    checar("fila de saúde: a mesma URL em alvo, consulta ou dia diferentes são entradas distintas, e as duas rodadas entram",
           (_u[1], _u[2], _u[3]) == (3, 3, 4))
    checar("recusa vira Issue por arquivo, uma só enquanto estiver aberta",
           avisar_recusa(["data/a.json: caminho sem resolução conhecida", "data/b.json: caminho sem resolução conhecida"],
                         gh=_falso) == ["Mesclagem recusada: data/b.json"])
    _chamadas.clear()
    avisar_recusa([], ["data/a.json: unido pela base", "data/c.json: unido pela base"], gh=_falso)
    checar("arquivo que volta a se unir fecha a sua Issue, e só a sua",
           [c[2] for c in _chamadas if c[:2] == ["issue", "close"]] == ["7"])

    if falhas:
        print(f"\n✗ UNIÃO DE CONFLITO: {len(falhas)} falha(s).")
        return 1
    print("\n✓ UNIÃO DE CONFLITO OK — une o que sabe pela base comum, recusa o resto.")
    return 0


def avisar_recusa(recusados: list, resolvidos: list = (), gh=None) -> list:
    """Uma Issue por arquivo recusado (`scripts/avisos.py`): a recusa deixa de viver só no log de um run
    vermelho (15/11/2026: três recusas derrubaram a rodada semanal sem aviso). O arquivo que volta a se unir
    fecha a sua (24/11/2026: nada fechava). Devolve os títulos abertos."""
    from scripts import avisos
    gh = gh or avisos._gh
    abertas, feitas = avisos.issues_abertas(gh), []
    for linha in recusados if abertas is not None else []:
        caminho, _, motivo = str(linha).partition(": ")
        titulo = f"Mesclagem recusada: {caminho}"
        if avisos.avisar(titulo, f"O elo perdeu o commit porque `{caminho}` conflitou e não tem política de "
                         f"mesclagem ({motivo}). O trabalho foi para o artefato do run. Declarar a política em "
                         f"`scripts/unir_conflito_de_rodada.py`.", gh=gh, abertas=abertas) == "aberta":
            feitas.append(titulo)
    for linha in resolvidos if abertas is not None else []:
        avisos.avisar(f"Mesclagem recusada: {str(linha).partition(': ')[0]}", gh=gh, abertas=abertas,
                      ao_fechar="O arquivo voltou a se unir numa rodada. Fechada.")
    return feitas


def main() -> int:
    if "--autoteste" in sys.argv[1:]:
        return autoteste()

    resolvidos, regenerar, recusados = resolver()
    if not resolvidos and not recusados:
        print("Nada em conflito.")
        return 0
    for r in resolvidos:
        print(f"  resolvido  {r}")
    for r in recusados:
        print(f"  RECUSADO   {r}")
    if regenerar:
        print("REGENERAR=" + " ".join(regenerar))
    try:
        avisar_recusa(recusados, resolvidos)
    except Exception as e:  # noqa: BLE001 — o aviso é do GitHub; a recusa já está no log
        print(f"::warning::aviso de recusa não enviado: {type(e).__name__}")
    if recusados:
        print(f"::error::{len(recusados)} caminho(s) sem resolução conhecida; a rodada não "
              f"comita. Adivinhar a mesclagem apagaria dado sem aviso.")
        return 2
    print(f"{len(resolvidos)} caminho(s) resolvido(s).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
