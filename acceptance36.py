from pathlib import Path
from bs4 import BeautifulSoup
import subprocess
s=BeautifulSoup(Path('index.html').read_text(),'html.parser').script.text
code=s[s.index('function invoiceBreakdown('):s.index('function state(')]+'''\nconst cents=x=>Math.round(Number(x)*100);const assert=require('node:assert/strict');let o={price:215,estimateDetails:{jobs:[{name:'TV',qty:2,labor:100,materials:25},{name:'Hourly',qty:3,labor:90,materials:0}]}};for(const [r,n,t] of [['tenerife',20093,1407],['alicante',17769,3731]]){let b=invoiceBreakdown(o,r);assert.equal(b.net,n);assert.equal(b.tax,t);assert.equal(b.lines.length,3);assert.equal(b.lines.reduce((a,j)=>a+j.gross,0),21500)}o.price=200;assert.equal(invoiceBreakdown(o,'tenerife').lines.at(-1).gross,-1500);console.log('PASS 9 invoice gross, tax and quote reconciliation assertions');'''
subprocess.run(['node','-e',code],check=True)
assert 'name="description" required' not in s
assert 'confirmation.showModal()' in s
assert 'name="time" type="time" required' not in s
print('PASS 3 static booking checks')
