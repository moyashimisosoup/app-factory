// Public, no-data health endpoint only. No authentication bypass or data endpoint.
function reply(body,status=200) {
  return new Response(JSON.stringify(body),{status,headers:{"Content-Type":"application/json; charset=utf-8","Cache-Control":"no-store","X-Content-Type-Options":"nosniff"}});
}
export default {
  async fetch(request,env) {
    if (request.method!=="GET") return reply({error:"method_not_allowed"},405);
    if (new URL(request.url).pathname!=="/health") return reply({error:"not_found"},404);
    if (!["staging","production"].includes(env.ENVIRONMENT)||!/^APP-[0-9]{3,8}$/.test(env.APP_ID)) return reply({error:"configuration_error"},503);
    return reply({status:"ok",app_id:env.APP_ID,environment:env.ENVIRONMENT});
  }
};
