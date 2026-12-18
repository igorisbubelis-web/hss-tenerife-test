from bs4 import BeautifulSoup
from pathlib import Path
import subprocess
s=BeautifulSoup(Path('index.html').read_text(),'html.parser').script.string
code=s[s.index('function received('):s.index('function paymentPanel(')]+s[s.index('function cents('):].split('\n')[0]+ '\n'+s[s.index('function financeSummary('):s.index('function debtPanel(')]
code+='''\nconst a=require('node:assert/strict');let o={price:100.01,invoice:{},state:2};let p=addPayment(o,'30,02','x');a.equal(received(p),3002);a.equal(remaining(p),6999);a.equal(financeSummary([p],[]).debt,6999);a.equal(financeSummary([p],[]).income,3002);a.equal(received(o),0);let q=addPayment(p,'69.99','y');a.equal(remaining(q),0);a.equal(q.paidAt,'y');a.equal(q.payments.length,2);for(let x of ['0','-1','70','1.001','NaN',''])a.throws(()=>addPayment(p,x,'z'));a.equal(received({...o,paidAt:'old'}),10001);a.throws(()=>addPayment({...o,state:6},'1','x'));console.log('PASS 16 assertions');'''
Path('/tmp/hss-payment7.js').write_text(code);subprocess.run(['node','/tmp/hss-payment7.js'],check=True)
