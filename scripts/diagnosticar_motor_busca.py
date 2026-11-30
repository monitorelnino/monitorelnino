"""Diagnóstico do Buscador 2: o motor de busca (SearXNG) e as falhas de rede. Só lê e imprime.

Não grava nada: não toca `data/`, não entra na fila de pistas. Roda na válvula `coleta-dia/*`
com `precisa_searxng=true`, para subir a instância local. Mede três coisas, em ordem:
  1. se o motor responde e quantos resultados dão três consultas de plano de contingência;
  2. quais motores o SearXNG marca como `unresponsive_engines` nessas consultas;
  3. de quais hosts vêm as falhas de rede da fila, com uma sonda HEAD por host (até 8).

Cliente identificado (`ua_de`), uma sonda por host, pausa entre sondas.
"""
import collections
import json
import pathlib
import sys
import time
import urllib.error
import urllib.request
from urllib.parse import urlparse

RAIZ = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

import monitorar_busca_web as m  # noqa: E402
from coletores_base import ua_de  # noqa: E402
from seguir_pistas import falha_de_rede  # noqa: E402

CONSULTAS = [
    "plano de contingencia defesa civil site:rs.gov.br",
    "plano municipal de contingencia prefeitura site:sc.gov.br",
    "plano de contingencia defesa civil site:pr.gov.br",
]
HOSTS_SONDADOS = 8


def motor() -> None:
    for q in CONSULTAS:
        try:
            d = m.buscar_searxng(q, timeout=25)
            mortos = d.get("unresponsive_engines") or []
            print(f"motor | {q} | resultados={len(d.get('results') or [])} "
                  f"total={d.get('number_of_results')} sem_resposta={json.dumps(mortos, ensure_ascii=False)[:300]}")
        except Exception as e:  # noqa: BLE001 - diagnóstico registra qualquer falha
            print(f"motor | {q} | ERRO {type(e).__name__}: {str(e)[:200]}")


def _url(p: dict) -> str:
    return p.get("url_final") or p.get("url") or ""


def redes() -> None:
    dados = json.loads((RAIZ / "data" / "pistas_imprensa.json").read_text(encoding="utf-8"))
    pistas = dados.get("pistas", []) if isinstance(dados, dict) else dados
    pistas = list(pistas.values()) if isinstance(pistas, dict) else pistas
    falhas = [p for p in pistas if falha_de_rede(p)]
    print(f"redes | falhas_de_rede={len(falhas)} de pistas={len(pistas)}")
    hosts = collections.Counter(urlparse(_url(p)).netloc for p in falhas)
    print(f"redes | hosts_mais_frequentes={hosts.most_common(12)}")
    for host, n in hosts.most_common(HOSTS_SONDADOS):
        url = next(_url(p) for p in falhas if urlparse(_url(p)).netloc == host)
        req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": ua_de("diagnostico do buscador 2")})
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                print(f"sonda | {host} | n={n} | HTTP {r.status}")
        except urllib.error.HTTPError as e:
            print(f"sonda | {host} | n={n} | HTTP {e.code}")
        except Exception as e:  # noqa: BLE001
            print(f"sonda | {host} | n={n} | {type(e).__name__}: {str(e)[:120]}")
        time.sleep(3)


if __name__ == "__main__":
    motor()
    redes()
