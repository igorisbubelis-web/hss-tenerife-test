import os, secrets, sqlite3, time, hmac, json, hashlib
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from http.cookies import SimpleCookie
ROOT=Path(__file__).parent
DB=os.environ.get('HSS_DB',str(ROOT/'chat.sqlite3'))
PASSWORD=os.environ.get('HSS_ADMIN_PASSWORD','')
SECURE=os.environ.get('HSS_INSECURE_TEST')!='1'
def db():
 c=sqlite3.connect(DB); c.execute('CREATE TABLE IF NOT EXISTS sessions (token TEXT PRIMARY KEY, role TEXT, expires INTEGER)'); c.execute('CREATE TABLE IF NOT EXISTS messages (id INTEGER PRIMARY KEY, thread TEXT, role TEXT, body TEXT, created INTEGER)'); return c
def digest(s): return hashlib.sha256(s.encode()).hexdigest()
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
  if p=='/api/session':
   with db() as c:
    role,_=self.role(c); self.reply(200,{'role':role or 'client'},None if role else self.session(c,'client'))
  elif p=='/api/chat':
   with db() as c:
    role,t=self.role(c)
    if not role: return self.reply(401,{'error':'session'})
    rows=c.execute('SELECT id,thread,role,body,created FROM messages '+('ORDER BY id DESC LIMIT 200' if role=='admin' else 'WHERE thread=? ORDER BY id DESC LIMIT 200'),() if role=='admin' else (t,)).fetchall(); self.reply(200,{'messages':[dict(zip(('id','thread','role','body','created'),r)) for r in reversed(rows)]})
  else:
   f=ROOT/'index.html' if p=='/' else ROOT/p.lstrip('/')
   if not (p in ('/','/index.html','/hss-chat.js') or (p.startswith('/catalog/') and f.suffix=='.webp')) or not f.resolve().is_relative_to(ROOT.resolve()) or not f.is_file(): return self.reply(404,{'error':'not found'})
   b=f.read_bytes(); self.send_response(200); self.send_header('Content-Type',{'html':'text/html; charset=utf-8','js':'application/javascript','webp':'image/webp'}[f.suffix[1:]]); self.send_header('Content-Length',str(len(b))); self.end_headers(); self.wfile.write(b)
 def do_POST(self):
  if self.headers.get('Content-Type','').split(';')[0]!='application/json': return self.reply(415,{'error':'json required'})
  try:
   n=int(self.headers.get('Content-Length','0')); assert 0<n<=16000; d=json.loads(self.rfile.read(n)); assert isinstance(d,dict)
  except Exception: return self.reply(400,{'error':'invalid body'})
  with db() as c:
   role,t=self.role(c)
   if self.path=='/api/login':
    if len(PASSWORD)<12: return self.reply(503,{'error':'admin not configured'})
    if not hmac.compare_digest(str(d.get('password','')).encode(),PASSWORD.encode()): return self.reply(403,{'error':'login failed'})
    c.execute('DELETE FROM sessions WHERE token=?',(t,)); self.reply(200,{'role':'admin'},self.session(c,'admin'))
   elif self.path=='/api/logout':
    c.execute('DELETE FROM sessions WHERE token=?',(t,)); c.commit(); self.reply(200,{'role':'client'},self.session(c,'client'))
   elif self.path=='/api/chat':
    if not role: return self.reply(401,{'error':'session'})
    body=d.get('body'); thread=d.get('thread') if role=='admin' else t
    if not isinstance(body,str) or not body.strip() or len(body)>2000 or not isinstance(thread,str): return self.reply(400,{'error':'invalid message'})
    if role=='admin' and not c.execute('SELECT 1 FROM messages WHERE thread=?',(thread,)).fetchone(): return self.reply(404,{'error':'thread'})
    c.execute('INSERT INTO messages(thread,role,body,created) VALUES (?,?,?,?)',(thread,role,body.strip(),int(time.time()))); c.commit(); self.reply(201,{'ok':True})
   else: self.reply(404,{'error':'not found'})
if __name__=='__main__': ThreadingHTTPServer(('0.0.0.0',int(os.environ.get('PORT','8080'))),Handler).serve_forever()
