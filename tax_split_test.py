from pathlib import Path
from bs4 import BeautifulSoup
import subprocess
s=BeautifulSoup(Path('index.html').read_text(),'html.parser').script.string
code=s[s.index('function taxEntry('):s.index('let taxRegion=')]+'''\nconst a=require('node:assert/strict');let sale=taxEntry('2026-12-01','S','sale',100,7,0,0),e=taxEntry('2026-12-02','E','expense',50,7,20,80);let t=taxSummary([sale,e],'2026-12');a.equal(t.input,70);a.equal(t.expenses,4000);a.equal(t.irpfBase,6000);a.equal(t.output,700);a.throws(()=>taxEntry('2026-12-02','E','expense',50,7,20,101));delete e.irpfDeductible;a.equal(taxSummary([e],'').expenses,1000);console.log('PASS 6 split tax assertions');'''
subprocess.run(['node','-e',code],check=True)
