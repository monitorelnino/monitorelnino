import re,time,sys
sys.path.insert(0,'.')
import coletores_base as cb
alvos={
 'RO':'https://diof.ro.gov.br/busca?diarios=decreto+emerg%C3%AAncia',
 'RO2':'https://diof.ro.gov.br/busca?diarios=decreto',
 'BA':'https://www.egba.ba.gov.br/egba/busca-solr-multisite?search_api_fulltext=decreto+emerg%C3%AAncia',
}
for k,u in alvos.items():
    try:
        b=cb.buscar(u,timeout=60)
        t=b.decode('utf-8','replace')
        pdfs=re.findall(r'href="([^"]+\.pdf[^"]*)"',t)
        links=re.findall(r'href="([^"]+)"',t)
        print('SONDA',k,'bytes',len(b),'nenhum' ,('nenhum resultado' in t.lower()),'pdfs',len(pdfs),'links',len(links),'amostra',pdfs[:3])
        for h in re.findall(r'<h[23][^>]*>(.*?)</h[23]>',t,re.S)[:6]: print('SONDA',k,'h:',re.sub(r'<[^>]+>|\s+',' ',h).strip()[:100])
    except Exception as e:
        print('SONDA',k,'erro',type(e).__name__,str(e)[:150])
    time.sleep(3)
