// Isolated browser smoke; no app, storage or external request.
import {parseCandidate,parseEnvelope,checkedInstant,BoundaryError} from "./boundary.mjs";
const result=document.getElementById("result");
const ensure=(ok)=>{if(!ok)throw Error("assertion")};
const rejects=fn=>{try{fn()}catch(e){return e instanceof BoundaryError}return false};
try{
 const response=await fetch("./lexical-vectors.synthetic.json",{cache:"no-store"});
 ensure(response.ok);
 const corpus=await response.json();
 ensure(corpus.version==="0.1"&&corpus.cases.length===31);
 for(const c of corpus.cases){
  let accepted=true;try{parseCandidate(c.raw)}catch(e){ensure(e instanceof BoundaryError);accepted=false}
  ensure(accepted===c.accept);
 }
 const expected={app_id:"fixture-app",schema_id:"fixture.draft",schema_version:"0.1"};
 const raw=JSON.stringify({...expected,contract_version:"0.1",operation:"create_draft",payload:{note:"<b>synthetic</b>",count:null}});
 const v=parseEnvelope(raw,expected);
 ensure(v.payload.count===null&&v.payload.note==="<b>synthetic</b>");
 ensure(Object.getPrototypeOf(v.payload)===null);
 ensure(rejects(()=>parseEnvelope(raw,{...expected,app_id:"another-app"})));
 const a=checkedInstant("2024-11-03T01:30-04:00","America/New_York");
 const b=checkedInstant("2024-11-03T01:30-05:00","America/New_York");
 ensure(b.instant-a.instant===3600000);
 ensure(rejects(()=>checkedInstant("2024-03-10T02:30-05:00","America/New_York")));
 ensure(checkedInstant("2024-01-02T08:00+09:00","Asia/Tokyo").utc==="2024-01-01T23:00:00.000Z");
 result.textContent="PASS:31 shared vectors + routing/timezone";
}catch{result.textContent="FAIL: synthetic boundary check"; }
