import unittest
from server import invoice_tax
class InvoiceDetail(unittest.TestCase):
 def test_two_tv(self):
  x=invoice_tax(96,{'regime':'repep'},{'estimateDetails':{'jobs':[{'name':'TV mounting','qty':2,'labor':100,'materials':0}]}})
  self.assertEqual(x['lines'],[{'name':'TV mounting','qty':2,'gross':10000},{'name':'Ajuste de precio / Price adjustment','qty':1,'gross':-400}]);self.assertEqual(sum(j['gross'] for j in x['lines']),9600)
 def test_invalid_detail(self):
  x=invoice_tax(107,{'regime':'igic'},{'estimateDetails':{'jobs':[None,{'name':'x','qty':0,'labor':100}]}});self.assertEqual(x['gross'],10700);self.assertEqual(x['tax'],700)
