const fs=require('fs'),a=require('assert/strict');
const html=fs.readFileSync('index.html','utf8'),chat=fs.readFileSync('hss-chat.js','utf8');
let orders=[{id:'foreign',category:0},{id:'own',category:0}],hssClientOrders=[{id:'own',category:0},{id:'rental',category:1}],category=0,location={protocol:'https:'};
eval(html.match(/function hssVisibleClientOrders\(\)\{[^\n]+/)[0]+';global.visible=hssVisibleClientOrders');
a.deepEqual(visible().map(x=>x.id),['own']);category=1;a.deepEqual(visible().map(x=>x.id),['rental']);hssClientOrders=[];a.deepEqual(visible(),[]);a.ok(html.includes('let list=hssVisibleClientOrders();'));a.ok(chat.includes("role='client';hssClientOrders=[];"));a.ok(chat.includes("role='admin';hssClientOrders=[];"));console.log('PASS 6 client visibility assertions (mock/static)');
