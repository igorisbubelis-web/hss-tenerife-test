from pathlib import Path
from playwright.sync_api import sync_playwright
import subprocess, threading, http.server, functools
from bs4 import BeautifulSoup
root=Path(__file__).parent
js=BeautifulSoup((root/'index.html').read_text(),'html.parser').script.string
Path('/tmp/hss-alpha.js').write_text(js);subprocess.run(['node','--check','/tmp/hss-alpha.js'],check=True);print('PASS JS syntax')
server=http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(http.server.SimpleHTTPRequestHandler,directory=str(root)));threading.Thread(target=server.serve_forever,daemon=True).start()
with sync_playwright() as p:
 b=p.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox']);page=b.new_page(viewport={'width':390,'height':844}); errors=[];page.on('pageerror',lambda e:errors.append(str(e)));page.route('https://hss-test.invalid/**',lambda route:route.fulfill(status=200,content_type='text/html',body=(root/'index.html').read_text()));page.goto('https://hss-test.invalid/index.html');
 for w in [390,1280]:
  page.set_viewport_size({'width':w,'height':844});page.click('#client');
  for i in range(3):
   page.locator('#categories button').nth(i).click();assert page.locator('#order').count()==1
  page.click('#admin');assert 'HSS BUSINESS CONTROL' in page.locator('#view').inner_text();print('PASS catalog and admin',w)
 result=page.evaluate('''()=>{let o={id:'test',category:1,name:'Demo',date:'2027-01-01',end:'2027-01-07',estimateDetails:{items:[{i:0,qty:2,start:'2027-01-01',end:'2027-01-07',price:101.01,deposit:200,name:'AC'}]}};let units=[{id:'A',kind:0},{id:'B',kind:0}];let r=planAllocation(o,units,[]);if(r.length!==2||Math.round(r.reduce((s,x)=>s+x.price,0)*100)!==10101)throw Error('allocation');let rejected=0;for(let h of [[{unit:'A',status:'reserved',start:o.date,end:o.end}],[{unit:'B',status:'out',start:'2026-01-01',end:'2026-01-02'}]]){try{planAllocation(o,units,h)}catch(e){rejected++}}if(rejected!==2)throw Error('conflicts');return r}''');print('PASS allocation, cent split, overlap and overdue exclusion',result)
 assert not errors,errors;print('PASS no page errors');b.close()
