// E3c minimal aggregate projection candidate, no network, records, or AI.
// Adapter supplies trusted precomputed statistics. Policy supplied by app,
// never selected by candidate JSON. A small group guard is not anonymity.
import {BoundaryError} from "./boundary.mjs";
const need=(ok,code)=>{if(!ok)throw new BoundaryError(code)};
const integer=n=>Number.isSafeInteger(n)&&n>=0;
const identifier=s=>typeof s==="string"&&/^[a-z][a-z0-9_.-]{0,79}$/.test(s)&&!s.endsWith("\n");
const units=new Set(["count","days","ms","ratio","fraction","percent"]);
export function createAggregateProjector({appId,engineVersion,metrics,minSample=5,authorize}){
 need(identifier(appId)&&identifier(engineVersion)&&Array.isArray(metrics)&&metrics.length>0&&metrics.length<=32&&
  integer(minSample)&&minSample>=1&&typeof authorize==="function","policy");
 const rules=new Map();
 for(const m of metrics){
  need(m&&identifier(m.id)&&units.has(m.unit)&&!rules.has(m.id),"policy");
  rules.set(m.id,{unit:m.unit});
 }
 return function project({scope,selection,periodDays,displayAllowed,population,compute}){
  // Authorize and check visibility before inspecting population or computing.
  need(authorize(scope,"analysis")===true&&displayAllowed===true,"denied");
  need([7,30,90].includes(periodDays)&&Array.isArray(selection)&&selection.length>0&&selection.length<=rules.size&&
   new Set(selection).size===selection.length&&selection.every(k=>rules.has(k)),"selection");
  need(population&&integer(population.eligible)&&integer(population.completed)&&population.eligible<=population.completed,"population");
  const header={packet_version:"0.1",app_id:appId,engine_version:engineVersion,period_days:periodDays};
  if(population.eligible<minSample||population.completed<minSample)return {...header,status:"insufficient_sample"};
  need(typeof compute==="function","compute");
  const values=compute();
  need(values&&typeof values==="object"&&!Array.isArray(values),"metrics");
  const output=selection.map(id=>{
   need(Object.hasOwn(values,id),"missing_metric");
   const m=values[id],unit=rules.get(id).unit;
   need(m&&integer(m.denominator)&&m.denominator<=population.eligible&&
    (m.value===null||typeof m.value==="number"&&Number.isFinite(m.value)),"metric");
   // Null is not zero. Do not expose a small sub-group count/metric.
   if(m.denominator<minSample)return {metric_id:id,unit,status:"insufficient_sample"};
   if(m.value!==null){
    need(unit!=="fraction"||m.value>=0&&m.value<=1,"metric");
    need(!["count","days"].includes(unit)||integer(m.value),"metric");
   }
   return {metric_id:id,unit,value:m.value,denominator:m.denominator,status:m.value===null?"unavailable":"available"};
  });
  return {...header,status:"aggregate_preview",metrics:output,
   population:{completed:population.completed,eligible:population.eligible,excluded:population.completed-population.eligible},
   limitations:["descriptive_only","not_anonymous","app_defined_eligibility"]};
 };
}
