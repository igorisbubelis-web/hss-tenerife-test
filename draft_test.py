from pathlib import Path
from bs4 import BeautifulSoup
import subprocess
s=BeautifulSoup(Path('index.html').read_text(),'html.parser').script.text
code=s[s.index('function hssDraftSnapshot'):s.index("const hssContactLabels")]
# isolated orchestration regression, not browser DOM test
harness='''const assert=require('node:assert/strict');let mode=0,category=0,language='LT',careSelected=new Set([2]);let hssLangs=['LT','EN','ES','RU','PL'];let document={documentElement:{}};let calls=[];let file={type:'file'};let field={type:'text',value:'synthetic',checked:false};let f={querySelectorAll:s=>s.includes('.job')||s.includes('.rent-line')?[]:[field,file],querySelector:s=>file,dispatchEvent:e=>calls.push('input')};let jobs={innerHTML:''};let $=id=>id==='order'?f:jobs;file.replaceWith=x=>assert.equal(x,file);function render(){field.value='';careSelected.clear();calls.push('render')}function hssLocalize(){calls.push('localize')}'''
checks='''hssChangeLanguage('ES');assert.equal(field.value,'synthetic');assert.equal(language,'ES');assert.equal(document.documentElement.lang,'es');assert.deepEqual(calls,['render','input','localize']);hssChangeLanguage('XX');assert.equal(language,'ES');category=2;careSelected=new Set([2]);hssChangeLanguage('PL');assert.deepEqual([...careSelected],[2]);console.log('PASS 6 draft orchestration assertions (mock DOM)');'''
subprocess.run(['node','-e',harness+code+checks],check=True)
