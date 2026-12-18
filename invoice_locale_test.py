from pathlib import Path
from bs4 import BeautifulSoup
import subprocess
s=BeautifulSoup(Path('index.html').read_text(),'html.parser').script.text
code=s[s.index('const hssTranslationRows'):s.index('function hssLocalize')]+ '\n'+s[s.index('function showInvoice('):].split('\n')[0]+'''
let language='LT',out='';const assert=require('node:assert/strict');const esc=x=>String(x??'').replaceAll('&','&amp;').replaceAll('<','&lt;');const money=x=>String(x);const paymentLabels={bank:'Bank'};const orders=[{id:'x',invoice:{number:'PF1',issued:'2026-12-01',price:50,deposit:20,seller:{seller:'<TEST>'},payment:'bank',name:'TEST'}}];const window={open:()=>({document:{write:s=>out=s,close(){}}})};for(const l of hssLangs){language=l;showInvoice('x');assert.ok(out.includes('lang="'+l.toLowerCase()+'"'));for(const k of ['TESTAS – ne mokestinė sąskaita','Mokėtina suma','Spausdinti / išsaugoti PDF','Grąžinamas užstatas'])assert.ok(out.includes(esc(hssTranslate(k))));assert.ok(out.includes('&lt;TEST>'));assert.ok(out.includes('>70<'));}console.log('PASS 35 invoice localization assertions');
'''
subprocess.run(['node','-e',code],check=True)
