// Provider-neutral contract. No built-in token decoder; no trusted client header.
// verify() must be an independently reviewed server-side verifier for issuer,
// signature, audience, expiry, nonce/session revocation as applicable.
export async function requireIdentity(request,verify){
 if(typeof verify!=="function") throw new Error("identity_provider_missing");
 const principal=await verify(request);
 if(!principal || typeof principal.subject!=="string" || !/^[A-Za-z0-9._:@-]{1,200}$/.test(principal.subject)) throw new Error("unauthorized");
 return Object.freeze({subject:principal.subject});
}
