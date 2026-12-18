from pathlib import Path
from bs4 import BeautifulSoup
import subprocess
s=BeautifulSoup(Path('index.html').read_text(),'html.parser').script.string
code=s[s.index('function received('):s.index('function paymentPanel(')]+s[s.index('function cents('):].split('\n')[0]+'\n'+s[s.index('function paymentRows('):s.index('function paymentReport(')]
code+='''\nconst a=require('node:assert/strict');let o={price:100,invoice:{number:'T'},state:2,payment:'bank'};let p=addPayment(o,'30','2026-12-01','cash');let q=addPayment(p,'70','2026-12-02','card');a.equal(received(q),10000);a.equal(remaining(q),0);a.equal(q.payments[0].method,'cash');a.equal(q.payments[1].method,'card');a.equal(paymentRows([q])[0].method,'card');a.equal(paymentRows([q])[1].method,'cash');a.throws(()=>addPayment(o,'1','x','invalid'));a.equal(addPayment(o,'1','x').payments[0].method,'bank');console.log('PASS 8 payment method assertions');'''
subprocess.run(['node','-e',code],check=True)
