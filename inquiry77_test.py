import unittest,tempfile,threading,urllib.request,urllib.error,http.cookiejar,json,uuid
import server
class InquiryTest(unittest.TestCase):
 def test_private(self):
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
    self.assertEqual(req(a,'inquiries')[0],401)
    for o in (a,b,c):req(o,'session')
    req(c,'login',{'password':server.PASSWORD})
    r=dict(id=str(uuid.uuid4()),name='Fictional',address='Test',description='Repair',phone='+34000000000',email='test@example.test',channel='both',photos=[])
    self.assertEqual(req(a,'inquiries',r)[0],201)
    self.assertEqual(req(a,'inquiries',r)[0],200)
    self.assertEqual(req(b,'inquiries')[1]['inquiries'],[])
    self.assertEqual(req(c,'inquiries')[1]['inquiries'],[r])
    self.assertEqual(req(a,'inquiries')[1]['inquiries'],[r])
    self.assertEqual(req(c,'inquiries',r)[0],403)
    self.assertEqual(req(a,'inquiries',dict(r,photos=['data:image/svg+xml;base64,AAAA']))[0],400)
    self.assertEqual(req(a,'inquiries',dict(r,description='Changed'))[0],409)
   finally:h.shutdown();h.server_close()
