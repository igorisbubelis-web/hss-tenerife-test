from pathlib import Path
from bs4 import BeautifulSoup
import subprocess
s=BeautifulSoup(Path('index.html').read_text(),'html.parser').script.string
code=s[s.index('function depreciation('):s.index('function depreciationPanel(')]+'''\nconst a=require('node:assert/strict');a.deepEqual(depreciation(100.01,3,1),{acc:33.34,book:66.67});a.deepEqual(depreciation(100.01,3,3),{acc:100.01,book:0});a.deepEqual(depreciation(100.01,3,99),{acc:100.01,book:0});a.deepEqual(depreciation(0,60,0),{acc:0,book:0});for(let x of [[-1,3,1],[1,0,1],[1,3,-1],[1,3,1.5]])a.throws(()=>depreciation(...x));console.log('PASS depreciation: 8 cases');'''
Path('/tmp/hss-depreciation.js').write_text(code);subprocess.run(['node','/tmp/hss-depreciation.js'],check=True)
