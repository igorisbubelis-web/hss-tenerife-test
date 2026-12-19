from backup46_test import req,client,data,base
import urllib.request,urllib.error,json
x=client(); y=client()
for c in (x,y): assert req(c,'login',{'password':'fictional-test-123'})[0]==200
assert req(x,'backup',data)[0]==200
sha=req(x,'backup/latest')[1]['sha']
def put(c,d,tag):
 try:
  with c.open(urllib.request.Request(base+'backup',data=json.dumps(d).encode(),headers={'Content-Type':'application/json','If-Match':tag})) as r:return r.status
 except urllib.error.HTTPError as e:return e.code
new={**data,'orders':[{'id':'fictional-new'}]}
assert put(x,new,sha)==200
assert put(y,data,sha)==409
assert req(y,'backup/latest')[1]['snapshot']==new
assert put(client(),data,sha)==403
assert put(x,data,'empty')==409
assert put(x,data,req(x,'backup/latest')[1]['sha'])==200
print('PASS conditional snapshot write: stale writer rejected, latest preserved, auth, empty mismatch, current writer accepted')
