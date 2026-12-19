from backup46_test import req,client,data
import hashlib,json
x=client(); assert req(x,'backup/revisions')[0]==403
assert req(x,'login',{'password':'fictional-test-123'})[0]==200
assert req(x,'backup',data)[0]==200
empty={**data,'orders':[]}; assert req(x,'backup',empty)[0]==200
sha=hashlib.sha256(json.dumps(data,ensure_ascii=False,sort_keys=True,allow_nan=False).encode()).hexdigest()
assert req(x,'backup/revisions/'+sha)==(200,data)
assert req(client(),'backup/revisions/'+sha)[0]==403
assert req(x,'backup/revisions/missing')[0]==404
before=req(x,'backup/revisions')[1]; assert req(x,'backup',empty)[0]==200
assert req(x,'backup/revisions')[1]==before
assert req(x,'backup',{**data,'orders':[{'price':float('nan')}]})[0]==400
assert req(x,'backup/latest')[1]['snapshot']==empty
print('PASS 11 revision assertions')
