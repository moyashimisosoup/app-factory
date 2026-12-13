import test from "node:test";
import assert from "node:assert/strict";
import {createDraftController} from "./draft-controller.mjs";
import {createAggregateProjector} from "./aggregate-projector.mjs";
import {parseCandidate} from "./boundary.mjs";
function fixture(){
 let now=1000,n=0,allow=true;
 const ctx={scope:"synthetic-a",revision:"r1"},raw='{"value":1}';
 const controller=createDraftController({clock:()=>now,newId:()=>"draft-"+(++n),authorize:(s)=>allow&&s===ctx.scope,
  validate:raw=>{const p=parseCandidate(raw);return p.value===null?{status:"needs_review",issues:["value"],preview:{value:null}}:{status:"ready_for_review",preview:{value:p.value}}}});
 const accept=(d,over={})=>controller.accept({draft_id:d.draft_id,shown_preview:d.preview,raw,...ctx,...over});
 return {controller,ctx,raw,accept,advance:t=>now+=t,deny:()=>allow=false};
}
test("acceptance is one-shot, isolated snapshot, never commit",()=>{
 const f=fixture(),d=f.controller.prepare(f.raw,f.ctx);
 d.preview.value=99;assert.throws(()=>f.accept(d),/preview_changed/);
 const fresh=f.controller.prepare(f.raw,f.ctx);
 const a=f.accept(fresh);assert.equal(a.status,"accepted_for_app");assert.equal(a.preview.value,1);
 assert.equal(a.expected_revision,"r1");assert.throws(()=>f.accept(fresh));
 assert.ok(!Object.hasOwn(a,"receipt"));
});
test("cancel and replacement invalidate old slot",()=>{
 const f=fixture(),a=f.controller.prepare(f.raw,f.ctx);f.controller.cancel();assert.throws(()=>f.accept(a));
 const b=f.controller.prepare(f.raw,f.ctx),c=f.controller.prepare(f.raw,f.ctx);assert.throws(()=>f.accept(b));
 assert.throws(()=>f.accept(c)); // stale click consumes current slot fail closed
});
test("scope, revision, raw text, permission and expiration rechecked",()=>{
 for(const p of [{scope:"other"},{revision:"r2"},{raw:'{"value":2}'}]){
  const f=fixture(),d=f.controller.prepare(f.raw,f.ctx);assert.throws(()=>f.accept(d,p));assert.throws(()=>f.accept(d));
 }
 const f=fixture(),d=f.controller.prepare(f.raw,f.ctx);f.deny();assert.throws(()=>f.accept(d));
 const g=fixture(),e=g.controller.prepare(g.raw,g.ctx);g.advance(300000);assert.throws(()=>g.accept(e));
});
test("needs_review cannot be accepted and bad input clears previous slot",()=>{
 const f=fixture(),d=f.controller.prepare(f.raw,f.ctx),x=f.controller.prepare('{"value":null}',f.ctx);
 assert.equal(x.status,"needs_review");assert.throws(()=>f.accept(x));assert.throws(()=>f.accept(d));
 const e=f.controller.prepare(f.raw,f.ctx);assert.throws(()=>f.controller.prepare('{"x":1,"x":2}',f.ctx));assert.throws(()=>f.accept(e));
});
test("clock regression fails closed",()=>{
 const f=fixture(),d=f.controller.prepare(f.raw,f.ctx);f.advance(-1);assert.throws(()=>f.accept(d));
});
const make=()=>createAggregateProjector({appId:"fixture-app",engineVersion:"v1",metrics:[{id:"median_ratio",unit:"ratio"},{id:"on_time",unit:"fraction"},{id:"count",unit:"count"}],authorize:(s,a)=>s==="synthetic"&&a==="analysis"});
const input={scope:"synthetic",selection:["median_ratio","on_time"],periodDays:7,displayAllowed:true,population:{eligible:8,completed:10}};
test("permission/visibility before compute or population access",()=>{
 const p=make();for(const over of [{displayAllowed:false},{scope:"other"}]){
  assert.throws(()=>p({...input,...over,population:null,compute:()=>{throw Error("must not execute")}}),/denied/);
 }
});
test("small overall population suppresses counts and computation",()=>{
 const p=make(),r=p({...input,population:{eligible:4,completed:20},compute:()=>{throw Error("must not execute")}});
 assert.equal(r.status,"insufficient_sample");assert.ok(!Object.hasOwn(r,"population"));
});
test("allowlisted aggregate preserves null, denominator, units; no extra fields",()=>{
 const p=make(),r=p({...input,compute:()=>({median_ratio:{value:1.5,denominator:8,secret:"x"},on_time:{value:null,denominator:5},hidden:{value:10,denominator:8}})});
 assert.deepEqual(r.metrics,[{metric_id:"median_ratio",unit:"ratio",value:1.5,denominator:8,status:"available"},{metric_id:"on_time",unit:"fraction",value:null,denominator:5,status:"unavailable"}]);
 assert.equal(r.population.excluded,2);assert.ok(!JSON.stringify(r).includes("secret"));assert.ok(!JSON.stringify(r).includes("hidden"));
});
test("small subgroup suppresses value and denominator",()=>{
 const r=make()({...input,compute:()=>({median_ratio:{value:1,denominator:2},on_time:{value:0,denominator:8}})});
 assert.deepEqual(r.metrics[0],{metric_id:"median_ratio",unit:"ratio",status:"insufficient_sample"});assert.equal(r.metrics[1].value,0);
});
test("invalid selection, values and denominator rejected",()=>{
 for(const over of [{selection:["hidden"]},{selection:["median_ratio","median_ratio"]},{periodDays:1},{population:{eligible:11,completed:10}}])
  assert.throws(()=>make()({...input,...over,compute:()=>({})}));
 for(const m of [{value:Infinity,denominator:8},{value:1.2,denominator:8},{value:0,denominator:9}])
  assert.throws(()=>make()({...input,selection:["on_time"],compute:()=>({on_time:m})}));
});

