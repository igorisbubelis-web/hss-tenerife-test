from pathlib import Path
from bs4 import BeautifulSoup
import subprocess
s=BeautifulSoup(Path('index.html').read_text(),'html.parser').script.string
code=s[s.index('function taxEntry('):s.index('let taxRegion=')]+'''
const a=require('node:assert/strict');const d='2026-12-01';let old=taxEntry(d,'A','sale',100,7,0);delete old.region;let rows=[old];for(const rate of [0,4,10,21]){let r=taxEntry(d,'B'+rate,'sale',100,rate,0,0,'alicante');a.equal(r.vat,rate*100);rows.push(r)}a.equal(taxSummary(rows,'2026-12','tenerife').output,700);a.equal(taxSummary(rows,'2026-12','alicante').output,3500);a.throws(()=>taxEntry(d,'X','sale',100,7,0,0,'alicante'));a.throws(()=>taxEntry(d,'X','sale',100,21,0,0,'unknown'));a.equal(taxSummary(rows,'2027','alicante').output,0);console.log('PASS 9 region assertions');'''
subprocess.run(['node','-e',code],check=True)
