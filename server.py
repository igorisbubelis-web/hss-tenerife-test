from decimal import Decimal, ROUND_HALF_UP, InvalidOperation
import base64, binascii, uuid, re, math, threading, datetime, os, secrets, sqlite3, time, hmac, json, hashlib
from contextlib import contextmanager, closing
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from http.cookies import SimpleCookie
ROOT=Path(__file__).parent
DB=os.environ.get('HSS_DB',str(ROOT/'chat.sqlite3'))
PASSWORD=os.environ.get('HSS_ADMIN_PASSWORD','')
SECURE=os.environ.get('HSS_INSECURE_TEST')!='1'
@contextmanager
def db():
 with closing(sqlite3.connect(DB)) as c, c:
   c.execute('CREATE TABLE IF NOT EXISTS sessions (token TEXT PRIMARY KEY, role TEXT, expires INTEGER)'); c.execute('CREATE TABLE IF NOT EXISTS messages (id INTEGER PRIMARY KEY, thread TEXT, role TEXT, body TEXT, created INTEGER)'); c.execute('CREATE TABLE IF NOT EXISTS backups (week TEXT PRIMARY KEY, payload TEXT NOT NULL, created INTEGER NOT NULL)'); c.execute("CREATE TABLE IF NOT EXISTS backup_source (id INTEGER PRIMARY KEY CHECK(id=1), payload TEXT NOT NULL, updated INTEGER NOT NULL)"); c.execute("CREATE TABLE IF NOT EXISTS backup_revisions (sha TEXT PRIMARY KEY, payload TEXT NOT NULL, created INTEGER NOT NULL)"); c.execute("CREATE TABLE IF NOT EXISTS order_intake (id TEXT PRIMARY KEY, owner TEXT NOT NULL, payload TEXT NOT NULL)"); c.execute("CREATE TABLE IF NOT EXISTS inquiries (id TEXT PRIMARY KEY, owner TEXT NOT NULL, payload TEXT NOT NULL)"); c.execute("CREATE TABLE IF NOT EXISTS rental_units (id TEXT PRIMARY KEY, payload TEXT NOT NULL)"); c.execute("CREATE TABLE IF NOT EXISTS rental_reservations (id TEXT PRIMARY KEY, payload TEXT NOT NULL)"); c.execute('CREATE TABLE IF NOT EXISTS rental_reconciliation (id TEXT PRIMARY KEY, payload TEXT NOT NULL)'); yield c
def invoice_tax(price, settings, order=None):
 gross=int((Decimal(str(price))*100).quantize(Decimal('1'),rounding=ROUND_HALF_UP))
 regime=settings.get('regime','unconfigured')
 rate={'repep':0,'igic':7,'iva':21}.get(regime)
 if rate is None: return None
 net=int((Decimal(gross)*100/(100+rate)).quantize(Decimal('1'),rounding=ROUND_HALF_UP))
 lines=[]
 def add(name,qty,amount):
  if not isinstance(name,str) or not name.strip() or len(name)>4000: return
  if type(qty) not in (int,float) or not math.isfinite(qty) or not 0<qty<=1000000: return
  if type(amount) not in (int,float) or not math.isfinite(amount) or not 0<=amount<=1000000: return
  cents=int((Decimal(str(amount))*100).quantize(Decimal('1'),rounding=ROUND_HALF_UP))
  if cents: lines.append(dict(name=name,qty=qty,gross=cents))
 v=(order or {}).get('estimateDetails') or {}
 if isinstance(v,dict):
  for key,amount in [('jobs','labor'),('items','price')]:
   rows=v.get(key,[])
   if isinstance(rows,list):
    for j in rows[:100]:
     if isinstance(j,dict):
      add(j.get('name'),j.get('qty',1),j.get(amount))
      if key=='jobs' and isinstance(j.get('name'),str): add('Materiales / Materials – '+j['name'],1,j.get('materials'))
  for key,name in [('transport','Transport'),('logistics','Logistics'),('deliveryFee','Delivery'),('setupFee','Setup')]: add(name,1,v.get(key))
 if not lines: lines=[dict(name=(order or {}).get('serviceName') or 'Importe acordado / Agreed amount',qty=1,gross=gross)]
 diff=gross-sum(j['gross'] for j in lines)
 if diff: lines.append(dict(name='Ajuste de precio / Price adjustment',qty=1,gross=diff))
 return dict(gross=gross,net=net,tax=gross-net,rate=rate,regime=regime,region='alicante' if regime=='iva' else 'tenerife',lines=lines,note='Exención franquicia fiscal' if regime=='repep' else '')
