from pathlib import Path
from bs4 import BeautifulSoup
import subprocess
s=BeautifulSoup(Path('index.html').read_text(),'html.parser').script.string
code=s[s.index('function received('):s.index('function paymentPanel(')]+s[s.index('function cents('):].split('\n')[0]+'\n'+s[s.index('function paymentRows('):s.index('function debtPanel(')]+s[s.index('function csvCell('):].split('\n')[0]
code+='''\nconst a=require('node:assert/strict');let os=[{invoice:{number:'=TEST'},price:10.01,payments:[{at:'2026-12-01',cents:300},{at:'2026-12-02',cents:201}]},{id:'legacy',price:2.01,paidAt:'2026-12-03'},{id:'unpaid',price:99,deposit:100}];let r=paymentRows(os);a.equal(r.length,3);a.equal(r[0].number,'legacy');a.equal(r.reduce((n,p)=>n+p.cents,0),702);a.equal(paymentRows([]).length,0);a.ok(paymentCSV(os).includes("'=TEST"));a.ok(paymentCSV(os).includes('"2.01"'));a.ok(!paymentCSV(os).includes('unpaid'));console.log('PASS 7 payment register assertions');'''
Path('/tmp/hss8-test.js').write_text(code);subprocess.run(['node','/tmp/hss8-test.js'],check=True)
