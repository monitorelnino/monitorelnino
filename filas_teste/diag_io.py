import sys,urllib.request,urllib.error,json;sys.path.insert(0,'.')
from coletores_base import UA
print('UA',UA)
def t(nome,url,h,data=None):
  try:
    r=urllib.request.urlopen(urllib.request.Request(url,data=data,headers=h),timeout=30);b=r.read();print(nome,'OK',r.status,len(b),b[:120])
  except urllib.error.HTTPError as e: print(nome,'HTTP',e.code,e.read()[:300])
  except Exception as e: print(nome,'ERRO',repr(e)[:200])
u='https://diof.io.org.br/api/dados-cliente/info/425'
t('a_base',u,{'User-Agent':UA,'Accept':'*/*'})
t('b_json',u,{'User-Agent':UA,'Accept':'application/json'})
t('c_origem',u,{'User-Agent':UA,'Accept':'application/json, text/plain, */*','Origin':'https://diario.io.org.br','Referer':'https://diario.io.org.br/'})
t('d_semUA',u,{'Accept':'application/json'})
t('e_sai',"https://sai.io.org.br/ba/jequie/site/diariooficial",{'User-Agent':UA,'Accept':'text/html'})
t('f_post','https://diof.io.org.br/api/diario-oficial/edicoes-anteriores-group',{'User-Agent':UA,'Accept':'application/json','Content-Type':'application/json','Origin':'https://diario.io.org.br','Referer':'https://diario.io.org.br/'},json.dumps({"cod_cliente":425,"dat_envio_ini":"2026-06-29","dat_envio_fim":"2026-11-30","edicao":None,"des_observacao":"emergência","page":1,"itemsPerPage":20}).encode())
