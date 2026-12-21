import unittest
from server import invoice_tax
class Repep(unittest.TestCase):
 def test_repep(self):
  x=invoice_tax(500,{'regime':'repep'});self.assertEqual((x['gross'],x['net'],x['tax']),(50000,50000,0));self.assertEqual(x['note'],'Exención franquicia fiscal')
 def test_igic(self):
  x=invoice_tax(107,{'regime':'igic'});self.assertEqual((x['net'],x['tax']),(10000,700))
 def test_iva(self):
  x=invoice_tax(121,{'regime':'iva'});self.assertEqual((x['net'],x['tax']),(10000,2100))
 def test_unconfigured(self): self.assertIsNone(invoice_tax(500,{}))
 def test_cents(self): self.assertEqual(invoice_tax(100.01,{'regime':'repep'})['net'],10001)
if __name__=='__main__':unittest.main()
