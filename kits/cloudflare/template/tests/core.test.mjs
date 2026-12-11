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
