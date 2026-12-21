import unittest, tempfile, sqlite3
import server
class ConnectionTest(unittest.TestCase):
 def test_commit_close_and_rollback(self):
  with tempfile.TemporaryDirectory() as d:
   old=server.DB; server.DB=d+'/qa.db'
   try:
    with server.db() as c:
     c.execute("INSERT INTO sessions VALUES ('fictional','client',1)")
    with self.assertRaises(sqlite3.ProgrammingError): c.execute('SELECT 1')
    with self.assertRaises(ValueError):
     with server.db() as c:
      c.execute("INSERT INTO sessions VALUES ('rollback','client',1)")
      raise ValueError('fictional failure')
    with self.assertRaises(sqlite3.ProgrammingError): c.execute('SELECT 1')
    with server.db() as c:
     self.assertEqual(c.execute('SELECT token FROM sessions').fetchall(), [('fictional',)])
   finally: server.DB=old
if __name__=='__main__': unittest.main()
