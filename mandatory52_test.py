from backup46_test import req,client,data,base
import urllib.request,urllib.error,json
x=client();assert req(x,'login',{'password':'fictional-test-123'})[0]==200
old=req(x,'backup/latest')[1]
def put(tag=None):
 h={'Content-Type':'application/json'}
 if tag is not None:h['If-Match']=tag
 try:
  with x.open(urllib.request.Request(base+'backup',data=json.dumps(data).encode(),headers=h)) as r:return r.status
 except urllib.error.HTTPError as e:return e.code
assert put()==428
assert req(x,'backup/latest')[1]==old
assert put('stale')==409
assert put(old['sha'])==200
print('PASS 4 mandatory version checks')
