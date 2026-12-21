import unittest, copy
from server import plan_server_allocation
class Allocation(unittest.TestCase):
 def setUp(self):
  self.o=dict(id='fictional',date='2026-12-21',end='2026-12-22',estimateDetails=dict(custom=False,items=[dict(i=0,qty=1,start='2026-12-21',end='2026-12-22',days=2)]))
  self.u=[dict(id='HSS-AC-001',kind=0),dict(id='HSS-AC-002',kind=0)]
 def test_overlap(self):
  a=plan_server_allocation(self.o,self.u,[]); b=plan_server_allocation(self.o,self.u,a); self.assertNotEqual(a[0]['unit'],b[0]['unit']); self.assertRaises(ValueError,plan_server_allocation,self.o,self.u,a+b)
 def test_boundary(self):
  for status,end,expected in [('reserved','2026-12-20','HSS-AC-001'),('reserved','2026-12-21','HSS-AC-002'),('out','2026-12-20','HSS-AC-002'),('returned','2026-12-22','HSS-AC-001')]:
   self.assertEqual(plan_server_allocation(self.o,self.u,[dict(unit='HSS-AC-001',status=status,start='2026-12-19',end=end)])[0]['unit'],expected)
 def test_retired_duplicate_custom(self):
  self.assertRaises(ValueError,plan_server_allocation,self.o,self.u+self.u,[])
  self.assertRaises(ValueError,plan_server_allocation,self.o,[dict(id='x',kind=0,retired=True)],[])
  o=copy.deepcopy(self.o);o['estimateDetails']['custom']=True;self.assertRaises(ValueError,plan_server_allocation,o,self.u,[])
 def test_atomic_plan(self):
  o=copy.deepcopy(self.o);o['estimateDetails']['items'].append(dict(i=1,qty=1,start=o['date'],end=o['end'],days=2)); history=[];self.assertRaises(ValueError,plan_server_allocation,o,self.u,history);self.assertEqual(history,[])
