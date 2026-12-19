from pathlib import Path
import hashlib,io,json,server
from email.message import Message
root=Path(__file__).parent
assert not list(root.glob('HSS-V*/index.html'))
assert len(list((root/'catalog').glob('*.webp')))==37
assert '<title>HSS — HOME SMART SOLUTIONS</title>' in (root/'index.html').read_text()
def get(path):
 h=object.__new__(server.Handler);h.path=path;h.headers=Message();h.wfile=io.BytesIO();out={};h.send_response=lambda status:out.update(status=status);h.send_header=lambda k,v:out.update({k:v});h.end_headers=lambda:None;h.do_GET();return out,h.wfile.getvalue()
a,b=get('/');assert a['status']==200 and a['Cache-Control']=='no-store';assert b==(root/'index.html').read_bytes()
a,b=get('/api/version');assert json.loads(b)=={'version':'V0.7.0-alpha57','index_sha256':hashlib.sha256((root/'index.html').read_bytes()).hexdigest()}
assert get('/hss-chat.js')[0]['Cache-Control']=='no-store'
print('PASS deployment structure, 37 images, served bytes, version hash, cache policy')
