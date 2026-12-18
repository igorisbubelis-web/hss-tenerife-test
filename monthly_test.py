from pathlib import Path
from bs4 import BeautifulSoup
import subprocess
s=BeautifulSoup(Path('index.html').read_text(),'html.parser').script.string
code=s[s.index('function received('):s.index('function paymentPanel(')]+s[s.index('function cents('):].split('\n')[0]+'\n'+s[s.index('function paymentRows('):s.index('function debtPanel(')]+s[s.index('function csvCell('):].split('\n')[0]
code+='''\nconst a=require('node:assert/strict');let os=[{price:10.01,payments:[{at:'2026-12-01',cents:300},{at:'2027-01-02',cents:201}]},{price:2.01,paidAt:'2026-12-03'},{price:99,deposit:100}];let ls=[{kind:'expense',date:'2026-12-02',amount:1.02}];a.deepEqual(monthlyCash(os,ls,'2026-12'),{income:501,expenses:102,net:399});a.equal(monthlyCash(os,ls,'2027-01').income,201);a.equal(monthlyCash(os,ls,'').income,702);a.equal(monthlyCash([],[],'2026-12').net,0);a.throws(()=>monthlyCash(os,ls,'2026-13'));a.ok(monthlyCSV(os,ls,'2026-12').includes('3.99'));console.log('PASS 6 monthly cash assertions');'''
Path('/tmp/hss9-test.js').write_text(code);subprocess.run(['node','/tmp/hss9-test.js'],check=True)
