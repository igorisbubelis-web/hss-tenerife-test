from intake58_test import *
from concurrent.futures import ThreadPoolExecutor
class Reconciliation88(unittest.TestCase):
 def test_atomic(self):
  with tempfile.TemporaryDirectory() as d:
   server.DB=d+'/test.db';server.PASSWORD='fictional-test-password';server.SECURE=False
   h=server.ThreadingHTTPServer(('127.0.0.1',0),server.Handler);threading.Thread(target=h.serve_forever,daemon=True).start()
   try:
    def browser():return urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    def req(o,p,data=None):
     r=urllib.request.Request('http://127.0.0.1:'+str(h.server_port)+'/api/'+p,data=None if data is None else json.dumps(data).encode(),headers={'Content-Type':'application/json'})
     try:
      with o.open(r) as x:return x.status,json.load(x)
     except urllib.error.HTTPError as x:return x.code,json.load(x)
    a,b,m=browser(),browser(),browser()
    for x in (a,b,m):req(x,'session')
    req(m,'login',{'password':server.PASSWORD})
    unit=dict(kind=0,model='Fictional AC',date='2026-12-20',cost=200)
    self.assertEqual(req(a,'rental-unit',unit)[0],403);self.assertEqual(req(a,'rental-register')[0],403)
    self.assertEqual(req(m,'rental-unit',unit)[0],201)
    def order(client,qty=1):
     o=dict(id=str(uuid.uuid4()),category=1,state=0,terms=True,name='Test',phone='123',email='test@example.test',address='Test',serviceName='AC',date='2026-12-21',end='2026-12-27',price=60,deposit=100.01,estimateDetails=dict(custom=False,items=[dict(i=0,qty=qty,start='2026-12-21',end='2026-12-27',days=7,price=60*qty,deposit=100*qty)]))
     self.assertEqual(req(client,'order-intake',o)[0],201)
     q=dict(price=60,deposit=100.01,date=o['date'],time='10:00',end=o['end'],conditions='Test',payment='cash')
     self.assertEqual(req(m,'order-transition',dict(id=o['id'],**{'from':0,'to':1},quote=q))[0],200)
     return dict(id=o['id'],**{'from':1,'to':2})
    bad=order(a,2);self.assertEqual(req(a,'order-transition',bad)[0],409);self.assertEqual(req(m,'rental-register')[1]['reservations'],[])
    x,y=order(a),order(b)
    with ThreadPoolExecutor(2) as pool: results=list(pool.map(lambda z:req(z[0],'order-transition',z[1])[0],[(a,x),(b,y)]))
    self.assertEqual(sorted(results),[200,409]);r=req(m,'rental-register')[1]['reservations'];self.assertEqual(len(r),1);self.assertEqual(r[0]['deposit'],100.01)
    self.assertEqual(r[0]['price'],60)
    # Simulate original alpha83 pending financial record, without altering live data.
    with server.db() as c:
     old=dict(r[0],price=0,financialPending=True)
     c.execute('UPDATE rental_reservations SET payload=? WHERE id=?',(json.dumps(old),old['id']))
    q={'id':old['orderId'],'apply':False}
    self.assertEqual(req(a,'rental-reconcile',q)[0],403)
    self.assertEqual(req(m,'rental-reconcile',q)[1]['prices'][0]['cents'],6000)
    self.assertEqual(req(m,'rental-register')[1]['reservations'][0]['price'],0)
    q['apply']=True
    result=req(m,'rental-reconcile',q); self.assertEqual(result[0],200)
    self.assertEqual(req(m,'rental-reconcile',q),result)
    self.assertEqual(req(m,'rental-register')[1]['reservations'][0]['price'],60)
    op=dict(id=r[0]['id'],key=str(uuid.uuid4()),action='received',amount='100.01',method='cash',reason='')
    self.assertEqual(req(a,'rental-deposit',op)[0],403)
    self.assertEqual(req(m,'rental-deposit',op)[0],200)
    self.assertEqual(req(m,'rental-deposit',op)[0],200)
    self.assertEqual(req(m,'rental-deposit',dict(op,amount='1'))[0],409)
    self.assertEqual(req(m,'rental-deposit',dict(op,key=str(uuid.uuid4())))[0],409)
    self.assertEqual(req(m,'rental-deposit',dict(op,key=str(uuid.uuid4()),action='retained',amount='10.01',method='none',reason='Test damage'))[0],200)
    self.assertEqual(req(m,'rental-deposit',dict(op,key=str(uuid.uuid4()),action='returned',amount='90'))[0],200)
    self.assertEqual(req(m,'rental-deposit',dict(op,key=str(uuid.uuid4()),action='returned',amount='1'))[0],409)
    rr=req(m,'rental-register')[1]['reservations'][0]
    self.assertEqual(rr['depositAccount'],dict(received=100.01,returned=90,retained=10.01))
    self.assertEqual(len(rr['depositAudit']),3)
    winner=(a,x) if results[0]==200 else (b,y);self.assertEqual(req(*[winner[0],'order-transition',winner[1]])[0],409)
    self.assertEqual(req(a,'rental-state',dict(id=r[0]['id'],status='out'))[0],403)
    self.assertEqual(req(m,'rental-state',dict(id=r[0]['id'],status='out'))[0],200)
    self.assertEqual(req(m,'rental-state',dict(id=r[0]['id'],status='returned'))[0],200)
    loser=y if results[0]==200 else x;self.assertEqual(req(m,'order-transition',loser)[0],200)
    self.assertEqual(len(req(m,'rental-register')[1]['reservations']),2)
   finally:h.shutdown();h.server_close()
