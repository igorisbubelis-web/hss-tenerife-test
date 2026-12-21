const fs=require('fs'),assert=require('assert');
const src=fs.readFileSync('hss-chat.js','utf8');
let hssClientOrders=[],role='client',mode=0,intakeBusy=false,orders=[{id:'a',state:0,price:50,notes:'keep'},{id:'b',state:2,invoice:{number:'test'},price:90},{id:'c',state:1,price:30}],remote=[{id:'a',state:1,price:60,payment:'bank'},{id:'b',state:1,price:20},{id:'c',state:0,price:10},{id:'d',state:0}],renders=0;
const api=async()=>({orders:remote}),persist=()=>true,render=()=>renders++,document={querySelector:()=>null},backupStatus={};
eval(src.slice(src.indexOf('async function refreshIntake()'),src.indexOf('async function weeklyBackup()'))+';global.run=refreshIntake');
(async()=>{await run();assert.equal(orders[0].price,60);assert.equal(orders[0].state,1);assert.equal(orders[0].notes,'keep');assert.equal(orders[1].price,90);assert.equal(orders[2].price,30);assert.equal(orders.length,4);await run();assert.equal(orders.length,4);assert.equal(renders,1);console.log('PASS 8 mock synchronization assertions')})().catch(e=>{console.error(e);process.exitCode=1});
