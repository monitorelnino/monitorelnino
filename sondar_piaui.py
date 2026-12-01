#!/usr/bin/env python3
"""Sonda (ramo de válvula, nunca mesclado): a busca pública do diário dos municípios do Piauí (ScriptCase).
Só lê e imprime; cliente identificado; recusa encerra."""
import re
from coletar_diarios_consorciados import nova_sessao, sessao_get, sessao_post

BASE = "https://www.diarioficialdosmunicipios.org/consulta/ConPublicacaoGeral/"


def limpo(h):
    h = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", h)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", h)).strip()


opener, jar = nova_sessao()
f = sessao_get(opener, BASE + "ConPublicacaoGeral.php").decode("latin-1", "replace")
ocultos = dict(re.findall(r'(?i)<input[^>]*type="hidden"[^>]*name="(\w+)"[^>]*value="([^"]*)"', f))
print("ocultos:", {k: v for k, v in ocultos.items() if not k.startswith("data_")})
for doc, mun in (("emerg", "Picos##@@Picos"), ("decreto", "Acaua##@@Acaua")):
    campos = dict(ocultos)
    campos.update({"nmgp_opcao": "busca", "nomedoc": doc, "nomedoc_cond": "qp", "nomeentidade": "Prefeitura##@@Prefeitura", "nomemunicipio": mun,
                   "data_cond": "bw", "data_dia_de": "29/06/2026", "data_dia_ate": "30/11/2026", "data_dia": "29", "data_mes": "06", "data_ano": "2026", "data_input_2_dia": "30", "data_input_2_mes": "11", "data_input_2_ano": "2026", "numedicao": "", "codigo": "",
                   "bprocessa": "pesq", "form_condicao": "3"})
    r = sessao_post(opener, BASE + "ConPublicacaoGeral.php", campos).decode("latin-1", "replace")
    print(f"===== POST nomedoc={doc} {mun}: {len(r)} caracteres")
    print("  FORMS", re.findall(r"(?i)<form[^>]*>", r)[:5])
    print("  LINKS", sorted(set(re.findall(r'(?i)(?:href|src|action)=["\']([^"\'#]+)', r)))[:40])
    print("  JSNAV", sorted(set(re.findall(r"(?i)(nm_gp_\w+\([^)]{0,120}\)|window\.open\([^)]{0,200}\)|ConPublicacaoGeral_\w+\.php[^\"' ]*)", r)))[:30])
    print("  BRUTO", r[:1500].replace("\n", " "))
    print("  TEXTO", limpo(r)[:5000])
    for alvo in re.findall(r"(?:location(?:\.href)?\s*=\s*|replace\(|\.src\s*=\s*)['\"]([^'\"]+)", r)[:2]:
        u = alvo if alvo.startswith("http") else BASE + alvo.lstrip("./")
        g = sessao_get(opener, u).decode("latin-1", "replace")
        print(f"  ----- SEGUE {u}: {len(g)} caracteres")
        print("  LINKS", sorted(set(re.findall(r'(?i)(?:href|src)=["\']([^"\'#]+)', g)))[:60])
        print("  JSNAV", sorted(set(re.findall(r"(?i)(nm_gp_\w+\([^)]{0,160}\)|window\.open\([^)]{0,200}\)|\w+\.php\?[^\"' ]{0,160})", g)))[:40])
        print("  TEXTO", limpo(g)[:6000])
        for marca in ("scGridFieldOdd", "scGridFieldEven", "sc_grid", "nm_grid", "Nenhum registro", "id_sc_field", "abrirPdf", ".pdf"):
            i = g.find(marca); print("  MARCA", marca, i, re.sub(r"\s+", " ", g[max(0, i - 200):i + 600]) if i >= 0 else "")
        print("  FORMS", re.findall(r"(?i)<form[^>]*>", g)[:6])
        print("  IFRAMES", re.findall(r"(?i)<iframe[^>]*>", g)[:6])
        print("  OPCOES", sorted(set(re.findall(r"nmgp_opcao[\"']?\s*[:=.]\s*(?:value\s*=\s*)?[\"']([a-z_]+)", g)))[:30])
    # a grade costuma vir de outra página da mesma aplicação, na sessão
    for alvo in sorted(set(re.findall(r"(ConPublicacaoGeral(?:_\w+)?\.php)", r)) - {"ConPublicacaoGeral.php"})[:3]:
        g = sessao_get(opener, BASE + alvo).decode("latin-1", "replace")
        print(f"  ----- GET {alvo}: {len(g)} caracteres")
        print("  LINKS", sorted(set(re.findall(r'(?i)(?:href|src)=["\']([^"\'#]+)', g)))[:40])
        print("  TEXTO", limpo(g)[:4000])

print("MUNICIPIOS_N", len(re.findall(r"##@@", f))) if False else None
#print("MUNICIPIOS", re.findall(r'<OPTION value="([^"#]+)##@@', f[f.find('name="nomemunicipio"'):f.find('</SELECT>', f.find('name="nomemunicipio"'))]))
