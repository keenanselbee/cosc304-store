const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs'),vm=require('node:vm'),path=require('node:path');
const source=fs.readFileSync(path.join(__dirname,'../static/js/auction-finale.js'),'utf8');
const math=source.slice(source.indexOf('  function plateMotion('),source.indexOf('  function openingTendrils('));
const context=vm.createContext({});vm.runInContext(math,context);
const {plateMotion,tendrilPoint}=context;

test('snaking tendrils remain attached to moving plates and the sphere throughout collapse',()=>{
  for(let t=1305;t<=4650;t+=17)for(let i=0;i<8;i++){
    const p=plateMotion(i,t),start=tendrilPoint(i,p,0,t),end=tendrilPoint(i,p,1,t);
    assert(Math.hypot(start.x-p.x,start.y-p.y)<1e-9);
    assert(Math.hypot(end.x,end.y)<1e-9);
    for(let u=0;u<=1;u+=.1){const v=tendrilPoint(i,p,u,t);assert(Number.isFinite(v.x)&&Number.isFinite(v.y));assert(Math.abs(v.x)<95&&Math.abs(v.y)<95,'Stay in the table-local canvas');}
  }
});
test('strands bend off their straight chord and change shape while metal hovers',()=>{
  const p=plateMotion(0,3300),a=tendrilPoint(0,p,.35,3300),b=tendrilPoint(0,p,.35,3500);
  const distance=Math.abs(a.x*p.y-a.y*p.x)/Math.hypot(p.x,p.y);
  assert(distance>2);assert(Math.hypot(a.x-b.x,a.y-b.y)>1);
});
test('plates are consumed in staggered groups before the existing lights-out transition ends',()=>{
  const midway=Array.from({length:8},(_,i)=>plateMotion(i,4550));
  assert(midway.some(p=>p.alpha===0));assert(midway.some(p=>p.alpha>0));
  for(let i=0;i<8;i++){
    const end=plateMotion(i,4650);assert.equal(end.scale,0);assert.equal(end.alpha,0);
    assert.equal(plateMotion(i,0).alpha,0);
  }
});
