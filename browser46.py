from playwright.sync_api import sync_playwright
with sync_playwright() as p:
 for engine in ('chromium','webkit'):
  try:
   b=getattr(p,engine).launch(**({'executable_path':'/usr/bin/chromium','args':['--no-sandbox']} if engine=='chromium' else {}))
   for w in (390,768,1280):
    page=b.new_page(viewport={'width':w,'height':900});errors=[];page.on('pageerror',lambda e:errors.append(str(e)));page.goto('http://127.0.0.1:18765/',timeout=10000);page.screenshot(path=f'evidence/{engine}-{w}-client.png');page.on('dialog',lambda d:d.accept('fictional-test-123'));page.locator('#admin').click();page.wait_for_timeout(800);page.screenshot(path=f'evidence/{engine}-{w}-admin.png');print(engine,w,'admin',page.evaluate('mode'),'overflow',page.evaluate('document.documentElement.scrollWidth-innerWidth'),'errors',errors,flush=True);page.close()
   b.close()
  except Exception as e:print(engine,'BLOCKED',str(e)[:500],flush=True)
