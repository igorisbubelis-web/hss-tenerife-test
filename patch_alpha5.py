from pathlib import Path
import json
vendor=Path('/opt/nvm/versions/node/v22.16.0/lib/node_modules/npm/node_modules/qrcode-terminal/vendor/QRCode')
modules=',\n'.join(json.dumps('./'+p.stem)+':function(module,exports,require){\n'+p.read_text()+'\n}' for p in sorted(vendor.glob('*.js')))
bundle='const HSSQR=(()=>{const modules={'+modules+'},cache={};function load(k){if(!cache[k]){const m={exports:{}};cache[k]=m;modules[k](m,m.exports,load);}return cache[k].exports;}return load("./index");})();\n'
fn=r'''function inventoryQR(id){if(typeof id!=='string'||!/^HSS-(AC|DH|HT|BC|ST|BS|CT|SC)-[0-9]{3,12}$/.test(id))throw Error('Invalid inventory ID');let q=new HSSQR(2,1);q.addData(id);q.make();let n=q.getModuleCount(),path='';for(let y=0;y<n;y++)for(let x=0;x<n;x++)if(q.isDark(y,x))path+=`M${x+4} ${y+4}h1v1h-1z`;return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${n+8} ${n+8}" width="160" height="160" role="img" aria-label="QR ${id}" shape-rendering="crispEdges"><rect width="100%" height="100%" fill="white"/><path d="${path}" fill="black"/></svg>`;}
function qrPanel(a){try{return `<details><summary>QR etiketė</summary>${inventoryQR(a.id)}<div>${esc(a.id)}</div><button onclick="downloadQR(${inv.indexOf(a)})">SVG etiketė</button></details>`;}catch(e){return '<p>Netinkamas inventoriaus QR numeris</p>';}}
function downloadQR(i){if(!mode||!inv[i])return;let a=inv[i],url=URL.createObjectURL(new Blob([inventoryQR(a.id)],{type:'image/svg+xml'})),link=document.createElement('a');link.href=url;link.download=a.id+'.svg';link.click();setTimeout(()=>URL.revokeObjectURL(url),1000);}
'''
p=Path('index.html');s=p.read_text();assert 'function invStats(a)' in s;s=s.replace('function invStats(a)',bundle+fn+'function invStats(a)',1);assert '${depreciationPanel(a)}' in s;s=s.replace('${depreciationPanel(a)}','${depreciationPanel(a)}${qrPanel(a)}',1);p.write_text(s)
Path('QR-LICENSE.txt').write_text((vendor.parent.parent/'LICENSE').read_text()+'\nBundled QRCode: Copyright (c) 2009 Kazuhiko Arase, MIT; original notice retained in index.html.\n')
