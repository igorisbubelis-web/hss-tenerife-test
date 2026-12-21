import unittest,server
class Validation87(unittest.TestCase):
 def test_invalid_rows(self):
  row=dict(i=0,qty=1,start='2026-12-21',end='2026-12-21',days=1,price=60)
  o=dict(date=row['start'],end=row['end'],estimateDetails=dict(custom=False,items=[row]))
  self.assertTrue(server.rental_period_valid(o))
  for bad in [None,[],{}, {k:v for k,v in row.items() if k!='price'},dict(row,price='nonnumeric')]:
   o['estimateDetails']['items']=[bad];self.assertFalse(server.rental_period_valid(o))
