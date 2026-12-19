from playwright.sync_api import sync_playwright
from pathlib import Path
with sync_playwright() as p:
 for engine in ('chromium','webkit'):
  try: b=getattr(p,engine).launch(**({'executable_path':'/usr/bin/chromium','args':['--no-sandbox']} if engine=='chromium' else {}))
  except Exception as e: print(engine,'BLOCKED',str(e).splitlines()[0]);continue
  for w,h in [(390,844),(1280,900)]:
   page=b.new_page(viewport={'width':w,'height':h});errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
   page.goto('http://127.0.0.1:18765/',wait_until='networkidle');page.screenshot(path=f'evidence/alpha48-{engine}-{w}-client.png',full_page=True)
   print(engine,w,'client overflow',page.evaluate('document.documentElement.scrollWidth-innerWidth'),'errors',errors)
   page.on('dialog',lambda d:d.accept('fictional-test-123'));page.locator('#admin').click();page.wait_for_timeout(800);page.screenshot(path=f'evidence/alpha48-{engine}-{w}-admin.png',full_page=True)
   print(engine,w,'admin mode',page.evaluate('mode'),'overflow',page.evaluate('document.documentElement.scrollWidth-innerWidth'),'errors',errors);page.close()
  b.close()
