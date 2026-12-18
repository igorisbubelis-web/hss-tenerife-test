from pathlib import Path
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
 for engine in ['chromium','webkit']:
  try:
   b=getattr(p,engine).launch(**({'executable_path':'/usr/bin/chromium','args':['--no-sandbox']} if engine=='chromium' else {}))
   for width in [390,1280]:
    page=b.new_page(viewport={'width':width,'height':900}); page.route('https://hss-test.invalid/**',lambda r:r.fulfill(status=200,content_type='text/html',body=Path('index.html').read_text())); page.goto('https://hss-test.invalid/index.html',timeout=10000); page.locator('[data-cat="1"]').click(); assert page.locator('.rent-card').count()==8; page.locator('#hss-book').click(); assert page.locator('#order').count()==1; print('PASS',engine,width); page.close()
   b.close()
  except Exception as e: print('BLOCKED/FAIL',engine,str(e))
