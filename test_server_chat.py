import os, subprocess, tempfile, time, urllib.request as u, urllib.error, http.cookiejar, json
with tempfile.TemporaryDirectory() as d:
 p=subprocess.Popen(['python','server.py'],env={**os.environ,'PORT':'18765','HSS_DB':d+'/db','HSS_ADMIN_PASSWORD':'synthetic-test-password','HSS_INSECURE_TEST':'1'},stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
 try:
  
  for attempt in range(50):
   try:
    u.urlopen("http://127.0.0.1:18765/api/version",timeout=1).close();break
   except OSError: time.sleep(.1)
  else: raise RuntimeError("QA server did not start")
  def client(): return u.build_opener(u.HTTPCookieProcessor(http.cookiejar.CookieJar()))
  def req(c,path,data=None):
   try:
    r=c.open(u.Request('http://127.0.0.1:18765'+path,data=None if data is None else json.dumps(data).encode(),headers={'Content-Type':'application/json'})); return r.status,json.load(r)
   except urllib.error.HTTPError as e:return e.code,json.load(e)
  a,b,m=client(),client(),client()
  assert req(a,'/api/chat')[0]==401
  for c in (a,b,m):assert req(c,'/api/session')[0]==200
  assert req(a,'/api/chat',{'body':'synthetic A'})[0]==201
  assert req(b,'/api/chat')[1]['messages']==[]
  assert req(m,'/api/login',{'password':'wrong'})[0]==403
  assert req(m,'/api/login',{'password':'synthetic-test-password'})[0]==200
  t=req(m,'/api/chat')[1]['messages'][0]['thread']
  assert req(m,'/api/chat',{'body':'reply','thread':t})[0]==201
  assert len(req(a,'/api/chat')[1]['messages'])==2
  assert req(b,'/api/chat')[1]['messages']==[]
  assert req(m,'/api/logout',{})[0]==200
  assert req(m,'/api/chat')[1]['messages']==[]
  assert req(a,'/server.py')[0]==404
  print('PASS: 13 assertions/groups, isolated chat, login/logout, static allowlist')
 finally:p.terminate();p.wait()
