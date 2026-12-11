import test from "node:test";
import assert from "node:assert/strict";
import worker from "../src/index.mjs";
test("read-only health and no sensitive route",async()=>{
 const env={APP_ID:"APP-000",ENVIRONMENT:"staging",SECRET:"hidden"};
 const get=(path,method="GET",e=env)=>worker.fetch(new Request("https://example.invalid"+path,{method}),e);
 const r=await get("/health");
 assert.deepEqual(await r.json(),{status:"ok",app_id:"APP-000",environment:"staging"});
 assert.equal(r.headers.get("cache-control"),"no-store");
 assert.equal((await get("/health","POST")).status,405);
 assert.equal((await get("/sync")).status,404);
 assert.equal((await get("/health","GET",{})).status,503);
});

test("production health is distinct and configuration fails closed",async()=>{
 const req=new Request("https://example.invalid/health");
 const env={APP_ID:"APP-000",ENVIRONMENT:"production",SECRET:"synthetic-hidden"};
 const result=await worker.fetch(req,env);
 assert.deepEqual(await result.json(),{status:"ok",app_id:"APP-000",environment:"production"});
 for(const e of [{APP_ID:"APP-000",ENVIRONMENT:"unknown"},{APP_ID:"bad",ENVIRONMENT:"staging"}]){
   assert.equal((await worker.fetch(req,e)).status,503);
 }
 for(const path of ["/auth","/records","/admin","/sync","/storage"]){
   assert.equal((await worker.fetch(new Request("https://example.invalid"+path),env)).status,404);
 }
});
