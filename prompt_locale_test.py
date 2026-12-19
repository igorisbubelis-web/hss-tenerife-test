from pathlib import Path
from bs4 import BeautifulSoup
import subprocess
s=BeautifulSoup(Path('index.html').read_text(),'html.parser').script.text
start=s.index('const hssTranslationRows');end=s.index('function hssLocalize',start)
code=s[start:end]+'''\nlet language='LT';const assert=require('node:assert/strict');let count=0;for(const k of ['Gauta suma (€)','Suma EUR','Naudingo tarnavimo laikas mėnesiais']){const row=hssTranslationRows.find(r=>r[0]===k);assert.equal(new Set(row).size,5);for(let i=0;i<5;i++){language=hssLangs[i];assert.equal(hssTranslate(k),row[i]);count++}}console.log(count+' prompt translation assertions PASS');'''
for k in ['Gauta suma (€)','Naudingo tarnavimo laikas mėnesiais']:
 assert "prompt(hssTranslate('"+k+"')" in s
assert "esc(hssTranslate('Suma EUR'))" in s[s.index('function depositRecord'):s.index('function depositPanel')]
subprocess.run(['node','-e',code],check=True)
