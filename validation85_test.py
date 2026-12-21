import unittest, server
class Money85(unittest.TestCase):
 def test_money(self):
  for v in ['nonnumeric',True,-1,1.001,float('nan'),float('inf'),1000001]: self.assertFalse(server.valid_money(v))
  for v in [0,60,100.01,1000000]: self.assertTrue(server.valid_money(v))
 def test_rental(self):
  o=dict(date='2026-12-21',end='2026-12-21',estimateDetails=dict(custom=False,items=[dict(i=0,qty=1,start='2026-12-21',end='2026-12-21',days=1,price='nonnumeric')]))
  self.assertFalse(server.rental_period_valid(o));o['estimateDetails']['items'][0]['price']=60;self.assertTrue(server.rental_period_valid(o))
