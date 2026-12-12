// Pure local quota classification, not account plan verification or enforcement.
export function quotaStatus(used,limit){
 if(!Number.isSafeInteger(used)||used<0||!Number.isSafeInteger(limit)||limit<=0) throw new Error("invalid_usage");
 return used>=limit?"limit":used>=Math.ceil(limit*0.8)?"warning":"normal";
}
