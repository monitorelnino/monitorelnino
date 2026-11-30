import sys,json,re,urllib.request;sys.path.insert(0,'.')
from coletores_base import UA, referencia_ibge, normalizar_nome, buscar
P={'User-Agent':UA,'Accept':'application/json, text/plain, */*','Origin':'https://diario.io.org.br','Referer':'https://diario.io.org.br/'}
def get(u,h): return urllib.request.urlopen(urllib.request.Request(u,headers=h),timeout=40).read()
por,_=referencia_ibge();out={}
for l in open('filas_teste/io_links.txt'):
  ibge,uf,url=l.split()[:3]
  if ibge in out: continue
  try:
    m=re.search(r'diario\.io\.org\.br/(\d+)',url);cod=m.group(1) if m else None
    if not cod and 'io.org.br' in url and 'diof' not in url:
      h=get(url,{'User-Agent':UA,'Accept':'text/html'}).decode('utf-8','replace');m=re.search(r'diario\.io\.org\.br/(\d+)',h);cod=m.group(1) if m else None
      if not cod: print('SEMCOD',ibge,uf,url,h[:200].replace('\n',' '));continue
    if not cod: print('SEMCOD',ibge,uf,url);continue
    info=json.loads(get(f'https://diof.io.org.br/api/dados-cliente/info/{cod}',P))
    ok=normalizar_nome(info.get('des_cidade',''))==normalizar_nome(por[ibge]['nome']) and (info.get('des_uf') or '').upper()==uf
    print('IOCOD',ibge,uf,cod,info.get('des_cidade'),'OK' if ok else 'DIVERGE '+str(info.get('des_nome_org')))
    if ok: out[ibge]=cod
  except Exception as e: print('ERRO',ibge,url,repr(e)[:150])
try:
  b=buscar('https://diof.io.org.br/api/diario-oficial/download/2026_09_185088004251.pdf',timeout=60,origem='medir_io');print('PDF',len(b),b[:8])
except Exception as e: print('PDFERRO',repr(e)[:200])
print('IOJSON',json.dumps(out))
