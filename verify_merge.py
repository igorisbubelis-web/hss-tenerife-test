from playwright.sync_api import sync_playwright
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from pathlib import Path
from PIL import Image
import threading,json,hashlib
class Quiet(SimpleHTTPRequestHandler):
 def log_message(self,*a): pass
out=Path('HSS-V0.7.0-alpha30')
import os
manifest=json.loads((out/'catalog-manifest.json').read_text())
items=[i for v in manifest.values() for i in v]
assert len({i['id'] for i in items})==len(items)
assert len({hashlib.sha256((out/i['path']).read_bytes()).digest() for i in items})==len(items)
for i in items:
 with Image.open(out/i['path']) as im:
  assert (im.size,im.format)==((480,360),'WEBP');im.load()
sv=ThreadingHTTPServer(('127.0.0.1',0),Quiet)
threading.Thread(target=sv.serve_forever,daemon=True).start()
url=f'http://127.0.0.1:{sv.server_port}/'
shot=Path('HSS-V0.7.0-alpha30/evidence');shot.mkdir(exist_ok=True)
paths=['HSS-V0.7.0-alpha29/','HSS-V0.7.0-alpha30/']
def open_app(b,path,w):
 context=b.new_context(viewport={'width':w,'height':1000},locale='lt-LT',timezone_id='Atlantic/Canary',service_workers='block')
 context.route('**/*',lambda r:r.fulfill(path=str(Path(r.request.url[len(url):])/'index.html') if r.request.url.endswith('/') else r.request.url[len(url):]) if r.request.url.startswith(url) else r.abort())
 page=context.new_page();errs=[]; page.on('pageerror',lambda e:errs.append(str(e)))
 page.goto(url+path)
 return page,context,errs
def rent_check(p):
 p.locator('#categories button').nth(1).click()
 cards=p.locator('.rent-card input');cards.nth(0).check();cards.nth(1).check()
 form=p.locator('#order')
 form.locator('[name=delivery]').select_option('1')
 for i,start,end,qty in ((0,'2026-12-19','2026-12-25','1'),(1,'2026-12-20','2026-12-20','2')):
  f=form.locator(f'.rent-line[data-i="{i}"]');f.locator('.rs').fill(start);f.locator('.re').fill(end);f.locator('.rq').fill(qty)
 v=p.evaluate("multiEstimate(document.getElementById('order').elements)")
 assert (v['base'],v['deposit'])==(80,300),v
 assert [x['days'] for x in v['items']]==[7,1],v
 assert '80' in p.locator('#estimate').inner_text()
 for k,value in dict(description='Sintetinis nuomos bandymas',address='Bandomoji 1',date='2026-12-19',time='12:00',end='2026-12-25',name='QA Example',phone='600000001',email='qa@example.test').items():
  f=form.locator(f'[name={k}]')
  if f.is_visible(): f.fill(value)
 form.locator('[name=terms]').check()
 p.once('dialog',lambda dialog:dialog.accept())
 form.get_by_role('button',name='Pateikti',exact=True).click()
 saved=p.evaluate("orders.map(o=>({price:o.price,deposit:o.deposit, items:o.estimateDetails?.items?.map(x=>[x.i,x.qty,x.days,x.price])}))")
 assert saved==[{'price':80,'deposit':300,'items':[[0,1,7,60],[1,2,1,20]]}],saved
 return v,saved
def fixed_check(p):
 p.locator('#categories button').first.click()
 p.locator('input[data-action=job][data-i="1"]').check()
 job=p.locator('#jobs .job').first
 q=job.locator('input[type=number]').first
 q.fill('2')
 q.dispatch_event('input')
 # Underlying pricing and fixed unit choice must be consistent after clicking the card.
 assert p.evaluate("jobUnit(2)")=='pcs'
 assert '100.00' in p.locator('#estimate').inner_text(),p.locator('#estimate').inner_text()
def photos(p,c):
 p.locator('#categories button').nth(c).click()
 imgs=p.locator('#view img[data-photo-id]')
 expected=[i['id'] for k in [['period','job'],['rent'],['care']][c] for i in manifest.get(k,[])]
 assert imgs.count()==len(expected),(c,imgs.count(),expected)
 assert imgs.evaluate_all('(xs)=>xs.map(x=>x.dataset.photoId)')==expected
 for j,img in enumerate(imgs.all()):
  img.scroll_into_view_if_needed()
  assert img.evaluate('(x)=>x.decode().then(()=>x.naturalWidth===480 && x.naturalHeight===360)'),expected[j]
 assert p.evaluate('document.documentElement.scrollWidth <= innerWidth'),(c,p.viewport_size)
 return len(expected)
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox'])
 for w in (390,1280):
  a,ac,ae=open_app(b,paths[0],w);aresult=rent_check(a)
  assert not ae,ae;ac.close()
  p,ctx,err=open_app(b,paths[1],w)
  assert p.evaluate('document.documentElement.scrollWidth <= innerWidth')
  p.screenshot(path=shot/f'HSS-pradzia-{w}.png')
  for index,c in enumerate((0,1,2),1):
   p.locator('.hss-link').nth(index-1).click()
   assert p.locator('#categories button').nth(c).get_attribute('aria-pressed')=='true'
  p.locator('#hss-book').click()
  assert p.locator('#order').is_visible()
  p.locator('#client').click()
  assert p.locator('#view').is_hidden()
  n=0
  for c in range(3):
   n+=photos(p,c)
   if c==1:
    p.locator('#view').scroll_into_view_if_needed()
    # Full catalogue from its first row through the final rental card.
    p.locator('.rent-grid').screenshot(path=shot/f'HSS-nuoma-{w}.png')
   elif w==1280:
    p.locator('#view details').first.screenshot(path=shot/f'HSS-{["paslaugos","nuoma","prieziura"][c]}-{w}.png')
  assert n==len(items)
  fixed_check(p)
  actual=rent_check(p);assert actual==aresult
  ctx.close();assert not err,err
  print(f'PASS Chromium {b.version} {w}px: {n} decoded catalogue assets; nav PASS; no overflow; 2 TV mounts/100 EUR; rental 7+1 days/80 EUR/300 EUR, submitted order unchanged')
 # Check translated illustrative captions in all supported languages.
 p,ctx,err=open_app(b,paths[1],1280)
 for lang,label in [('LT','Iliustracinis vaizdas'),('EN','Illustrative image'),('ES','Imagen ilustrativa'),('RU','Иллюстративное изображение'),('PL','Zdjęcie poglądowe')]:
  p.locator('#lang').select_option(lang);p.locator('#categories button').nth(1).click()
  assert p.locator('.rent-card .catalog-photo-note').first.inner_text()==label
 assert not err,err;ctx.close();b.close()
 print('PASS 5 language captions')
