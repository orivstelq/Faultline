#!/usr/bin/env node
import {parseArgs} from 'node:util';
import {mkdtemp, mkdir, writeFile, readFile, rm} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join,resolve} from 'node:path';
import {createHash,randomUUID} from 'node:crypto';
import {spawn} from 'node:child_process';
import assert from 'node:assert/strict';
import {Store,startServer} from './consumer.mjs';
import {independentObserver} from './observer.mjs';
import {GROUPS,EVENTS,EFFECTS,ORDERS,JOBS,SETTLEMENTS} from './model.mjs';
import {MAX_HISTORY} from './history.mjs';

const matrix=JSON.parse(await readFile(new URL('expectations.json',import.meta.url),'utf8'));
const SHA=data=>createHash('sha256').update(data).digest('hex');
const defaults={events:EVENTS,expectedDeliveries:EVENTS.length,effects:EFFECTS,jobs:JOBS,orders:ORDERS,settlements:SETTLEMENTS};
const one={events:[EVENTS[0]],expectedDeliveries:1,effects:[EFFECTS[0]],jobs:[JOBS[0]],orders:[['tenant-A','order-1',1,'open',2]],settlements:[SETTLEMENTS[0]]};

function runBinary(binary,args){
  return new Promise((resolve,reject)=>{
    const child=spawn(binary,args,{stdio:['ignore','pipe','pipe']});let stdout=[],size=0,stderr=[],diagnosticSize=0;
    const timer=setTimeout(()=>child.kill('SIGKILL'),20_000);
    child.stdout.on('data',chunk=>{size+=chunk.length;if(size>2*1024*1024)child.kill('SIGKILL');else stdout.push(chunk)});
    child.stderr.on('data',chunk=>{diagnosticSize+=chunk.length;if(diagnosticSize<65536)stderr.push(chunk)});
    child.once('error',()=>{clearTimeout(timer);reject(Error('candidate unavailable'))});
    child.once('close',(code)=>{clearTimeout(timer);try{resolve({code,decision:JSON.parse(Buffer.concat(stdout).toString('utf8')),diag:Buffer.concat(stderr).toString('utf8')})}catch{reject(Error('candidate produced no valid decision'))}});
  });
}

function scenario(origin,scope,seed,required,model){
  const assertions=[
    ['deliveries','/received',model.expectedDeliveries,'invariant'],['effects','/effects',model.effects.length,'invariant'],['jobs','/jobs',model.jobs.length,'invariant'],['expected-total','/total',model.orders.reduce((sum,row)=>sum+row[4],0),'invariant'],
    ['missing-effects','/missing_effects',0,'invariant'],['unexpected-effects','/unexpected_effects',0,'invariant'],['job-errors','/job_errors',0,'invariant'],['order-errors','/order_errors',0,'invariant'],['settlement-errors','/settlement_errors',0,'invariant'],['settled','/settled',true,'completion'],
  ].map(([public_id,path,equals,role])=>({public_id,path,equals,role}));
  if(required)assertions.push(
    {public_id:'history-version',path:'/history/version',equals:1},
    {public_id:'history-scope',path:'/history/scope',equals:scope},
    {public_id:'history-terminal',path:'/history/terminal',equals:true,role:'completion'},
    {public_id:'history-complete',path:'/history/complete',equals:true,role:'completion'},
    {public_id:'history-gaps',path:'/history/gaps',equals:0,role:'completion'},
    {public_id:'history-conflicts',path:'/history/conflicts',equals:0,role:'completion'},
    {public_id:'history-lower-bound',path:'/history/watermark',gte:model.effects.length,role:'completion'},
    {public_id:'history-upper-bound',path:'/history/watermark',lte:MAX_HISTORY,role:'completion'},
    {public_id:'history-violations',path:'/history/violations',equals:0},
  );
  return {version:1,public_scenario:'lifecycle-consumer',target:origin,request:{method:'POST',path:'/events',expected_statuses:[200],headers:{'Content-Type':'application/json'},event_bodies:model.events.map(e=>JSON.stringify(e))},execution:{request_count:model.events.length,concurrency:Math.min(2,model.events.length),schedule:{order:'listed',seed,max_jitter:'2ms'},limits:{request_timeout:'2s',overall_timeout:'5s',max_response_bytes:4096}},verification:{path:'/state',settle:{interval:'25ms',deadline:'500ms'}},state_assertions:assertions};
}
async function execute(binary,work,origin,scope,seed,required,model){
  const document=scenario(origin,scope,seed,required,model),raw=JSON.stringify(document),source=join(work,'scenario.json');
  await writeFile(source,raw,{mode:0o600});
  const policy={version:1,comparison:'none',runs:[{id:'lifecycle-consumer',revision:'lifecycle-v1',candidate:{path:'scenario.json',sha256:SHA(raw)},request_count:model.events.length,assertions:document.state_assertions.map(a=>({id:a.public_id,role:a.role||'invariant',operator:Object.keys(a).find(key=>['equals','gte','lte'].includes(key))}))}]};
  await writeFile(join(work,'policy.json'),JSON.stringify(policy),{mode:0o600});
  return runBinary(binary,['gate',join(work,'policy.json')]);
}
function summary(history,scope){if(!history)return {status:'unobserved'};const {scope:observed,...bounded}=history;return {...bounded,scope_matched:observed===scope,status:history.complete?'complete':'inconclusive'}}

