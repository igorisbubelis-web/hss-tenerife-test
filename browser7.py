from playwright.sync_api import sync_playwright
from pathlib import Path
with sync_playwright() as p:
 for engine in ['chromium','webkit']:
  try:
   b=getattr(p,engine).launch(**({'executable_path':'/usr/bin/chromium','args':['--no-sandbox']} if engine=='chromium' else {}))
   for width in [390,1280]:
    page=b.new_page(viewport={'width':width,'height':844}); errors=[];page.on('pageerror',lambda e:errors.append(str(e)));page.goto(Path('index.html').resolve().as_uri());page.locator('#admin').click();assert not errors,errors;assert page.locator('#view').is_visible();print(engine,width,'PASS smoke');page.close()
   b.close()
  except Exception as e: print(engine,'BLOCKED/FAIL',str(e)[:500])
