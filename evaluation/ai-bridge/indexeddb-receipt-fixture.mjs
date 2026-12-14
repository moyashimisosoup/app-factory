// E3e: real IndexedDB, synthetic data only. Not an app store or auth adapter.
// Keep trusted UI consent in a page-local slot. After reload, only a completed
// receipt can be recovered; a pending confirmation must be made anew.
const need=(ok,code)=>{if(!ok)throw Error(code)};
const req=r=>new Promise((resolve,reject)=>{r.onsuccess=()=>resolve(r.result);r.onerror=()=>reject(r.error)});
const equal=(a,b)=>a&&b&&Object.keys(a).length===Object.keys(b).length&&Object.entries(a).every(([k,v])=>Object.hasOwn(b,k)&&b[k]===v);
export async function openReceiptFixture({name,appId,authorize,clock=()=>Date.now(),newId=()=>crypto.randomUUID()}){
 need(name.startsWith("af-synthetic-")&&typeof appId==="string"&&typeof authorize==="function","fixture_only");
 const opening=indexedDB.open(name,1);
 opening.onupgradeneeded=()=>{
  const d=opening.result;
  d.createObjectStore("meta").add({appId,revision:0},"state");
  d.createObjectStore("records",{keyPath:"opId"});
  d.createObjectStore("receipts",{keyPath:"opId"});
 };
 const db=await req(opening);
 db.onversionchange=()=>db.close();
 let pending=null,generation=0;
 const allow=(s,a)=>need(typeof s==="string"&&authorize(s,a)===true,"denied");
 function tx(mode,work){
  return new Promise((resolve,reject)=>{
   const t=db.transaction(["meta","records","receipts"],mode);
   let value, failure;
   t.oncomplete=()=>failure?reject(failure):resolve(value);
   t.onabort=()=>reject(failure??t.error??Error("aborted"));
   Promise.resolve().then(()=>work(t.objectStore("meta"),t.objectStore("records"),t.objectStore("receipts"),t))
    .then(v=>value=v,e=>{failure=e;try{t.abort()}catch{reject(e)}});
  });
 }
 async function meta(store){
  const m=await req(store.get("state"));
  need(m?.appId===appId&&Number.isSafeInteger(m.revision)&&m.revision>=0,"identity");
  return m;
 }
 const valid=(s,n,d)=>{allow(s,"prepare");need(typeof n==="string"&&n.length<=65536&&typeof d==="string"&&d.length<=1024,"adapter_contract")};
 async function inspect(scope,normalized,duplicateKey){
  valid(scope,normalized,duplicateKey);
  return tx("readonly",async(m,r)=>{
   const state=await meta(m), records=await req(r.getAll());
   return {revision:state.revision,duplicate_warning:records.some(x=>x.scope===scope&&x.duplicateKey===duplicateKey)};
  });
 }
 async function confirm({scope,normalized,duplicateKey,revision,acknowledgedDuplicate=false,ttlMs=300000}){
  pending=null;const ticket=++generation;allow(scope,"confirm");
  const preview=await inspect(scope,normalized,duplicateKey);
  allow(scope,"confirm");need(ticket===generation,"superseded");
  need(preview.revision===revision,"conflict");
  need(!preview.duplicate_warning||acknowledgedDuplicate===true,"duplicate_review");
  const t=clock(),opId=newId();
  need(Number.isSafeInteger(t)&&Number.isSafeInteger(ttlMs)&&ttlMs>0&&ttlMs<=600000&&Number.isSafeInteger(t+ttlMs)&&typeof opId==="string"&&opId.length>0&&opId.length<=128,"policy");
  pending={appId,scope,normalized,duplicateKey,revision,opId,issuedAt:t,expires:t+ttlMs};
  return structuredClone(pending);
 }
 function cancel(){++generation;pending=null}
 async function receipt(binding){
  const b=structuredClone(binding);
  allow(b.scope,"receipt");need(b.appId===appId,"identity");
  return tx("readonly",async(m,r,s)=>{
   await meta(m);const entry=await req(s.get(b.opId));
   allow(b.scope,"receipt");
   if(!entry)return null;
   need(equal(entry.binding,b),"binding_mismatch");
   return entry.receipt;
  });
 }
 async function commit(binding,{abortAfterRecord=false,loseResponse=false}={}){
  const b=structuredClone(binding);
  allow(b.scope,"commit");need(b.appId===appId,"identity");
  const result=await tx("readwrite",async(m,r,s)=>{
   const state=await meta(m),entry=await req(s.get(b.opId));
   allow(b.scope,"commit");
   if(entry){need(equal(entry.binding,b),"binding_mismatch");return entry.receipt}
   need(equal(pending,b),"not_confirmed");
   const now=clock();
   need(Number.isSafeInteger(now)&&now>=b.issuedAt&&now<b.expires,"expired");
   need(state.revision===b.revision&&Number.isSafeInteger(state.revision+1),"conflict");
   const result={status:"committed",app_id:appId,operation_id:b.opId,revision:state.revision+1,committed_at:now};
   await req(r.add({opId:b.opId,scope:b.scope,normalized:b.normalized,duplicateKey:b.duplicateKey}));
   if(abortAfterRecord)throw Error("synthetic_abort_after_record");
   await req(s.add({opId:b.opId,binding:b,receipt:result}));
   await req(m.put({appId,revision:result.revision},"state"));
   // Recheck consent and authorization before the transaction is allowed to finish.
   allow(b.scope,"commit");need(equal(pending,b),"not_confirmed");
   return result;
  });
  if(equal(pending,b))pending=null;
  if(loseResponse)throw Error("synthetic_response_lost");
  return result;
 }
 async function snapshot(){
  return tx("readonly",async(m,r,s)=>({revision:(await meta(m)).revision,records:await req(r.count()),receipts:await req(s.count())}));
 }
 return Object.freeze({inspect,confirm,cancel,commit,receipt,snapshot,close:()=>{cancel();db.close()}});
}
