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
   c.execute('CREATE TABLE IF NOT EXISTS sessions (token TEXT PRIMARY KEY, role TEXT, expires INTEGER)'); c.execute('CREATE TABLE IF NOT EXISTS messages (id INTEGER PRIMARY KEY, thread TEXT, role TEXT, body TEXT, created INTEGER)'); c.execute('CREATE TABLE IF NOT EXISTS backups (week TEXT PRIMARY KEY, payload TEXT NOT NULL, created INTEGER NOT NULL)'); c.execute("CREATE TABLE IF NOT EXISTS backup_source (id INTEGER PRIMARY KEY CHECK(id=1), payload TEXT NOT NULL, updated INTEGER NOT NULL)"); c.execute("CREATE TABLE IF NOT EXISTS backup_revisions (sha TEXT PRIMARY KEY, payload TEXT NOT NULL, created INTEGER NOT NULL)"); c.execute("CREATE TABLE IF NOT EXISTS order_intake (id TEXT PRIMARY KEY, owner TEXT NOT NULL, payload TEXT NOT NULL)"); c.execute("CREATE TABLE IF NOT EXISTS inquiries (id TEXT PRIMARY KEY, owner TEXT NOT NULL, payload TEXT NOT NULL)"); c.execute("CREATE TABLE IF NOT EXISTS rental_units (id TEXT PRIMARY KEY, payload TEXT NOT NULL)"); c.execute("CREATE TABLE IF NOT EXISTS rental_reservations (id TEXT PRIMARY KEY, payload TEXT NOT NULL)"); c.execute('CREATE TABLE IF NOT EXISTS rental_reconciliation (id TEXT PRIMARY KEY, payload TEXT NOT NULL)'); c.execute('CREATE TABLE IF NOT EXISTS tax_documents (region TEXT, kind TEXT, ref TEXT, payload TEXT NOT NULL, created TEXT NOT NULL, PRIMARY KEY(region,kind,ref))'); yield c
def archive_projection(o):
 # Only fields relevant to archive eligibility; no customer contacts.
 payments=o.get('payments')
 return [o['id'],o.get('category'),o.get('state'),o.get('price'),o.get('deposit'),bool(o.get('paidAt')),
         [[v.get('key'),v.get('cents'),v.get('method')] for v in payments] if isinstance(payments,list) else None]