def digest(s): return hashlib.sha256(s.encode()).hexdigest()
def valid_money(v):
 try:
  return type(v) in (int,float) and math.isfinite(v) and 0<=v<=1000000 and Decimal(str(v))*100 == (Decimal(str(v))*100).to_integral_value()
 except (InvalidOperation,OverflowError,ValueError): return False
def rental_period_valid(order):
 def date(value):
  if not isinstance(value,str): raise ValueError('date')
  result=datetime.date.fromisoformat(value)
  if result.isoformat()!=value: raise ValueError('date')
  return result
 try:
  start,end=date(order['date']),date(order['end'])
  if end<start: return False
  details=order['estimateDetails']; items=details['items']
  if type(details['custom']) is not bool or not isinstance(items,list) or len(items)>8: return False
  if not items: return details['custom']
  seen=set(); starts=[]; ends=[]
  for item in items:
   if not isinstance(item,dict) or 'price' not in item or not valid_money(item['price']): return False
   kind,qty=item['i'],item['qty']; a,b=date(item['start']),date(item['end'])
   if type(kind) is not int or not 0<=kind<8 or kind in seen or type(qty) is not int or not 1<=qty<=100 or not 1<=(b-a).days+1<=366: return False
   if type(item['days']) is not int or item['days']!=(b-a).days+1: return False
   seen.add(kind); starts.append(a); ends.append(b)
  return start==min(starts) and end==max(ends)
 except (KeyError,TypeError,ValueError,OverflowError): return False
def plan_server_allocation(order, units, existing):
 """Pure allocation planner; caller must persist atomically in authoritative inventory DB."""
 if not rental_period_valid(order) or order['estimateDetails']['custom']:
  raise ValueError('invalid or custom rental')
 ids=[u['id'] for u in units]
 if len(ids)!=len(set(ids)): raise ValueError('duplicate inventory ID')
 result=[]
 for item in order['estimateDetails']['items']:
  available=sorted((u['id'] for u in units if u['kind']==item['i'] and not u.get('retired') and not any(r['unit']==u['id'] and (r['status']=='out' or (r['status']=='reserved' and r['start']<=item['end'] and r['end']>=item['start'])) for r in existing+result)))
  if len(available)<item['qty']: raise ValueError('insufficient inventory')
  result.extend(dict(unit=u,orderId=order['id'],start=item['start'],end=item['end'],status='reserved') for u in available[:item['qty']])
 return result
def weekly_snapshot(c, now=None):
 now=now or datetime.datetime.now(datetime.timezone.utc)
 week=now.strftime('%G-W%V')
 cur=c.execute('INSERT OR IGNORE INTO backups SELECT ?,payload,? FROM backup_source WHERE id=1',(week,int(now.timestamp())))
 return week,bool(cur.rowcount)
def backup_worker(stop):
 while not stop.is_set():
  try:
   with db() as c: weekly_snapshot(c)
  except sqlite3.Error as e: print('Backup scheduler:',e,flush=True)
  stop.wait(60)
