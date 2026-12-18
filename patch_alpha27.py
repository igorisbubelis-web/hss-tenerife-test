from pathlib import Path
from PIL import Image
from io import BytesIO
import base64
p=Path('index.html'); s=p.read_text(); s=s.replace('alpha26','alpha27')
# Local original generated mockup crops: illustrative category images, not catalogue product photos.
im=Image.open('/mnt/data/a_crisp_modern_website_homepage_screenshot_for_h.png').convert('RGB'); w,h=im.size
for i,box in enumerate([(0.38,.33,.56,.45),(.59,.33,.77,.45),(.80,.33,.98,.45)]):
 b=BytesIO(); im.crop(tuple(int(v*(w if j%2==0 else h)) for j,v in enumerate(box))).save(b,'JPEG',quality=85); data=base64.b64encode(b.getvalue()).decode(); s=s.replace('<style>',f'<style>.hss-landing:not(.admin-mode) .categories button:nth-child({i+1})::before{{content:"";background:center/cover url(data:image/jpeg;base64,{data});height:100px;border-radius:10px;margin:0 0 10px}}</style><style>',1)
s=s.replace('<style>','<style>.hss-landing:not(.admin-mode) .categories button{display:flex;flex-direction:column;align-items:stretch;min-height:220px;text-align:center}.hss-landing:not(.admin-mode) .categories button small{margin:8px 0;color:#475569}.hss-landing:not(.admin-mode) .categories button::after{content:"›";background:#ff7900;color:#fff;border-radius:8px;margin-top:auto;padding:6px;font-size:24px}.hss-landing:not(.admin-mode) .categories button:focus-visible{outline:3px solid #e88725;outline-offset:2px}@media(max-width:600px){.hss-landing:not(.admin-mode) .categories{grid-template-columns:1fr}.hss-landing:not(.admin-mode) .categories button{min-height:44px;display:grid;grid-template-columns:76px 1fr 32px;align-items:center;gap:8px}.hss-landing:not(.admin-mode) .categories button::before{height:64px;grid-row:span 2;margin:0}.hss-landing:not(.admin-mode) .categories button small{grid-column:2;margin:0}.hss-landing:not(.admin-mode) .categories button::after{grid-column:3;grid-row:1/span 2;margin:0}}</style><style>',1)
p.write_text(s)
