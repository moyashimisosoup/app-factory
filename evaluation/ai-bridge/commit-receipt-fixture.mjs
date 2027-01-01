// E3d: synthetic transaction contract only. No production store, auth or external tool.
// Trusted app supplies exact normalized JSON and semantic duplicate key. AI cannot
// supply confirmation, operation ID, revision, scope or receipt.
// A single in-memory state swap models an atomic durable transaction; it is NOT one.
export function createCommitFixture({appId, authorize, clock, newId, initialRevision=0}) {
  const need=(ok,code)=>{if(!ok)throw Error(code)};
  need(typeof appId==="string" && typeof authorize==="function" && typeof clock==="function" && typeof newId==="function","policy");
  let state={revision:initialRevision, records:[], operations:new Map()};
  const allowed=(scope,action)=>need(typeof scope==="string" && authorize(scope,action)===true,"denied");
  const clone=structuredClone;
  function inspect(scope, normalized, duplicateKey) {
    allowed(scope,"prepare");
    need(typeof normalized==="string" && typeof duplicateKey==="string","adapter_contract");
    return {revision:state.revision, duplicate_warning:state.records.some(r=>r.scope===scope && r.duplicateKey===duplicateKey)};
  }
  // Trusted UI alone calls confirm after showing the exact normalized snapshot,
  // expected revision and duplicate warning. Pending consent is separate from records.
  function confirm({scope, normalized, duplicateKey, revision, acknowledgedDuplicate=false, expires}) {
    allowed(scope,"confirm");
    const preview=inspect(scope,normalized,duplicateKey);
    need(revision===preview.revision,"conflict");
    need(!preview.duplicate_warning || acknowledgedDuplicate===true,"duplicate_review");
    const t=clock();
    need(Number.isSafeInteger(t)&&Number.isSafeInteger(expires)&&expires>t&&expires-t<=600000,"expiry");
    const opId=newId();
    need(typeof opId==="string"&&opId.length>0&&opId.length<=128&&!state.operations.has(opId),"operation_id");
    const binding={appId,scope,opId,normalized,duplicateKey,revision,expires};
    const operations=new Map(state.operations);
    operations.set(opId,{binding,status:"confirmed"});
    state={...state,operations};
    return clone(binding);
  }
  function lookup(request,action) {
    need(request&&typeof request==="object","request");
    allowed(request.scope,action);
    const op=state.operations.get(request.opId);
    need(op && Object.keys(request).length===Object.keys(op.binding).length &&
      Object.entries(op.binding).every(([k,v])=>Object.hasOwn(request,k)&&request[k]===v),"binding_mismatch");
    return op;
  }
  function cancel(request) {
    const op=lookup(request,"cancel");
    need(op.status==="confirmed","not_pending");
    const operations=new Map(state.operations);
    operations.set(request.opId,{...op,status:"cancelled"});
    state={...state,operations};
  }
  function commit(request,{failBeforeSwap=false,loseResponse=false}={}) {
    // Recheck authorization and binding even for replay; only an already
    // committed operation can return its receipt after expiry/revision change.
    const op=lookup(request,"commit");
    if(op.status==="committed")return clone(op.receipt);
    need(op.status==="confirmed","not_pending");
    const t=clock();
    need(Number.isSafeInteger(t)&&t<op.binding.expires,"expired");
    need(op.binding.revision===state.revision,"conflict");
    need(Number.isSafeInteger(state.revision+1),"revision");
    const receipt={status:"committed",app_id:appId,operation_id:request.opId,revision:state.revision+1,committed_at:t};
    const operations=new Map(state.operations);
    operations.set(request.opId,{...op,status:"committed",receipt});
    const next={revision:receipt.revision,operations,records:[...state.records,{scope:op.binding.scope,normalized:op.binding.normalized,duplicateKey:op.binding.duplicateKey}]};
    if(failBeforeSwap)throw Error("synthetic_abort");
    state=next;
    if(loseResponse)throw Error("synthetic_response_lost");
    return clone(receipt);
  }
  function receipt(request) {
    const op=lookup(request,"receipt");
    return op.status==="committed"?clone(op.receipt):null;
  }
  // Test-only view, never exposed by a production adapter or external AI.
  function snapshot(){return {revision:state.revision,count:state.records.length}}
  return Object.freeze({inspect,confirm,cancel,commit,receipt,snapshot});
}
