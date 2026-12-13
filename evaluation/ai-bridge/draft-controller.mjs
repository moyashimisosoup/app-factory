// Independent E3c evaluation: one local, ephemeral confirmation slot.
// No storage, receipt, authentication implementation, remote operation or DOM.
// Trusted UI invokes these methods; a hostile same-process script is out of scope.
import {BoundaryError} from "./boundary.mjs";
const need=(ok,code)=>{if(!ok)throw new BoundaryError(code)};
const text=(v,max)=>typeof v==="string"&&v.length>0&&v.length<=max;
const contextOk=c=>c&&text(c.scope,128)&&text(c.revision,128);
const clone=x=>structuredClone(x);
export function createDraftController({validate,authorize,clock=()=>Date.now(),newId=()=>crypto.randomUUID(),ttlMs=300000}){
 need(typeof validate==="function"&&typeof authorize==="function"&&typeof clock==="function"&&typeof newId==="function","policy");
 need(Number.isSafeInteger(ttlMs)&&ttlMs>=1000&&ttlMs<=600000,"policy");
 let pending=null,lastClock=null;
 function time(){
  const t=clock();
  need(Number.isSafeInteger(t)&&t>=0,"clock");
  if(lastClock!==null&&t<lastClock){pending=null;lastClock=t;throw new BoundaryError("clock_regression")}
  lastClock=t;return t;
 }
 function allowed(c,action){need(contextOk(c)&&authorize(c.scope,action)===true,"denied")}
 function cancel(){pending=null}
 function prepare(raw,c){
  cancel();allowed(c,"prepare");const t=time();
  need(typeof raw==="string"&&raw.length<=65536&&new TextEncoder().encode(raw).length<=65536,"size");
  const result=validate(raw);
  need(result&&["ready_for_review","needs_review"].includes(result.status),"validator_contract");
  // Validation is synchronous; async integration needs its own generation fence.
  const preview=clone(result.preview);
  need(preview!==null&&typeof preview==="object"&&!Array.isArray(preview),"validator_contract");
  if(result.status==="needs_review")return {status:"needs_review",issues:clone(result.issues??[]),preview};
  const id=newId();need(text(id,128)&&Number.isSafeInteger(t+ttlMs),"policy");
  const shown=JSON.stringify(preview);
  pending={id,raw,scope:c.scope,revision:c.revision,preview,shown,expires:t+ttlMs};
  return {status:"ready_for_review",draft_id:id,preview:clone(preview),expires:pending.expires};
 }
 function accept({draft_id,raw,scope,revision,shown_preview}){
  const d=pending;
  // A click can only consume the current slot once. Any attempted confirmation
  // invalidates the slot, including stale, denied and mismatching requests.
  cancel();allowed({scope,revision},"accept");const t=time();
  need(d&&d.id===draft_id&&d.raw===raw&&d.scope===scope&&d.revision===revision,"stale_or_changed");
  need(t<d.expires,"expired");
  need(shown_preview!==undefined&&JSON.stringify(shown_preview)===d.shown,"preview_changed");
  // This is a snapshot for the app's trusted editor/store, NOT a commit.
  // App must revalidate authorization, revision, semantics and idempotency
  // inside its durable transaction; do not display a saved status here.
  return {status:"accepted_for_app",draft_id:d.id,expected_revision:d.revision,scope:d.scope,preview:clone(d.preview)};
 }
 return Object.freeze({prepare,accept,cancel});
}
