from pathlib import Path
from bs4 import BeautifulSoup
import subprocess
s=BeautifulSoup(Path('index.html').read_text(),'html.parser').script.string
code=s[s.index('function received('):s.index('function paymentPanel(')]+s[s.index('function cents('):].split('\n')[0]+'\n'+s[s.index('function invoiceRegister('):s.index('function debtPanel(')]+s[s.index('function csvCell('):].split('\n')[0]
code+='''\nconst a=require('node:assert/strict');let os=[{price:10.01,deposit:100,invoice:{number:'=TEST',issued:'2026-12-01',price:10.01},payments:[{cents:300}]},{price:99},{price:2,paidAt:'2027-01-02',invoice:{number:'PF2',issued:'2027-01-01',price:2}}];let r=invoiceRegister(os,'2026-12');a.equal(r.length,1);a.equal(r[0].gross,1001);a.equal(r[0].received,300);a.equal(r[0].balance,701);a.equal(invoiceRegister(os).length,2);a.equal(invoiceRegister(os,'2027-01')[0].balance,0);a.ok(invoiceRegisterCSV(os,'2026-12').includes("'=TEST"));a.ok(invoiceRegisterCSV(os,'2026-12').includes('7.01'));console.log('PASS 8 invoice register assertions');'''
Path('/tmp/hss10-test.js').write_text(code);subprocess.run(['node','/tmp/hss10-test.js'],check=True)
