import {openReceiptFixture} from "./indexeddb-receipt-fixture.mjs";
const need=(condition,label)=>{if(!condition)throw Error(label)};
const same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
async function rejects(fn,pattern){try{await fn()}catch(e){need(String(e).includes(pattern),"unexpected rejection: "+String(e));return}throw Error("expected "+pattern)}
let allowed=true,now=1000;
const base={scope:"fixture-scope",normalized:'{"value":1}',duplicateKey:"one"};
const open=()=>openReceiptFixture({name:"af-synthetic-browser-receipt",appId:"fixture-app",authorize:s=>allowed&&s===base.scope,clock:()=>now});
async function confirm(api,extra={}){
 const v=await api.inspect(base.scope,base.normalized,base.duplicateKey);
 return api.confirm({...base,revision:v.revision,...extra});
}
const result=document.querySelector("#result");
window.runSeed=async()=>{
 const a=await open(),b=await open();
 try{
  need(same(await a.snapshot(),{revision:0,records:0,receipts:0}),"initial");
  const first=await confirm(a);
  const other=await confirm(b,{normalized:'{"value":2}',duplicateKey:"two"});
  await rejects(()=>a.commit(first,{abortAfterRecord:true}),"synthetic_abort");
  need(same(await b.snapshot(),{revision:0,records:0,receipts:0}),"atomic abort");
  need(await b.receipt(first)===null,"no false receipt");
  await rejects(()=>a.commit(first,{loseResponse:true}),"response_lost");
  const saved=await b.receipt(first);
  need(saved?.status==="committed"&&saved.revision===1,"durable receipt");
  need(same(await b.commit(first),saved),"replay via other connection");
  await rejects(()=>b.commit(other),"conflict");
  await rejects(()=>confirm(a),"duplicate_review");
  const deliberate=await confirm(a,{acknowledgedDuplicate:true});
  need((await a.commit(deliberate)).revision===2,"intentional duplicate");
  await rejects(()=>b.commit({...first,normalized:"different"}),"binding_mismatch");
  allowed=false;
  await rejects(()=>b.receipt(first),"denied");
  await rejects(()=>b.commit(first),"denied");
  allowed=true;
  const expired=await confirm(a,{acknowledgedDuplicate:true,ttlMs:1});
  now+=1;
  await rejects(()=>a.commit(expired),"expired");
  const cancelled=await confirm(a,{acknowledgedDuplicate:true});
  a.cancel();await rejects(()=>a.commit(cancelled),"not_confirmed");
  const pending=await confirm(a,{acknowledgedDuplicate:true});
  need(same(await a.snapshot(),{revision:2,records:2,receipts:2}),"exact counts");
  result.textContent="PASS seed";
  return {first,pending,saved};
 }finally{a.close();b.close()}
};
window.runReload=async({first,pending,saved})=>{
 const a=await open();
 try{
  now=999999;
  need(same(await a.receipt(first),saved),"receipt survives real reload");
  need(same(await a.commit(first),saved),"replay after expiry");
  await rejects(()=>a.commit(pending),"not_confirmed");
  need(same(await a.snapshot(),{revision:2,records:2,receipts:2}),"reload count");
  result.textContent="PASS reload";
  return true;
 }finally{a.close()}
};
window.runRace=async()=>{
 const a=await open();
 try{
  // Two actual tabs prepare at the same revision, then CDP calls commit concurrently.
  const binding=await confirm(a,{normalized:'{"value":3}',duplicateKey:"race",acknowledgedDuplicate:true});
  window.commitRace=async()=>{
   try{return {status:(await a.commit(binding)).status}}catch(e){return {status:String(e).includes("conflict")?"conflict":"unexpected"}}finally{a.close()}
  };
  return binding.revision;
 }catch(e){a.close();throw e}
};
window.checkRace=async()=>{
 const a=await open();try{return await a.snapshot()}finally{a.close()}
};
