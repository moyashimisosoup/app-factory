import test from "node:test";
import assert from "node:assert/strict";
import {prepareMutation} from "../modules/sync.mjs";
test("principal ownership, stale revision, tombstone and size checks",()=>{
 const p={subject:"fixture-user"};
 const a={id:"note",operationId:"op1",baseRevision:1,deleted:false,value:"text"};
 assert.deepEqual(prepareMutation(p,a,2),{status:409,revision:2});
 assert.equal(prepareMutation(p,a,1).revision,2);
 assert.equal(prepareMutation(p,a,1).owner,p.subject);
 assert.throws(()=>prepareMutation(p,{...a,owner:"other"},1),/shape/);
 assert.throws(()=>prepareMutation(null,a,1),/unauthorized/);
 assert.throws(()=>prepareMutation(p,{...a,value:"x".repeat(65537)},1),/bad_value/);
 assert.throws(()=>prepareMutation(p,{...a,deleted:true},1),/bad_value/);
});
