from pathlib import Path
import subprocess
s=Path('index.html').read_text();f=s[s.index('function customerGroups'):s.index('function orderSearchMatch')]
subprocess.run(['node','-e',f+'''const a={id:'1',name:'Test',email:'TEST@example.invalid'},b={...a,id:'2',email:'test@example.invalid'},c={...a,id:'3',name:'Other'},d={id:'4',name:'Test'},e={...d,id:'5'},f={id:'6',name:'Phone',phone:'+34 123'},g={...f,id:'7',phone:'+34123'};for(const [rows,n] of [[[a,b],1],[[a,c],2],[[d,e],2],[[f,g],1],[[],0],[[a,b,c,d,e,f,g],5]])if(customerGroups(rows).length!==n)throw Error('grouping');console.log('PASS 6 customer grouping cases');'''],check=True)
