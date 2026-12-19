from pathlib import Path
import subprocess
s=Path('index.html').read_text(); fn=next(x for x in s.splitlines() if x.startswith('function allowedOrderTransition'))
subprocess.run(['node','-e',fn+'''\nconst assert=require('node:assert/strict');for(let a=0;a<7;a++)for(let b=0;b<7;b++)for(const admin of [true,false]){const expected=(admin?['0:2','0:6','1:2','1:6','2:3','3:4','4:5']:['1:2','1:6']).includes(a+':'+b);assert.equal(allowedOrderTransition(a,b,admin),expected)} console.log('PASS 98 transition cases');'''],check=True)
assert "[0,1].includes(o.state)?`<button onclick=\"state('${o.id}',2)\"" in s
