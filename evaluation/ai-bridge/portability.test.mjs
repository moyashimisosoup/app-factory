// Factory-only, ephemeral substitution evaluation. No app source is committed,
// vendored, modified on disk or redistributed. All inputs are synthetic.
// This is a deliberately pin-bound test harness, NOT a production loader.
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {execFileSync} from "node:child_process";
import {fileURLToPath,pathToFileURL} from "node:url";
import {resolve} from "node:path";
import {runInNewContext} from "node:vm";
import {test,after} from "node:test";
import {checkedInstant,parseCandidate,parseEnvelope} from "./boundary.mjs";

const here=fileURLToPath(new URL("./",import.meta.url));
const pins=JSON.parse(readFileSync(resolve(here,"portability-pins.json"),"utf8"));
const root=fileURLToPath(new URL("../../.ai-bridge-eval/",import.meta.url));
const git=(dir,...args)=>execFileSync("git",["-C",dir,...args],{encoding:"utf8"}).trim();
const sharedUrl=new URL("./boundary.mjs",import.meta.url).href;
assert.equal(git(here,"hash-object",resolve(here,"boundary.mjs")),pins.boundary_blob);
const corpus=JSON.parse(readFileSync(resolve(here,"lexical-vectors.synthetic.json"),"utf8"));
const toJSON=x=>JSON.parse(JSON.stringify(x));
const now=Date.parse("2024-12-01T00:00:00Z");

function replaceOnce(source,oldText,newText){
 const i=source.indexOf(oldText);
 assert.ok(i>=0&&source.indexOf(oldText,i+oldText.length)<0,"pinned anchor mismatch");
 return source.slice(0,i)+newText+source.slice(i+oldText.length);
}
function replaceSection(source,start,end,replacement){
 const i=source.indexOf(start),j=source.indexOf(end,i+start.length);
 assert.ok(i>=0&&j>i&&source.indexOf(start,i+start.length)<0&&source.indexOf(end,j+end.length)<0,"pinned section mismatch");
 return source.slice(0,i)+replacement+"\n\n"+source.slice(j);
}
function checkCheckout(key){
 const pin=pins.apps[key],dir=resolve(root,key);
 assert.equal(git(dir,"rev-parse","HEAD"),pin.commit);
 assert.equal(git(dir,"status","--porcelain"),"");
 for(const [file,blob] of Object.entries(pin.files)){
  assert.equal(git(dir,"hash-object",file),blob,"pinned blob mismatch: "+key+"/"+file);
 }
 return dir;
}
const weatherDir=checkCheckout("weather"),timerDir=checkCheckout("timer");
after(()=>{
 assert.equal(git(weatherDir,"status","--porcelain"),"");
 assert.equal(git(timerDir,"status","--porcelain"),"");
});
async function load(key,dir){
 const file=resolve(dir,"evaluation/ai-bridge.mjs");
 const original=await import(pathToFileURL(file).href);
 let s=readFileSync(file,"utf8");
 if(key==="weather"){
  for(const name of ["model","analysis-quality"]){
   s=replaceOnce(s,'"../src/'+name+'.mjs"',JSON.stringify(pathToFileURL(resolve(dir,"src",name+".mjs")).href));
  }
  s=replaceSection(s,"export function strictParse(raw){","const payloadKeys=",
   "export function strictParse(raw){return afParse(raw,{reservedKeys:[...forbidden]});}");
  s=replaceSection(s,"function checkedTime(value,zone){","export function preparePreview(raw){",
   'function checkedTime(value,zone){need(typeof zone==="string"&&zone.includes("/"),"time");return afTime(value,zone,{minYear:1900,maxYear:2100}).utc;}');
  s=replaceOnce(s,' const env=strictParse(raw);\n need(exact(env,[...Object.keys(CONTRACT),"payload"])&&Object.entries(CONTRACT).every(([k,v])=>env[k]===v),"contract");',
   ' const env=afEnvelope(raw,CONTRACT,{reservedKeys:[...forbidden]});');
 }else{
  s=replaceSection(s,"export function readDraftJSON(raw){","// Validate real calendar date,",
   "export function readDraftJSON(raw){return afParse(raw,{reservedKeys:[...reserved]});}");
  s=replaceSection(s,"export function checkedInstant(s,zone){","export function preparePreview(raw,core,now){",
   'export function checkedInstant(s,zone){require(typeof zone==="string"&&zone.includes("/"),"time");const t=afTime(s,zone,{minYear:1970,maxYear:2100});require(t.instant>=0,"instant");return {instant:t.instant,offset:t.offsetMinutesWest};}');
  s=replaceOnce(s,' const env=readDraftJSON(raw);require(exact(env,[...Object.keys(contract),"payload"])&&Object.entries(contract).every(([k,v])=>env[k]===v),"contract");',
   ' const env=afEnvelope(raw,contract,{reservedKeys:[...reserved]});');
 }
 const importLine='import {parseCandidate as afParse,parseEnvelope as afEnvelope,checkedInstant as afTime} from '+JSON.stringify(sharedUrl)+';\n';
 // Only the verified pinned text is adapted in memory; no files are written.
 const replaced=await import("data:text/javascript;base64,"+Buffer.from(importLine+s).toString("base64"));
 const sample=readFileSync(resolve(dir,"evaluation/example-draft.synthetic.json"),"utf8");
 return {original,replaced,sample};
}
const weather=await load("weather",weatherDir),timer=await load("timer",timerDir);
const html=readFileSync(resolve(timerDir,"index.html"),"utf8");
const coreMatch=html.match(/<script id="core">([\s\S]*?)<\/script>/);
assert.ok(coreMatch,"pinned timer core missing");
const timerCore=runInNewContext(coreMatch[1]+";makeCore()");
const weatherModel=await import(pathToFileURL(resolve(weatherDir,"src/model.mjs")).href);
const weatherQuality=await import(pathToFileURL(resolve(weatherDir,"src/analysis-quality.mjs")).href);

