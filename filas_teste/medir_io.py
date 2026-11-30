import sys,json,re,time;sys.path.insert(0,'.')
from coletores_base import buscar, referencia_ibge, normalizar_nome
por,_=referencia_ibge();out={}
for l in open('filas_teste/io_links.txt'):
  ibge,uf,url=l.split()[:3]
  if ibge in out: continue
  cod=None
  m=re.search(r'diario\.io\.org\.br/(\d+)',url)
  try:
    if m: cod=m.group(1)
    elif 'sai' in url and 'io.org.br' in url:
      h=buscar(url,timeout=40,origem='medir_io').decode('utf-8','replace');m=re.search(r'diario\.io\.org\.br/(\d+)',h);cod=m.group(1) if m else None
    if not cod: print('SEMCOD',ibge,uf,url);continue
    info=json.loads(buscar(f'https://diof.io.org.br/api/dados-cliente/info/{cod}',timeout=40,origem='medir_io'))
    ok=normalizar_nome(info.get('des_cidade',''))==normalizar_nome(por[ibge]['nome']) and info.get('des_uf','').upper()==uf
    print('IOCOD',ibge,uf,cod,info.get('des_cidade'),'OK' if ok else 'DIVERGE '+str(info.get('des_nome_org')))
    if ok: out[ibge]=cod
  except Exception as e: print('ERRO',ibge,url,repr(e)[:150])
print('IOJSON',json.dumps(out))
