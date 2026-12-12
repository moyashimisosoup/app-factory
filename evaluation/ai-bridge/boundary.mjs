// AF AI-BRIDGE E3a: independent, synthetic-only ES module candidate.
// No third-party code, network, storage, DOM, AI provider, auth or commit.
// The app owns domain validation, trusted context and all persistence.
export const VERSION="0.1.0-experimental";
export const LIMITS=Object.freeze({bytes:65536,depth:16,payloadProperties:64});
const COMMON_RESERVED=Object.freeze(["__proto__","prototype","constructor","owner","owner_id",
 "record_id","created_at","recorded_at","updated_at","confirmed_at","approval","confirmed",
 "revision","permission","analysis_seen","displayAllowed","operation_id","draft_id"]);
export class BoundaryError extends Error{
 constructor(code){super(code);this.name="BoundaryError";this.code=code;}
}
function check(ok,code){if(!ok)throw new BoundaryError(code)}
const own=(obj,key)=>Object.hasOwn(obj,key);
const isObject=v=>v!==null&&typeof v==="object"&&!Array.isArray(v);
const whitespace=c=>c===" "||c==="\t"||c==="\r"||c==="\n";

// Scan once, then use the native parser for primitive tokens. Build null-
// prototype objects to avoid inherited keys. Duplicate comparison occurs
// after string decoding; app-specific reserved fields only extend the list.
export function parseCandidate(input,{reservedKeys=[]}={}){
 check(typeof input==="string"&&input.length<=LIMITS.bytes,"size_or_type");
 check(new TextEncoder().encode(input).byteLength<=LIMITS.bytes,"size_or_type");
 check(Array.isArray(reservedKeys)&&reservedKeys.every(k=>typeof k==="string"),"invalid_policy");
 const reserved=new Set([...COMMON_RESERVED,...reservedKeys]);
 let pos=0;
 const skip=()=>{while(pos<input.length&&whitespace(input[pos]))pos++};
 const invalid=()=>{throw new BoundaryError("invalid_json")};
 function string(){
  const start=pos++;
  while(pos<input.length){
   const c=input[pos++];
   if(c==="\\"){if(pos===input.length)invalid();pos++;continue}
   if(c==='"'){
    let s;try{s=JSON.parse(input.slice(start,pos))}catch{invalid()}
    // With Unicode mode, a valid surrogate pair is one code point.
    check(!/[\uD800-\uDFFF]/u.test(s),"invalid_unicode");return s;
   }
  }
  invalid();
 }
 function read(depth){
  check(depth<=LIMITS.depth,"depth");skip();
  const c=input[pos];
  if(c==='"')return string();
  if(c==="{"){
   pos++;skip();const obj=Object.create(null);
   if(input[pos]==="}"){pos++;return obj}
   while(true){
    skip();if(input[pos]!=='"')invalid();const key=string();
    check(!reserved.has(key),"reserved_key");check(!own(obj,key),"duplicate_key");
    skip();if(input[pos++]!==":")invalid();
    obj[key]=read(depth+1);skip();
    const sep=input[pos++];if(sep==="}")return obj;if(sep!==",")invalid();
   }
  }
  if(c==="["){
   pos++;skip();const arr=[];
   if(input[pos]==="]"){pos++;return arr}
   while(true){
    arr.push(read(depth+1));skip();const sep=input[pos++];
    if(sep==="]")return arr;if(sep!==",")invalid();
   }
  }
  const literal=/true|false|null|-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?/y;
  literal.lastIndex=pos;const match=literal.exec(input);if(!match)invalid();
  pos=literal.lastIndex;const value=JSON.parse(match[0]);
  if(typeof value==="number"){
   check(Number.isFinite(value),"nonfinite");
   check(!Number.isInteger(value)||Number.isSafeInteger(value),"unsafe_integer");
  }
  return value;
 }
 const result=read(0);skip();check(pos===input.length,"invalid_json");
 return result;
}

