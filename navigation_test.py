from pathlib import Path
from bs4 import BeautifulSoup
import subprocess
s=Path('index.html').read_text(); d=BeautifulSoup(s,'html.parser')
for id in ['client','admin','lang']:
 assert len(d.select('#'+id))==1 and d.select_one('.hss-primary #'+id)
assert d.select_one('#lang')['aria-label']
assert d.select_one('.hss-topbar .hss-brand')
js=d.script.string
assert "$('client').setAttribute('aria-pressed',String(!mode))" in js
assert "$('admin').setAttribute('aria-pressed',String(!!mode))" in js
assert '.hss-primary :focus-visible' in s and '.hss-primary button,.hss-primary select{width:auto;min-height:44px' in s
Path('/tmp/hss28.js').write_text(js); subprocess.run(['node','--check','/tmp/hss28.js'],check=True)
print('PASS navigation structure, unique controls, state bindings, focus, touch targets, JS syntax (static)')
