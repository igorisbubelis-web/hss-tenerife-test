from pathlib import Path
import qrcode, io, base64, re
p=Path('index.html');s=p.read_text(); anchor='function invStats(a)'; assert anchor in s
# QR labels generated offline for all supported sequential IDs; use compact SVG paths, no external service.
# Runtime generation via bundled locally installed JS library if available is preferable; instead implement printable inventory label with precomputed QR for 999 IDs per type? avoid huge bundle: use Python generator as separate utility.
# Add depreciation and validate manual rental inputs.
old='function addRental(e){e.preventDefault();let f=e.target.elements,u=f.unit.value,a=f.start.value,b=f.end.value;if(b<a||'
new='function addRental(e){e.preventDefault();let f=e.target.elements,u=f.unit.value,a=f.start.value,b=f.end.value;if(!inv.some(x=>x.id===u)||!a||!b||!f.client.value.trim()||![f.price.value,f.deposit.value].every(v=>v!==""&&Number.isFinite(+v)&&+v>=0)||b<a||'
assert old in s;s=s.replace(old,new)
fn='''function depreciation(cost,months,elapsed){if(!Number.isFinite(cost)||cost<0||!Number.isInteger(months)||months<1||!Number.isInteger(elapsed)||elapsed<0)throw Error('Invalid depreciation');let c=Math.round(cost*100),used=Math.min(months,elapsed),acc=Math.round(c*used/months);return {acc:acc/100,book:(c-acc)/100};}
function depreciationPanel(a){let months=a.lifeMonths||60,now=new Date(),start=new Date(a.date+'T00:00:00Z'),elapsed=Math.max(0,(now.getUTCFullYear()-start.getUTCFullYear())*12+now.getUTCMonth()-start.getUTCMonth());let d=depreciation(a.cost,months,elapsed);return `<div>Valdymo nusidėvėjimas (ne mokestinis): ${money(d.acc)} · likutinė vertė ${money(d.book)} · ${months} mėn.</div><button onclick="setLife(${inv.indexOf(a)})">Keisti naudingo tarnavimo laiką</button>`;}
function setLife(i){let a=inv[i];if(!a)return;let v=prompt('Naudingo tarnavimo laikas mėnesiais',a.lifeMonths||60);if(v===null)return;let n=Number(v);if(!Number.isInteger(n)||n<1||n>600)return alert('1–600 mėn.');a.lifeMonths=n;saveBusiness();adminRender();}
'''
s=s.replace(anchor,fn+anchor);old='<div>Atsipirkimas ${v.ratio.toFixed(1)} %</div>';assert old in s;s=s.replace(old,old+'${depreciationPanel(a)}');p.write_text(s)
