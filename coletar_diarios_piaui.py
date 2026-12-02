#!/usr/bin/env python3
"""
coletar_diarios_piaui.py
========================
Diário Oficial dos Municípios do Piauí (`diarioficialdosmunicipios.org`, Teresina): o diário em que as
prefeituras piauienses publicam os atos, consultado pela busca pública da própria página
(`consulta/ConPublicacaoGeral/ConPublicacaoGeral.php`, ScriptCase).

POR QUE EXISTE (01/12/2026): o portal publica os decretos de centenas de prefeituras do Piauí e nenhum leitor do
MARÉ o lia. Em Fronteiras e Patos do Piauí o decreto de situação de emergência estava lá ("Decreto 025-26
Situacao de Emergencia", 15/07/2026; "Decreto 019-26", 29/09/2026), e em Paulistana, Santa Luz e Marcolândia, com
reconhecimento federal, os decretos do período têm título só com o número: o assunto está no PDF.

COMO LÊ: a busca exige o município; os nomes são os da lista do próprio formulário, casados à referência do IBGE.
Para cada município e cada termo do nome do documento ("decreto", "conting"), a grade da janela é lida página a
página; cada linha leva ao PDF do próprio documento (o recorte da edição), que é baixado, preservado e lido.
Decreto pela regra única (`classificar_trechos`) entra em `atos_resposta.json`; plano de contingência vira pista
pela porta única.

O QUE NÃO LÊ: a página de edições anteriores, que exige captcha (Cloudflare Turnstile) e por isso fica de fora,
como toda recusa. A busca pública não tem captcha nem login.

O que nunca faz: gravar em municipios.json, estados.json, indice.json ou saude; disfarçar o cliente (a sessão é a
de `coletar_diarios_consorciados`, cliente identificado, com a espera e o detector de muro de todos).

USO
  python3 coletar_diarios_piaui.py --autoteste
  python3 coletar_diarios_piaui.py [--desde 2026-06-29 | --ultimos-dias 8] [--limite N]
"""
import html as html_lib
import re, sys, time, urllib.parse
from html.parser import HTMLParser

from coletores_base import (buscar, carimbar_atos, preservar_evidencia, log_busca, registrar_lacuna, desde_de,
                            marcar_fonte_consultada, referencia_ibge, ler, gravar, rodar_autoteste, hoje_editorial,
                            normalizar_nome, INICIO_DO_CICLO, RAIZ)
from coletar_diarios_consorciados import nova_sessao, sessao_get, sessao_post, extrair_texto_pdf
from coletar_diarios_municipais import classificar_trechos
from coletar_diarios_dosp import trechos_do_texto
from coletar_diarios_agape import br
from scripts.pistas import gravar_lote

FONTE = "Diário Oficial dos Municípios do Piauí"
BASE = "https://www.diarioficialdosmunicipios.org/consulta/ConPublicacaoGeral/ConPublicacaoGeral.php"
TERMOS = ("decreto", "conting")
POR_PAGINA = 10      # a grade do portal devolve dez linhas por página
MAX_PAGINAS = 40
PAUSA = 1.0
_TOTAL = re.compile(r"\[\s*\d+\s+a\s+\d+\s+de\s+(\d+)\s*\]")
_VAZIA = re.compile(r"Registros\s+n[ãa]o\s+encontrados", re.I)
_PDF = re.compile(r"nm_gp_submit5\(\s*'([^']+\.pdf)\s*'", re.I)


