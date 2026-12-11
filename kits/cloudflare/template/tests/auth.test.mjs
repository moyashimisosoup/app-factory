import test from "node:test";
import assert from "node:assert/strict";
import {requireIdentity} from "../modules/auth.mjs";
test("fail closed: never derive user from client headers",async()=>{
 const r=new Request("https://example.invalid",{headers:{"X-User":"alice",Authorization:"Bearer forged"}});
 await assert.rejects(requireIdentity(r),/provider_missing/);
 await assert.rejects(requireIdentity(r,async()=>null),/unauthorized/);
 await assert.rejects(requireIdentity(r,async()=>({subject:""})),/unauthorized/);
 assert.deepEqual(await requireIdentity(r,async()=>({subject:"fixture-user"})),{subject:"fixture-user"});
});
