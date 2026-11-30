import sys,json,urllib.request;sys.path.insert(0,'.')
from coletores_base import UA
for u in ["https://ioes.dio.es.gov.br/robots.txt","https://ioes.dio.es.gov.br/busca/busca/buscar/query/0/di:2026-06-29/df:2026-11-30/?1=1&q=%22situa%C3%A7%C3%A3o%20de%20emerg%C3%AAncia%22&subtheme=dom"]:
  try:
    r=urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":UA}),timeout=40);b=r.read();print("OK",r.status,len(b),b[:300])
  except Exception as e: print("ERRO",u,repr(e)[:300])
