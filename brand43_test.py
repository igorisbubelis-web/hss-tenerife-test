from pathlib import Path
import subprocess
s=Path('index.html').read_text()
parts=[s[s.index('function choose('):].split('\n')[0],s[s.index('function adminGo('):].split('\n')[0],s[s.index('function brandCategoryCards('):].split('\n')[0]]
subprocess.run(['node','-e','\n'.join(parts)+'''\nconst assert=require('node:assert/strict');let mode=1,category=0,filter=3,adminTab='home',renders=0;const render=()=>renders++;const esc=x=>x;const tabsNow=()=>['Services','Rentals','Care','All'];assert.equal((brandCategoryCards().match(/<button/g)||[]).length,3);for(let i=0;i<3;i++){choose(i);assert.equal(filter,i);assert.equal(adminTab,'orders')}adminGo('home');assert.equal(adminTab,'home');adminGo('orders');assert.equal(filter,3);mode=0;choose(2);assert.equal(category,2);console.log('PASS category navigation and home');'''],check=True)
assert "if(adminTab==='home')html+=brandDashboard();" in s
assert 'brand-home .categories{display:none!important}' in s
