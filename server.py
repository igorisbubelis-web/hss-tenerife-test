import math, threading, datetime, os, secrets, sqlite3, time, hmac, json, hashlib
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from http.cookies import SimpleCookie
ROOT=Path(__file__).parent
DB=os.environ.get('HSS_DB',str(ROOT/'chat.sqlite3'))
PASSWORD=os.environ.get('HSS_ADMIN_PASSWORD','')
SECURE=os.environ.get('HSS_INSECURE_TEST')!='1'
def db():
 c=sqlite3.connect(DB); c.execute('CREATE TABLE IF NOT EXISTS sessions (token TEXT PRIMARY KEY, role TEXT, expires INTEGER)'); c.execute('CREATE TABLE IF NOT EXISTS messages (id INTEGER PRIMARY KEY, thread TEXT, role TEXT, body TEXT, created INTEGER)'); c.execute('CREATE TABLE IF NOT EXISTS backups (week TEXT PRIMARY KEY, payload TEXT NOT NULL, created INTEGER NOT NULL)'); c.execute("CREATE TABLE IF NOT EXISTS backup_source (id INTEGER PRIMARY KEY CHECK(id=1), payload TEXT NOT NULL, updated INTEGER NOT NULL)"); c.execute("CREATE TABLE IF NOT EXISTS backup_revisions (sha TEXT PRIMARY KEY, payload TEXT NOT NULL, created INTEGER NOT NULL)"); c.execute("CREATE TABLE IF NOT EXISTS order_intake (id TEXT PRIMARY KEY, owner TEXT NOT NULL, payload TEXT NOT NULL)"); return c
def digest(s): return hashlib.sha256(s.encode()).hexdigest()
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
   return self.reply(200,{'version':'V0.7.0-alpha58-intake','index_sha256':hashlib.sha256((ROOT/'index.html').read_bytes()).hexdigest()})
  if p=='/api/session':
   with db() as c:
    role,_=self.role(c); self.reply(200,{'role':role or 'client'},None if role else self.session(c,'client'))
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
   if not (p in ('/','/index.html','/hss-chat.js') or (p.startswith('/catalog/') and f.suffix=='.webp')) or not f.resolve().is_relative_to(ROOT.resolve()) or not f.is_file(): return self.reply(404,{'error':'not found'})
   b=f.read_bytes(); self.send_response(200); self.send_header('Content-Type',{'html':'text/html; charset=utf-8','js':'application/javascript','webp':'image/webp'}[f.suffix[1:]]); self.send_header('Content-Length',str(len(b))); self.send_header('Cache-Control','no-store' if f.suffix in ('.html','.js') else 'public, max-age=3600'); self.end_headers(); self.wfile.write(b)
 def do_POST(self):
  if self.headers.get('Content-Type','').split(';')[0]!='application/json': return self.reply(415,{'error':'json required'})
  try:
   n=int(self.headers.get('Content-Length','0')); assert 0<n<=(2200000 if self.path in ('/api/backup','/api/order-intake') else 16000); d=json.loads(self.rfile.read(n)); assert isinstance(d,dict)
  except Exception: return self.reply(400,{'error':'invalid body'})
  with db() as c:
   role,t=self.role(c)
   if self.path=='/api/login':
    if len(PASSWORD)<12: return self.reply(503,{'error':'admin not configured'})
    if not hmac.compare_digest(str(d.get('password','')).encode(),PASSWORD.encode()): return self.reply(403,{'error':'login failed'})
    c.execute('DELETE FROM sessions WHERE token=?',(t,)); self.reply(200,{'role':'admin'},self.session(c,'admin'))
   elif self.path=='/api/logout':
    c.execute('DELETE FROM sessions WHERE token=?',(t,)); c.commit(); self.reply(200,{'role':'client'},self.session(c,'client'))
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
   elif self.path=='/api/order-intake':
    if role!='client': return self.reply(403,{'error':'client required'})
    import uuid
    try:
     assert str(uuid.UUID(d['id']))==d['id'] and type(d['category']) is int and d['category'] in (0,1,2)
     assert d['state']==0 and d['terms'] is True
     assert all(isinstance(d[k],str) and len(d[k])<=4000 for k in ('name','phone','email','address','serviceName','date'))
     assert all(type(d[k]) in (int,float) and math.isfinite(d[k]) and 0<=d[k]<=1000000 for k in ('price','deposit'))
     assert not any(k in d for k in ('payments','invoice','paidAt','depositHistory'))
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
