from pathlib import Path
from bs4 import BeautifulSoup
import subprocess
s=BeautifulSoup(Path('index.html').read_text(),'html.parser').script.string
code=s[s.index('function received('):s.index('function paymentPanel(')]+s[s.index('function cents('):s.index('function cents(')+s[s.index('function cents('):].index('\n')]+ '\n'+s[s.index('function financeSummary('):s.index('function debtPanel(')]
code+='''\nconst a=require('node:assert/strict');let o={price:100.01,invoice:{},state:2,deposit:100};a.equal(financeSummary([o],[]).debt,10001);a.equal(financeSummary([{...o,paidAt:'2026-12-17'}],[]).debt,0);a.equal(financeSummary([{...o,paidAt:'x'}],[]).income,10001);a.equal(financeSummary([{...o,state:6}],[]).debt,0);a.equal(financeSummary([{...o,state:0}],[]).debt,0);a.equal(financeSummary([o,{...o,price:.02}],[]).debt,10003);a.equal(financeSummary([{...o,paidAt:'x'}],[{kind:'expense',amount:20.02}]).net,7999);a.throws(()=>financeSummary([{...o,price:-1}],[]));console.log('PASS 8 finance assertions');'''
Path('/tmp/hss-finance6.js').write_text(code);subprocess.run(['node','/tmp/hss-finance6.js'],check=True)
