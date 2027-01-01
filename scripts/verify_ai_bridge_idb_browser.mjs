// Node 22 built-ins only; isolated real Chrome and two actual tabs.
import {createServer} from "node:http";
import {mkdtemp,readFile,rm} from "node:fs/promises";
import {tmpdir} from "node:os";
import {join} from "node:path";
import {spawn,spawnSync} from "node:child_process";
import {once} from "node:events";
import {setTimeout as sleep} from "node:timers/promises";
import assert from "node:assert/strict";
const names=new Set(["/receipt.browser.html","/receipt.browser.mjs","/indexeddb-receipt-fixture.mjs"]);
const server=createServer(async(req,res)=>{
 if(req.method!=="GET"||!names.has(req.url)){res.writeHead(404);res.end();return}
 try{
  const bytes=await readFile(new URL("../evaluation/ai-bridge"+req.url,import.meta.url));
  res.writeHead(200,{"Content-Type":req.url.endsWith(".html")?"text/html; charset=utf-8":"text/javascript; charset=utf-8","Content-Security-Policy":"default-src 'none'; script-src 'self'; connect-src 'none'; base-uri 'none'; frame-ancestors 'none'","Cache-Control":"no-store"});
  res.end(bytes);
 }catch{res.writeHead(500);res.end()}
});
const chrome=["google-chrome","google-chrome-stable","chromium"].find(n=>spawnSync(n,["--version"],{stdio:"ignore"}).status===0);
if(!chrome)throw Error("Chrome required, no silent skip");
const profile=await mkdtemp(join(tmpdir(),"af-ai-idb-"));
let child;
const clients=[];
async function poll(fn,ms=15000){
 const until=Date.now()+ms;
 while(Date.now()<until){try{const v=await fn();if(v)return v}catch{}await sleep(100)}
 throw Error("browser readiness timeout");
}
async function connect(url){
 const ws=new WebSocket(url);
 await new Promise((resolve,reject)=>{
  ws.addEventListener("open",resolve,{once:true});ws.addEventListener("error",reject,{once:true});
 });
 let seq=0;
 const pending=new Map();
 const events=new Map();
 ws.addEventListener("message",e=>{
  const m=JSON.parse(e.data);
  if(m.id&&pending.has(m.id)){
   const p=pending.get(m.id);pending.delete(m.id);clearTimeout(p.timer);
   if(m.error)p.reject(Error(m.error.message));else p.resolve(m.result);
  }else if(m.method&&events.has(m.method)){
   const handlers=events.get(m.method);events.delete(m.method);for(const f of handlers)f(m.params);
  }
 });
 function send(method,params={}){
  return new Promise((resolve,reject)=>{
   const id=++seq,timer=setTimeout(()=>{pending.delete(id);reject(Error("CDP timeout "+method))},20000);
   pending.set(id,{resolve,reject,timer});ws.send(JSON.stringify({id,method,params}));
  });
 }
 function event(method){
  return new Promise((resolve,reject)=>{
   const timer=setTimeout(()=>reject(Error("CDP event timeout "+method)),20000);
   const f=v=>{clearTimeout(timer);resolve(v)};
   events.set(method,[...(events.get(method)??[]),f]);
  });
 }
 async function evaluate(expression){
  const v=await send("Runtime.evaluate",{expression,awaitPromise:true,returnByValue:true});
  if(v.exceptionDetails)throw Error(v.exceptionDetails.exception?.description??v.exceptionDetails.text);
  return v.result.value;
 }
 const api={send,event,evaluate,close:()=>ws.close()};
 clients.push(api);await send("Page.enable");return api;
}
try{
 server.listen(0,"127.0.0.1");await once(server,"listening");
 const page="http://127.0.0.1:"+server.address().port+"/receipt.browser.html";
 child=spawn(chrome,["--headless=new","--disable-gpu","--disable-dev-shm-usage","--disable-background-networking","--no-first-run","--no-default-browser-check","--remote-debugging-port=0","--remote-debugging-address=127.0.0.1","--user-data-dir="+profile,"about:blank"],{stdio:"ignore"});
 const port=await poll(async()=>Number((await readFile(join(profile,"DevToolsActivePort"),"utf8")).split("\n")[0]));
 async function tab(){
  const res=await fetch("http://127.0.0.1:"+port+"/json/new?"+encodeURIComponent(page),{method:"PUT",signal:AbortSignal.timeout(5000)});
  if(!res.ok)throw Error("new tab failed");
  const c=await connect((await res.json()).webSocketDebuggerUrl);
  await poll(()=>c.evaluate("typeof window.runSeed === 'function'"));
  return c;
 }
 const a=await tab(),seed=await a.evaluate("window.runSeed()");
 assert.equal(seed.saved.revision,1);
 const loaded=a.event("Page.loadEventFired");await a.send("Page.reload",{ignoreCache:true});await loaded;
 await poll(()=>a.evaluate("typeof window.runReload === 'function'"));
 assert.equal(await a.evaluate("window.runReload("+JSON.stringify(seed)+")"),true);
 const b=await tab();
 assert.deepEqual(await Promise.all([a.evaluate("window.runRace()"),b.evaluate("window.runRace()")]),[2,2]);
 const race=await Promise.all([a.evaluate("window.commitRace()"),b.evaluate("window.commitRace()")]);
 assert.deepEqual(race.map(x=>x.status).sort(),["committed","conflict"]);
 assert.deepEqual(await b.evaluate("window.checkRace()"),{revision:3,records:3,receipts:3});
 console.log("PASS: real IndexedDB abort, response loss, exact replay, duplicate review, permission, expiry, cancel, reload and two-tab CAS");
}finally{
 for(const c of clients)c.close();
 if(child&&child.exitCode===null&&child.signalCode===null){child.kill();await Promise.race([once(child,"exit"),sleep(5000)]);if(child.exitCode===null&&child.signalCode===null)child.kill("SIGKILL")}
 server.closeAllConnections();server.close();
 await rm(profile,{recursive:true,force:true,maxRetries:3,retryDelay:200});
}
