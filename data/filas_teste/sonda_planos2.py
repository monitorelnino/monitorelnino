import io, os, re, urllib.request
import pdfplumber
UA = {"User-Agent": "MonitorElNino/sonda (monitorelnino.com.br)"}
B = "https://www.gov.br/saude/pt-br/centrais-de-conteudo/publicacoes/svsa/vigilancia-ambiental/"
os.makedirs("data/filas_teste/img", exist_ok=True)
g = lambda a: pdfplumber.open(io.BytesIO(urllib.request.urlopen(urllib.request.Request(B + a, headers=UA), timeout=180).read()))
seca = g("plano-de-contingencia-seca-e-estiagem.pdf"); seca.pages[17].to_image(resolution=110).save("data/filas_teste/img/seca_p18.png")
ch = g("plano-de-contingencia-para-emergencias-em-saude-publica-por-chuvas-intensas-e-desastres-associados.pdf")
print("sumário:", (ch.pages[5].extract_text() or "")[:2500])
for i, p in enumerate(ch.pages, 1):
    t = p.extract_text() or ""
    if re.search(r"(?i)níve(l|is) de (ativa|resposta)|estágio|mobiliza|ativação do coe|quadro \d", t):
        print("  p.", i, "|", re.findall(r"(?i)(quadro \d+[^\n]{0,80}|n[ií]ve[li]s? [^\n]{0,60}|est[aá]gio[^\n]{0,60})", t)[:4])
