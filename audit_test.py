from pathlib import Path
from bs4 import BeautifulSoup
import subprocess
s=BeautifulSoup(Path('index.html').read_text(),'html.parser').script.string
code=s[s.index('function cents('):s.index('function depositRecord(')]+s[s.index('function csvCell('):s.index('function exportCSV(')]+'''
const a=require('node:assert/strict');let x={deposit:100};Object.assign(x,depositAuditChange(x,'received',100,'t1','cash'));Object.assign(x,depositAuditChange(x,'returned',70.01,'t2','card'));Object.assign(x,depositAuditChange(x,'retained',29.99,'t3',null,'damage'));a.deepEqual(x.depositAudit.map(y=>y.balance),[100,29.99,0]);a.equal(x.depositAudit.length,3);let old=JSON.stringify(x);a.throws(()=>depositAuditChange(x,'returned',1,'t4','cash'));a.equal(JSON.stringify(x),old);let legacy=depositAuditChange({deposit:100,depositAccount:{received:50}},'returned',10,'t','bank');a.equal(legacy.depositAudit[0].balance,40);a.equal(csvCell('=1+1'),`"'=1+1"`);a.equal(csvCell('hello"world'),'"hello""world"');a.equal(csvCell(12.5),'"12.5"');console.log('PASS audit balances, rejected operation unchanged, legacy balance, CSV formula protection, quoting, numeric export');'''
Path('/tmp/hss-audit.js').write_text(code);subprocess.run(['node','/tmp/hss-audit.js'],check=True)
