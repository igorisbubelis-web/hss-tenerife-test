from pathlib import Path
from bs4 import BeautifulSoup
import subprocess
s=BeautifulSoup(Path('index.html').read_text(),'html.parser');j=s.script.string
assert 'mode=0,category=0,filter=3' in j
assert "$('client').onclick=()=>{mode=0;category=0;render()}" in j
assert '(mode?[0,2,1,3]:[0,2,1])' in j
assert [x['data-cat'] for x in s.select('.hss-link')]==['0','2','1']
for title in ['Valandinis meistro darbas','Hourly handyman work','Trabajo por horas','Почасовая работа мастера','Praca godzinowa fachowca']: assert title in j
print('PASS startup, priority, five hourly headings (static)')