class _Formulario(HTMLParser):
    """Os campos do formulário F1 como o navegador os enviaria: input com nome (caixa e rádio só marcados) e o
    `select` com a opção marcada ou a primeira. Guarda também as opções de cada `select`."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.dentro, self.campos, self.opcoes, self._sel = False, {}, {}, None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "form":
            self.dentro = (a.get("name") == "F1")
        elif not self.dentro:
            return
        elif tag == "input" and a.get("name"):
            tipo = (a.get("type") or "text").lower()
            if tipo in ("checkbox", "radio") and "checked" not in a:
                return
            if tipo not in ("button", "submit", "image", "reset"):
                self.campos.setdefault(a["name"], a.get("value") or "")
        elif tag == "select" and a.get("name"):
            self._sel = a["name"]
            self.opcoes[self._sel] = []
        elif tag == "option" and self._sel:
            v = a.get("value") or ""
            self.opcoes[self._sel].append(v)
            if "selected" in a or self._sel not in self.campos:
                self.campos[self._sel] = v

    def handle_endtag(self, tag):
        if tag == "select":
            self._sel = None
        elif tag == "form":
            self.dentro = False


def formulario(pagina: str) -> tuple:
    """(campos, opções por select) do formulário de busca. Função pura."""
    f = _Formulario()
    f.feed(pagina or "")
    return f.campos, f.opcoes


def _chave(nome: str) -> str:
    return " ".join(normalizar_nome(nome).replace("'", " ").split())


def municipios_do_formulario(opcoes: list, ref_pi: dict) -> tuple:
    """({ibge: [valores da opção]}, [opções sem par no IBGE]). O portal grafa sem acento e sem apóstrofo e abrevia
    "do Piauí" em "do Pi"; nada além disso é suposto. A lista tem também itens que não são município (arquivos,
    capa), que ficam sem par. Um município pode ter duas grafias na lista ("Santana do Pi", "Santana do Piaui"):
    as duas são lidas. Função pura."""
    ref = {_chave(n): c for n, c in ref_pi.items()}
    pares, sem = {}, []
    for v in opcoes:
        nome = v.split("##@@")[0].strip()
        if not nome:
            continue
        cod = ref.get(_chave(re.sub(r"\s+do\s+Pi$", " do Piaui", nome, flags=re.I)))
        if cod:
            pares.setdefault(cod, []).append(v)
        else:
            sem.append(nome)
    return pares, sem


_ASSUNTO_DE_RESPOSTA = re.compile(r"emerg|calamid|estiag|seca\b|chuva|enchente|inunda|alag|desastre|defesa\s+civil|"
                                  r"h[íi]dric|abastec|conting", re.I)
_SO_NUMERO = re.compile(r"^\s*decreto\s+n?[ºo°.]*\s*\d+(?:[.-]?[a-z]|\.\d+)?(?:\s*[-./]\s*\d{2,4})?\s*$", re.I)


def vale_ler(titulo: str) -> bool:
    """O documento pode ser o que se procura? Título só com o número ("Decreto 104-26") ou com assunto de
    resposta a emergência, sim; título com outro assunto ("Decreto 078-26 Credito Suplementar"), não: o ato que
    declara emergência leva o assunto no título ou não leva assunto nenhum. Na 1ª varredura (01/12/2026), 1.400
    PDFs em três horas e meia, a maioria de crédito suplementar, nomeação e regulamento. Função pura."""
    return bool(_SO_NUMERO.match(titulo or "") or _ASSUNTO_DE_RESPOSTA.search(titulo or ""))


def mesmo_numero(titulo: str, numero: str) -> bool:
    """O decreto lido é o do título da grade? "Decreto 025-26 Situacao de Emergencia" e "025/2026" sim. Função pura.

    O PDF de cada documento é a PÁGINA da edição onde ele está, e a página traz atos de outras prefeituras (em
    Fronteiras, 15/07/2026, uma portaria de Regeneração ao lado do decreto), em colunas que o texto mistura. Sem
    o número do título, um decreto de outra cidade na mesma página seria atribuído a quem se buscou."""
    t = re.search(r"(\d+)\s*[-./]\s*(\d{2,4})\b", titulo or "")
    n = re.match(r"\D*(\d+)\D+(\d{2,4})\b", numero or "")
    return bool(t and n and int(t.group(1)) == int(n.group(1)) and t.group(2)[-2:] == n.group(2)[-2:])


def campos_da_busca(base: dict, municipio: str, termo: str, desde: str, ate: str) -> dict:
    """O formulário com a prefeitura, o município, o termo no nome do documento e a janela. Função pura."""
    (da, ma, dd), (aa, mm, ad) = desde.split("-"), ate.split("-")
    c = dict(base)
    c.update({"nmgp_opcao": "busca", "bprocessa": "pesq", "nomeentidade": "Prefeitura##@@Prefeitura",
              "nomemunicipio": municipio, "nomedoc": termo, "nomedoc_cond": "qp", "data_cond": "bw",
              "data_dia_de": f"{dd}/{ma}/{da}", "data_dia_ate": f"{ad}/{mm}/{aa}",
              "data_dia": dd, "data_mes": ma, "data_ano": da,
              "data_input_2_dia": ad, "data_input_2_mes": mm, "data_input_2_ano": aa})
    return c


def endereco_da_grade(resposta: str):
    """A resposta da busca manda o quadro da grade abrir `ConPublicacaoGeral.php?nmgp_opcao=pesq&…`; ou None, com a
    mensagem de erro do portal. Função pura."""
    m = re.search(r"\.src\s*=\s*'([^']*nmgp_opcao=pesq[^']*)'", resposta or "")
    if m:
        return urllib.parse.urljoin(BASE, m.group(1)), None
    erro = re.search(r"NM_exibe_erro\('([^']*)'\)", resposta or "")
    return None, (erro.group(1).strip() if erro else "resposta sem a grade")


def _texto(celula: str) -> str:
    return re.sub(r"\s+", " ", html_lib.unescape(re.sub(r"<[^>]+>", " ", celula))).strip()


def linhas_da_grade(pagina: str) -> tuple:
    """([{edicao, data (aaaa-mm-dd), municipio, categoria, documento, identificador, pdf}], total). O PDF é o do
    próprio documento (`…_pag_N.pdf`), não o da edição inteira. Função pura."""
    total = _TOTAL.search(pagina or "")
    saida = []
    for tr in re.findall(r"(?is)<tr[^>]*>(.*?)</tr>", pagina or ""):
        if "<tr" in tr.lower():
            continue
        celulas = re.findall(r"(?is)<td[^>]*>(.*?)</td>", tr)
        txt = [_texto(c) for c in celulas]
        if len(txt) < 10 or not txt[1].isdigit() or not re.fullmatch(r"\d{2}/\d{2}/\d{4}", txt[3]):
            continue
        pdfs = [u.strip() for u in _PDF.findall(tr)]
        doc = [u for u in pdfs if "_pag_" in u] or pdfs[1:] or pdfs
        if not doc:
            continue
        d, m, a = txt[3].split("/")
        saida.append({"edicao": txt[1], "data": f"{a}-{m}-{d}", "municipio": txt[4], "categoria": txt[6],
                      "documento": txt[7], "identificador": txt[9], "pdf": doc[0]})
    return saida, (int(total.group(1)) if total else len(saida))


class SemPublicacaoNoPortal(Exception):
    """O portal responde com a mensagem vazia quando a prefeitura não tem nenhuma publicação nele: Acauã, que publica
    no DIOENET, dá a mesma mensagem de 2020 a hoje e sem termo nenhum; município com publicação e nada no filtro dá a
    grade vazia (Marcolândia, "emerg", 01/12/2026). O município fica fora do canal: nada se conclui sobre ele."""


class Portal:
    """Uma sessão do portal: o formulário traz `script_case_init`, a sessão e o cookie; a busca e a grade são da
    mesma sessão. `get`/`post` trocáveis no autoteste."""

    def __init__(self, get=None, post=None, pausa=PAUSA):
        if get is None:
            # A grade só sai para quem vem da página de busca (`Referer`): sem ele, o portal devolve a página inteira
            # de novo e a grade fica vazia, sem erro (válvula 46622009831: 151 municípios, nenhum documento; sonda
            # 46635356600: com a origem, 22 decretos em Fronteiras).
            opener, _ = nova_sessao()
            origem = {"Referer": BASE}
            get = lambda url: sessao_get(opener, url, timeout=60, cabecalhos=origem).decode("latin-1", "replace")
            post = lambda url, campos: sessao_post(opener, url, campos, timeout=60,
                                                   cabecalhos=origem).decode("latin-1", "replace")
        self.get, self.post, self.pausa = get, post, pausa
        self.campos, opcoes = formulario(self.get(BASE))
        self.municipios = opcoes.get("nomemunicipio", [])
        if "script_case_init" not in self.campos:
            raise ValueError("formulário de busca sem script_case_init")

    def documentos(self, municipio: str, termo: str, desde: str, ate: str) -> list:
        time.sleep(self.pausa)
        grade, erro = endereco_da_grade(self.post(BASE, campos_da_busca(self.campos, municipio, termo, desde, ate)))
        if not grade:
            if not erro.strip():
                raise SemPublicacaoNoPortal(municipio)
            raise ValueError(f"busca recusada pelo portal: {erro[:80]}")
        pagina = self.get(grade)
        if not _TOTAL.search(pagina):
            # Grade vazia diz "Registros não encontrados"; o que não tem nem o contador nem essa frase não é a grade,
            # e nada se conclui dela (sem a origem da página, o portal devolvia o formulário inteiro de novo).
            if _VAZIA.search(pagina):
                return []
            raise ValueError("a resposta não é a grade (sem contador nem \"Registros não encontrados\")")
        linhas, total = linhas_da_grade(pagina)
        init, sessao = self.campos["script_case_init"], self.campos.get("script_case_session", "")
        for inicio in range(POR_PAGINA + 1, min(total, POR_PAGINA * MAX_PAGINAS) + 1, POR_PAGINA):
            time.sleep(self.pausa)
            q = urllib.parse.urlencode({"nmgp_opcao": "rec", "rec": inicio, "script_case_init": init,
                                        "script_case_session": sessao})
            mais, _ = linhas_da_grade(self.get(f"{BASE}?{q}"))
            if not mais:
                break
            linhas += mais
        return linhas


def ler_edicao(url: str) -> tuple:
    """(bytes, texto) da página da edição. 02/12/2026: o leitor dos diários (pypdf, na ordem das colunas); o
    pdfplumber junta as duas colunas linha a linha e o Decreto 025/2026 de Fronteiras saía entrelaçado."""
    bruto = buscar(url, timeout=90, origem="coletar_diarios_piaui")
    return bruto, extrair_texto_pdf(bruto)


def coletar(desde: str = INICIO_DO_CICLO, limite: int = None, portal=None, ler_documento_fn=None,
            ler_fn=None, gravar_fn=None) -> dict:
    ler_ = ler_fn or ler
    gravar_ = gravar_fn or gravar
    ler_documento_fn = ler_documento_fn or ler_edicao
    ate = hoje_editorial().isoformat()
    por_cod, _ = referencia_ibge()
    ref_pi = {normalizar_nome(r["nome"]): cod for cod, r in por_cod.items() if r.get("uf") == "PI"}
    atos = ler_("atos_resposta.json", {"eventos": []})
    vistos = {(e.get("nome"), e.get("uf"), e.get("data"), e.get("causa")) for e in atos.get("eventos", [])}
    pistas, balanco = [], {"cidades": 0, "sem_publicacao": 0, "documentos": 0, "decretos": 0, "pistas": 0, "lacunas": 0}
    try:
        portal = portal or Portal()
    except Exception as e:  # noqa: BLE001 — portal fora do ar é lacuna declarada da rodada, com nome
        registrar_lacuna(FONTE, f"formulário de busca: {type(e).__name__}: {str(e)[:120]}", canal="DOM", camada=1,
                         uf="PI", strings=[BASE])
        balanco["lacunas"] += 1
        print(f"Piauí: {balanco}")
        return balanco
    pares, _sem_par = municipios_do_formulario(portal.municipios, ref_pi)
    fora = sorted(por_cod[c]["nome"] for c in set(ref_pi.values()) - set(pares))
    print(f"Piauí: {len(pares)} município(s) na lista do portal; fora dela: {', '.join(fora) or 'nenhum'}")
    for cod, opcoes in (list(pares.items())[:limite] if limite else pares.items()):
        ref = por_cod[cod]
        try:
            docs = {}
            for opcao in opcoes:
                for termo in TERMOS:
                    for d in portal.documentos(opcao, termo, desde, ate):
                        docs.setdefault(d["identificador"] or d["pdf"], d)
        except SemPublicacaoNoPortal:
            balanco["sem_publicacao"] += 1
            continue
        except Exception as e:  # noqa: BLE001 — município que não abre é lacuna dele, nunca a queda da rodada
            registrar_lacuna(f"{FONTE}/{ref['nome']}", f"{type(e).__name__}: {str(e)[:120]}", canal="DOM", camada=1,
                             uf="PI", municipio=ref["nome"], ibge=cod, strings=[BASE])
            balanco["lacunas"] += 1
            continue
        balanco["cidades"] += 1
        decretos_c = pistas_c = lidos = 0
        for doc in sorted((d for d in docs.values() if vale_ler(d["documento"])),
                          key=lambda d: (d["data"], d["identificador"])):
            try:
                bruto, texto = ler_documento_fn(doc["pdf"])
            except Exception as e:  # noqa: BLE001
                registrar_lacuna(f"{FONTE}/{ref['nome']}", f"{doc['documento'][:60]} de {br(doc['data'])} não lido: "
                                 f"{type(e).__name__}", canal="DOM", camada=1, uf="PI", municipio=ref["nome"],
                                 ibge=cod, strings=[doc["pdf"]])
                balanco["lacunas"] += 1
                continue
            lidos += 1
            decretos, planos = classificar_trechos([{"data": doc["data"], "url": doc["pdf"],
                                                     "trechos": trechos_do_texto(texto)}])
            um = {}
            for d in (x for x in decretos if mesmo_numero(doc["documento"], x["decreto"])):
                if d["decreto"] not in um or (d.get("data_ato") and not um[d["decreto"]].get("data_ato")):
                    um[d["decreto"]] = d
            if not (um or planos):
                continue
            # 01/12/2026: só o documento que deu ato ou pista é evidência. Cada PDF é a página inteira da edição
            # (1 a 3 MB); preservar os 1.873 lidos na varredura do ciclo passou de 2 GB e o envio foi recusado.
            h = preservar_evidencia(bruto, doc["pdf"], "pdf", "coletar_diarios_piaui")
            for d in um.values():
                data_ato = d.get("data_ato") or br(doc["data"])
                chave = (ref["nome"], "PI", data_ato, d["tipo"])
                if chave in vistos:
                    continue
                atos["eventos"].append({"nome": ref["nome"], "uf": "PI", "ibge": cod, "data": data_ato,
                                        "causa": d["tipo"], "decreto": d["decreto"], "fonte": FONTE, "url": doc["pdf"],
                                        "lat": ref["lat"], "lon": ref["lon"], "canal": "DOM", "hash_evidencia": h,
                                        "data_publicacao": br(doc["data"])})
                vistos.add(chave); decretos_c += 1
            for p in planos[:3]:
                pistas.append({"url_final": doc["pdf"], "tipo": "plano", "alvo": cod, "nivel": "B", "data": doc["data"],
                               "origem": "coletar_diarios_piaui",
                               "titulo": f"Diário Oficial dos Municípios (PI), {ref['nome']}: {doc['documento']}, "
                                         f"{br(doc['data'])}",
                               "trecho": p["trecho"], "hash_evidencia": h})
                pistas_c += 1
        balanco["documentos"] += lidos; balanco["decretos"] += decretos_c; balanco["pistas"] += pistas_c
        if decretos_c:   # a varredura do ciclo leva horas: o decreto achado não espera o fim da rodada
            gravar_("atos_resposta.json", carimbar_atos(atos))
        resultado = f"{len(docs)} documento(s) com os termos; {decretos_c} decreto(s), {pistas_c} pista(s)"
        marcar_fonte_consultada([cod], FONTE, "nao_verificado", resultado=resultado)
        log_busca("DOM", 1, list(TERMOS), "registro" if decretos_c else ("com_excerto" if docs else "coberto_sem_mencao"),
                  uf="PI", municipio=ref["nome"], ibge=cod, n_resultados=len(docs), resultados=resultado)
    gravar_("atos_resposta.json", carimbar_atos(atos))
    if pistas:
        r = gravar_lote(pistas, origem="coletar_diarios_piaui", ler_fn=ler_, gravar_fn=gravar_)
        balanco["porta"] = {k: r.get(k) for k in ("gravadas", "recusadas", "motivos")}
    print(f"Piauí: {balanco}")
    return balanco


# Fixtures: trechos reduzidos do formulário e da grade reais (navegador do app, 01/12/2026).
_FORM = ('<form name="F1" method="post" action="ConPublicacaoGeral.php">'
         '<input type="hidden" name="script_case_init" value="4563"/>'
         '<input type=hidden id="s" name="script_case_session" value="abc"/>'
         '<input type="hidden" name="nmgp_opcao" value="busca"/><input type="text" name="nomedoc" value=""/>'
         '<input type="checkbox" name="nao_marcado" value="1"/><input type="button" name="b" value="Pesquisar"/>'
         '<select name="nomeentidade"><option value="">Todos</option><option value="Prefeitura##@@Prefeitura">'
         'Prefeitura</option></select>'
         '<select name="nomemunicipio"><option value="">Selecione</option><option value="Picos##@@Picos">Picos</option>'
         '<option value="Patos do Pi##@@Patos do Pi">Patos do Pi</option><option value="Inventada##@@Inventada">'
         'Inventada</option></select></form><form name="F2"><input name="fora" value="x"/></form>')
_GRADE = ('<table><tr><td></td><td>N° Edição</td><td>Ano</td><td>Data</td></tr>'
          '<tr class="scGridFieldOdd"><td></td><td>5658</td><td>2.026</td><td>21/09/2026</td><td>Fronteiras</td>'
          '<td>Prefeitura</td><td>Decreto</td><td>Decreto 025-26 Situacao de Emergencia</td><td>'
          '<a href="javascript:nm_gp_submit5(\'http://www.diarioficialdosmunicipios.org/intranet/_lib/file/doc/pdfs/'
          'novo2/5658/DM_5658.pdf\', \'/consulta/x.php\', \'OrScLink\', \'_blank\')">ed</a>'
          '<a href="javascript:nm_gp_submit5(\'http://www.diarioficialdosmunicipios.org/intranet/_lib/file/doc/pdfs/'
          'novo2/5658/DM_5658_245_Fronteiras_Decreto_025-26_pag_74.pdf \', \'/consulta/x.php\', \'OrScLink\')">pdf</a>'
          '</td><td>167C53CDBA2F3882</td></tr></table><span>[1 a 1 de 1]</span>')


def autoteste() -> int:
    def t1():  # o formulário como o navegador o envia: só F1, caixa desmarcada e botão de fora, select na opção
        c, o = formulario(_FORM)
        return (c.get("script_case_init") == "4563" and c.get("script_case_session") == "abc" and "fora" not in c
                and "nao_marcado" not in c and "b" not in c and c.get("nomeentidade") == ""
                and o["nomemunicipio"][1:] == ["Picos##@@Picos", "Patos do Pi##@@Patos do Pi", "Inventada##@@Inventada"])
    def t2():  # nomes do portal ao IBGE: "do Pi" é "do Piauí"; o que não casa fica sem par
        ref = {"picos": "2208007", "patos do piaui": "2207793", "barra d'alcantara": "2201309",
               "santana do piaui": "2209351"}
        pares, sem = municipios_do_formulario(["", "Picos##@@Picos", "Patos do Pi##@@Patos do Pi", "Inventada##@@X",
                                               "Barra D Alcantara##@@Barra D Alcantara", "Santana do Pi##@@a",
                                               "Santana do Piaui##@@b", "Contra Capa (atual)##@@c"],
                                              {normalizar_nome(k): v for k, v in ref.items()})
        return (list(pares) == ["2208007", "2207793", "2201309", "2209351"] and pares["2209351"] == ["Santana do Pi##@@a",
                "Santana do Piaui##@@b"] and sem == ["Inventada", "Contra Capa (atual)"])
    def t3():  # a busca leva à grade; erro do portal vem com a mensagem
        ok = endereco_da_grade("parent.document.getElementById('x').src = 'ConPublicacaoGeral.php?nmgp_opcao=pesq&"
                               "script_case_init=4563';")
        erro = endereco_da_grade("parent.NM_exibe_erro('Informe o Município!')")
        return ok[0] == BASE + "?nmgp_opcao=pesq&script_case_init=4563" and erro == (None, "Informe o Município!")
    def t4():  # a linha da grade com a data, o documento e o PDF do próprio documento (não o da edição)
        l, total = linhas_da_grade(_GRADE)
        return (total == 1 and len(l) == 1 and l[0]["data"] == "2026-09-21" and l[0]["edicao"] == "5658"
                and l[0]["documento"] == "Decreto 025-26 Situacao de Emergencia"
                and l[0]["pdf"].endswith("_pag_74.pdf") and l[0]["identificador"] == "167C53CDBA2F3882")
    def t5():  # campos da busca: janela nos campos visíveis e nos ocultos
        c = campos_da_busca({"script_case_init": "1"}, "Picos##@@Picos", "decreto", "2026-06-29", "2026-12-01")
        return (c["data_dia_de"] == "29/06/2026" and c["data_dia_ate"] == "01/12/2026" and c["data_mes"] == "06"
                and c["data_input_2_dia"] == "01" and c["script_case_init"] == "1" and c["nomedoc_cond"] == "qp")
    def t6():  # rodada falsa: decreto ao ato com a data dele, município com erro vira lacuna; nada em data/
        g = globals()
        salvos = {k: g[k] for k in ("preservar_evidencia", "marcar_fonte_consultada", "log_busca", "registrar_lacuna",
                                    "referencia_ibge")}
        g["preservar_evidencia"] = lambda *a, **k: "h"
        g["marcar_fonte_consultada"] = g["log_busca"] = g["registrar_lacuna"] = lambda *a, **k: None
        g["referencia_ibge"] = lambda: ({"2203909": {"nome": "Fronteiras", "uf": "PI", "lat": 0, "lon": 0},
                                         "2208007": {"nome": "Picos", "uf": "PI", "lat": 0, "lon": 0},
                                         "2200053": {"nome": "Acauã", "uf": "PI", "lat": 0, "lon": 0}}, None)
        mem = {"atos_resposta.json": {"eventos": []}, "pistas_imprensa.json": {"pistas": []}}

        class Falso:
            municipios = ["Fronteiras##@@Fronteiras", "Picos##@@Picos", "Acaua##@@Acaua"]
            def documentos(self, mun, termo, desde, ate):
                if mun.startswith("Acaua"):
                    raise SemPublicacaoNoPortal(mun)
                if mun.startswith("Picos"):
                    raise ValueError("busca recusada pelo portal: x")
                return linhas_da_grade(_GRADE)[0] if termo == "decreto" else []
        texto = ("x " * 200 + "DECRETO Nº 025/2026, DE 15 DE JULHO DE 2026 Declara situação de emergência no Município de "
                 "Fronteiras em decorrência da estiagem " + "y " * 200)
        try:
            b = coletar(portal=Falso(), ler_documento_fn=lambda url: (b"%PDF", texto),
                        ler_fn=lambda n, p=None: mem.get(n, p), gravar_fn=lambda n, d: mem.__setitem__(n, d))
        finally:
            g.update(salvos)
        ev = mem["atos_resposta.json"]["eventos"]
        return (b["lacunas"] == 1 and b["sem_publicacao"] == 1 and b["documentos"] == 1 and len(ev) == 1 and ev[0]["nome"] == "Fronteiras"
                and ev[0]["data"] == "15/07/2026" and ev[0]["data_publicacao"] == "21/09/2026"
                and ev[0]["url"].endswith("_pag_74.pdf"))
    def t8():  # a sessão: a grade vem com o contador; vazia é "Registros não encontrados"; o formulário de novo é erro
        form = _FORM
        respostas = {"grade": _GRADE, "vazia": "<td>Registros não encontrados</td>", "form": form}
        estado = {"qual": "grade"}
        def get(url):
            return form if url == BASE else respostas[estado["qual"]]
        def post(url, campos):
            return "x.src = 'ConPublicacaoGeral.php?nmgp_opcao=pesq&script_case_init=4563';"
        p = Portal(get=get, post=post, pausa=0)
        a = p.documentos("Picos##@@Picos", "decreto", "2026-06-29", "2026-12-01")
        estado["qual"] = "vazia"; b = p.documentos("Picos##@@Picos", "decreto", "2026-06-29", "2026-12-01")
        estado["qual"] = "form"
        try:
            p.documentos("Picos##@@Picos", "decreto", "2026-06-29", "2026-12-01"); c = False
        except ValueError:
            c = True
        return len(a) == 1 and b == [] and c
    def t9():  # o decreto lido só vale se for o do título: a página traz atos de outras prefeituras
        return (mesmo_numero("Decreto 025-26 Situacao de Emergencia", "Decreto municipal nº 025/2026")
                and mesmo_numero("Decreto 019-2026", "Decreto municipal nº 19/2026")
                and not mesmo_numero("Decreto 025-26", "Decreto municipal nº 026/2026")
                and not mesmo_numero("Decreto 025-26", "Decreto municipal nº 025/2025")
                and not mesmo_numero("Decreto Situacao de Emergencia", "Decreto municipal nº 025/2026"))
    def t10():  # só se lê o documento que pode ser o procurado
        return (vale_ler("Decreto 104-26") and vale_ler("Decreto 038.A-26") and vale_ler("Decreto 0408-26")
                and vale_ler("Decreto 025-26 Situacao de Emergencia") and vale_ler("Plano Municipal de Contingencia")
                and not vale_ler("Decreto 078-26 Credito Suplementar") and not vale_ler("Decreto 016-26 Programa "
                                                                                       "Vacinacao nas Escolas"))
    def t7():  # trava estrutural: nunca escreve nos bancos do índice
        fonte = (RAIZ / "coletar_diarios_piaui.py").read_text(encoding="utf-8").split("def autoteste")[0]
        return not re.search(r"gravar\w*\(\s*[\"'](municipios|estados|indice|saude_uf|monitor_saude)\.json", fonte)
    return rodar_autoteste({"o formulário como o navegador o envia": t1, "nomes do portal casados ao IBGE": t2,
                            "a busca leva à grade, ou ao erro do portal": t3,
                            "a linha da grade leva ao PDF do documento": t4, "a janela nos campos da busca": t5,
                            "rodada falsa: decreto ao ato, erro é lacuna, sem publicação fica fora": t6,
                            "a grade, a grade vazia e a página errada": t8,
                            "decreto de outra prefeitura na mesma página não entra": t9,
                            "só se lê o documento que pode ser o procurado": t10,
                            "não escreve nos bancos do índice": t7})


if __name__ == "__main__":
    if "--autoteste" in sys.argv:
        sys.exit(autoteste())
    lim = sys.argv[sys.argv.index("--limite") + 1] if "--limite" in sys.argv else None
    coletar(desde_de(sys.argv, INICIO_DO_CICLO), limite=int(lim) if lim else None)
