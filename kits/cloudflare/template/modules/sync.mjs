// Pure validation and optimistic concurrency contract; not a deployed endpoint.
// An actual adapter must authenticate and commit CAS + operation receipt atomically.
export function prepareMutation(principal,input,currentRevision){
 if(!principal || typeof principal.subject!=="string"||!principal.subject) throw new Error("unauthorized");
 if(!input||typeof input!=="object"||Array.isArray(input)||Object.keys(input).sort().join(",")!=="baseRevision,deleted,id,operationId,value") throw new Error("bad_shape");
 for(const key of ["id","operationId"]) if(typeof input[key]!=="string"||!/^[A-Za-z0-9_-]{1,80}$/.test(input[key])) throw new Error("bad_id");
 if(!Number.isSafeInteger(input.baseRevision)||input.baseRevision<0||!Number.isSafeInteger(currentRevision)||currentRevision<0||currentRevision>=Number.MAX_SAFE_INTEGER) throw new Error("bad_revision");
 if(typeof input.deleted!=="boolean"||typeof input.value!=="string"||new TextEncoder().encode(input.value).length>65536||(input.deleted&&input.value!=="")) throw new Error("bad_value");
 if(input.baseRevision!==currentRevision) return {status:409,revision:currentRevision};
 return {status:200,owner:principal.subject,id:input.id,operationId:input.operationId,revision:currentRevision+1,deleted:input.deleted,value:input.value};
}
