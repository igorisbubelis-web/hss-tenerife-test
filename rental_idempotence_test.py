from pathlib import Path
from bs4 import BeautifulSoup
import subprocess
s=BeautifulSoup(Path('index.html').read_text(),'html.parser').script.string
fn=s[s.index('function toggleRent('):s.index('function multiEstimate(')]
code='''const assert=require('node:assert/strict');const cfg={rent:Array(8)};let rows=new Set(),events=0;const box={querySelector(q){let i=+q.match(/\\d+/)[0];return rows.has(i)?{remove(){rows.delete(i)}}:null},insertAdjacentHTML(_,html){rows.add(+html.match(/data-i="(\\d+)"/)[1])}};const $=id=>id==='rentLines'?box:{dispatchEvent(){events++}};const names=()=>Array(8).fill('demo');const esc=x=>x;'''+fn+'''\ntoggleRent(0,true);toggleRent(0,true);assert.equal(rows.size,1);assert.equal(events,1);toggleRent(1,true);assert.equal(rows.size,2);toggleRent(8,true);toggleRent(-1,true);toggleRent(1.5,true);assert.equal(rows.size,2);toggleRent(0,false);assert.deepEqual([...rows],[1]);console.log('PASS rental selection idempotence and invalid IDs');'''
subprocess.run(['node','-e',code],check=True)
