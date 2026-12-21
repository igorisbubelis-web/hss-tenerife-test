import unittest,tempfile,threading,urllib.request,urllib.error,http.cookiejar,json
import server
class BillingSync(unittest.TestCase):
 def test_shared_settings(self):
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
    for o in (a,b,c):req(o,'session')
    for o in (a,b):req(o,'login',{'password':server.PASSWORD})
    self.assertEqual(req(a,'billing-settings'),(200,{'settings':{}}))
    settings=dict(seller='Fictional',taxId='TEST',address='Test',iban='',bic='',email='test@example.test',regime='repep')
    self.assertEqual(req(c,'billing-settings')[0],403)
    self.assertEqual(req(c,'billing-settings',settings)[0],403)
    self.assertEqual(req(a,'billing-settings',settings)[0],200)
    self.assertEqual(req(b,'billing-settings'),(200,{'settings':settings}))
    self.assertEqual(req(b,'billing-settings',dict(settings,regime='invalid'))[0],400)
    self.assertEqual(req(a,'billing-settings'),(200,{'settings':settings}))
   finally:h.shutdown();h.server_close()