// This intentionally implements ONLY the fixed envelope contract, not
// a generic Draft 2020-12 validator. No schema fetching or arbitrary routing.
const fields=["contract_version","app_id","schema_id","schema_version","operation","payload"];
const id=/^[a-z][a-z0-9-]{2,63}$/;
const schemaId=/^[a-z][a-z0-9._-]{2,79}$/;
const schemaVersion=/^[0-9]{1,4}\.[0-9]{1,4}(?:\.[0-9]{1,4})?$/;
function matchString(value,pattern){
 // JS '$' may match just before a final line terminator. Require full length.
 return typeof value==="string"&&pattern.exec(value)?.[0]===value;
}
function identity(v){
 return isObject(v)&&matchString(v.app_id,id)&&matchString(v.schema_id,schemaId)&&matchString(v.schema_version,schemaVersion);
}
export function parseEnvelope(input,expected,{reservedKeys=[]}={}){
 check(identity(expected),"invalid_policy");
 const v=parseCandidate(input,{reservedKeys});
 check(isObject(v)&&Object.keys(v).length===fields.length&&fields.every(k=>own(v,k)),"envelope_fields");
 check(v.contract_version==="0.1"&&v.operation==="create_draft"&&identity(v),"contract");
 check(v.app_id===expected.app_id&&v.schema_id===expected.schema_id&&v.schema_version===expected.schema_version,"wrong_app_or_schema");
 check(isObject(v.payload)&&Object.keys(v.payload).length<=LIMITS.payloadProperties,"payload");
 return v;
}

// Supported subset: minute/second local RFC3339-like wall time with explicit
// offset and IANA zone (UTC explicitly accepted). No relative time inference.
// Return both the original wall-time representation and the UTC instant.
// Year range, future/ordering rules and unknown precision remain app-owned.
export function checkedInstant(input,zone,{minYear=1900,maxYear=2100}={}){
 check(Number.isInteger(minYear)&&Number.isInteger(maxYear)&&minYear>=100&&maxYear<=9999&&minYear<=maxYear,"invalid_policy");
 check(typeof input==="string"&&input.length<=25&&typeof zone==="string"&&zone.length<=64&&(zone==="UTC"||zone.includes("/")),"time");
 const m=/^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})(?::(\d{2}))?(Z|[+-]\d{2}:\d{2})$/.exec(input);
 check(m&&m[0]===input&&m[7]!=="-00:00","time");
 const [y,mo,d,h,mi,s]=m.slice(1,7).map(v=>Number(v??0));
 check(y>=minYear&&y<=maxYear&&mo>=1&&mo<=12&&d>=1&&d<=31&&h<24&&mi<60&&s<60,"calendar");
 const wall=Date.UTC(y,mo-1,d,h,mi,s),wallDate=new Date(wall);
 check(wallDate.getUTCFullYear()===y&&wallDate.getUTCMonth()===mo-1&&wallDate.getUTCDate()===d,"calendar");
 let east=0;
 if(m[7]!=="Z"){
  const oh=Number(m[7].slice(1,3)),om=Number(m[7].slice(4));
  check(oh<=14&&om<60&&(oh!==14||om===0),"offset");
  east=(oh*60+om)*(m[7][0]==="-"?-1:1);
 }
 const instant=wall-east*60000;
 check(Number.isSafeInteger(instant),"instant");
 let parts;
 try{
  const format=new Intl.DateTimeFormat("en-GB",{timeZone:zone,calendar:"gregory",numberingSystem:"latn",
   year:"numeric",month:"2-digit",day:"2-digit",hour:"2-digit",minute:"2-digit",second:"2-digit",hourCycle:"h23"});
  parts=Object.fromEntries(format.formatToParts(instant).map(p=>[p.type,p.value]));
 }catch{throw new BoundaryError("zone")}
 check([+parts.year,+parts.month,+parts.day,+parts.hour,+parts.minute,+parts.second].every((v,i)=>v===[y,mo,d,h,mi,s][i]),"zone_offset");
 return Object.freeze({original:input,zone,instant,utc:new Date(instant).toISOString(),
  offsetMinutesWest:east===0?0:-east,precision:m[6]===undefined?"minute":"second"});
}