class Handler(BaseHTTPRequestHandler):
 def reply(self,status,data,cookie=None):
  b=json.dumps(data,ensure_ascii=False).encode(); self.send_response(status); self.send_header('Content-Type','application/json; charset=utf-8'); self.send_header('Cache-Control','no-store'); self.send_header('Content-Length',str(len(b)))
  if cookie: self.send_header('Set-Cookie',cookie)
  self.end_headers(); self.wfile.write(b)
 def token(self):
  c=SimpleCookie(self.headers.get('Cookie','')); return c['hss'].value if 'hss' in c else ''
 def role(self,c):
  t=self.token(); r=c.execute('SELECT role FROM sessions WHERE token=? AND expires>?',(digest(t),int(time.time()))).fetchone(); return (r[0],digest(t)) if r else ('','')
 def session(self,c,role):
  t=secrets.token_urlsafe(32); c.execute('INSERT INTO sessions VALUES (?,?,?)',(digest(t),role,int(time.time())+(1800 if role=='admin' else 86400*7))); c.commit(); return 'hss='+t+'; Path=/; HttpOnly; SameSite=Strict'+('; Secure' if SECURE else '')
 def do_GET(self):
  p=self.path.split('?')[0]
  if p=='/api/version':
   return self.reply(200,{'version':'V0.7.0-alpha88-reconciliation','index_sha256':hashlib.sha256((ROOT/'index.html').read_bytes()).hexdigest()})
  if p=='/api/session':
   with db() as c:
    role,_=self.role(c); self.reply(200,{'role':role or 'client'},None if role else self.session(c,'client'))
  elif p=='/api/rental-register':
   with db() as c:
    if self.role(c)[0]!='admin': return self.reply(403,{'error':'admin required'})
    return self.reply(200,{'units':[json.loads(r[0]) for r in c.execute('SELECT payload FROM rental_units')],'reservations':[json.loads(r[0]) for r in c.execute('SELECT payload FROM rental_reservations')]})
  elif p=='/api/backup/revisions':
   with db() as c:
    if self.role(c)[0]!='admin': return self.reply(403,{'error':'admin required'})
    rows=c.execute('SELECT sha,created FROM backup_revisions ORDER BY created DESC,sha LIMIT 100').fetchall(); return self.reply(200,{'revisions':[dict(zip(('sha','created'),r)) for r in rows]})
  elif p.startswith('/api/backup/revisions/'):
   with db() as c:
    if self.role(c)[0]!='admin': return self.reply(403,{'error':'admin required'})
    row=c.execute('SELECT payload FROM backup_revisions WHERE sha=?',(p.rsplit('/',1)[1],)).fetchone(); return self.reply(200,json.loads(row[0])) if row else self.reply(404,{'error':'not found'})
  elif p=='/api/backup/latest':
   with db() as c:
    if self.role(c)[0]!='admin': return self.reply(403,{'error':'admin required'})
    row=c.execute('SELECT payload,updated FROM backup_source WHERE id=1').fetchone()
    return self.reply(200,{'snapshot':json.loads(row[0]),'updated':row[1],'sha':digest(row[0])}) if row else self.reply(404,{'error':'not found'})
  elif p.startswith('/api/backup/'):
   with db() as c:
    if self.role(c)[0]!='admin': return self.reply(403,{'error':'admin required'})
    row=c.execute('SELECT payload FROM backups WHERE week=?',(p.rsplit('/',1)[1],)).fetchone(); return self.reply(200,json.loads(row[0])) if row else self.reply(404,{'error':'not found'})
  elif p=='/api/backup':
   with db() as c:
    if self.role(c)[0]!='admin': return self.reply(403,{'error':'admin required'})
    rows=c.execute('SELECT week,created FROM backups ORDER BY week DESC').fetchall(); return self.reply(200,{'backups':[dict(zip(('week','created'),r)) for r in rows]})
  elif p=='/api/billing-settings':
   with db() as c:
    if self.role(c)[0]!='admin': return self.reply(403,{'error':'admin required'})
    c.execute('CREATE TABLE IF NOT EXISTS billing_settings (id INTEGER PRIMARY KEY CHECK(id=1), payload TEXT NOT NULL)')
    row=c.execute('SELECT payload FROM billing_settings WHERE id=1').fetchone()
    return self.reply(200,{'settings':json.loads(row[0]) if row else {}})
  elif p=='/api/inquiries':
   with db() as c:
    role,t=self.role(c)
    if not role: return self.reply(401,{'error':'session'})
    rows=c.execute('SELECT payload FROM inquiries'+('' if role=='admin' else ' WHERE owner=?')+' ORDER BY rowid DESC LIMIT 50',() if role=='admin' else (t,)).fetchall()
    return self.reply(200,{'inquiries':[json.loads(r[0]) for r in rows]})
  elif p=='/api/order-intake':
   with db() as c:
    role,t=self.role(c)
    if not role: return self.reply(401,{'error':'session'})
    rows=c.execute('SELECT payload FROM order_intake'+('' if role=='admin' else ' WHERE owner=?'),() if role=='admin' else (t,)).fetchall()
    return self.reply(200,{'orders':[json.loads(r[0]) for r in rows]})
  elif p=='/api/chat':
   with db() as c:
    role,t=self.role(c)
    if not role: return self.reply(401,{'error':'session'})
    rows=c.execute('SELECT id,thread,role,body,created FROM messages '+('ORDER BY id DESC LIMIT 200' if role=='admin' else 'WHERE thread=? ORDER BY id DESC LIMIT 200'),() if role=='admin' else (t,)).fetchall(); self.reply(200,{'messages':[dict(zip(('id','thread','role','body','created'),r)) for r in reversed(rows)]})
  else:
   f=ROOT/'index.html' if p=='/' else ROOT/p.lstrip('/')
   if not (p in ('/','/index.html','/hss-chat.js','/brand/logo-header.webp','/brand/coast.webp','/brand/logo-original.webp','/brand/coast79.webp','/brand/services.webp','/brand/rentals.webp','/brand/care.webp') or (p.startswith('/catalog/') and f.suffix=='.webp')) or not f.resolve().is_relative_to(ROOT.resolve()) or not f.is_file(): return self.reply(404,{'error':'not found'})
   b=f.read_bytes(); self.send_response(200); self.send_header('Content-Type',{'html':'text/html; charset=utf-8','js':'application/javascript','webp':'image/webp'}[f.suffix[1:]]); self.send_header('Content-Length',str(len(b))); self.send_header('Cache-Control','no-store' if f.suffix in ('.html','.js') else 'public, max-age=3600'); self.end_headers(); self.wfile.write(b)
 def do_POST(self):
  if self.headers.get('Content-Type','').split(';')[0]!='application/json': return self.reply(415,{'error':'json required'})
  try:
   n=int(self.headers.get('Content-Length','0')); assert 0<n<=(2200000 if self.path in ('/api/backup','/api/order-intake','/api/inquiries') else 16000); d=json.loads(self.rfile.read(n)); assert isinstance(d,dict)
  except Exception: return self.reply(400,{'error':'invalid body'})
  with db() as c:
   role,t=self.role(c)
   if self.path=='/api/login':
    if len(PASSWORD)<12: return self.reply(503,{'error':'admin not configured'})
    if not hmac.compare_digest(str(d.get('password','')).encode(),PASSWORD.encode()): return self.reply(403,{'error':'login failed'})
    c.execute('DELETE FROM sessions WHERE token=?',(t,)); self.reply(200,{'role':'admin'},self.session(c,'admin'))
   elif self.path=='/api/logout':
    c.execute('DELETE FROM sessions WHERE token=?',(t,)); c.commit(); self.reply(200,{'role':'client'},self.session(c,'client'))
   elif self.path=='/api/rental-unit':
    if role!='admin': return self.reply(403,{'error':'admin required'})
    try:
     assert set(d)=={'kind','model','date','cost'} and type(d['kind']) is int and 0<=d['kind']<8
     assert isinstance(d['model'],str) and 0<len(d['model'].strip())<=200
     assert datetime.date.fromisoformat(d['date']).isoformat()==d['date']
     assert valid_money(d['cost'])
    except (AssertionError,ValueError,TypeError,KeyError): return self.reply(400,{'error':'invalid unit'})
    c.execute('BEGIN IMMEDIATE')
    prefix='HSS-'+['AC','DH','HT','BC','ST','BS','CT','SC'][d['kind']]+'-'
    n=max([int(r[0].split('-')[-1]) for r in c.execute('SELECT id FROM rental_units WHERE id LIKE ?',(prefix+'%',))]+[0])+1
    u=dict(d,id=prefix+str(n).zfill(3)); c.execute('INSERT INTO rental_units VALUES (?,?)',(u['id'],json.dumps(u))); c.commit(); return self.reply(201,{'unit':u})
   elif self.path=='/api/rental-reconcile':
    if role!='admin': return self.reply(403,{'error':'admin required'})
    if set(d)!={'id','apply'} or not isinstance(d['id'],str) or type(d['apply']) is not bool: return self.reply(400,{'error':'invalid reconciliation'})
    c.execute('BEGIN IMMEDIATE')
    row=c.execute('SELECT payload FROM order_intake WHERE id=?',(d['id'],)).fetchone()
    if not row: return self.reply(404,{'error':'order not found'})
    o=json.loads(row[0]); rs=[json.loads(r[0]) for r in c.execute('SELECT payload FROM rental_reservations')]; rs=sorted([r for r in rs if r.get('orderId')==d['id']],key=lambda r:r['id'])
    prior=c.execute('SELECT payload FROM rental_reconciliation WHERE id=?',(d['id'],)).fetchone()
    if prior: return self.reply(200,json.loads(prior[0]))
    try:
     if not rs or not all(r.get('financialPending') is True and r.get('price')==0 for r in rs) or not rental_period_valid(o) or not valid_money(o['invoice']['price']): raise ValueError()
     units={u['id']:u['kind'] for u in (json.loads(r[0]) for r in c.execute('SELECT payload FROM rental_units'))}; items={j['i']:j for j in o['estimateDetails']['items']}
     for k,j in items.items():
      group=[r for r in rs if units[r['unit']]==k]
      if len(group)!=j['qty'] or any(r['start']!=j['start'] or r['end']!=j['end'] for r in group): raise ValueError()
     if len(rs)!=sum(j['qty'] for j in items.values()): raise ValueError()
     gross=int(Decimal(str(o['invoice']['price']))*100); weights=[Decimal(str(items[units[r['unit']]]['price']))/items[units[r['unit']]]['qty'] for r in rs]
     if not sum(weights): weights=[Decimal(1)]*len(rs)
     shares=[gross*w/sum(weights) for w in weights]; prices=[int(v) for v in shares]
     for j in sorted(range(len(prices)),key=lambda j:shares[j]-prices[j],reverse=True)[:gross-sum(prices)]: prices[j]+=1
    except (ValueError,KeyError,TypeError,InvalidOperation,OverflowError): return self.reply(409,{'error':'manual reconciliation required'})
    audit={'id':d['id'],'before':rs,'prices':[{'id':r['id'],'cents':v} for r,v in zip(rs,prices)],'applied':d['apply']}
    if d['apply']:
     audit.update(actor=t,at=datetime.datetime.now(datetime.timezone.utc).isoformat())
     for r,v in zip(rs,prices):
      updated=dict(r,price=v/100,financialPending=False); c.execute('UPDATE rental_reservations SET payload=? WHERE id=?',(json.dumps(updated),r['id']))
     c.execute('INSERT INTO rental_reconciliation VALUES (?,?)',(d['id'],json.dumps(audit))); c.commit()
    return self.reply(200,audit)
   elif self.path=='/api/rental-deposit':
    if role!='admin': return self.reply(403,{'error':'admin required'})
    try:
     assert set(d)=={'id','key','action','amount','method','reason'}
     assert all(isinstance(d[k],str) for k in d)
     assert re.fullmatch(r'[0-9a-f-]{36}',d['key']) and re.fullmatch(r'[0-9]{1,7}(\.[0-9]{1,2})?',d['amount'])
     n=int(Decimal(d['amount'])*100); action=d['action']; assert n>0 and action in ('received','returned','retained')
     assert len(d['reason'])<=2000 and ((action=='retained' and d['reason'].strip() and d['method']=='none') or (action!='retained' and d['method'] in ('cash','card','bank','other')))
    except (AssertionError,ValueError,TypeError): return self.reply(400,{'error':'invalid deposit operation'})
    c.execute('BEGIN IMMEDIATE')
    row=c.execute('SELECT payload FROM rental_reservations WHERE id=?',(d['id'],)).fetchone()
    if not row: return self.reply(404,{'error':'reservation not found'})
    r=json.loads(row[0]); audit=r.get('depositAudit',[])
    for event in audit:
     if event.get('key')==d['key']:
      return self.reply(200,{'reservation':r}) if event.get('request')==d else self.reply(409,{'error':'idempotency conflict'})
    def cent(v): return int((Decimal(str(v))*100).quantize(Decimal('1'),rounding=ROUND_HALF_UP))
    a={k:cent(r.get('depositAccount',{}).get(k,0)) for k in ('received','returned','retained')}
    if (action=='received' and a['received']+n>cent(r['deposit'])) or (action!='received' and n>a['received']-a['returned']-a['retained']): return self.reply(409,{'error':'deposit balance exceeded'})
    a[action]+=n; r['depositAccount']={k:v/100 for k,v in a.items()}
    audit.append(dict(key=d['key'],request=d,action=action,amount=n/100,method=d['method'],reason=d['reason'],at=datetime.datetime.now(datetime.timezone.utc).isoformat(),balance=(a['received']-a['returned']-a['retained'])/100,actor=t)); r['depositAudit']=audit
    c.execute('UPDATE rental_reservations SET payload=? WHERE id=?',(json.dumps(r),r['id'])); c.commit(); return self.reply(200,{'reservation':r})
   elif self.path=='/api/rental-state':
    if role!='admin': return self.reply(403,{'error':'admin required'})
    c.execute('BEGIN IMMEDIATE')
    row=c.execute('SELECT payload FROM rental_reservations WHERE id=?',(str(d.get('id','')),)).fetchone()
    if not row: return self.reply(404,{'error':'reservation not found'})
    r=json.loads(row[0]); new=d.get('status')
    if (r['status'],new) not in [('reserved','out'),('out','returned')]: return self.reply(409,{'error':'invalid rental state'})
    if new=='out' and any(x['id']!=r['id'] and x['unit']==r['unit'] and x['status']=='out' for x in (json.loads(v[0]) for v in c.execute('SELECT payload FROM rental_reservations'))): return self.reply(409,{'error':'unit already out'})
    r['status']=new; r['handedAt' if new=='out' else 'returnedAt']=datetime.datetime.now(datetime.timezone.utc).isoformat(); c.execute('UPDATE rental_reservations SET payload=? WHERE id=?',(json.dumps(r),r['id'])); c.commit(); return self.reply(200,{'reservation':r})
   elif self.path=='/api/backup':
    if role!='admin': return self.reply(403,{'error':'admin required'})
    if set(d)!=set(('orders','inv','history','ledger','cfg','billing','taxRows')) or any(not isinstance(d[k],list) for k in ('orders','inv','history','ledger','taxRows')) or any(not isinstance(d[k],dict) for k in ('cfg','billing')): return self.reply(400,{'error':'invalid snapshot'})
    # Preserve the previous snapshot before replacing it, including legacy databases.
    try: payload=json.dumps(d,ensure_ascii=False,sort_keys=True,allow_nan=False)
    except (ValueError,TypeError): return self.reply(400,{'error':'invalid numeric value'})
    c.execute('BEGIN IMMEDIATE')
    old=c.execute('SELECT payload,updated FROM backup_source WHERE id=1').fetchone()
    expected=self.headers.get('If-Match')
    if expected is None:
     return self.reply(428,{'error':'snapshot version required'})
    if expected != (digest(old[0]) if old else 'empty'):
     return self.reply(409,{'error':'snapshot conflict'})
    if old:
     c.execute('INSERT OR IGNORE INTO backup_revisions VALUES (?,?,?)',(digest(old[0]),old[0],old[1]))
    c.execute('INSERT OR IGNORE INTO backup_revisions VALUES (?,?,?)',(digest(payload),payload,int(time.time())))
    # Bound extra storage to 100 distinct revisions (weekly archives are unaffected).
    c.execute('DELETE FROM backup_revisions WHERE sha IN (SELECT sha FROM backup_revisions ORDER BY created DESC,rowid DESC LIMIT -1 OFFSET 100)')
    c.execute('INSERT INTO backup_source VALUES (1,?,?) ON CONFLICT(id) DO UPDATE SET payload=excluded.payload,updated=excluded.updated',(payload,int(time.time()))); week,created=weekly_snapshot(c); c.commit(); return self.reply(201 if created else 200,{'week':week,'created':created,'sha':digest(payload)})
   elif self.path=='/api/billing-settings':
    if role!='admin': return self.reply(403,{'error':'admin required'})
    keys=('seller','taxId','address','iban','bic','email','regime')
    if set(d)!=set(keys) or any(not isinstance(d[k],str) or len(d[k])>500 for k in keys) or d['regime'] not in ('repep','igic','iva','unconfigured'): return self.reply(400,{'error':'invalid billing settings'})
    c.execute('CREATE TABLE IF NOT EXISTS billing_settings (id INTEGER PRIMARY KEY CHECK(id=1), payload TEXT NOT NULL)')
    c.execute('INSERT OR REPLACE INTO billing_settings VALUES (1,?)',(json.dumps(d),)); c.commit(); return self.reply(200,{'saved':True})
   elif self.path=='/api/order-payment':
    if role!='admin': return self.reply(403,{'error':'admin required'})
    try:
     assert set(d)=={'id','key','cents','method'} and str(uuid.UUID(d['key']))==d['key'] and isinstance(d['id'],str)
     assert type(d['cents']) is int and 0<d['cents']<=100000000 and d['method'] in ('cash','card','bank')
    except (AssertionError,ValueError,TypeError,KeyError): return self.reply(400,{'error':'invalid payment'})
    c.execute('BEGIN IMMEDIATE')
    row=c.execute('SELECT payload FROM order_intake WHERE id=?',(d['id'],)).fetchone()
    if not row: return self.reply(404,{'error':'not found'})
    o=json.loads(row[0]); payments=o.get('payments',[])
    for p in payments:
     if p.get('key')==d['key']:
      return self.reply(200,{'order':o}) if p['cents']==d['cents'] and p['method']==d['method'] else self.reply(409,{'error':'payment key conflict'})
    if not o.get('invoice') or o['state'] not in (2,3,4): return self.reply(409,{'error':'order not payable'})
    total=int((Decimal(str(o['invoice']['price']))*100).quantize(Decimal('1'),rounding=ROUND_HALF_UP))
    balance=total-sum(p['cents'] for p in payments)
    if d['cents']>balance: return self.reply(409,{'error':'payment exceeds balance'})
    at=datetime.datetime.now(datetime.timezone.utc).isoformat()
    payments.append(dict(key=d['key'],cents=d['cents'],method=d['method'],at=at)); o['payments']=payments; o['paidAt']=at if d['cents']==balance else None
    c.execute('UPDATE order_intake SET payload=? WHERE id=?',(json.dumps(o,ensure_ascii=False,allow_nan=False),d['id'])); c.commit(); return self.reply(200,{'order':o})
   elif self.path=='/api/order-transition':
    if role not in ('admin','client'): return self.reply(401,{'error':'session'})
    if not isinstance(d.get('id'),str) or type(d.get('from')) is not int or type(d.get('to')) is not int: return self.reply(400,{'error':'invalid transition'})
    c.execute('BEGIN IMMEDIATE')
    row=c.execute('SELECT owner,payload FROM order_intake WHERE id=?',(d['id'],)).fetchone()
    if not row or (role=='client' and row[0]!=t): return self.reply(404,{'error':'not found'})
    o=json.loads(row[1]); old,new=d['from'],d['to']
    if o['state']!=old: return self.reply(409,{'error':'stale state'})
    if not ((role=='admin' and ((old in (0,1) and new in (1,2,6)) or (old in (2,3,4) and new==old+1))) or (role=='client' and old==1 and new in (2,6))): return self.reply(403,{'error':'transition forbidden'})
    if new==5 and (not o.get('invoice') or not o.get('paidAt')): return self.reply(409,{'error':'unpaid balance'})
    if new==2 and o['category']==1:
     try:
      units=[json.loads(r[0]) for r in c.execute('SELECT payload FROM rental_units')]
      existing=[json.loads(r[0]) for r in c.execute('SELECT payload FROM rental_reservations')]
      allocations=plan_server_allocation(o,units,existing)
      total=int((Decimal(str(o['deposit']))*100).quantize(Decimal('1'),rounding=ROUND_HALF_UP))
      gross=int((Decimal(str(o['price']))*100).quantize(Decimal('1'),rounding=ROUND_HALF_UP))
      kinds={u['id']:u['kind'] for u in units}; items={j['i']:j for j in o['estimateDetails']['items']}
      weights=[max(Decimal(0),Decimal(str(items[kinds[r['unit']]].get('price',0))))/items[kinds[r['unit']]]['qty'] for r in allocations]
      if not sum(weights): weights=[Decimal(1)]*len(allocations)
      shares=[gross*w/sum(weights) for w in weights]; prices=[int(v) for v in shares]
      for j in sorted(range(len(prices)),key=lambda j:shares[j]-prices[j],reverse=True)[:gross-sum(prices)]: prices[j]+=1
      for i,r in enumerate(allocations):
       r.update(id=str(uuid.uuid4()),client=o['name'],deposit=(total//len(allocations)+(i<total%len(allocations)))/100,price=prices[i]/100,financialPending=False)
       c.execute('INSERT INTO rental_reservations VALUES (?,?)',(r['id'],json.dumps(r)))
     except (ValueError,KeyError,TypeError,InvalidOperation,OverflowError):
      c.rollback(); return self.reply(409,{'error':'insufficient inventory or invalid rental periods'})
    if new==1:
     q=d.get('quote'); fields=('price','deposit','date','time','end','conditions','payment')
     if not isinstance(q,dict) or set(q)!=set(fields): return self.reply(400,{'error':'invalid quote'})
     if any(not valid_money(q[k]) for k in ('price','deposit')) or any(not isinstance(q[k],str) or len(q[k])>4000 for k in fields[2:]): return self.reply(400,{'error':'invalid quote'})
     if q['payment'] not in ('cash','card','bank','transfer'): return self.reply(400,{'error':'invalid payment'})
     if o['category']==1 and not rental_period_valid(dict(o,**q)): return self.reply(400,{'error':'invalid rental periods'})
     o.update(q)
    if new==2:
     c.execute('CREATE TABLE IF NOT EXISTS billing_settings (id INTEGER PRIMARY KEY CHECK(id=1), payload TEXT NOT NULL)')
     settings=c.execute('SELECT payload FROM billing_settings WHERE id=1').fetchone()
     seller=json.loads(settings[0]) if settings else {}
     o['payments']=[]; o['paidAt']=None
     o['invoice']={'number':'PF-'+o['id'].upper(),'issued':datetime.datetime.now(datetime.timezone.utc).isoformat(),'seller':seller,'breakdown':invoice_tax(o['price'],seller,o),'payment':o.get('payment','cash'),'price':o['price'],'deposit':o['deposit'] if o['category']==1 else 0,'service':o['serviceName'],**{k:o.get(k,'') for k in ('date','time','end','conditions','name','address','email')}}
    o['state']=new
    c.execute('UPDATE order_intake SET payload=? WHERE id=?',(json.dumps(o,ensure_ascii=False,sort_keys=True,allow_nan=False),d['id'])); c.commit(); return self.reply(200,{'order':o})
   elif self.path=='/api/inquiries':
    if role!='client': return self.reply(403,{'error':'client required'})
    try:
     assert set(d)=={'id','name','address','description','phone','email','channel','photos'}
     assert str(uuid.UUID(d['id']))==d['id']
     for k,limit in [('name',120),('address',300),('description',3000),('phone',30),('email',254)]:
      assert isinstance(d[k],str) and len(d[k])<=limit
     assert all(d[k].strip() for k in ('name','address','description'))
     assert d['channel'] in ('wa','email','both')
     assert d['channel']=='email' or re.fullmatch(r'\+[1-9][0-9]{7,14}',d['phone'])
     assert d['channel']=='wa' or re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',d['email'])
     assert isinstance(d['photos'],list) and len(d['photos'])<=5
     for photo in d['photos']:
      assert isinstance(photo,str) and photo.startswith('data:image/jpeg;base64,')
      raw=base64.b64decode(photo.split(',',1)[1],validate=True)
      assert 4<=len(raw)<=300000 and raw.startswith(b'\xff\xd8\xff') and raw.endswith(b'\xff\xd9')
     payload=json.dumps(d,ensure_ascii=False,sort_keys=True)
    except (AssertionError,ValueError,TypeError,KeyError,binascii.Error): return self.reply(400,{'error':'invalid inquiry'})
    c.execute('BEGIN IMMEDIATE')
    old=c.execute('SELECT owner,payload FROM inquiries WHERE id=?',(d['id'],)).fetchone()
    if old: return self.reply(200,{'id':d['id']}) if old==(t,payload) else self.reply(409,{'error':'conflict'})
    if c.execute('SELECT count(*) FROM inquiries WHERE owner=?',(t,)).fetchone()[0]>=50: return self.reply(429,{'error':'limit'})
    c.execute('INSERT INTO inquiries VALUES (?,?,?)',(d['id'],t,payload)); c.commit(); return self.reply(201,{'id':d['id']})
   elif self.path=='/api/order-intake':
    if role!='client': return self.reply(403,{'error':'client required'})
    try:
     assert str(uuid.UUID(d['id']))==d['id'] and type(d['category']) is int and d['category'] in (0,1,2)
     assert d['state']==0 and type(d['terms']) is bool
     assert d['category']!=1 or (d['terms'] is True and rental_period_valid(d))
     assert all(isinstance(d[k],str) and len(d[k])<=4000 for k in ('name','phone','email','address','serviceName','date'))
     assert all(valid_money(d[k]) for k in ('price','deposit'))
     assert not any(k in d for k in ('payments','invoice','paidAt','depositHistory','allocations'))
     payload=json.dumps(d,ensure_ascii=False,sort_keys=True,allow_nan=False)
    except (AssertionError,KeyError,ValueError,TypeError): return self.reply(400,{'error':'invalid order'})
    c.execute('BEGIN IMMEDIATE')
    old=c.execute('SELECT owner,payload FROM order_intake WHERE id=?',(d['id'],)).fetchone()
    if old: return self.reply(200,{'id':d['id']}) if old==(t,payload) else self.reply(409,{'error':'order conflict'})
    c.execute('INSERT INTO order_intake VALUES (?,?,?)',(d['id'],t,payload)); c.commit(); return self.reply(201,{'id':d['id']})
   elif self.path=='/api/chat':
    if not role: return self.reply(401,{'error':'session'})
    body=d.get('body'); thread=d.get('thread') if role=='admin' else t
    if not isinstance(body,str) or not body.strip() or len(body)>2000 or not isinstance(thread,str): return self.reply(400,{'error':'invalid message'})
    if role=='admin' and not c.execute('SELECT 1 FROM messages WHERE thread=?',(thread,)).fetchone(): return self.reply(404,{'error':'thread'})
    c.execute('INSERT INTO messages(thread,role,body,created) VALUES (?,?,?,?)',(thread,role,body.strip(),int(time.time()))); c.commit(); self.reply(201,{'ok':True})
   else: self.reply(404,{'error':'not found'})
if __name__=='__main__':
 threading.Thread(target=backup_worker,args=(threading.Event(),),daemon=True).start()
 ThreadingHTTPServer(('0.0.0.0',int(os.environ.get('PORT','8080'))),Handler).serve_forever()
