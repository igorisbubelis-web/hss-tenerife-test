import os,tempfile,threading,unittest,uuid,json,urllib.request,urllib.error,http.cookiejar
import server
class Intake(unittest.TestCase):
 def test_flow(self):
  with tempfile.TemporaryDirectory() as d:
   server.DB=d+'/test.db';server.PASSWORD='fictional-test-password';server.SECURE=False
   h=server.ThreadingHTTPServer(('127.0.0.1',0),server.Handler);threading.Thread(target=h.serve_forever,daemon=True).start()
   try:
    def browser():return urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    a,b,c=browser(),browser(),browser()
    def req(o,p,data=None):
     r=urllib.request.Request('http://127.0.0.1:'+str(h.server_port)+'/api/'+p,data=None if data is None else json.dumps(data).encode(),headers={'Content-Type':'application/json'})
     try:
      with o.open(r) as x:return x.status,json.load(x)
     except urllib.error.HTTPError as x:return x.code,json.load(x)
    self.assertEqual(req(a,'order-intake')[0],401)
    for o in (a,b,c):req(o,'session')
    order=dict(id=str(uuid.uuid4()),category=0,state=0,terms=True,name='Test',phone='123',email='test@example.test',address='Test',serviceName='TV',date='2026-12-20',price=50,deposit=0,end='2026-12-20',estimateDetails={'custom':True,'items':[]})
    self.assertEqual(req(a,'order-intake',order)[0],201)
    for category,terms,expected in [(0,False,201),(2,False,201),(1,False,400),(1,True,201),(0,'false',400)]:
     other=dict(order,id=str(uuid.uuid4()),category=category,terms=terms)
     self.assertEqual(req(b,'order-intake',other)[0],expected)
    self.assertEqual(req(a,'order-intake',order)[0],200)
    self.assertEqual(len(req(b,'order-intake')[1]['orders']),3)
    self.assertEqual(req(b,'order-intake',order)[0],409)
    self.assertEqual(req(c,'login',{'password':server.PASSWORD})[0],200)
    self.assertIn(order,req(c,'order-intake')[1]['orders'])
    self.assertEqual(req(c,'order-intake',order)[0],403)
    self.assertEqual(req(a,'order-intake',dict(order,id=str(uuid.uuid4()),state=5))[0],400)
   finally:h.shutdown();h.server_close()
if __name__=='__main__':unittest.main()
