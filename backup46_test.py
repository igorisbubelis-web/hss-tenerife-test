import json, urllib.request, urllib.error, http.cookiejar
base='http://127.0.0.1:18765/api/'
def client():return urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
def req(c,p,d=None):
 headers={'Content-Type':'application/json'}
 if p=='backup' and d is not None:
  status,latest=req(c,'backup/latest')
  if status in (200,404): headers['If-Match']=latest.get('sha') or 'empty' 
 try:
  with c.open(urllib.request.Request(base+p,data=None if d is None else json.dumps(d).encode(),headers=headers)) as r:return r.status,json.load(r)
 except urllib.error.HTTPError as e:return e.code,json.load(e)
a=client();b=client();data={k:[] for k in ('orders','inv','history','ledger','taxRows')};data.update(cfg={},billing={});data['orders']=[{'id':'fictional'}]
assert req(a,'session')[0]==200
assert req(a,'backup',data)[0]==403
assert req(a,'backup')[0]==403
assert req(a,'login',{'password':'wrong'})[0]==403
assert req(a,'login',{'password':'fictional-test-123'})[0]==200
assert req(a,'backup',{})[0]==400
status,res=req(a,'backup',data);assert status==201;week=res['week']
assert req(a,'backup',{**data,'orders':[]})[0]==200
assert req(a,'backup/'+week)==(200,data)
assert req(b,'backup/'+week)[0]==403
assert req(a,'logout',{})[0]==200
assert req(a,'backup/'+week)[0]==403
print('PASS 11 assertions: auth, schema, weekly idempotence, retrieval, isolation, logout')
