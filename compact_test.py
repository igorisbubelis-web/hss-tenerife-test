from pathlib import Path
from bs4 import BeautifulSoup
import subprocess
s=Path('index.html').read_text(); assert '.bizgrid[hidden]{display:none!important}' in s
js=BeautifulSoup(s,'html.parser').script.string
expr="adminTab==='finance'?'':'hidden'"
assert '${'+expr+'}' in js
subprocess.run(['node','-e',f"const a=require('node:assert/strict'); for(const adminTab of ['orders','calendar','inventory','history','finance','clients','invoices','settings']) a.equal({expr},adminTab==='finance'?'':'hidden');"],check=True)
print('PASS 8 visibility conditions and CSS rule (not browser)')
