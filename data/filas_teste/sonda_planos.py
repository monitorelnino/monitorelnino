import io, os, re, urllib.request
import pdfplumber
UA = {"User-Agent": "MonitorElNino/sonda (monitorelnino.com.br)"}
B = "https://www.gov.br/saude/pt-br/centrais-de-conteudo/publicacoes/svsa/vigilancia-ambiental/"
os.makedirs("data/filas_teste/img", exist_ok=True)
for nome, arq, fixas in (("seca", "plano-de-contingencia-seca-e-estiagem.pdf", [15, 16, 17]),
                         ("chuvas", "plano-de-contingencia-para-emergencias-em-saude-publica-por-chuvas-intensas-e-desastres-associados.pdf", [])):
    try:
        b = urllib.request.urlopen(urllib.request.Request(B + arq, headers=UA), timeout=180).read()
    except Exception as e:
        print("##", nome, "ERRO", e); continue
    pdf = pdfplumber.open(io.BytesIO(b)); print("\n##", nome, len(b), "páginas:", len(pdf.pages))
    alvo = list(fixas)
    for i, p in enumerate(pdf.pages, 1):
        t = p.extract_text() or ""
        if re.search(r"Quadro \d+", t) and sum(k in t for k in ("Mobiliza", "Alerta", "Crise", "Emergência", "Normalidade")) >= 3:
            print("  quadro de estágios na p.", i, "|", re.findall(r"Quadro \d+[^\n]{0,90}", t)[:3]); alvo.append(i)
        if nome == "chuvas" and i <= 12: print("  p.", i, t[:160].replace("\n", " "))
    for i in sorted(set(alvo))[:8]:
        pdf.pages[i - 1].to_image(resolution=110).save(f"data/filas_teste/img/{nome}_p{i:02d}.png")
        print("  imagem", nome, i)
