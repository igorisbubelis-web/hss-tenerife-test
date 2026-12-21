import unittest, tempfile, threading, urllib.request, urllib.error
from pathlib import Path
import server
class BrandAssets(unittest.TestCase):
 def test_assets(self):
  with tempfile.TemporaryDirectory() as d:
   server.DB=d+'/test.db'
   h=server.ThreadingHTTPServer(('127.0.0.1',0),server.Handler)
   threading.Thread(target=h.serve_forever,daemon=True).start()
   try:
    base=f'http://127.0.0.1:{h.server_port}'
    for path in ('logo-header.webp','coast.webp','logo-original.webp','coast79.webp','services.webp','rentals.webp','care.webp'):
     with urllib.request.urlopen(base+'/brand/'+path) as r:
      self.assertEqual(r.headers.get_content_type(),'image/webp');self.assertEqual(r.read(),Path('brand',path).read_bytes())
    for path in ('/brand/../server.py','/brand/unknown.webp','/server.py'):
     with self.assertRaises(urllib.error.HTTPError) as e:urllib.request.urlopen(base+path)
     self.assertEqual(e.exception.code,404)
   finally:h.shutdown();h.server_close()
 def test_container(self):
  self.assertIn('COPY brand ./brand',Path('Dockerfile').read_text())
  self.assertEqual(len(list(Path('catalog').glob('*.webp'))),37)