async function trial(binary,base,seed,entry,model=defaults){
  const work=await mkdtemp(join(tmpdir(),'faultline-node-case-'));
  const scope=randomUUID(),store=new Store(join(work,'fixture.sqlite'),scope);
  const observe=independentObserver(scope,{...model,history:entry.history});
  let server;
  try{
    server=await startServer(store,observe,{mode:entry.mode});
    const result=await execute(binary,work,server.origin,scope,seed,entry.required,model);
    const report=result.decision.runs[0]?.candidate;
    const actual={name:entry.name,mode:entry.mode,seed,expected_status:entry.status,status:result.decision.status,exit:result.code,classification:entry.classification,reads:report?.counts.reads_completed??0,peak_client_in_flight:report?.peak_client_in_flight??0,assertions:report?.verification.assertions.map(a=>({id:a.public_id,outcome:a.outcome}))??[],history:entry.mode==='missing-observer'?{status:'unobserved'}:summary(observe(store).history,scope)};
    if(base){await writeFile(join(base,entry.name+'.json'),JSON.stringify(result.decision)+'\n',{flag:'wx'});await writeFile(join(base,entry.name+'-history.json'),JSON.stringify(actual.history)+'\n',{flag:'wx'})}
    return {actual,decision:result.decision};
  }finally{if(server)await server.close();store.close();await rm(work,{recursive:true,force:true})}
}
function qualify(entry,result){
  const {actual}=result;
  assert.equal(actual.status,entry.status,entry.name+' status');assert.equal(actual.exit,entry.exit,entry.name+' exit');
  for(const id of entry.mismatches||[])assert.equal(actual.assertions.find(a=>a.id===id)?.outcome,'mismatch',`${entry.name} ${id}`);
  if(entry.classification==='deterministic_fault')assert.equal(actual.reads,12);
  if(entry.name==='transient-history'){assert.equal(actual.history.complete,true);assert.equal(actual.history.violations,1)}
  if(entry.name==='transient-sampling')assert.equal(actual.history.status,'unobserved');
  if(entry.name==='history-gap')assert.ok(actual.history.gaps>0&&!actual.history.complete);
  if(entry.name==='history-conflict')assert.ok(actual.history.conflicts>0&&!actual.history.complete);
}
async function restart(binary,base,seed){
  const work=await mkdtemp(join(tmpdir(),'faultline-node-restart-')),scope=randomUUID(),path=join(work,'fixture.sqlite');
  let store=new Store(path,scope);let service;
  try{
    service=await startServer(store,independentObserver(scope,one),{loseAck:true});
    const first=await execute(binary,work,service.origin,scope,seed,true,one);
    assert.equal(first.code,4);assert.equal(first.decision.status,'INCONCLUSIVE');
    assert.equal(independentObserver(scope,one)(store).effects,1);
    await service.close();service=null;store.close();store=null;
    store=new Store(path,scope,{reopen:true});
    const retry={...one,expectedDeliveries:2};
    service=await startServer(store,independentObserver(scope,retry));
    const second=await execute(binary,work,service.origin,scope,seed,true,retry);
    assert.equal(second.code,0);assert.equal(second.decision.status,'PASS');
    const observation=independentObserver(scope,retry)(store);assert.equal(observation.effects,1);assert.equal(observation.history.watermark,1);
    if(base){await writeFile(join(base,'restart-uncertain.json'),JSON.stringify(first.decision)+'\n',{flag:'wx'});await writeFile(join(base,'restart-correct.json'),JSON.stringify(second.decision)+'\n',{flag:'wx'})}
    return [{name:'restart-uncertain',classification:'incomplete_observation',status:first.decision.status,exit:first.code},{name:'restart-correct',classification:'valid_control',status:second.decision.status,exit:second.code}];
  }finally{if(service)await service.close();if(store)store.close();await rm(work,{recursive:true,force:true})}
}
async function main(){
  const {values}=parseArgs({options:{binary:{type:'string'},case:{type:'string'},seed:{type:'string',default:'42'},evidence:{type:'string'},paired:{type:'boolean',default:false}}});
  if(!values.binary)throw Error('Specify --binary');const binary=resolve(values.binary),seed=Number(values.seed);
  if(!Number.isSafeInteger(seed)||seed<0)throw Error('Invalid seed');
  const base=values.evidence?resolve(values.evidence):null;if(base)await mkdir(base,{recursive:false,mode:0o700});
  if(values.case){const entry=matrix.cases.find(c=>c.name===values.case);if(!entry)throw Error('Unknown synthetic case');const result=await trial(binary,base,seed,entry);console.log(JSON.stringify(result.decision));return result.actual.exit??1}
  // Independent expected outcomes are frozen in expectations.json, with
  // separate dependency groups and per-tenant operation expectations.
  assert.ok(GROUPS.every((group,i)=>group.after.every(dep=>GROUPS.slice(0,i).some(previous=>previous.id===dep))));
  const observations=[];let failed=false;
  for(const entry of matrix.cases){const result=await trial(binary,base,seed,entry);observations.push(result.actual);try{qualify(entry,result)}catch(e){failed=true;console.error(String(e))}console.log(entry.name,result.actual.status,result.actual.exit)}
  // Two concurrently dispatched copies of the same transport identity.
  const concurrent={name:'concurrent-retry',mode:'correct',history:true,required:true,status:'PASS',exit:0,classification:'valid_control'};
  const concurrentResult=await trial(binary,base,seed,concurrent,{...one,events:[one.events[0],one.events[0]],expectedDeliveries:2});qualify(concurrent,concurrentResult);observations.push(concurrentResult.actual);
  observations.push(...await restart(binary,base,seed));
  if(values.paired){for(const pairedSeed of [7,42,99])for(let repeat=0;repeat<2;repeat++)for(const name of ['correct','double-drop','transient-history']){
    const entry=matrix.cases.find(c=>c.name===name),paired={...entry,name:`${name}-seed${pairedSeed}-r${repeat+1}`};
    const result=await trial(binary,base,pairedSeed,paired);observations.push(result.actual);try{qualify(paired,result)}catch(e){failed=true;console.error(String(e))}
  }}
  if(base)await writeFile(join(base,'matrix.json'),JSON.stringify({version:1,observations},null,2)+'\n',{flag:'wx'});
  return failed?1:0;
}
try{process.exitCode=await main()}catch(error){console.error('Lifecycle fixture failed:',error.message);process.exitCode=1}
