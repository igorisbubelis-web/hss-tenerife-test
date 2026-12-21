from playwright.sync_api import sync_playwright
from pathlib import Path
import mimetypes
root=Path(__file__).resolve().parent
with sync_playwright() as p:
 b=p.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox']);
 for w,h in [(1648,928),(390,844)]:
  page=b.new_page(viewport={'width':w,'height':h});errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
  def route(r):
   path=r.request.url.split('hss.test',1)[-1].split('?')[0];f=root/(path.lstrip('/') or 'index.html');
   if f.is_file():r.fulfill(body=f.read_bytes(),content_type=mimetypes.guess_type(f)[0] or 'application/octet-stream')
   else:r.fulfill(status=503,content_type='application/json',body='{}')
  page.route('http://hss.test/**',route)
  try:
   page.goto('http://hss.test/',timeout=12000);page.select_option('#lang','EN');page.locator('.request-cta').click(timeout=5000);page.wait_for_timeout(500);page.screenshot(path=f'/mnt/data/HSS-alpha79-{w}.png');print(w,'overflow',page.evaluate('document.documentElement.scrollWidth > innerWidth'),'panel',page.locator('.request-panel').is_visible(),'errors',errors)
  except Exception as e:print(w,repr(e))
  page.close()
 b.close()
