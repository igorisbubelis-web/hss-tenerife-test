from pathlib import Path
from bs4 import BeautifulSoup
import subprocess,json
s=BeautifulSoup(Path('index.html').read_text(),'html.parser').script.text
start=s.index('const hssTranslationRows'); end=s.index('function hssLocalize',start)
code=s[start:end]+'''\nlet language='LT';const assert=require('node:assert/strict');let count=0;for(const row of hssTranslationRows)for(let i=0;i<5;i++){assert.equal(hssTranslate(row[0],hssLangs[i]),row[i]);count++}console.log(count+' translation assertions PASS');'''
subprocess.run(['node','-e',code],check=True)
