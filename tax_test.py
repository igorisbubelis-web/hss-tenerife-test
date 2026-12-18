from pathlib import Path
from bs4 import BeautifulSoup
import subprocess
s=BeautifulSoup(Path('index.html').read_text(),'html.parser').script.string
code=s[s.index('function taxEntry('):s.index('let taxRegion=')]+'''\nconst a=require('node:assert/strict');let sale=taxEntry('2026-12-01','S1','sale',100,7,0),exp=taxEntry('2026-12-02','E1','expense',50,7,50);a.equal(sale.vat,700);a.equal(exp.vat,350);a.deepEqual(taxSummary([sale,exp],'2026-12'),{sales:10000,expenses:2500,output:700,input:175,irpfBase:7500});a.equal(taxSummary([sale],'2027-01').sales,0);a.throws(()=>taxEntry('2026-02-30','X','sale',1,7,0));a.throws(()=>taxEntry('2026-12-01','X','sale',-1,7,0));a.throws(()=>taxEntry('2026-12-01','X','expense',1,7,101));a.equal(taxEntry('2026-12-01','X','sale',0.15,7,0).vat,1);console.log('PASS 8 tax assertions');'''
Path('/tmp/hss11-test.js').write_text(code);subprocess.run(['node','/tmp/hss11-test.js'],check=True)
Path('/tmp/hss11-full.js').write_text(s);subprocess.run(['node','--check','/tmp/hss11-full.js'],check=True)