function sameOutcome(oldFn,newFn,accept,description){
 if(accept===false){
  assert.throws(oldFn,undefined,description+" original");
  assert.throws(newFn,undefined,description+" shared");
  return;
 }
 const before=oldFn(),after=newFn();
 assert.deepEqual(toJSON(after),toJSON(before),description);
 if(accept!==true)assert.equal(after.status,accept,description);
}
function patch(raw,payload={},envelope={}){
 const value=JSON.parse(raw);
 return JSON.stringify({...value,...envelope,payload:{...value.payload,...payload}});
}
const cases=[
 {key:"weather",data:weather,parser:"strictParse",preview:(m,x)=>m.preparePreview(x)},
 {key:"timer",data:timer,parser:"readDraftJSON",preview:(m,x)=>m.preparePreview(x,timerCore,now)}
];
for(const {key,data,parser,preview} of cases){
 test(key+" same 31 lexical cases with one shared module",()=>{
  for(const c of corpus.cases){
   sameOutcome(()=>data.original[parser](c.raw),()=>data.replaced[parser](c.raw),c.accept,c.id);
  }
 });
 test(key+" real domain preview, routing and management rejection",()=>{
  sameOutcome(()=>preview(data.original,data.sample),()=>preview(data.replaced,data.sample),"ready_for_review","sample");
  for(const raw of [
   patch(data.sample,{}, {app_id:"wrong-app"}),
   patch(data.sample,{}, {schema_version:"99.0"}),
   patch(data.sample,{}, {operation:"commit_record"}),
   patch(data.sample,{}, {confirmed:true}),
   patch(data.sample,{record_id:"forbidden"}),
   patch(data.sample,{unknown_field:1})
  ])sameOutcome(()=>preview(data.original,raw),()=>preview(data.replaced,raw),false,"reject");
 });
}
test("weather domain semantics and exact/approximate time are preserved",()=>{
 for(const [p,result] of [
  [{time_precision:"approximate"},"needs_review"],[{observed_at:null},"needs_review"],
  [{entry_type:null},"needs_review"],[{symptoms:[]},"needs_review"],
  [{severity:5},false],[{symptoms:["症状なし","頭痛"]},false],
  [{factors_absent:["疲労"]},false],[{region_id:"synthetic"},false],
  [{observed_at:"2024-02-30T08:00+09:00"},false],
  [{observed_at:"2024-01-02T08:00Z"},false],
  [{observed_at:"2024-01-02T08:00Z",time_zone:"UTC"},false],
  [{observed_at:"2024-11-03T01:30-04:00",time_zone:"America/New_York"},"ready_for_review"],
  [{observed_at:"2024-03-10T02:30-05:00",time_zone:"America/New_York"},false]
 ]){
  const raw=patch(weather.sample,p);
  sameOutcome(()=>weather.original.preparePreview(raw),()=>weather.replaced.preparePreview(raw),result,"weather domain");
 }
});
test("timer real retrospective, future/ordering, DST and missing estimate are preserved",()=>{
 for(const [p,result] of [
  [{time_precision:"approximate"},"needs_review"],[{start:null},"needs_review"],
  [{title:null},"ready_for_review"],[{end:"2024-01-02T14:00+09:00"},false],
  [{end:"2025-01-01T14:40+09:00"},false],[{initialEstimateMs:60000},false],
  [{kind:"prospective"},false],[{active:0},false],
  [{start:"2024-01-02T14:10Z",end:"2024-01-02T14:40Z",zone:"UTC"},false],
  [{start:"2024-11-03T01:30-04:00",end:"2024-11-03T01:30-05:00",zone:"America/New_York"},"ready_for_review"],
  [{start:"2024-03-10T02:30-05:00",end:"2024-03-10T03:30-04:00",zone:"America/New_York"},false]
 ]){
  const raw=patch(timer.sample,p);
  sameOutcome(()=>timer.original.preparePreview(raw,timerCore,now),()=>timer.replaced.preparePreview(raw,timerCore,now),result,"timer domain");
 }
 const p=timer.replaced.preparePreview(timer.sample,timerCore,now).preview;
 assert.equal(p.elapsed_ms,1800000);
 for(const k of ["active_ms","paused_ms","estimate_ms"])assert.equal(p[k],null);
 const r=timerCore.retrospective("synthetic","",1000,2000,"Asia/Tokyo",-540,3000);
 assert.equal(timerCore.stats([r]).n,0);
});
test("weather existing analysis projection unchanged, weather stays hidden",()=>{
 const records=[weatherModel.makeRecord({id:"synthetic",observed:"2024-01-02T08:00+09:00",
  recorded:"2024-01-02T00:00Z",updated:"2024-01-02T00:00Z",entryType:"scheduled",
  selected:["頭痛"],severity:2,factors:[],memo:"synthetic only",timeZone:"Asia/Tokyo",regionId:"tokyo",analysisSeen:false})];
 const a=weather.original.readinessPreview(records,"scheduled_counts"),b=weather.replaced.readinessPreview(records,"scheduled_counts");
 assert.deepEqual(b,a);assert.equal(b.display_allowed,false);assert.equal(b.scheduled_records,1);
 assert.equal(weatherQuality.qualityReport(records,[]).readiness.displayAllowed,false);
 assert.throws(()=>weather.replaced.readinessPreview(records,"weather"));
});
test("timer existing aggregate unchanged, privacy and small-sample guard retained",()=>{
 const start=now-3600000,records=Array.from({length:5},(_,i)=>timerCore.transition(timerCore.start("f"+i,"synthetic name",60000,start,"Asia/Tokyo",-540),"complete",start+(i+1)*60000));
 const a=timer.original.analysisPreview(timerCore,records,{days:7,now}),b=timer.replaced.analysisPreview(timerCore,records,{days:7,now});
 assert.deepEqual(b,a);assert.equal(b.eligible_count,5);assert.ok(!JSON.stringify(b).includes("synthetic name"));
 assert.equal(timer.replaced.analysisPreview(timerCore,records.slice(0,4),{days:7,now}).status,"insufficient_sample");
});
test("shared candidate UTC support is opt-in; compatibility wrappers retain app policy",()=>{
 assert.equal(checkedInstant("2024-01-02T08:00Z","UTC").utc,"2024-01-02T08:00:00.000Z");
 assert.throws(()=>timer.replaced.checkedInstant("2024-01-02T08:00Z","UTC"));
 assert.equal(parseCandidate("null"),null);
 assert.throws(()=>parseEnvelope(timer.sample,weather.original.CONTRACT));
});
