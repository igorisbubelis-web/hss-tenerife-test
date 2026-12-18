from pathlib import Path
from bs4 import BeautifulSoup
import subprocess
s=BeautifulSoup(Path('index.html').read_text(),'html.parser').script.text
assert 'esc(depositActionLabel(a.action))' in s
assert 'hssFormat("likutis {0}",money(a.balance))' in s
code=s[s.index('const hssTranslationRows'):s.index('function hssLocalize')]+'''
let language='LT';const a=require('node:assert/strict');const expected=[['Užstatas gautas','Užstatas grąžintas','Užstatas išskaitytas'],['Deposit received','Deposit refunded','Deposit retained'],['Fianza recibida','Fianza devuelta','Fianza retenida'],['Залог получен','Залог возвращён','Залог удержан'],['Kaucja otrzymana','Kaucja zwrócona','Kaucja potrącona']];for(let i=0;i<5;i++){language=hssLangs[i];for(let j=0;j<3;j++)a.equal(depositActionLabel(['received','returned','retained'][j]),expected[i][j]);a.equal(depositActionLabel('constructor'),'constructor');}console.log('20 deposit action assertions PASS');'''
subprocess.run(['node','-e',code],check=True)
