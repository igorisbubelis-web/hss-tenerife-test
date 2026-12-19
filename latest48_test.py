from backup46_test import req,client,data
x=client(); assert req(x,'backup/latest')[0]==403
assert req(x,'login',{'password':'fictional-test-123'})[0]==200
assert req(x,'backup/latest')[1]['snapshot']['orders']==[]
assert req(x,'backup',data)[0]==200
assert req(x,'backup/latest')[1]['snapshot']==data
assert req(x,'logout',{})[0]==200
assert req(x,'backup/latest')[0]==403
print('PASS latest snapshot retrieval, updated content, auth and logout')
