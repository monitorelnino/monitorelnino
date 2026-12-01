#!/usr/bin/env python3
"""Sonda (válvula, nunca mesclada): o que o link de edição do dioenet.com.br devolve."""
import re
from coletores_base import buscar
for u in ("https://www.dioenet.com.br/uploads/diarios/138d3c470002c5ca398da839760fb705?utm_edicao=907",
          "https://www.govbrdioenet.com.br/uploads/view/35800?utm_edicao=1300"):
    b = buscar(u, timeout=60, origem="sonda")
    print("=====", u, len(b), b[:8])
    if not b.startswith(b"%PDF"):
        h = b.decode("utf-8", "replace")
        print("  SRC", re.findall(r'(?i)(?:src|href|data|file)=["\']([^"\']+)', h)[:40])
        print("  PDFS", re.findall(r'[\w:/.\-?=&%]+\.pdf[\w?=&%\-]*', h)[:20])
        print("  JS", re.findall(r'(?i)(?:url|file|pdf)\s*[:=]\s*["\']([^"\']+)', h)[:20])
        print("  BRUTO", re.sub(r"\s+", " ", h)[:3000])