import {createCommitFixture} from "./commit-receipt-fixture.mjs";
function commitFixture(){
 let now=1000, n=0, allow=true;
 const api=createCommitFixture({appId:"synthetic",authorize:(s)=>allow&&s==="scope-a",clock:()=>now,newId:()=>"op-"+(++n)});
 const base={scope:"scope-a",normalized:'{"value":1}',duplicateKey:"same"};
 const confirm=(over={})=>api.confirm({...base,revision:api.snapshot().revision,expires:now+1000,...over});
 return {api,base,confirm,advance:t=>now+=t,deny:()=>allow=false};
}
test("confirmed operation is not a saved record; lost response returns same receipt",()=>{
 const f=commitFixture(),op=f.confirm();
 assert.equal(f.api.receipt(op),null);assert.equal(f.api.snapshot().count,0);
 assert.throws(()=>f.api.commit(op,{loseResponse:true}),/response_lost/);
 const saved=f.api.receipt(op);f.advance(2000);
 assert.deepEqual(f.api.commit(op),saved);assert.equal(f.api.snapshot().count,1);
 saved.revision=99;assert.equal(f.api.receipt(op).revision,1);
});
test("atomic abort leaves no record or receipt, exact retry succeeds",()=>{
 const f=commitFixture(),op=f.confirm();
 assert.throws(()=>f.api.commit(op,{failBeforeSwap:true}),/abort/);
 assert.deepEqual(f.api.snapshot(),{revision:0,count:0});assert.equal(f.api.receipt(op),null);
 assert.equal(f.api.commit(op).status,"committed");
});
test("new operation with same meaning requires explicit duplicate review, not blanket rejection",()=>{
 const f=commitFixture(),a=f.confirm();f.api.commit(a);
 assert.equal(f.api.inspect(f.base.scope,f.base.normalized,f.base.duplicateKey).duplicate_warning,true);
 assert.throws(()=>f.confirm(),/duplicate_review/);
 const b=f.confirm({acknowledgedDuplicate:true});assert.notEqual(a.opId,b.opId);
 f.api.commit(b);assert.equal(f.api.snapshot().count,2);
 assert.equal(f.api.commit(a).revision,1);
});
test("competing confirmed operation needs fresh review after revision change",()=>{
 const f=commitFixture(),a=f.confirm(),b=f.confirm({normalized:'{"value":2}',duplicateKey:"other"});
 f.api.commit(a);assert.throws(()=>f.api.commit(b),/conflict/);
 assert.equal(f.api.receipt(b),null);assert.equal(f.api.snapshot().count,1);
});
test("changed binding, cross-scope access and revoked permission fail even on replay",()=>{
 const f=commitFixture(),op=f.confirm();f.api.commit(op);
 for(const over of [{appId:"other"},{normalized:"changed"},{duplicateKey:"changed"},{revision:9},{scope:"scope-b"}]){
  assert.throws(()=>f.api.commit({...op,...over}));
  assert.throws(()=>f.api.receipt({...op,...over}));
 }
 f.deny();assert.throws(()=>f.api.commit(op),/denied/);assert.throws(()=>f.api.receipt(op),/denied/);
});
test("cancelled or expired operation cannot produce a receipt",()=>{
 const f=commitFixture(),a=f.confirm();f.api.cancel(a);
 assert.throws(()=>f.api.commit(a),/not_pending/);assert.equal(f.api.receipt(a),null);
 const b=f.confirm();f.advance(1000);assert.throws(()=>f.api.commit(b),/expired/);
 assert.equal(f.api.snapshot().count,0);
});
