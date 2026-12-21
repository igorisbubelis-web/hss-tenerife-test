from intake58_test import *
class Payment(unittest.TestCase):
 def test_payment(self):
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
    req(c,'login',{'password':server.PASSWORD})
    for category,target in [(0,2),(0,6),(1,2)]:
     order=dict(id=str(uuid.uuid4()),category=category,state=0,terms=True,name='Test',phone='123',email='test@example.test',address='Test',serviceName='TV',date='2026-12-20',price=50,deposit=0,end='2026-12-20',estimateDetails={'custom':True,'items':[]})
     self.assertEqual(req(a,'order-intake',order)[0],201)
     q=dict(price=60,deposit=0,date='2026-12-20',time='10:00',end='2026-12-20' if category==1 else '',conditions='Test',payment='cash')
     change={'id':order['id'],'from':0,'to':1,'quote':q}
     self.assertEqual(req(a,'order-transition',change)[0],403)
     self.assertEqual(req(c,'order-transition',change)[0],200)
     self.assertEqual(req(c,'order-transition',change)[0],409)
     self.assertEqual(next(x for x in req(a,'order-intake')[1]['orders'] if x['id']==order['id'])['price'],60)
     change={'id':order['id'],'from':1,'to':target}
     self.assertEqual(req(b,'order-transition',change)[0],404)
     self.assertEqual(req(a,'order-transition',change)[0],409 if category==1 else 200)
     self.assertEqual(next(x for x in req(c,'order-intake')[1]['orders'] if x['id']==order['id'])['state'],1 if category==1 else target)
     if category==0 and target==2:
      master=next(x for x in req(c,'order-intake')[1]['orders'] if x['id']==order['id'])
      client=next(x for x in req(a,'order-intake')[1]['orders'] if x['id']==order['id'])
      self.assertEqual(master['invoice'],client['invoice']);self.assertEqual(master['invoice']['price'],60)
      for old,new in [(2,3),(3,4)]:
       change={'id':order['id'],'from':old,'to':new}
       self.assertEqual(req(a,'order-transition',change)[0],403)
       self.assertEqual(req(c,'order-transition',change)[0],200)
       self.assertEqual(next(x for x in req(a,'order-intake')[1]['orders'] if x['id']==order['id'])['state'],new)
      pay=dict(id=order['id'],key=str(uuid.uuid4()),cents=4000,method='cash')
      self.assertEqual(req(a,'order-payment',pay)[0],403)
      self.assertEqual(req(c,'order-transition',dict(id=order['id'],**{'from':4,'to':5}))[0],409)
      self.assertEqual(req(c,'order-payment',pay)[0],200)
      self.assertEqual(req(c,'order-payment',pay)[0],200)
      self.assertEqual(req(c,'order-payment',dict(pay,cents=4001))[0],409)
      self.assertEqual(req(c,'order-payment',dict(pay,key=str(uuid.uuid4()),cents=2001))[0],409)
      self.assertEqual(req(c,'order-payment',dict(pay,key=str(uuid.uuid4()),cents=2000))[0],200)
      self.assertEqual(req(c,'order-transition',dict(id=order['id'],**{'from':4,'to':5}))[0],200)
      result=next(x for x in req(a,'order-intake')[1]['orders'] if x['id']==order['id'])
      self.assertEqual(result['state'],5); self.assertEqual(sum(p['cents'] for p in result['payments']),6000); self.assertEqual(len(result['payments']),2)
   finally:h.shutdown();h.server_close()
if __name__=='__main__':unittest.main()
