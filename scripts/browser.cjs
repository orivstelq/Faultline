// Optional integration check. Use an installed playwright-core and local Chromium.
const engine = process.env.ENGINE || "chromium";
const browserType = require("playwright-core")[engine];
const {spawn} = require("node:child_process");
const fs = require("node:fs");
const assert = require("node:assert/strict");
const [binary, directory, capture] = process.argv.slice(2);
const path = name => directory + "/" + name + ".json";
function fixture(){
  const r=JSON.parse(fs.readFileSync("docs/report-example.json"));
  const d=r.deliveries[0];
  r.deliveries=[]; r.plan.entries=[]; r.verification.assertions=[];
  r.plan.concurrency=1; r.peak_client_in_flight=1; r.max_batch_dispatch_spread_ns=0;
  for(let i=1;i<=1000;i++){
    r.deliveries.push({...d,sequence:i,dispatch_order:i,completion_order:i,
      dispatch_offset_ns:i*2000000,completion_offset_ns:i*2000000+d.duration_ns});
    r.plan.entries.push({sequence:i,id:i,batch:i,delay_ns:0});
    r.verification.assertions.push({id:i,outcome:"matched"});
  }
  r.counts.planned=r.counts.attempted=r.counts.headers_received=r.counts.reads_completed=r.counts.assertions.matched=1000;
  return JSON.stringify(r);
}
async function measure(page){
  const data=fixture();
  // Isolate the embedded renderer from file and network round trips.
  for(let i=0;i<6;i++){
    const sample=await page.evaluate(async data=>{
      const start=performance.now();
      showReport(data,"benchmark.json");
      const height=document.body.offsetHeight;
      const layout=performance.now()-start;
      await new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)));
      return {layout,frame:performance.now()-start,nodes:document.querySelectorAll("*").length,
        heap:performance.memory?.usedJSHeapSize,height};
    },data);
    console.log(JSON.stringify(sample));
  }
}
async function main(){
 const proc=spawn(binary,["ui",...(capture?["--report",path("inventory")]:[])]);
 let browser;
 try{
 const origin=await new Promise((resolve,reject)=>{
   proc.stdout.once("data",s=>resolve(String(s).match(/http:\/\/127\.0\.0\.1:\d+\//)[0]));
   proc.once("exit",()=>reject(Error("listener unavailable")));proc.once("error",reject);
 });
 browser=await browserType.launch(engine === "chromium" ? {executablePath:process.env.CHROME,args:["--enable-precise-memory-info"]} : {});
 const page=await browser.newPage({viewport:{width:1360,height:760},colorScheme:"light",reducedMotion:"reduce"});
 page.setDefaultTimeout(5000);
 const errors=[];
 page.on("pageerror",e=>errors.push(e.message));
 page.on("request",r=>{if(!r.url().startsWith(origin))errors.push(r.url())});
 await page.goto(origin);
 if(capture) await inspect(page);
 else await measure(page);
 assert.deepEqual(errors,[]);
 }finally{proc.kill("SIGINT");await browser?.close()}
}
main().catch(e=>{console.error(e);process.exitCode=1});

async function inspect(page) {
 const shot=async name=>{
   assert(await page.evaluate(()=>document.body.scrollWidth<=innerWidth));
   await page.screenshot({path:capture+"/"+name+".png",fullPage:true});
 };
 const upload=async(id,name)=>page.setInputFiles("#"+id,path(name));
 await page.waitForSelector(".trace-mark");
 for (const colorScheme of ["dark","light"]) {
   await page.emulateMedia({colorScheme});
   const minimum=await page.evaluate(()=>{
     const probe=document.createElement("span");
     document.body.append(probe);
     const luminance=token=>{
       probe.style.color="var(--"+token+")";
       const rgb=getComputedStyle(probe).color.match(/\d+/g).map(x=>Number(x)/255)
         .map(x=>x<=.04045?x/12.92:((x+.055)/1.055)**2.4);
       return rgb[0]*.2126+rgb[1]*.7152+rgb[2]*.0722;
     };
     const ratios=[];
     for(const bg of ["surface","canvas","selected"]) for(const fg of ["text","muted","good","bad","warn"]){
       const a=luminance(bg),b=luminance(fg);
       ratios.push((Math.max(a,b)+.05)/(Math.min(a,b)+.05));
     }
     probe.remove();
     return Math.min(...ratios);
   });
   assert(minimum>=4.5);
   console.log(engine,colorScheme,"minimum sampled text contrast",minimum);
 }
 assert.equal(await page.locator(".trace-mark").count(),12);
 await shot("overview");
 await page.selectOption("#delivery-sort","dispatch_order");
 await page.focus(".trace-mark");
 await page.keyboard.press("ArrowDown");
 assert.equal(await page.locator(".selected td:nth-child(6)").textContent(),"2");
 await page.emulateMedia({colorScheme:"dark"});
 await shot("timeline");
 await page.focus("#tab-deliveries");
 await page.keyboard.press("ArrowRight");
 await page.waitForSelector("#assertion-rows tr");
 assert.equal(await page.evaluate(()=>document.activeElement.id),"tab-assertions");
 assert(await page.locator("#tab-assertions").evaluate(el=>getComputedStyle(el).outlineStyle!=="none"));
 await shot("invariants");
 await page.fill("#find-id","stock");
 assert.equal(await page.locator("#assertion-rows tr").count(),2);
 await upload("second","oversell");
 await page.waitForSelector("#pairs tr");
 assert.equal(await page.textContent("#change"),"observed degradation");
 await page.emulateMedia({colorScheme:"light"});
 await shot("comparison");
 await upload("file","fulfillment");
 await page.waitForFunction(()=>document.querySelector("#identity").textContent==="fulfillment");
 await page.click("#tab-raw");
 for(const key of ["plan","deliveries","counts","evidence","verification"]){
   await page.selectOption("#section",key);
   JSON.parse(await page.textContent("#raw-source"));
 }
 await page.fill("#query","completion");
 await shot("explorer");
 if(engine==="chromium"){
   await page.context().grantPermissions(["clipboard-read","clipboard-write"]);
   await page.click("#copy-section");
   assert.equal(await page.evaluate(()=>navigator.clipboard.readText()),await page.textContent("#raw-source"));
 }
 await page.setViewportSize({width:390,height:844});
 await page.click("#tab-deliveries");
 await shot("mobile");
 await upload("second","stalled");
 await page.waitForSelector("#pairs tr");
 assert.equal(await page.textContent("#change"),"changed evidence");
 await page.setInputFiles("#file",{name:"invalid.json",mimeType:"application/json",buffer:Buffer.from("{}")});
 await page.waitForSelector('#status[data-kind="error"]');
 assert.equal(await page.textContent("#identity"),"fulfillment");
 await page.setInputFiles("#file",{name:"large.json",mimeType:"application/json",buffer:Buffer.from(fixture())});
 await page.waitForFunction(()=>document.querySelector("#source").textContent==="large.json");
 await page.click("#next");
 assert.equal(await page.textContent("#delivery-rows th"),"#51");
 await page.click("#tab-assertions");
 await page.click("#assertion-next");
 assert.equal(await page.textContent("#assertion-rows th"),"#101");
 const exact=JSON.parse(fixture());
 exact.deliveries=exact.deliveries.slice(0,1);
 exact.plan.entries=exact.plan.entries.slice(0,1);
 exact.counts.planned=exact.counts.attempted=exact.counts.reads_completed=exact.counts.headers_received=1;
 Object.assign(exact.deliveries[0],{dispatch_offset_ns:0,completion_offset_ns:123456789,duration_ns:123456789});
 const wire=JSON.stringify(exact).replaceAll("123456789","9007199254740993");
 await page.setInputFiles("#file",{name:"exact.json",mimeType:"application/json",buffer:Buffer.from(wire)});
 await page.waitForFunction(()=>document.querySelector("#source").textContent==="exact.json");
 assert((await page.textContent("#interval")).includes("9007199254740993 ns"));
 console.log(engine,"browser integration passed");
}
