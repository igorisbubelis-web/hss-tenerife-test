from pathlib import Path
from bs4 import BeautifulSoup
import subprocess
s=BeautifulSoup(Path('index.html').read_text(),'html.parser').script.text
code=s[s.index('const hssTranslationRows'):s.index('function hssLocalize')]+'''\nlet language='LT';const a=require('node:assert/strict');let count=0;for(const row of hssTranslationRows.filter(r=>r[0].includes('{0}'))){for(let i=0;i<5;i++){language=hssLangs[i];let args=['12.34 €','56.78 €','90.12 €'];a.equal(hssFormat(row[0],...args),row[i].replace(/\\{(\\d+)\\}/g,(_,n)=>args[n]));count++}}console.log(count+' dynamic translation assertions PASS');'''
subprocess.run(['node','-e',code],check=True)
