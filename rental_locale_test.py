from pathlib import Path
from bs4 import BeautifulSoup
import subprocess
s=BeautifulSoup(Path('index.html').read_text(),'html.parser').script.text
assert s.count('esc(rentalStatusLabel(x.status))')==2
assert 'hssFormat("Inventorius {0} vnt.",inv.length)' in s
assert "hssFormat('Užstatas {0}',money(o.deposit))" in s
code=s[s.index('const hssTranslationRows'):s.index('function hssLocalize')]+'''\nlet language='LT';const a=require('node:assert/strict');const expected=[['Rezervuota','Perduota','Grąžinta'],['Reserved','Handed over','Returned'],['Reservado','Entregado','Devuelto'],['Забронировано','Передано','Возвращено'],['Zarezerwowane','Wydano','Zwrócono']];for(let i=0;i<5;i++){language=hssLangs[i];for(let j=0;j<3;j++)a.equal(rentalStatusLabel(['reserved','out','returned'][j]),expected[i][j]);}console.log('15 rental status assertions PASS');'''
subprocess.run(['node','-e',code],check=True)
