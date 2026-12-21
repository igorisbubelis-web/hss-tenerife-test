import unittest, copy
from server import rental_period_valid
class RentalPeriods(unittest.TestCase):
 def test_cases(self):
  base={'date':'2026-12-21','end':'2026-12-28','estimateDetails':{'custom':False,'items':[{'i':0,'qty':1,'start':'2026-12-21','end':'2026-12-22','days':2},{'i':1,'qty':2,'start':'2026-12-25','end':'2026-12-28','days':4}]}}
  self.assertTrue(rental_period_valid(base))
  for field,value in [('qty',True),('qty',0),('i',1),('days',3),('end','2026-02-30'),('start','2026-12-23')]:
   with self.subTest(field=field,value=value):
    x=copy.deepcopy(base);x['estimateDetails']['items'][0][field]=value;self.assertFalse(rental_period_valid(x))
  self.assertFalse(rental_period_valid(dict(base,end='2026-12-29')))
  self.assertFalse(rental_period_valid(dict(base,estimateDetails={'custom':False,'items':[]})))
  self.assertTrue(rental_period_valid(dict(base,estimateDetails={'custom':True,'items':[]})))
if __name__=='__main__':unittest.main()
