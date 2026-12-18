from pathlib import Path
import subprocess
s=Path('index.html').read_text(); j=Path('hss-chat.js').read_text()
assert 'grid-template-columns:repeat(auto-fit' in s
assert 'overflow:visible' in s.split('id="alpha40-navigation"')[1]
assert len(list(Path('catalog').glob('*.webp')))==37
assert 'catch(e){alert(e.message)}' not in j
assert all(x in j for x in ['Prisijungimas atmestas','Login denied','Acceso denegado','Доступ запрещён','Odmowa dostępu'])
subprocess.run(['node','--check','hss-chat.js'],check=True)
print('PASS current navigation static invariants; no historical source dependency')
