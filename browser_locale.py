from playwright.sync_api import sync_playwright
from pathlib import Path
with sync_playwright() as p:
 for engine in ['chromium','webkit']:
  try:
   b=getattr(p,engine).launch(**({'executable_path':'/usr/bin/chromium','args':['--no-sandbox']} if engine=='chromium' else {}))
   for width in [390,1280]:
    page=b.new_page(viewport={'width':width,'height':900});page.goto(Path('index.html').resolve().as_uri());page.select_option('#lang','ES');page.click('#admin');page.get_by_role('button',name='Finanzas',exact=True).click();page.get_by_text('Número de documento',exact=True).wait_for(timeout=3000);print(engine,width,'PASS');page.close()
   b.close()
  except Exception as e: print(engine,'BLOCKED/FAIL',str(e)[:500])
