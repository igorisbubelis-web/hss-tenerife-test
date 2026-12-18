from playwright.sync_api import sync_playwright
from pathlib import Path
with sync_playwright() as p:
 for engine in ('chromium','webkit'):
  try:
   b=getattr(p,engine).launch(**({'executable_path':'/usr/bin/chromium','args':['--no-sandbox']} if engine=='chromium' else {}))
   for w,h in [(320,568),(390,844),(768,1024),(1024,768),(1280,900)]:
    page=b.new_page(viewport={'width':w,'height':h})
    page.goto(Path('/mnt/data/HSS-Tenerife-alpha31.html').as_uri(),timeout=10000)
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    page.screenshot(path=f'evidence/mobile-{engine}-{w}.png');page.close()
    print(engine,w,'PASS')
   b.close()
  except Exception as e: print(engine,'BLOCKED/FAIL',str(e)[:700])
