from pathlib import Path
from bs4 import BeautifulSoup
import subprocess, json, cv2, cairosvg, numpy as np
s=BeautifulSoup(Path('index.html').read_text(),'html.parser').script.string
code=s[s.index('const HSSQR='):s.index('function qrPanel(')]+'''\nconst a=require('node:assert/strict');for(const id of ['<script>','HSS-XX-001','HSS-AC-1'])a.throws(()=>inventoryQR(id));console.log(JSON.stringify(['AC','DH','HT','BC','ST','BS','CT','SC'].map(k=>['HSS-'+k+'-001','HSS-'+k+'-123456789012']).flat().map(id=>[id,inventoryQR(id)])));'''
p=Path('/tmp/hss-qr-test.js');p.write_text(code)
for id,svg in json.loads(subprocess.check_output(['node',str(p)])):
 png=cairosvg.svg2png(bytestring=svg.encode(),output_width=330,output_height=330);img=cv2.imdecode(np.frombuffer(png,np.uint8),0);decoded,_,_=cv2.QRCodeDetector().detectAndDecode(img);assert decoded==id,(id,decoded)
print('PASS 16 QR image decode cases and 3 invalid ID cases')
