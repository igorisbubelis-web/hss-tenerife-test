import io,json,tempfile,server
from email.message import Message
from pathlib import Path
with tempfile.TemporaryDirectory() as d:
 server.DB=d+'/db';server.PASSWORD='synthetic-password';server.SECURE=False
 def req(path,cookie='',data=None):
  h=object.__new__(server.Handler);h.path=path;h.headers=Message();h.headers['Cookie']=cookie;h.wfile=io.BytesIO();out={};h.send_response=lambda status:out.update(status=status);h.send_header=lambda k,v:out.update({k:v});h.end_headers=lambda:None
  if data is None:h.do_GET()
  else:
   b=json.dumps(data).encode();h.rfile=io.BytesIO(b);h.headers['Content-Type']='application/json';h.headers['Content-Length']=str(len(b));h.do_POST()
  out['body']=h.wfile.getvalue();return out
 def session():return req('/api/session')['Set-Cookie'].split(';')[0]
 a,b,m=session(),session(),session()
 old=server.PASSWORD;server.PASSWORD=''
 assert req('/api/login',m,{'password':'anything'})['status']==503
 server.PASSWORD=old
 assert req('/api/chat')['status']==401
 assert req('/api/chat',a,{'body':'fiction A'})['status']==201
 assert json.loads(req('/api/chat',b)['body'])['messages']==[]
 assert req('/api/login',m,{'password':'ž'})['status']==403
 r=req('/api/login',m,{'password':server.PASSWORD});assert r['status']==200
 admin=r['Set-Cookie'].split(';')[0];assert req('/api/chat',m)['status']==401
 t=json.loads(req('/api/chat',admin)['body'])['messages'][0]['thread']
 assert req('/api/chat',admin,{'body':'reply','thread':t})['status']==201
 assert len(json.loads(req('/api/chat',a)['body'])['messages'])==2
 assert json.loads(req('/api/chat',b)['body'])['messages']==[]
 assert req('/api/logout',admin,{})['status']==200
 assert req('/api/chat',admin)['status']==401
 assert req('/server.py')['status']==404
 assert b'<script src="/hss-chat.js"></script>' in req('/')['body']
 assert req('/hss-chat.js')['status']==200
 print('PASS 15 assertions: handler-level, no network')
