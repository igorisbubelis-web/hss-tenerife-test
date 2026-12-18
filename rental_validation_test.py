from pathlib import Path
from bs4 import BeautifulSoup
import subprocess
s=BeautifulSoup(Path('index.html').read_text(),'html.parser').script.string
fn=s[s.index('function rentalDateValid('):s.index('function applyRentalDays(')]
code='''const a=require('node:assert/strict');let rows=[];const cfg={rent:[[10,60,100,180,100],[10,60,100,180,100]],delivery:10,setup:5};const names=()=>['A','B'];const $=()=>({querySelectorAll:()=>rows});const row=(i,start,end,qty=1)=>({dataset:{i},querySelector:k=>({value:({'.rq':qty,'.rs':start,'.re':end})[k]})});const f={customRent:{checked:false},date:{value:''},end:{value:''},delivery:{value:'1'},setup:{checked:false}};'''+fn+'''
rows=[row(0,'2026-12-19','2026-12-25'),row(1,'2026-12-20','2026-12-20',2)];a.equal(multiEstimate(f).base,80);a.equal(multiEstimate(f).deposit,300);a.deepEqual(multiEstimate(f).items.map(x=>x.days),[7,1]);for(const r of [row(0,'2026-02-30','2026-03-03'),row(2,'2026-12-19','2026-12-20'),row(0,'2026-12-20','2026-12-19'),row(0,'2026-12-19','2026-12-20',1.5)]){rows=[r];a.equal(multiEstimate(f),null)}rows=[row(0,'2026-12-19','2026-12-20'),row(0,'2026-12-21','2026-12-22')];a.equal(multiEstimate(f),null);rows=[];f.customRent.checked=true;f.date.value='2026-02-30';f.end.value='2026-03-03';a.equal(multiEstimate(f),null);a.equal(rentalDateValid('2028-02-29'),true);console.log('PASS 10 rental validation assertions');'''
subprocess.run(['node','-e',code],check=True)
