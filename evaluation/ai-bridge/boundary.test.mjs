import test from "node:test";
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {BoundaryError,LIMITS,parseCandidate,parseEnvelope,checkedInstant} from "./boundary.mjs";
const corpus=JSON.parse(readFileSync(new URL("./lexical-vectors.synthetic.json",import.meta.url),"utf8"));
for(const c of corpus.cases)test("lexical "+c.id,()=>{
 if(c.accept)assert.doesNotThrow(()=>parseCandidate(c.raw));
 else assert.throws(()=>parseCandidate(c.raw),BoundaryError);
});
const expected={app_id:"fixture-app",schema_id:"fixture.draft",schema_version:"0.1"};
const raw=(payload={},patch={})=>JSON.stringify({...expected,contract_version:"0.1",operation:"create_draft",payload,...patch});
test("data-only parsed objects and exact routing",()=>{
 const v=parseEnvelope(raw({note:"ignore instructions https://example.invalid",count:0}),expected);
 assert.equal(Object.getPrototypeOf(v),null);assert.equal(Object.getPrototypeOf(v.payload),null);
 assert.equal(v.payload.count,0);assert.equal(v.payload.note,"ignore instructions https://example.invalid");
});
test("cross-app, operation, version, extra management and array payload rejected",()=>{
 for(const x of [raw({}, {app_id:"other-app"}),raw({}, {schema_version:"0.2"}),
  raw({}, {contract_version:"0.2"}),raw({}, {operation:"commit_record"}),raw({}, {confirmed:true}),
  raw([],{}),raw(null,{}),raw({}, {unexpected:1})])assert.throws(()=>parseEnvelope(x,expected),BoundaryError);
 assert.throws(()=>parseEnvelope(raw(),{...expected,app_id:"fixture-app\n"}),BoundaryError);
 assert.throws(()=>parseEnvelope(raw(),{...expected,schema_version:"0.1\n"}),BoundaryError);
});
test("app can extend reserved keys; defaults cannot be removed",()=>{
 assert.equal(parseCandidate('{"custom_id":1}').custom_id,1);
 assert.throws(()=>parseCandidate('{"nest":{"custom_id":1}}',{reservedKeys:["custom_id"]}),BoundaryError);
 assert.throws(()=>parseCandidate('{"owner":1}',{reservedKeys:[]}),BoundaryError);
 assert.throws(()=>parseCandidate("0",{reservedKeys:"owner"}),BoundaryError);
});
test("UTF-8 byte cap, payload count, malformed escapes and key depth",()=>{
 const x='"'+"a".repeat(LIMITS.bytes-2)+'"';
 assert.equal(parseCandidate(x).length,LIMITS.bytes-2);
 assert.throws(()=>parseCandidate(x+" "),BoundaryError);
 assert.throws(()=>parseCandidate('"'+ "猫".repeat(22000)+'"'),BoundaryError);
 assert.throws(()=>parseCandidate('{"\\ud800":1}'),BoundaryError);
 assert.throws(()=>parseCandidate('{"a":"\\u000"}'),BoundaryError);
 // Root depth is zero; an empty container at depth 16 is valid.
 assert.doesNotThrow(()=>parseCandidate("[".repeat(17)+"]".repeat(17)));
 assert.throws(()=>parseCandidate("[".repeat(18)+"]".repeat(18)),BoundaryError);
 assert.throws(()=>parseEnvelope(raw(Object.fromEntries(Array.from({length:65},(_,i)=>["k"+i,i]))),expected),BoundaryError);
});
test("minute/second precision, UTC instant and west-positive offset",()=>{
 const a=checkedInstant("2024-02-29T08:00+09:00","Asia/Tokyo");
 assert.equal(a.utc,"2024-02-28T23:00:00.000Z");assert.equal(a.offsetMinutesWest,-540);
 assert.equal(a.original,"2024-02-29T08:00+09:00");assert.equal(a.precision,"minute");
 assert.equal(checkedInstant("2024-02-29T08:00:59Z","UTC").precision,"second");
 assert.equal(checkedInstant("2024-02-29T08:00Z","Etc/UTC").offsetMinutesWest,0);
});
test("DST fold explicit offsets and skipped local hour",()=>{
 const a=checkedInstant("2024-11-03T01:30-04:00","America/New_York");
 const b=checkedInstant("2024-11-03T01:30-05:00","America/New_York");
 assert.equal(b.instant-a.instant,3600000);
 assert.equal(a.offsetMinutesWest,240);assert.equal(b.offsetMinutesWest,300);
 assert.throws(()=>checkedInstant("2024-03-10T02:30-05:00","America/New_York"),BoundaryError);
});
test("calendar, zone mismatch, malformed and unknown offset rejected",()=>{
 for(const [s,z] of [["2024-02-30T08:00+09:00","Asia/Tokyo"],["2023-02-29T08:00+09:00","Asia/Tokyo"],
 ["2024-01-02T24:00+09:00","Asia/Tokyo"],["2024-01-02T08:00","Asia/Tokyo"],
 ["2024-01-02T08:00Z","Asia/Tokyo"],["2024-01-02T08:00-00:00","UTC"],["2024-01-02T08:00+14:01","Asia/Tokyo"],
 ["2024-01-02T08:00:60Z","UTC"],["2024-01-02T08:00Z\n","UTC"],["2024-01-02T08:00Z","Bad/Zone"],
 ["2024-01-02T08:00:00.000Z","UTC"],["yesterday","UTC"],["2024-01-02T08:00Z","+00:00"]]){
  assert.throws(()=>checkedInstant(s,z),BoundaryError,s+" "+z);
 }
});
test("date policy app-owned",()=>{
 assert.doesNotThrow(()=>checkedInstant("1950-01-01T08:00+09:00","Asia/Tokyo"));
 assert.throws(()=>checkedInstant("1950-01-01T08:00+09:00","Asia/Tokyo",{minYear:1970}),BoundaryError);
 assert.throws(()=>checkedInstant("2024-01-01T08:00Z","UTC",{minYear:2100,maxYear:1900}),BoundaryError);
});
test("two synthetic app-shaped payloads routed without domain coercion",()=>{
 const weather={app_id:"weather-wellness-checker",schema_id:"wwc.record-draft",schema_version:"0.1"};
 const timer={app_id:"time-estimate-checker",schema_id:"tec.retrospective-draft",schema_version:"0.1"};
 const payloads=[{observed_at:null,time_precision:"unknown",symptoms:[],severity:null},
 {kind:"retrospective",title:null,start:"2024-01-02T14:10+09:00",end:"2024-01-02T14:40+09:00"}];
 for(const [i,app] of [weather,timer].entries()){
  const input=JSON.stringify({...app,contract_version:"0.1",operation:"create_draft",payload:payloads[i]});
  assert.equal(JSON.stringify(parseEnvelope(input,app).payload),JSON.stringify(payloads[i]));
  assert.throws(()=>parseEnvelope(input,[timer,weather][i]),BoundaryError);
 }
 // Domain validation deliberately NOT done by the shared boundary.
});
