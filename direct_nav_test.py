from pathlib import Path
from bs4 import BeautifulSoup
import subprocess
s=BeautifulSoup(Path('index.html').read_text(),'html.parser'); js=s.script.string
assert [x['data-cat'] for x in s.select('.hss-link')]==['0','2','1']
fn=js[js.index('function hssNav(){'):js.index('function render(){')]
code='''const assert=require('assert');let mode=0,category=-1,language='EN',renders=0,scrolls=0;const buttons=[0,2,1].map(cat=>({dataset:{cat:String(cat)},setAttribute(k,v){this[k]=v}}));const nodes={'hss-book':{},view:{scrollIntoView(){scrolls++}},order:{scrollIntoView(){scrolls++}}};const $=k=>nodes[k];const document={querySelectorAll:()=>buttons};function render(){renders++;hssNav()}\n'''+fn+'''\nfor(const lang of ['LT','EN','ES','RU','PL']){language=lang;hssNav();assert(buttons.every(b=>b.textContent));assert(nodes['hss-book'].textContent)};language='EN';hssNav();buttons[2].onclick();assert.equal(category,1);assert.equal(buttons[2]['aria-pressed'],'true');let old=renders;buttons[2].onclick();assert.equal(renders,old);nodes['hss-book'].onclick();assert.equal(category,1);assert.equal(renders,old);mode=1;nodes['hss-book'].onclick();assert.equal(mode,0);assert.equal(category,0);console.log('PASS direct navigation mock DOM, five languages, active state, booking and no same-category reset');'''
subprocess.run(['node','-e',code],check=True)