def historical_financial_collisions(c):
 # Diagnostic only. Do not repair, re-key, delete, or duplicate historical accounting.
 scopes={}
 def add(key,kind,entity):
  if isinstance(key,str) and key:
   scopes.setdefault(key,[]).append([kind,entity])
 for (raw,) in c.execute('SELECT payload FROM order_intake'):
  o=json.loads(raw)
  for v in o.get('payments',[]): add(v.get('key'),'order-payment',o['id'])
 tables={x[0] for x in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
 for table,kind in [('deposit_batches','rental-deposit-batch'),('damage_payments','rental-damage-payment')]:
  if table in tables:
   for key,req in c.execute(f'SELECT key,request FROM {table}'):
    d=json.loads(req)
    add(key,kind,d.get('ids',d.get('id')))
 for (raw,) in c.execute('SELECT payload FROM rental_reservations'):
  r=json.loads(raw)
  for e in r.get('depositAudit',[]):
   if e.get('request') is not None: add(e.get('key'),'rental-deposit',r['id'])
 return [{'key':key,'scopes':rows} for key,rows in sorted(scopes.items()) if len(rows)>1]

def financial_key(c, kind, d):
 # Called under BEGIN IMMEDIATE; historical records remain untouched.
 c.execute('CREATE TABLE IF NOT EXISTS financial_operations (key TEXT PRIMARY KEY, kind TEXT NOT NULL, request TEXT NOT NULL, result TEXT NOT NULL)')
 key=d['key']; scopes=[]
 for (raw,) in c.execute('SELECT payload FROM order_intake'):
  o=json.loads(raw)
  for v in o.get('payments',[]):
   if v.get('key')==key: scopes.append(('/api/order-payment',o['id']))
 for table, route in [('deposit_batches','/api/rental-deposit-batch'),('damage_payments','/api/rental-damage-payment')]:
  c.execute(f'CREATE TABLE IF NOT EXISTS {table} (key TEXT PRIMARY KEY, request TEXT NOT NULL, result TEXT NOT NULL)')
  if c.execute(f'SELECT 1 FROM {table} WHERE key=?',(key,)).fetchone(): scopes.append((route,None))
 for (raw,) in c.execute('SELECT payload FROM rental_reservations'):
  r=json.loads(raw)
  for e in r.get('depositAudit',[]):
   if e.get('key')==key and e.get('request') is not None: scopes.append(('/api/rental-deposit',r['id']))
 if len(scopes)>1: return 409, {'error':'historical financial key collision; manual reconciliation required','scopes':scopes}
 old=c.execute('SELECT kind,request,result FROM financial_operations WHERE key=?',(key,)).fetchone()
 if old: return (200,json.loads(old[2])) if old[0]==kind and json.loads(old[1])==d else (409,{'error':'financial key conflict'})
 if scopes and (scopes[0][0]!=kind or (scopes[0][1] is not None and scopes[0][1]!=d.get('id'))): return 409,{'error':'financial key conflict'}
 return None

def record_financial(c,kind,d,result):
 c.execute('INSERT INTO financial_operations VALUES (?,?,?,?)',(d['key'],kind,json.dumps(d,sort_keys=True),json.dumps(result)))

PREV_PRICES={'rates': [35, 40, 50, 52.5, 70, 70], 'services': [['Baldų surinkimas', 60], ['TV kabinimas', 50], ['Paveikslų ir veidrodžių kabinimas', 35], ['Spynos remontas / keitimas', 70], ['Smulkūs santechnikos darbai', 45], ['Buitinės technikos pajungimas prie esamų jungčių', 50], ['Karnizų montavimas', 40], ['Lentynų montavimas', 40], ['Silikono siūlės', 45], ['Durų ir langų reguliavimas', 40], ['Dažymas', 50], ['Baldų remontas', 40]], 'rent': [[12, 60, 100, 180, 100], [10, 50, 80, 150, 100], [8, 40, 70, 120, 50], [8, 40, 70, 120, 50], [8, 40, 70, 120, 50], [12, 60, 100, 180, 100], [1, 5, 10, 18, 50], [1, 5, 10, 18, 50]], 'care': [['Valandinis darbas', 30], ['Būsto apžiūra', 35], ['Raktų saugojimas / mėn.', 10], ['Vėdinimas', 20], ['Paruošimas atvykimui', 40], ['Meistrų priežiūra / val.', 30], ['Skubus atvykimas', 60], ['Ataskaita su nuotraukomis', 25], ['BASIC / mėn.', 39], ['STANDARD / mėn.', 69], ['PREMIUM / mėn.', 119]], 'delivery': 15, 'setup': 20, 'tax': 7, 'procurement': [35, 25, 15], 'rentalPriceRevision': '2026-12-17'}
PRICE_DEFAULTS={'rates': [35, 40, 50, 52.5, 70, 70], 'services': [['Baldų surinkimas', 60], ['TV kabinimas', 50], ['Paveikslų ir veidrodžių kabinimas', 35], ['Spynos remontas / keitimas', 70], ['Smulkūs santechnikos darbai', 45], ['Buitinės technikos pajungimas prie esamų jungčių', 50], ['Karnizų montavimas', 35], ['Lentynų montavimas', 40], ['Silikono siūlės', 45], ['Durų ir langų reguliavimas', 40], ['Dažymas', 50], ['Baldų remontas', 40], ['Durų rankenos keitimas', 35], ['Spintelės durelių reguliavimas', 15], ['Maišytuvo keitimas', 45], ['Smulkus žaliuzių remontas', 40]], 'rent': [[12, 60, 100, 180, 100], [10, 50, 80, 150, 100], [8, 40, 70, 120, 50], [8, 32, 45, 80, 30], [8, 40, 70, 120, 50], [12, 60, 100, 180, 100], [1, 5, 10, 18, 50], [1, 5, 10, 18, 50]], 'care': [['Valandinis darbas', 30], ['Būsto apžiūra', 39], ['Raktų saugojimas / mėn.', 15], ['Vėdinimas', 20], ['Paruošimas atvykimui', 40], ['Meistrų priežiūra / val.', 30], ['Skubus atvykimas', 65], ['Ataskaita su nuotraukomis', 25], ['BASIC / mėn.', 59], ['STANDARD / mėn.', 99], ['PREMIUM / mėn.', 169], ['Patikra po audros', 39], ['Meistro įleidimas', 35], ['Papildomas vizitas', 39]], 'delivery': 15, 'setup': 20, 'tax': 7, 'procurement': [35, 25, 15], 'rentalPriceRevision': '2026-12-28'}
def upgrade_prices(c):
 if c.get('rentalPriceRevision')!=PREV_PRICES['rentalPriceRevision']: return c
 c=json.loads(json.dumps(c))
 for k in ('services','care','rent'):
  for i,row in enumerate(PREV_PRICES[k]):
   for j,val in enumerate(row):
    if c[k][i][j]==val: c[k][i][j]=PRICE_DEFAULTS[k][i][j]
  c[k].extend(PRICE_DEFAULTS[k][len(c[k]):])
 c['rentalPriceRevision']=PRICE_DEFAULTS['rentalPriceRevision']
 return c

PRICE_KEYS=set(PRICE_DEFAULTS)
def valid_catalog(d):
 if not isinstance(d,dict) or set(d)!=PRICE_KEYS: return False
 for k in ("rates","procurement"):
  if not isinstance(d[k],list) or len(d[k])!=len(PRICE_DEFAULTS[k]) or not all(valid_money(v) for v in d[k]): return False
 for k in ("services","care"):
  if not isinstance(d[k],list) or len(d[k])!=len(PRICE_DEFAULTS[k]): return False
  for row,original in zip(d[k],PRICE_DEFAULTS[k]):
   if not isinstance(row,list) or len(row)!=2 or row[0]!=original[0] or not valid_money(row[1]): return False
 return isinstance(d["rent"],list) and len(d["rent"])==8 and all(isinstance(r,list) and len(r)==5 and all(valid_money(v) for v in r) for r in d["rent"]) and all(valid_money(d[k]) for k in ("delivery","setup","tax")) and d["tax"]<=100 and d["rentalPriceRevision"]==PRICE_DEFAULTS["rentalPriceRevision"]
def catalog_current(c):
 c.execute("CREATE TABLE IF NOT EXISTS price_catalog (revision INTEGER PRIMARY KEY, payload TEXT NOT NULL)")
 row=c.execute("SELECT revision,payload FROM price_catalog ORDER BY revision DESC LIMIT 1").fetchone()
 old_revision,old_config=(row[0],json.loads(row[1])) if row else (0,PREV_PRICES)
 config=upgrade_prices(old_config)
 if config!=old_config:
  revision=old_revision+1
  c.execute('INSERT INTO price_catalog VALUES (?,?)',(revision,json.dumps(config,ensure_ascii=False,allow_nan=False)))
  c.execute('CREATE TABLE IF NOT EXISTS price_catalog_migrations (revision INTEGER PRIMARY KEY, previous_revision INTEGER NOT NULL, marker TEXT NOT NULL)')
  c.execute('INSERT INTO price_catalog_migrations VALUES (?,?,?)',(revision,old_revision,config['rentalPriceRevision']))
  return dict(revision=revision,config=config)
 return dict(revision=old_revision,config=config)
def standard_estimate(o, cfg):
 """Validate canonical selections and all monetary components against current catalog."""
 def money(v):
  if not valid_money(v): raise ValueError('money')
  return int(Decimal(str(v))*100)
 def num(v, lo=0, hi=100000):
  if type(v) not in (int,float) or not math.isfinite(v) or not lo<=v<=hi: raise ValueError('quantity')
  return Decimal(str(v))
 def idx(v,n):
  if type(v) is not int or not 0<=v<n: raise ValueError('selection')
  return v
 def rnd(v): return int(Decimal(v).quantize(Decimal('1'),rounding=ROUND_HALF_UP))
 def eq(v,c):
  if money(v)!=c: raise ValueError('price mismatch')
 v=o['estimateDetails']; cat=o['category']; dep=0
 if cat==0:
  rate=money(cfg['rates'][idx(v['periodIndex'],6)]); zone=idx(v['zoneIndex'],8)
  jobs=v['jobs']; labor=Decimal(0); materials=0; hourly=False
  if not isinstance(jobs,list) or len(jobs)>100 or jobs!=o['jobs']: raise ValueError('jobs')
  for j in jobs:
   i=idx(j['i'],len(cfg['services'])+1); q=num(j['qty'],Decimal('.5') if i==0 else 1,100)
   if q*(2 if i==0 else 1)!=(q*(2 if i==0 else 1)).to_integral_value(): raise ValueError('quantity')
   if j['unit']!=('h' if i==0 else 'pcs') or j['hours']!=(float(q) if i==0 else 0): raise ValueError('unit')
   if j['name']!=('Valandinis darbas' if i==0 else cfg['services'][i-1][0]): raise ValueError('name')
   amount=q*(rate if i==0 else money(cfg['services'][i-1][1])); eq(j['labor'],rnd(amount)); labor+=rnd(amount); materials+=money(j['materials']); hourly|=i==0
  labor=max(labor,max(3500,rate) if hourly else 3500) if jobs else 0
  transport=[0,0,0,1000,1000,1500,2000,0][zone]
  h,d,k=[num(v[x]) for x in ('buyHours','deliveryKg','carryKg')]
  logistics=h*money(cfg['procurement'][0])+(money(cfg['procurement'][1]) if 0<d<=150 else 0)+(money(cfg['procurement'][2]) if 0<k<=30 else 0)
  if not jobs and not (h or d or k): raise ValueError('empty')
  if v['individual']!=(d>150 or k>30): raise ValueError('individual')
  for field,value in [('labor',labor),('materials',materials),('transport',transport),('logistics',logistics)]: eq(v[field],rnd(value))
  total=rnd(labor)+materials+transport+rnd(logistics)
 elif cat==1:
  items=v['items']; other=any(j['i']<6 for j in items); rent=0
  for j in items:
   i=idx(j['i'],8); q=j['qty']; days=j['days']; r=list(map(money,cfg['rent'][i])); dp=[0]
   for day in range(1,days+1): dp.append(min(r[a]+dp[max(0,day-k)] for a,k in enumerate((1,7,14,30))))
   p=dp[days]*q*(2 if i==6 and not other else 1); z=r[4]*q; eq(j['price'],p); eq(j['deposit'],z); rent+=p; dep+=z
  delivery=money(cfg['delivery']) if idx(v['deliveryIndex'],2)==0 else 0
  if type(o['setup']) is not bool: raise ValueError('setup')
  setup=money(cfg['setup']) if o['setup'] else 0
  for field,value in [('rentFee',rent),('deliveryFee',delivery),('setupFee',setup)]: eq(v[field],value)
  total=rent+delivery+setup
 else:
  items=v['items']; seen=set(); total=0
  if not isinstance(items,list) or not items: raise ValueError('empty')
  hours=num(v['careHours'],1,100)
  for j in items:
   i=idx(j['i'],len(cfg['care'])); name,rate=cfg['care'][i]
   if i in seen or j['name']!=name: raise ValueError('item')
   seen.add(i); p=rnd(money(rate)*(hours if i in (0,5) else 1)); eq(j['price'],p); total+=p
  if len(seen.intersection((8,9,10)))>1: raise ValueError('multiple plans')
 eq(v['base'],total); eq(v['deposit'],dep); eq(o['price'],total); eq(o['deposit'],dep)
 return total,dep

RENT_NAMES=('Mobilus kondicionierius','Drėgmės surinkėjas','Keraminis kambarinis šildytuvas','Vaikiška lovytė','Vaikiškas vežimėlis','Paplūdimio komplektas (skėtis ir 2 sulankstomos kėdės)','Sulankstomas krovinių vežimėlis','Pirkinių vežimėlis')
def canonical_order(o):
 v=o['estimateDetails']; cat=o['category']
 if cat==0:
  names=[j['name'] for j in v['jobs']]+[name for k,name in [('buyHours','Medžiagų užpirkimas'),('deliveryKg','Medžiagų pristatymas'),('carryKg','Medžiagų užnešimas')] if v[k]]
 elif cat==1:
  for j in v['items']: j['name']=RENT_NAMES[j['i']]
  names=[j['name']+' × '+str(j['qty']) for j in v['items']]+(['Individuali nuomos užklausa'] if v.get('custom') else [])
 else:
  names=[j['name'] for j in v['items']]
  plan=next((j['i'] for j in v['items'] if j['i'] in (8,9,10)),None)
  if plan is not None:
   o['frequency']=next(j['name'] for j in v['items'] if j['i']==plan)
   o['visitsPerMonth']={8:1,9:2,10:4}[plan]; o['frequencyIndex']={8:3,9:2,10:1}[plan]
 o['serviceName']='; '.join(names)

def quote_required(o):
 v=o['estimateDetails']
 return bool(v.get('individual') or v.get('custom'))

def invoice_tax(price, settings, order=None, include_units=False):
 gross=int((Decimal(str(price))*100).quantize(Decimal('1'),rounding=ROUND_HALF_UP))
 regime=settings.get('regime','unconfigured')
 rate={'repep':0,'igic':7,'iva':21}.get(regime)
 if rate is None: return None
 net=int((Decimal(gross)*100/(100+rate)).quantize(Decimal('1'),rounding=ROUND_HALF_UP))
 lines=[]
 def add(name,qty,amount,unit=None):
  if not isinstance(name,str) or not name.strip() or len(name)>4000: return
  if type(qty) not in (int,float) or not math.isfinite(qty) or not 0<qty<=1000000: return
  if type(amount) not in (int,float) or not math.isfinite(amount) or not 0<=amount<=1000000: return
  cents=int((Decimal(str(amount))*100).quantize(Decimal('1'),rounding=ROUND_HALF_UP))
  if cents:
   line=dict(name=name,qty=qty,gross=cents)
   if include_units and unit in ("pcs","h","day","month"): line["unit"]=unit
   lines.append(line)
 v=(order or {}).get('estimateDetails') or {}
 if isinstance(v,dict):
  for key,amount in [('jobs','labor'),('items','price')]:
   rows=v.get(key,[])
   if isinstance(rows,list):
    for j in rows[:100]:
     if isinstance(j,dict):
      unit=j.get('unit') if key=='jobs' else ('day' if (order or {}).get('category')==1 else None)
      qty=j.get('qty',1)
      if include_units and unit=='h': qty=j.get('hours',qty)
      if include_units and unit=='day' and isinstance(j.get('days'),int) and type(qty) in (int,float): qty*=j['days']
      add(j.get('name'),qty,j.get(amount),unit)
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
class InsufficientInventory(ValueError):
 def __init__(self, shortages):
  super().__init__("insufficient inventory")
  self.shortages=shortages
def plan_server_allocation(order, units, existing):
 """Pure allocation planner; caller must persist atomically in authoritative inventory DB."""
 if not rental_period_valid(order) or order['estimateDetails']['custom']:
  raise ValueError('invalid or custom rental')
 ids=[u['id'] for u in units]
 if len(ids)!=len(set(ids)): raise ValueError('duplicate inventory ID')
 result=[]; shortages=[]
 for item in order['estimateDetails']['items']:
  available=sorted((u['id'] for u in units if u['kind']==item['i'] and not u.get('retired') and not any(r['unit']==u['id'] and (r['status']=='out' or (r['status']=='reserved' and r['start']<=item['end'] and r['end']>=item['start'])) for r in existing+result)))
  if len(available)<item['qty']:
   shortages.append(dict(kind=item['i'],requested=item['qty'],available=len(available),missing=item['qty']-len(available),start=item['start'],end=item['end']))
   continue
  result.extend(dict(unit=u,orderId=order['id'],start=item['start'],end=item['end'],status='reserved') for u in available[:item['qty']])
 if shortages: raise InsufficientInventory(shortages)
 return result
CARE_FREQUENCIES=(('once','one-off','vienkartinė','una vez','разово','jednorazowo','einmalig','одноразово'),('weekly','kas savaitę','semanal','еженедельно','co tydzień','wöchentlich','щотижня'),('fortnightly','kas dvi savaites','quincenal','раз в две недели','co dwa tygodnie','alle zwei wochen','кожні два тижні'),('monthly','kas mėnesį','mensual','ежемесячно','co miesiąc','monatlich','щомісяця'))
def care_frequency(o):
 if o.get('category')!=2: return 0
 if type(o.get('frequencyIndex')) is int and 0<=o['frequencyIndex']<=3: return o['frequencyIndex']
 value=str(o.get('frequency','')).strip().casefold()
 return next((i for i,words in enumerate(CARE_FREQUENCIES) if value in words),0)
def care_date(value):
 if not isinstance(value,str): raise ValueError('invalid date')
 d=datetime.date.fromisoformat(value)
 if d.isoformat()!=value: raise ValueError('invalid date')
 return d
def care_time(value):
 return isinstance(value,str) and (not value or bool(re.fullmatch(r'(?:[01][0-9]|2[0-3]):[0-5][0-9]',value)))
def care_schedule(o):
 import calendar
 f=care_frequency(o)
 start=care_date(o['date']); t=o.get('time','')
 if not care_time(t): raise ValueError('invalid time')
 year,month=(start.year+1,1) if start.month==12 else (start.year,start.month+1)
 end=datetime.date(year,month,min(start.day,calendar.monthrange(year,month)[1]))
 dates=[start]
 if f in (1,2):
  step=datetime.timedelta(days=7 if f==1 else 14)
  while dates[-1]+step<end: dates.append(dates[-1]+step)
 if o.get('visitsPerMonth') in (1,2,4): dates=dates[:o['visitsPerMonth']]
 return [dict(id=str(uuid.uuid4()),date=d.isoformat(),time=t,done=False,notes='',completedAt=None) for d in dates]
def care_ready(o):
 return not care_frequency(o) or bool(o.get('careVisits')) and all(v.get('done') is True for v in o['careVisits'])
def order_for_role(o,role):
 if role!='client': return o
 return {k:v for k,v in o.items() if k not in ('careVisitHistory','careVisitsRevision')} | ({'careVisits':[{k:v for k,v in x.items() if k!='notes'} for x in o['careVisits']]} if 'careVisits' in o else {})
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
def export_deposit_event(event):
 # Legacy retention cannot safely be classified as damage or fine.
 out={k:event[k] for k in ('key','action','kind','amount','method','at','balance') if k in event}
 if 'kind' not in out:
  out['kind']={'received':'receipt','returned':'refund','retained':'legacy_retention'}.get(out.get('action'),'unknown')
 return out

def export_settlement_context(reservation, reservations):
 # Settlement amounts describe only its own operation, not earlier refunds.
 settlement=reservation.get('depositSettlement')
 if not isinstance(settlement,dict): return {}
 group=[r for r in reservations if r['id']==reservation['id'] or (reservation.get('orderId') and r.get('orderId')==reservation['orderId'])]
 totals={'priorRefundCents':0,'priorRetentionCents':0,'settlementRefundCents':0,'settlementRetentionCents':0}
 for r in group:
  for raw in r.get('depositAudit',[]):
   e=export_deposit_event(raw)
   if e.get('action') not in ('returned','retained'): continue
   prefix='settlement' if e.get('key')==settlement.get('key') else 'prior'
   suffix='RefundCents' if e['action']=='returned' else 'RetentionCents'
   totals[prefix+suffix]+=int(Decimal(str(e['amount']))*100)
 return {'settlementContext':dict(totals,reviewRequired=totals['priorRetentionCents']>0)}

def final_invoice_table(c):
 c.execute("CREATE TABLE IF NOT EXISTS final_test_invoices (order_id TEXT PRIMARY KEY, number TEXT NOT NULL UNIQUE, year INTEGER NOT NULL, serial INTEGER NOT NULL, payload TEXT NOT NULL, UNIQUE(year,serial))")

def money_cents(v):
 if not valid_money(v): raise ValueError('invalid amount')
 return int(Decimal(str(v))*100)

def final_rental_ready(c,o):
 if o.get('category')!=1: return True
 rows=[json.loads(raw) for (raw,) in c.execute('SELECT payload FROM rental_reservations')]
 rows=[r for r in rows if r.get('orderId')==o['id']]
 # Even zero-deposit rental needs the return/settlement decision; damage can exist with no deposit.
 if not rows or len([r for r in rows if isinstance(r.get('depositSettlement'),dict) and r['depositSettlement'].get('key')])!=1: return False
 return all(r.get('status')=='returned' and not r.get('financialPending') and money_cents(r.get('depositAccount',{}).get('received',0))==money_cents(r.get('depositAccount',{}).get('returned',0))+money_cents(r.get('depositAccount',{}).get('retained',0)) for r in rows)

def final_invoice_document(o,seller,number,at):
 # TEST ONLY. PF revision/gross is preserved; deposit/compensation/penalties excluded from this service document.
 calc=invoice_tax(o['price'],seller,o,include_units=True)
 if calc is None or sum(x['gross'] for x in calc['lines'])!=calc['gross'] or calc['net']+calc['tax']!=calc['gross']: raise ValueError('invalid breakdown')
 paid=sum(p['cents'] for p in o.get('payments',[]))
 if not 0<=paid<=calc['gross']: raise ValueError('invalid paid balance')
 # Copy only the agreed service terms and test billing fields; do not copy checkout secrets or photos.
 return dict(schema='hss.final.test.v1',test=True,number=number,issued=at,orderId=o['id'],proformaNumber=o['invoice']['number'],proformaRevision=o['invoice'].get('revision',0),seller=dict(seller),price=o['price'],breakdown=calc,paidAtIssueCents=paid,balanceAtIssueCents=calc['gross']-paid,payment=o.get('payment','cash'),**{k:o.get(k,'') for k in ('date','time','end','conditions','serviceName','name','address','email')})

def operational_snapshot(c):
 orders=[json.loads(r[0]) for r in c.execute('SELECT payload FROM order_intake ORDER BY id')]
 reservations=[json.loads(r[0]) for r in c.execute('SELECT payload FROM rental_reservations ORDER BY id')]
 # Operational export only: no session tokens, customer contacts or private accounting.
 result={'schema':'hss.operational.snapshot.v1','orders':[{k:o[k] for k in ('id','category','state','price','serviceName','date','end','payments') if k in o} | {'proforma':{k:o['invoice'][k] for k in ('number','price','breakdown','revision','issued') if k in o['invoice']} if isinstance(o.get('invoice'),dict) else None} for o in orders], 'deposits':[{k:r[k] for k in ('id','orderId','deposit','depositAccount','financialPending','depositSettlement') if k in r} | {'events':[export_deposit_event(e) for e in r.get('depositAudit',[])]} | export_settlement_context(r,reservations) for r in reservations]}
 result['sha256']=digest(json.dumps(result,sort_keys=True,ensure_ascii=False,separators=(',',':')))
 return result

def versioned_snapshot(c):
 # Full snapshots: stable database identity and monotonic observed revision.
 c.execute('BEGIN IMMEDIATE')
 c.execute('CREATE TABLE IF NOT EXISTS gestor_sync_meta (singleton INTEGER PRIMARY KEY CHECK(singleton=1), source TEXT NOT NULL, revision INTEGER NOT NULL, sha TEXT NOT NULL)')
 snapshot=operational_snapshot(c)
 previous=c.execute('SELECT source,revision,sha FROM gestor_sync_meta WHERE singleton=1').fetchone()
 source=previous[0] if previous else str(uuid.uuid4())
 revision=(previous[1]+int(previous[2]!=snapshot['sha256'])) if previous else 1
 c.execute('INSERT INTO gestor_sync_meta VALUES(1,?,?,?) ON CONFLICT(singleton) DO UPDATE SET revision=excluded.revision,sha=excluded.sha',(source,revision,snapshot['sha256']))
 c.commit()
 return dict(schema='hss.operational.sync.v2',source=source,revision=revision,snapshot=snapshot)

class Handler(BaseHTTPRequestHandler):
 def reply(self,status,data,cookie=None):
  b=json.dumps(data,ensure_ascii=False).encode(); self.send_response(status); self.send_header('Content-Type','application/json; charset=utf-8'); self.send_header('Cache-Control','no-store'); self.send_header('Content-Length',str(len(b)))
  if cookie: self.send_header('Set-Cookie',cookie)
  self.end_headers(); self.wfile.write(b)
 def token(self,name='hss'):
  c=SimpleCookie(self.headers.get('Cookie','')); return c[name].value if name in c else ''
 def client_role(self,c):
  t=digest(self.token()); r=c.execute("SELECT 1 FROM sessions WHERE token=? AND role='client' AND expires>?",(t,int(time.time()))).fetchone(); return ('client',t) if r else ('','')
 def role(self,c):
  t=digest(self.token('hss_admin')); r=c.execute("SELECT 1 FROM sessions WHERE token=? AND role='admin' AND expires>?",(t,int(time.time()))).fetchone(); return ('admin',t) if r else self.client_role(c)
 def session(self,c,role):
  t=secrets.token_urlsafe(32); c.execute('INSERT INTO sessions VALUES (?,?,?)',(digest(t),role,int(time.time())+(1800 if role=='admin' else 86400*7))); c.commit(); return ('hss_admin' if role=='admin' else 'hss')+'='+t+'; Path=/; HttpOnly; SameSite=Strict'+('; Secure' if SECURE else '')
 def do_GET(self):
  p=self.path.split('?')[0]
  if p=='/api/version':
   return self.reply(200,{'version':'V0.7.0-RC1-FIX29-market-merged-test','index_sha256':hashlib.sha256((ROOT/'index.html').read_bytes()).hexdigest()})
  if p=='/api/session':
   with db() as c:
    role,_=self.role(c); self.reply(200,{'role':role or 'client'},None if role else self.session(c,'client'))
  elif p=='/api/price-catalog':
   with db() as c:
    c.execute('BEGIN IMMEDIATE'); result=catalog_current(c); c.commit(); return self.reply(200,result)
  elif p=='/api/gestor/v1/snapshot':
   with db() as c:
    if self.role(c)[0]!='admin': return self.reply(403,{'error':'admin required'})
    c.execute('BEGIN')
    return self.reply(200,operational_snapshot(c))
  elif p=='/api/gestor/v2/snapshot':
   # Dedicated read-only credential; never accepted by admin or mutation endpoints.
   secret=os.environ.get('HSS_GESTOR_SYNC_TOKEN','')
   auth=self.headers.get('Authorization','')
   if len(secret)<32 or not hmac.compare_digest(auth.encode(),('Bearer '+secret).encode()): return self.reply(403,{'error':'sync credential required'})
   if not SECURE and self.client_address[0] not in ('127.0.0.1','::1'): return self.reply(403,{'error':'test loopback only'})
   with db() as c: return self.reply(200,versioned_snapshot(c))
  elif p=='/api/final-invoices':
   with db() as c:
    role,t=self.role(c)
    if role not in ('admin','client'): return self.reply(401,{'error':'session'})
    final_invoice_table(c)
    q='SELECT f.payload FROM final_test_invoices f JOIN order_intake o ON o.id=f.order_id'+('' if role=='admin' else ' WHERE o.owner=?')+' ORDER BY f.year DESC,f.serial DESC'
    return self.reply(200,{'test':True,'rows':[json.loads(r[0]) for r in c.execute(q,() if role=='admin' else (t,))]})
  elif p=='/api/tax-register':
   with db() as c:
    if self.role(c)[0]!='admin': return self.reply(403,{'error':'admin required'})
    return self.reply(200,{'rows':[json.loads(r[0]) for r in c.execute('SELECT payload FROM tax_documents ORDER BY region,kind,ref')]})
  elif p=='/api/rental-register':
   with db() as c:
    if self.role(c)[0]!='admin': return self.reply(403,{'error':'admin required'})
    # Read the rental rows and the order classification fields in one SQLite snapshot.
    c.execute('BEGIN')
    units=[json.loads(r[0]) for r in c.execute('SELECT payload FROM rental_units')]
    reservations=[json.loads(r[0]) for r in c.execute('SELECT payload FROM rental_reservations')]
    archive_orders=[]
    for (raw,) in c.execute('SELECT payload FROM order_intake ORDER BY id'):
     o=json.loads(raw)
     if o.get('category')==1:
      archive_orders.append(archive_projection(o))
    return self.reply(200,{'units':units,'reservations':reservations,'archiveOrders':archive_orders})
  elif p=='/api/financial-reconciliation':
   with db() as c:
    if self.role(c)[0]!='admin': return self.reply(403,{'error':'admin required'})
    c.execute('BEGIN')
    return self.reply(200,{'collisions':historical_financial_collisions(c),'mode':'read-only'})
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
    return self.reply(200,{'orders':[order_for_role(json.loads(r[0]),role) for r in rows]})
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
    c.execute("DELETE FROM sessions WHERE token=? AND role='admin'",(digest(self.token('hss_admin')),)); self.reply(200,{'role':'admin'},self.session(c,'admin'))
   elif self.path=='/api/logout':
    c.execute("DELETE FROM sessions WHERE token=? AND role='admin'",(digest(self.token('hss_admin')),)); c.commit(); self.reply(200,{'role':'client'},'hss_admin=; Max-Age=0; Path=/; HttpOnly; SameSite=Strict'+('; Secure' if SECURE else ''))
   elif self.path=='/api/price-catalog':
    if role!='admin': return self.reply(403,{'error':'admin required'})
    if set(d)!={'revision','config'} or type(d['revision']) is not int or not valid_catalog(d['config']): return self.reply(400,{'error':'invalid catalog'})
    c.execute('BEGIN IMMEDIATE'); current=catalog_current(c)
    if current['config']==d['config']: return self.reply(200,current)
    if current['revision']!=d['revision']: return self.reply(409,{'error':'catalog revision conflict'})
    revision=current['revision']+1
    c.execute('INSERT INTO price_catalog VALUES (?,?)',(revision,json.dumps(d['config'],ensure_ascii=False,allow_nan=False))); c.commit()
    return self.reply(200,dict(revision=revision,config=d['config']))
   elif self.path=='/api/tax-register':
    if role!='admin': return self.reply(403,{'error':'admin required'})
    try:
     assert set(d)=={'date','ref','kind','net','rate','region','deductible','irpfDeductible','vat'}
     assert isinstance(d['date'],str) and datetime.date.fromisoformat(d['date']).isoformat()==d['date']
     assert isinstance(d['ref'],str) and 0<len(d['ref'].strip())<=100
     assert d['region'] in ('tenerife','alicante') and d['kind'] in ('sale','expense')
     assert type(d['net']) is int and 0<d['net']<=1000000000
     for k in ('rate','deductible','irpfDeductible'):
      assert valid_money(d[k]) and d[k]<=100
     assert d['region']!='alicante' or d['rate'] in (0,4,10,21)
     d['ref']=d['ref'].strip()
     if d['kind']=='sale': d['deductible']=d['irpfDeductible']=0
     d['vat']=int((Decimal(d['net'])*Decimal(str(d['rate']))/100).quantize(Decimal('1'),rounding=ROUND_HALF_UP))
     payload=json.dumps(d,sort_keys=True,ensure_ascii=False,allow_nan=False)
    except (AssertionError,ValueError,TypeError,KeyError,InvalidOperation): return self.reply(400,{'error':'invalid tax document'})
    c.execute('BEGIN IMMEDIATE')
    key=(d['region'],d['kind'],d['ref'])
    old=c.execute('SELECT payload FROM tax_documents WHERE region=? AND kind=? AND ref=?',key).fetchone()
    if old: return self.reply(200,{'row':d}) if json.loads(old[0])==d else self.reply(409,{'error':'document conflict'})
    c.execute('INSERT INTO tax_documents VALUES (?,?,?,?,?)',(*key,payload,datetime.datetime.now(datetime.timezone.utc).isoformat())); c.commit(); return self.reply(201,{'row':d})
   elif self.path=='/api/financial-cancel':
    if role!='admin': return self.reply(403,{'error':'admin required'})
    try:
     assert set(d)=={'route','intent'} and d['route'] in ('/api/order-payment','/api/rental-deposit','/api/rental-deposit-batch','/api/rental-damage-payment')
     intent=d['intent']; key=intent['key']; assert str(uuid.UUID(key))==key
    except (AssertionError,ValueError,TypeError,KeyError,AttributeError): return self.reply(400,{'error':'invalid intent'})
    c.execute('BEGIN IMMEDIATE')
    prior=financial_key(c,d['route'],intent)
    row=c.execute('SELECT kind,request,result FROM financial_operations WHERE key=?',(key,)).fetchone()
    if row:
     if row[0]==self.path and json.loads(row[1])==dict(d,key=key): return self.reply(200,json.loads(row[2]))
     if prior and prior[0]==200 and row[0]==d['route']: return self.reply(200,{'status':'committed','key':key})
     return self.reply(409,{'error':'financial key conflict'})
    if prior: return self.reply(*prior)
    # Historical matching scope can be present without registry; never cancel it.
    for table in ('order_intake','rental_reservations'):
     for (raw,) in c.execute('SELECT payload FROM '+table):
      obj=json.loads(raw)
      events=obj.get('payments',[])+obj.get('depositAudit',[])+(obj.get('depositSettlement') or {}).get('payments',[])
      if any(e.get('key')==key for e in events): return self.reply(409,{'error':'historical operation requires reconciliation'})
    for table in ('deposit_batches','damage_payments'):
     if c.execute('SELECT 1 FROM '+table+' WHERE key=?',(key,)).fetchone(): return self.reply(409,{'error':'historical operation requires reconciliation'})
    result={'status':'cancelled','key':key,'at':datetime.datetime.now(datetime.timezone.utc).isoformat()}
    record_financial(c,self.path,dict(d,key=key),result); c.commit(); return self.reply(200,result)
   elif self.path=='/api/acquisition-cancel':
    if role!='admin': return self.reply(403,{'error':'admin required'})
    try:
     assert set(d)=={'key'} and str(uuid.UUID(d['key']))==d['key']
    except (AssertionError,ValueError,TypeError,AttributeError): return self.reply(400,{'error':'invalid key'})
    c.execute('BEGIN IMMEDIATE')
    prior=financial_key(c,self.path,d)
    if prior:
     row=c.execute('SELECT kind,result FROM financial_operations WHERE key=?',(d['key'],)).fetchone()
     if row and row[0]=='/api/rental-unit' and prior[1].get('error')=='financial key conflict': return self.reply(200,{'status':'committed','result':json.loads(row[1])})
     return self.reply(*prior)
    result={'status':'cancelled','key':d['key'],'at':datetime.datetime.now(datetime.timezone.utc).isoformat()}
    record_financial(c,self.path,d,result); c.commit(); return self.reply(200,result)
   elif self.path=='/api/rental-unit':
    if role!='admin': return self.reply(403,{'error':'admin required'})
    try:
     assert set(d) in ({'kind','model','date','cost'},{'kind','model','date','cost','key'}) and type(d['kind']) is int and 0<=d['kind']<8
     assert isinstance(d['model'],str) and 0<len(d['model'].strip())<=200
     assert datetime.date.fromisoformat(d['date']).isoformat()==d['date']
     assert valid_money(d['cost'])
     if 'key' in d: assert isinstance(d['key'],str) and str(uuid.UUID(d['key']))==d['key']
    except (AssertionError,ValueError,TypeError,KeyError): return self.reply(400,{'error':'invalid unit'})
    c.execute('BEGIN IMMEDIATE')
    if 'key' in d:
     prior=financial_key(c,self.path,d)
     if prior: return self.reply(*prior)
    prefix='HSS-'+['AC','DH','HT','BC','ST','BS','CT','SC'][d['kind']]+'-'
    n=max([int(r[0].split('-')[-1]) for r in c.execute('SELECT id FROM rental_units WHERE id LIKE ?',(prefix+'%',))]+[0])+1
    u=dict({k:v for k,v in d.items() if k!='key'},id=prefix+str(n).zfill(3)); c.execute('INSERT INTO rental_units VALUES (?,?)',(u['id'],json.dumps(u)))
    if 'key' in d: record_financial(c,self.path,d,{'unit':u})
    c.commit(); return self.reply(201,{'unit':u})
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
   elif self.path=='/api/rental-damage-payment':
    if role!='admin': return self.reply(403,{'error':'admin required'})
    try:
     assert set(d)=={'id','key','amount','method'} and all(isinstance(v,str) for v in d.values())
     assert str(uuid.UUID(d['key']))==d['key'] and re.fullmatch(r'[0-9]{1,7}(\.[0-9]{1,2})?',d['amount']) and d['method'] in ('cash','card','bank','other')
     n=int(Decimal(d['amount'])*100); assert n>0
    except (AssertionError,ValueError,TypeError): return self.reply(400,{'error':'invalid damage payment'})
    c.execute('BEGIN IMMEDIATE')
    prior=financial_key(c,self.path,d)
    if prior: return self.reply(*prior)
    c.execute('CREATE TABLE IF NOT EXISTS damage_payments (key TEXT PRIMARY KEY, request TEXT NOT NULL, result TEXT NOT NULL)')
    old=c.execute('SELECT request,result FROM damage_payments WHERE key=?',(d['key'],)).fetchone()
    if old: return self.reply(200,json.loads(old[1])) if json.loads(old[0])==d else self.reply(409,{'error':'idempotency conflict'})
    c.execute('CREATE TABLE IF NOT EXISTS deposit_batches (key TEXT PRIMARY KEY, request TEXT NOT NULL, result TEXT NOT NULL)')
    if c.execute('SELECT 1 FROM deposit_batches WHERE key=?',(d['key'],)).fetchone() or any(e.get('key')==d['key'] for v in c.execute('SELECT payload FROM rental_reservations') for e in json.loads(v[0]).get('depositAudit',[])): return self.reply(409,{'error':'idempotency conflict'})
    row=c.execute('SELECT payload FROM rental_reservations WHERE id=?',(d['id'],)).fetchone()
    if not row: return self.reply(404,{'error':'reservation not found'})
    r=json.loads(row[0]); settlement=r.get('depositSettlement')
    if not settlement: return self.reply(409,{'error':'settlement required'})
    payments=settlement.setdefault('payments',[])
    debt=int(Decimal(str(settlement['debt']))*100); paid=sum(int(Decimal(str(v['amount']))*100) for v in payments)
    if n>debt-paid: return self.reply(409,{'error':'damage debt exceeded'})
    payments.append(dict(key=d['key'],amount=n/100,method=d['method'],at=datetime.datetime.now(datetime.timezone.utc).isoformat()))
    settlement['outstanding']=(debt-paid-n)/100
    result={'reservation':r}; c.execute('UPDATE rental_reservations SET payload=? WHERE id=?',(json.dumps(r),d['id']))
    c.execute('INSERT INTO damage_payments VALUES (?,?,?)',(d['key'],json.dumps(d),json.dumps(result))); record_financial(c,self.path,d,result); c.commit(); return self.reply(200,result)
   elif self.path=='/api/rental-deposit-batch':
    if role!='admin': return self.reply(403,{'error':'admin required'})
    try:
     assert set(d)=={'key','ids','action','amount','damage','fine','method','reason'}
     assert isinstance(d['ids'],list) and 0<len(d['ids'])<=100 and all(isinstance(v,str) for v in d['ids']) and len(set(d['ids']))==len(d['ids'])
     assert all(isinstance(d[k],str) for k in set(d)-{'ids'}) and str(uuid.UUID(d['key']))==d['key']
     assert d['action'] in ('received','settle') and d['method'] in ('cash','card','bank','other') and len(d['reason'])<=2000
     def parse(v):
      assert re.fullmatch(r'[0-9]{1,7}(\.[0-9]{1,2})?',v)
      return int(Decimal(v)*100)
     amount,damage,fine=map(parse,(d['amount'],d['damage'],d['fine']))
     assert (d['action']=='received' and amount>0 and damage==fine==0) or (d['action']=='settle' and (not damage+fine or d['reason'].strip()))
    except (AssertionError,ValueError,TypeError): return self.reply(400,{'error':'invalid batch'})
    c.execute('BEGIN IMMEDIATE')
    prior=financial_key(c,self.path,d)
    if prior: return self.reply(*prior)
    c.execute('CREATE TABLE IF NOT EXISTS damage_payments (key TEXT PRIMARY KEY, request TEXT NOT NULL, result TEXT NOT NULL)')
    if c.execute('SELECT 1 FROM damage_payments WHERE key=?',(d['key'],)).fetchone(): return self.reply(409,{'error':'idempotency conflict'})
    c.execute('CREATE TABLE IF NOT EXISTS deposit_batches (key TEXT PRIMARY KEY, request TEXT NOT NULL, result TEXT NOT NULL)')
    old=c.execute('SELECT request,result FROM deposit_batches WHERE key=?',(d['key'],)).fetchone()
    if old: return self.reply(200,json.loads(old[1])) if json.loads(old[0])==d else self.reply(409,{'error':'idempotency conflict'})
    if any(e.get('key')==d['key'] for v in c.execute('SELECT payload FROM rental_reservations') for e in json.loads(v[0]).get('depositAudit',[])): return self.reply(409,{'error':'idempotency conflict'})
    rows=[]
    for rid in d['ids']:
     row=c.execute('SELECT payload FROM rental_reservations WHERE id=?',(rid,)).fetchone()
     if not row: return self.reply(404,{'error':'reservation not found'})
     rows.append(json.loads(row[0]))
    if len(rows)>1 and (not rows[0].get('orderId') or len({r.get('orderId') for r in rows})!=1): return self.reply(409,{'error':'mixed orders'})
    def cent(v): return int((Decimal(str(v))*100).quantize(Decimal('1'),rounding=ROUND_HALF_UP))
    accounts=[{k:cent(r.get('depositAccount',{}).get(k,0)) for k in ('received','returned','retained')} for r in rows]
    caps=[cent(r['deposit'])-a['received'] if d['action']=='received' else a['received']-a['returned']-a['retained'] for r,a in zip(rows,accounts)]
    if d['action']=='settle' and (any(r['status']!='returned' or r.get('depositSettlement') for r in rows) or amount!=max(0,sum(caps)-damage-fine)): return self.reply(409,{'error':'settlement must equal held deposit on returned rentals'})
    if d['action']=='received' and (amount>sum(caps) or any(r['status']=='returned' for r in rows)): return self.reply(409,{'error':'deposit balance exceeded'})
    if any(v<0 for v in caps): return self.reply(409,{'error':'invalid balance'})
    if d['action']=='settle' and rows[0].get('orderId'):
     siblings=[json.loads(v[0]) for v in c.execute('SELECT payload FROM rental_reservations')]
     if any(r.get('orderId')==rows[0]['orderId'] and r['id'] not in d['ids'] for r in siblings): return self.reply(409,{'error':'complete order required'})
    remaining=caps[:]
    for action,total,kind in ([('received',amount,'receipt')] if d['action']=='received' else [('retained',damage,'damage'),('retained',fine,'fine'),('returned',amount,'refund')]):
     for i,r in enumerate(rows):
      n=min(total,remaining[i]); total-=n; remaining[i]-=n
      if not n: continue
      a=accounts[i]; a[action]+=n
      r.setdefault('depositAudit',[]).append(dict(key=d['key'],action=action,kind=kind,amount=n/100,method='none' if action=='retained' else d['method'],reason=d['reason'],at=datetime.datetime.now(datetime.timezone.utc).isoformat(),balance=(a['received']-a['returned']-a['retained'])/100,actor=t))
    if d['action']=='settle':
     rows[0]['depositSettlement']=dict(key=d['key'],damage=damage/100,fine=fine/100,debt=max(0,damage+fine-sum(caps))/100,refund=amount/100)
    for r,a in zip(rows,accounts):
     r['depositAccount']={k:v/100 for k,v in a.items()}; c.execute('UPDATE rental_reservations SET payload=? WHERE id=?',(json.dumps(r),r['id']))
    result={'reservations':rows}; c.execute('INSERT INTO deposit_batches VALUES (?,?,?)',(d['key'],json.dumps(d),json.dumps(result))); record_financial(c,self.path,d,result); c.commit(); return self.reply(200,result)
   elif self.path=='/api/rental-deposit':
    if role!='admin': return self.reply(403,{'error':'admin required'})
    try:
     assert set(d)=={'id','key','action','amount','method','reason'}
     assert all(isinstance(d[k],str) for k in d)
     assert str(uuid.UUID(d['key']))==d['key'] and re.fullmatch(r'[0-9]{1,7}(\.[0-9]{1,2})?',d['amount'])
     n=int(Decimal(d['amount'])*100); action=d['action']; assert n>0 and action in ('received','returned','retained')
     assert len(d['reason'])<=2000 and ((action=='retained' and d['reason'].strip() and d['method']=='none') or (action!='retained' and d['method'] in ('cash','card','bank','other')))
    except (AssertionError,ValueError,TypeError): return self.reply(400,{'error':'invalid deposit operation'})
    c.execute('BEGIN IMMEDIATE')
    prior=financial_key(c,self.path,d)
    if prior: return self.reply(*prior)
    row=c.execute('SELECT payload FROM rental_reservations WHERE id=?',(d['id'],)).fetchone()
    if not row: return self.reply(404,{'error':'reservation not found'})
    r=json.loads(row[0]); audit=r.get('depositAudit',[])
    for event in audit:
     if event.get('key')==d['key']:
      return self.reply(200,{'reservation':r}) if event.get('request')==d else self.reply(409,{'error':'idempotency conflict'})
    # Reject reuse of a single-unit key on another reservation or in a batch.
    c.execute('CREATE TABLE IF NOT EXISTS damage_payments (key TEXT PRIMARY KEY, request TEXT NOT NULL, result TEXT NOT NULL)')
    if c.execute('SELECT 1 FROM damage_payments WHERE key=?',(d['key'],)).fetchone(): return self.reply(409,{'error':'idempotency conflict'})
    c.execute('CREATE TABLE IF NOT EXISTS deposit_batches (key TEXT PRIMARY KEY, request TEXT NOT NULL, result TEXT NOT NULL)')
    if c.execute('SELECT 1 FROM deposit_batches WHERE key=?',(d['key'],)).fetchone(): return self.reply(409,{'error':'idempotency conflict'})
    if any(e.get('key')==d['key'] for v in c.execute('SELECT payload FROM rental_reservations') for e in json.loads(v[0]).get('depositAudit',[])): return self.reply(409,{'error':'idempotency conflict'})
    # Legacy single-unit endpoint must not reopen a settled order.
    siblings=[json.loads(v[0]) for v in c.execute('SELECT payload FROM rental_reservations')] if r.get('orderId') else [r]
    if any(x.get('depositSettlement') and (x['id']==r['id'] or (r.get('orderId') and x.get('orderId')==r['orderId'])) for x in siblings): return self.reply(409,{'error':'order already settled'})
    def cent(v): return int((Decimal(str(v))*100).quantize(Decimal('1'),rounding=ROUND_HALF_UP))
    a={k:cent(r.get('depositAccount',{}).get(k,0)) for k in ('received','returned','retained')}
    if action=='received' and r['status']=='returned': return self.reply(409,{'error':'rental already returned'})
    if (action=='received' and a['received']+n>cent(r['deposit'])) or (action!='received' and n>a['received']-a['returned']-a['retained']): return self.reply(409,{'error':'deposit balance exceeded'})
    a[action]+=n; r['depositAccount']={k:v/100 for k,v in a.items()}
    audit.append(dict(key=d['key'],request=d,action=action,kind={'received':'receipt','returned':'refund','retained':'legacy_retention'}[action],amount=n/100,method=d['method'],reason=d['reason'],at=datetime.datetime.now(datetime.timezone.utc).isoformat(),balance=(a['received']-a['returned']-a['retained'])/100,actor=t)); r['depositAudit']=audit
    c.execute('UPDATE rental_reservations SET payload=? WHERE id=?',(json.dumps(r),r['id'])); record_financial(c,self.path,d,{'reservation':r}); c.commit(); return self.reply(200,{'reservation':r})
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
   elif self.path in ('/api/order-final-invoice','/api/order-final-preview'):
    if role!='admin': return self.reply(403,{'error':'admin required'})
    try:
     assert set(d)==({'id','action','expectedCents','expectedRevision','reason','previewDigest'} if self.path=='/api/order-final-invoice' and d.get('action')=='issue' else {'id','action','expectedCents','expectedRevision','reason'}) and str(uuid.UUID(d['id']))==d['id']
     assert d['action'] in ('issue','skip') and type(d['expectedCents']) is int and 0<=d['expectedCents']<=100000000 and type(d['expectedRevision']) is int and d['expectedRevision']>=0
     assert isinstance(d['reason'],str) and len(d['reason'])<=500 and ((d['action']=='issue' and not d['reason']) or (d['action']=='skip' and bool(d['reason'].strip())))
    except (AssertionError,ValueError,TypeError,KeyError,AttributeError): return self.reply(400,{'error':'invalid invoice decision'})
    preview=self.path=='/api/order-final-preview'
    if preview and d['action']!='issue': return self.reply(400,{'error':'preview requires issue'})
    c.execute('BEGIN IMMEDIATE'); final_invoice_table(c)
    row=c.execute('SELECT payload FROM order_intake WHERE id=?',(d['id'],)).fetchone()
    if not row: return self.reply(404,{'error':'not found'})
    o=json.loads(row[0]); prev=c.execute('SELECT payload FROM final_test_invoices WHERE order_id=?',(d['id'],)).fetchone()
    if prev:
     doc=json.loads(prev[0])
     if not preview and d['action']=='issue' and d['expectedCents']==doc['breakdown']['gross'] and d['expectedRevision']==doc['proformaRevision'] and d.get('previewDigest')==doc.get('previewDigest'): return self.reply(200,{'order':o,'document':doc})
     return self.reply(409,{'error':'final test invoice already issued'})
    if o.get('finalInvoice'): return self.reply(409,{'error':'invoice registry reconciliation required'})
    try:
     if o['state'] not in (4,5) or not o.get('invoice') or o.get('pendingAdjustment') or not final_rental_ready(c,o): return self.reply(409,{'error':'finish the order, return/settle rental and resolve adjustments first'})
     if d['expectedCents']!=money_cents(o['price']) or d['expectedRevision']!=o['invoice'].get('revision',0) or money_cents(o['invoice']['price'])!=d['expectedCents']: return self.reply(409,{'error':'order price/revision changed; reload'})
    except (ValueError,KeyError,TypeError,InvalidOperation): return self.reply(409,{'error':'order reconciliation required'})
    now=datetime.datetime.now(datetime.timezone.utc); at=now.isoformat()
    if d['action']=='skip':
     old=o.get('finalInvoiceDecision')
     if old and old.get('status')=='skipped' and old.get('reason')==d['reason'].strip(): return self.reply(200,{'order':o,'document':None})
     if old: return self.reply(409,{'error':'invoice decision already recorded; issue instead'})
     o['finalInvoiceDecision']=dict(status='skipped',reason=d['reason'].strip(),at=at,priceCents=d['expectedCents'],revision=d['expectedRevision'])
     c.execute('UPDATE order_intake SET payload=? WHERE id=?',(json.dumps(o,ensure_ascii=False,allow_nan=False),o['id'])); c.commit(); return self.reply(200,{'order':o,'document':None})
    c.execute('CREATE TABLE IF NOT EXISTS billing_settings (id INTEGER PRIMARY KEY CHECK(id=1), payload TEXT NOT NULL)')
    row=c.execute('SELECT payload FROM billing_settings WHERE id=1').fetchone(); seller=json.loads(row[0]) if row else {}
    if seller.get('regime') not in ('igic','iva','repep') or not all(isinstance(seller.get(k),str) and seller[k].strip() for k in ('seller','taxId','address')): return self.reply(409,{'error':'configure fictional seller and billing regime first'})
    year=now.year; serial=c.execute('SELECT COALESCE(MAX(serial),0)+1 FROM final_test_invoices WHERE year=?',(year,)).fetchone()[0]
    number=f'TEST-SF-{year}-{serial:06d}'
    try: doc=final_invoice_document(o,seller,number,at)
    except (ValueError,KeyError,TypeError,InvalidOperation): return self.reply(409,{'error':'invoice calculation cannot be verified'})
    reviewed={k:v for k,v in doc.items() if k not in ('number','issued')}
    fingerprint=digest(json.dumps(reviewed,sort_keys=True,ensure_ascii=False,separators=(',',':'),allow_nan=False))
    if preview: return self.reply(200,{'preview':reviewed,'previewDigest':fingerprint})
    if d.get('previewDigest')!=fingerprint: return self.reply(409,{'error':'invoice preview changed; reopen and reconfirm'})
    doc['previewDigest']=fingerprint
    decision=dict(status='issued',at=at,number=number,priceCents=d['expectedCents'],revision=d['expectedRevision'])
    if o.get('finalInvoiceDecision'): decision['previous']=o['finalInvoiceDecision']
    o['finalInvoice']=doc; o['finalInvoiceDecision']=decision
    c.execute('INSERT INTO final_test_invoices VALUES (?,?,?,?,?)',(o['id'],number,year,serial,json.dumps(doc,ensure_ascii=False,sort_keys=True,allow_nan=False)))
    c.execute('UPDATE order_intake SET payload=? WHERE id=?',(json.dumps(o,ensure_ascii=False,allow_nan=False),o['id'])); c.commit(); return self.reply(201,{'order':o,'document':doc})
   elif self.path=='/api/order-adjustment':
    if role not in ('admin','client'): return self.reply(401,{'error':'session'})
    action=d.get('action'); key=d.get('key')
    try:
     assert isinstance(d.get('id'),str) and str(uuid.UUID(key))==key
     assert action in ('propose','accept','reject')
     assert set(d)==({'id','key','action','price','reason'} if action=='propose' else {'id','key','action'})
     if action=='propose': assert valid_money(d['price']) and isinstance(d['reason'],str) and 0<len(d['reason'].strip())<=500
    except (AssertionError,ValueError,TypeError,KeyError,AttributeError): return self.reply(400,{'error':'invalid adjustment'})
    if (action=='propose')!=(role=='admin'): return self.reply(403,{'error':'role forbidden'})
    c.execute('BEGIN IMMEDIATE')
    row=c.execute('SELECT owner,payload FROM order_intake WHERE id=?',(d['id'],)).fetchone()
    if not row or (role=='client' and row[0]!=t): return self.reply(404,{'error':'not found'})
    o=json.loads(row[1]); history=o.setdefault('adjustments',[])
    prior=next((x for x in history if x['key']==key),None)
    if prior:
     same=(prior['price']==d.get('price') and prior['reason']==d.get('reason')) if action=='propose' else prior['status']==action
     return self.reply(200,{'order':order_for_role(o,role)}) if same else self.reply(409,{'error':'adjustment conflict'})
    if o.get('finalInvoiceDecision') or o.get('finalInvoice') or o['category']==1 or o['state'] not in (2,3,4) or not o.get('invoice'): return self.reply(409,{'error':'adjustment unsupported for this order'})
    paid=sum(x['cents'] for x in o.get('payments',[])); at=datetime.datetime.now(datetime.timezone.utc).isoformat()
    pending=o.get('pendingAdjustment')
    if action=='propose':
     if pending:
      return self.reply(200,{'order':order_for_role(o,role)}) if pending['key']==key and pending['price']==d['price'] and pending['reason']==d['reason'] else self.reply(409,{'error':'pending adjustment'})
     if Decimal(str(d['price']))*100<paid or d['price']==o['price']: return self.reply(409,{'error':'invalid adjusted balance'})
     o['pendingAdjustment']=dict(key=key,price=d['price'],reason=d['reason'],previous=o['price'],proposed=at)
    else:
     if not pending or pending['key']!=key: return self.reply(409,{'error':'no matching proposal'})
     if action=='accept':
      if Decimal(str(pending['price']))*100<paid: return self.reply(409,{'error':'refund required'})
      pending['previousInvoice']=dict(o['invoice']); o['price']=pending['price']; o['invoice']['price']=o['price']; o['invoice']['breakdown']=invoice_tax(o['price'],o['invoice'].get('seller',{}),o); o['invoice']['revision']=len(history)+1
      o['paidAt']=at if Decimal(str(o['price']))*100==paid else None
     history.append(dict(pending,status=action,decided=at)); o.pop('pendingAdjustment')
    c.execute('UPDATE order_intake SET payload=? WHERE id=?',(json.dumps(o,ensure_ascii=False,allow_nan=False),d['id'])); c.commit(); return self.reply(200,{'order':order_for_role(o,role)})
   elif self.path=='/api/order-payment':
    if role!='admin': return self.reply(403,{'error':'admin required'})
    try:
     assert set(d)=={'id','key','cents','method'} and str(uuid.UUID(d['key']))==d['key'] and isinstance(d['id'],str)
     assert type(d['cents']) is int and 0<d['cents']<=100000000 and d['method'] in ('cash','card','bank')
    except (AssertionError,ValueError,TypeError,KeyError): return self.reply(400,{'error':'invalid payment'})
    c.execute('BEGIN IMMEDIATE')
    prior=financial_key(c,self.path,d)
    if prior:
     if prior[0]==200:
      current=c.execute('SELECT payload FROM order_intake WHERE id=?',(d['id'],)).fetchone()
      if current: return self.reply(200,{'order':json.loads(current[0])})
     return self.reply(*prior)
    row=c.execute('SELECT payload FROM order_intake WHERE id=?',(d['id'],)).fetchone()
    if not row: return self.reply(404,{'error':'not found'})
    o=json.loads(row[0]); payments=o.get('payments',[])
    for p in payments:
     if p.get('key')==d['key']:
      return self.reply(200,{'order':order_for_role(o,role)}) if p['cents']==d['cents'] and p['method']==d['method'] else self.reply(409,{'error':'payment key conflict'})
    if not o.get('invoice') or o['state'] not in (2,3,4): return self.reply(409,{'error':'order not payable'})
    total=int((Decimal(str(o['invoice']['price']))*100).quantize(Decimal('1'),rounding=ROUND_HALF_UP))
    balance=total-sum(p['cents'] for p in payments)
    if d['cents']>balance: return self.reply(409,{'error':'payment exceeds balance'})
    at=datetime.datetime.now(datetime.timezone.utc).isoformat()
    payments.append(dict(key=d['key'],cents=d['cents'],method=d['method'],at=at)); o['payments']=payments; o['paidAt']=at if d['cents']==balance else None
    c.execute('UPDATE order_intake SET payload=? WHERE id=?',(json.dumps(o,ensure_ascii=False,allow_nan=False),d['id'])); record_financial(c,self.path,d,{'order':order_for_role(o,role)}); c.commit(); return self.reply(200,{'order':order_for_role(o,role)})
   elif self.path=='/api/care-visit':
    if role!='admin': return self.reply(403,{'error':'admin required'})
    action=d.get('action')
    try:
     assert isinstance(d.get('id'),str) and type(d.get('revision')) is int and d['revision']>=0
     assert action in ('init','add','edit')
     fields={'id','revision','action'}
     if action!='init':
      fields|={'date','time','notes','done'}
      care_date(d['date']); assert care_time(d['time']) and isinstance(d['notes'],str) and len(d['notes'])<=2000 and type(d['done']) is bool
     if action=='edit': fields.add('visitId'); assert isinstance(d['visitId'],str)
     assert set(d)==fields
    except (AssertionError,ValueError,TypeError,KeyError,OverflowError): return self.reply(400,{'error':'invalid visit'})
    c.execute('BEGIN IMMEDIATE')
    row=c.execute('SELECT payload FROM order_intake WHERE id=?',(d['id'],)).fetchone()
    if not row: return self.reply(404,{'error':'not found'})
    o=json.loads(row[0])
    if not care_frequency(o) or o['state'] not in (2,3) or o.get('finalInvoiceDecision'): return self.reply(409,{'error':'visit schedule locked'})
    rev=o.get('careVisitsRevision',0)
    if rev!=d['revision']: return self.reply(409,{'error':'visit schedule changed','code':'STALE_VISITS'})
    visits=o.get('careVisits',[])
    at=datetime.datetime.now(datetime.timezone.utc).isoformat()
    before=None; after=None
    if action=='init':
     if visits: return self.reply(200,{'order':order_for_role(o,role)})
     try: visits=care_schedule(o)
     except (ValueError,KeyError,OverflowError): return self.reply(400,{'error':'invalid schedule start'})
    elif not visits: return self.reply(409,{'error':'initialize visit schedule first'})
    elif action=='add':
     if len(visits)>=60: return self.reply(409,{'error':'visit limit reached'})
     after={k:d[k] for k in ('date','time','notes','done')} | {'id':str(uuid.uuid4()),'completedAt':at if d['done'] else None}
     visits.append(after)
    else:
     i=next((i for i,x in enumerate(visits) if x['id']==d['visitId']),None)
     if i is None: return self.reply(404,{'error':'visit not found'})
     before=dict(visits[i]); after=before | {k:d[k] for k in ('date','time','notes','done')}
     after['completedAt']=(before.get('completedAt') or at) if after['done'] else None
     visits[i]=after
    o['careVisits']=sorted(visits,key=lambda v:(v['date'],v['time'],v['id']))
    o['careVisitsRevision']=rev+1
    o.setdefault('careVisitHistory',[]).append(dict(action=action,at=at,before=before,after=after))
    c.execute('UPDATE order_intake SET payload=? WHERE id=?',(json.dumps(o,ensure_ascii=False,sort_keys=True,allow_nan=False),d['id']))
    c.commit(); return self.reply(200,{'order':order_for_role(o,role)})
   elif self.path=='/api/order-stock-queue':
    if role!='admin': return self.reply(403,{'error':'admin required'})
    if set(d)!= {'id'} or not isinstance(d['id'],str): return self.reply(400,{'error':'invalid order'})
    c.execute('BEGIN IMMEDIATE')
    row=c.execute('SELECT payload FROM order_intake WHERE id=?',(d['id'],)).fetchone()
    if not row: return self.reply(404,{'error':'not found'})
    o=json.loads(row[0])
    if o['category']!=1 or o['state'] not in (0,1) or not rental_period_valid(o) or o['estimateDetails']['custom']: return self.reply(409,{'error':'order cannot wait for stock'})
    if not o.get('stockQueuedAt'):
     o['stockQueuedAt']=datetime.datetime.now(datetime.timezone.utc).isoformat()
     c.execute('UPDATE order_intake SET payload=? WHERE id=?',(json.dumps(o,ensure_ascii=False,sort_keys=True,allow_nan=False),d['id']))
    c.commit(); return self.reply(200,{'order':order_for_role(o,role)})
   elif self.path=='/api/order-transition':
    if role not in ('admin','client'): return self.reply(401,{'error':'session'})
    if not isinstance(d.get('id'),str) or type(d.get('from')) is not int or type(d.get('to')) is not int: return self.reply(400,{'error':'invalid transition'})
    c.execute('BEGIN IMMEDIATE')
    row=c.execute('SELECT owner,payload FROM order_intake WHERE id=?',(d['id'],)).fetchone()
    if not row or (role=='client' and row[0]!=t): return self.reply(404,{'error':'not found'})
    o=json.loads(row[1]); old,new=d['from'],d['to']
    if o['state']!=old: return self.reply(409,{'error':'stale state'})
    if not ((role=='admin' and ((old in (0,1) and new in (1,2,6)) or (old in (2,3,4) and new==old+1))) or (role=='client' and old==1 and new in (2,6))): return self.reply(403,{'error':'transition forbidden'})
    if new==2 and role=='admin' and not (old==1 and o.get('stockQueuedAt') and o.get('stockClientAcceptedAt') and o.get('quoteRevision')):
     if old!=0: return self.reply(403,{'error':'Client must accept quote'})
     current=catalog_current(c)
     try:
      if o.get('catalogRevision')!=current['revision'] or quote_required(o): raise ValueError('quote required')
      standard_estimate(o,current['config']); canonical_order(o)
     except (ValueError,KeyError,TypeError,InvalidOperation,OverflowError,IndexError):
      c.rollback(); return self.reply(409,{'error':'Refresh and obtain explicit client quote acceptance'})
    if new==2 and role=='client' and (not o.get('quoteRevision') or d.get('quoteRevision')!=o.get('quoteRevision')):
     return self.reply(409,{'error':'Quote changed; reload and confirm'})
    if (new==4 or new==5 and 'careVisits' in o) and not care_ready(o): return self.reply(409,{'error':'complete all scheduled visits first','code':'CARE_VISITS_PENDING'})
    if new==5 and (o.get('pendingAdjustment') or not o.get('invoice') or not o.get('paidAt')): return self.reply(409,{'error':'unpaid balance'})
    if new==2 and o['category']==1 and role=='client' and o.get('stockQueuedAt'):
     o['stockClientAcceptedAt']=o.get('stockClientAcceptedAt') or datetime.datetime.now(datetime.timezone.utc).isoformat()
     c.execute('UPDATE order_intake SET payload=? WHERE id=?',(json.dumps(o,ensure_ascii=False,sort_keys=True,allow_nan=False),d['id'])); c.commit(); return self.reply(200,{'order':order_for_role(o,role)})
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
       r.update(id=str(uuid.uuid4()),client=o['name'],deposit=(total//len(allocations)+(i<total%len(allocations)))/100,price=prices[i]/100,financialPending=False,depositAccount=dict(received=0,returned=0,retained=0))
       c.execute('INSERT INTO rental_reservations VALUES (?,?)',(r['id'],json.dumps(r)))
     except InsufficientInventory as e:
      if role=='client':
       now=datetime.datetime.now(datetime.timezone.utc).isoformat()
       o['stockQueuedAt']=o.get('stockQueuedAt') or now; o['stockClientAcceptedAt']=now
       c.execute('UPDATE order_intake SET payload=? WHERE id=?',(json.dumps(o,ensure_ascii=False,sort_keys=True,allow_nan=False),d['id'])); c.commit(); return self.reply(200,{'order':order_for_role(o,role)})
      c.rollback(); return self.reply(409,{'error':'insufficient inventory','code':'INSUFFICIENT_INVENTORY','shortages':e.shortages})
     except (ValueError,KeyError,TypeError,InvalidOperation,OverflowError):
      c.rollback(); return self.reply(409,{'error':'invalid rental periods or inventory data'})
    if new==1:
     q=d.get('quote'); fields=('price','deposit','date','time','end','conditions','payment')
     if not isinstance(q,dict) or set(q)!=set(fields): return self.reply(400,{'error':'invalid quote'})
     if any(not valid_money(q[k]) for k in ('price','deposit')) or any(not isinstance(q[k],str) or len(q[k])>4000 for k in fields[2:]): return self.reply(400,{'error':'invalid quote'})
     if q['payment'] not in ('cash','card','bank','transfer'): return self.reply(400,{'error':'invalid payment'})
     if o['category']==1 and not rental_period_valid(dict(o,**q)): return self.reply(400,{'error':'invalid rental periods'})
     o.update(q); o['quoteRevision']=str(uuid.uuid4())
     if 'stockClientAcceptedAt' in o: o['stockClientAcceptedAt']=None
    if new==2:
     if care_frequency(o):
      try: o['careVisits']=care_schedule(o); o['careVisitsRevision']=1
      except (ValueError,KeyError,OverflowError): return self.reply(400,{'error':'invalid schedule start'})
     c.execute('CREATE TABLE IF NOT EXISTS billing_settings (id INTEGER PRIMARY KEY CHECK(id=1), payload TEXT NOT NULL)')
     settings=c.execute('SELECT payload FROM billing_settings WHERE id=1').fetchone()
     seller=json.loads(settings[0]) if settings else {}
     o['payments']=[]; o['paidAt']=None
     o['invoice']={'number':'PF-'+o['id'].upper(),'issued':datetime.datetime.now(datetime.timezone.utc).isoformat(),'seller':seller,'breakdown':invoice_tax(o['price'],seller,o),'payment':o.get('payment','cash'),'price':o['price'],'deposit':o['deposit'] if o['category']==1 else 0,'service':o['serviceName'],**{k:o.get(k,'') for k in ('date','time','end','conditions','name','address','email')}}
    o['state']=new
    if new in (2,6) and 'stockQueuedAt' in o: o['stockQueuedAt']=None
    if new in (2,6) and 'stockClientAcceptedAt' in o: o['stockClientAcceptedAt']=None
    c.execute('UPDATE order_intake SET payload=? WHERE id=?',(json.dumps(o,ensure_ascii=False,sort_keys=True,allow_nan=False),d['id'])); c.commit(); return self.reply(200,{'order':order_for_role(o,role)})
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
     assert not any(k in d for k in ('payments','invoice','paidAt','depositHistory','allocations','finalInvoice','finalInvoiceDecision','pendingAdjustment','adjustments','stockQueuedAt','stockClientAcceptedAt','careVisits','careVisitsRevision','careVisitHistory','quoteRevision','visitsPerMonth'))
     if 'frequencyIndex' in d: assert d['category']==2 and type(d['frequencyIndex']) is int and 0<=d['frequencyIndex']<=3
     if care_frequency(d): care_date(d['date']); assert care_time(d.get('time',''))
     payload=json.dumps(d,ensure_ascii=False,sort_keys=True,allow_nan=False)
    except (AssertionError,KeyError,ValueError,TypeError): return self.reply(400,{'error':'invalid order'})
    c.execute('BEGIN IMMEDIATE')
    c.execute('CREATE TABLE IF NOT EXISTS order_intake_original (id TEXT PRIMARY KEY, owner TEXT NOT NULL, digest TEXT NOT NULL)')
    intake_digest=hashlib.sha256(payload.encode('utf-8')).hexdigest()
    old=c.execute('SELECT owner,payload FROM order_intake WHERE id=?',(d['id'],)).fetchone()
    if old:
     original=c.execute('SELECT owner,digest FROM order_intake_original WHERE id=?',(d['id'],)).fetchone()
     # Legacy records have no original digest: only exact unmodified payload can be proven.
     if old[0]!=t or (original!=(t,intake_digest) if original else old[1]!=payload):
      return self.reply(409,{'error':'order conflict'})
     if not original:
      c.execute('INSERT INTO order_intake_original VALUES (?,?,?)',(d['id'],t,intake_digest)); c.commit()
     return self.reply(200,{'id':d['id'],'state':json.loads(old[1])['state']})
    current=catalog_current(c)
    if type(d.get('catalogRevision')) is not int or d['catalogRevision']!=current['revision']:
     c.commit(); return self.reply(409,{'error':'Catalog changed or client outdated. Reload and confirm current prices.','revision':current['revision']})
    try: standard_estimate(d,current['config'])
    except (ValueError,KeyError,TypeError,InvalidOperation,OverflowError,IndexError):
     c.rollback(); return self.reply(409,{'error':'Invalid or changed standard estimate. Review selections and confirm current prices.','revision':current['revision']})
    canonical_order(d); payload=json.dumps(d,ensure_ascii=False,sort_keys=True,allow_nan=False)
    c.execute('INSERT INTO order_intake VALUES (?,?,?)',(d['id'],t,payload)); c.execute('INSERT INTO order_intake_original VALUES (?,?,?)',(d['id'],t,intake_digest)); c.commit(); return self.reply(201,{'id':d['id']})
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
