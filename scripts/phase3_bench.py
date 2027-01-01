#!/usr/bin/env python3
"""Predeclared paired local cost qualification; preserve all raw samples."""
import argparse
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import re
import shutil
import statistics
import subprocess
import tempfile
import threading
import time

ROOT=Path(__file__).resolve().parents[1]
QUALIFICATION=json.loads((ROOT/'docs/qualification/phase-3-plan.json').read_text())
PLAN=QUALIFICATION['before_measurement']
PACING=QUALIFICATION.get('pacing_amendment',{})


class Fixture:
    def __init__(self,count,delay):
        self.received=0;self.last=0;lock=threading.Lock();outer=self
        class Handler(BaseHTTPRequestHandler):
            def log_message(self,*_):pass
            def do_POST(self):
                length=int(self.headers.get('Content-Length','0'))
                if self.path!='/events' or not 0<=length<=1024:self.send_error(400);return
                self.rfile.read(length)
                with lock:outer.received+=1;outer.last=time.monotonic()
                self.send_response(200);self.send_header('Content-Length','0');self.end_headers()
            def do_GET(self):
                if self.path!='/state':self.send_error(404);return
                with lock:payload=json.dumps({'received':outer.received,'settled':outer.received==count and time.monotonic()-outer.last>=delay}).encode()
                self.send_response(200);self.send_header('Content-Length',str(len(payload)));self.end_headers();self.wfile.write(payload)
        class Server(ThreadingHTTPServer):
            request_queue_size=128
            daemon_threads=False
            def handle_error(self,*_):pass
        self.server=Server(('127.0.0.1',0),Handler)
        self.thread=threading.Thread(target=self.server.serve_forever,kwargs={'poll_interval':0.005})
    def __enter__(self):
        self.thread.start();return f'http://127.0.0.1:{self.server.server_port}'
    def __exit__(self,*_):
        self.server.shutdown();self.thread.join();self.server.server_close()


def scenario(origin,n,c,path):
    doc={'version':1,'public_scenario':'scale-contract','target':origin,'request':{'method':'POST','path':'/events','expected_statuses':[200],'body':'scale-synthetic'},'execution':{'request_count':n,'concurrency':c,'limits':{'request_timeout':'2s','overall_timeout':'10s','max_response_bytes':1024}},'verification':{'path':'/state','settle':{'interval':'25ms','deadline':'1s'}},'state_assertions':[{'public_id':'received','path':'/received','equals':n},{'public_id':'settled','path':'/settled','equals':True,'role':'completion'}]}
    raw=json.dumps(doc);path.write_text(raw)
    return {'version':1,'comparison':'none','runs':[{'id':'scale-contract','revision':'scale-v1','candidate':{'path':path.name,'sha256':hashlib.sha256(raw.encode()).hexdigest()},'request_count':n,'assertions':[{'id':'received','role':'invariant','operator':'equals'},{'id':'settled','role':'completion','operator':'equals'}]}]}


def command(binary,args,expected=0):
    started=time.perf_counter_ns()
    result=subprocess.run(['/usr/bin/time','-l',str(binary),*map(str,args)],capture_output=True,text=True,timeout=30)
    elapsed=(time.perf_counter_ns()-started)/1e6
    rss=re.search(r'(?m)^\s*(\d+)\s+maximum resident set size',result.stderr)
    try:doc=json.loads(result.stdout)
    except json.JSONDecodeError:doc=None
    return {'wall_ms':elapsed,'rss_bytes':int(rss.group(1)) if rss else None,'bytes':len(result.stdout.encode()),'exit':result.returncode,'expected_exit':expected},doc,result.stderr


def record(log,row,document,diagnostic,work):
    if row['exit']!=row['expected_exit']:
        row['anomaly']=True
        (work/f"anomaly-{row['id']}.json").write_text(json.dumps({'row':row,'report':document,'diagnostic':diagnostic[:4096]})+'\n')
    log.write(json.dumps(row)+'\n');log.flush()


def run_scale(base,candidate,work):
    work.mkdir();rows=[];representatives={};seq=0
    with (work/'scale.jsonl').open('w') as log,tempfile.TemporaryDirectory(prefix='faultline-scale-') as tmp:
        scenario_path=Path(tmp)/'scenario.json';policy_path=Path(tmp)/'policy.json'
        since_pause=0
        def pace(n):
            nonlocal since_pause
            limit=PACING.get('planned_deliveries_per_cooldown',10**9)
            if since_pause+n>limit:
                seconds=PACING.get('cooldown_seconds',0)
                started=time.perf_counter_ns();time.sleep(seconds)
                log.write(json.dumps({'stage':'pacing','planned_since_pause':since_pause,'wait_ms':(time.perf_counter_ns()-started)/1e6})+'\n');log.flush()
                since_pause=0
            since_pause+=n
        def measured(stage,variant,binary,args,n,c,kind,repeat,expected=0,meta=None):
            nonlocal seq
            row,document,diag=command(binary,args,expected);seq+=1;row.update(id=seq,stage=stage,variant=variant,n=n,concurrency=c,kind=kind,repeat=repeat)
            if meta:row.update(meta)
            if stage in ('run','gate') and document:
                report=document['runs'][0]['candidate'] if stage=='gate' and document.get('runs') else document
                if 'deliveries' in report:
                    last=max(d['completion_offset_ns'] for d in report['deliveries'])/1e6
                    sample=report.get('evidence',{}).get('last_sample_ns')
                    row.update(execution_client_ms=last,observation_ms=sample/1e6-last if sample is not None else None,peak_client_in_flight=report['peak_client_in_flight'],verdict=report['verification']['verdict'],reads=report['counts']['reads_completed'])
                    if row['reads']!=n or row['verdict']!='PASS':row['expected_exit']=0;row['unexpected_observation']=True
            if row.get('unexpected_observation'):
                (work/f'anomaly-{seq}.json').write_text(json.dumps({'row':row,'report':document,'diagnostic':diag[:4096]}))
            record(log,row,document,diag,work);rows.append(row)
            return document
        for n in PLAN['sizes']:
            for c in range(1,min(32,n)+1):
                reps=PLAN['paired_repetitions'] if c in PLAN['repeated_concurrency'] else PLAN['extra_sweep_repetitions']
                for repeat in range(reps):
                    versions=[('baseline',base),('candidate',candidate)]
                    if repeat%2:versions.reverse()
                    for variant,binary in versions:
                        scenario('http://127.0.0.1:1',n,c,scenario_path)
                        measured('plan',variant,binary,['plan',scenario_path],n,c,'fast',repeat)
                        pace(n)
                        setup=time.perf_counter_ns();fixture=Fixture(n,0)
                        with fixture as origin:
                            setup_ms=(time.perf_counter_ns()-setup)/1e6;scenario(origin,n,c,scenario_path)
                            document=measured('run',variant,binary,['run',scenario_path,'--format','json'],n,c,'fast',repeat,meta={'reset_setup_ms':setup_ms})
                            if c==min(32,n) and repeat==0 and document: representatives[(n,variant)]=document
                            stopped=time.perf_counter_ns()
                        log.write(json.dumps({'stage':'reset','variant':variant,'n':n,'concurrency':c,'repeat':repeat,'teardown_ms':(time.perf_counter_ns()-stopped)/1e6})+'\n')
            c=min(32,n)
            for repeat in range(PLAN['delayed_repetitions']):
                versions=[('baseline',base),('candidate',candidate)]
                if repeat%2:versions.reverse()
                for variant,binary in versions:
                    pace(n)
                    with Fixture(n,PLAN['delayed_worker_ms']/1000) as origin:
                        scenario(origin,n,c,scenario_path)
                        measured('run',variant,binary,['run',scenario_path,'--format','json'],n,c,'delayed',repeat)
            for c in sorted({1,min(32,n)}):
                for repeat in range(PLAN['paired_repetitions']):
                    pace(n)
                    with Fixture(n,0) as origin:
                        policy=scenario(origin,n,c,scenario_path);policy_path.write_text(json.dumps(policy))
                        decision=measured('gate','candidate',candidate,['gate',policy_path],n,c,'fast',repeat)
                        if decision:
                            decision_path=Path(tmp)/'decision.json';decision_path.write_text(json.dumps(decision))
                            measured('gate-import','candidate',candidate,['gate-report',decision_path],n,c,'fast',repeat)
            if all((n,v) in representatives for v in ['baseline','candidate']):
                paths=[]
                for variant in ['baseline','candidate']:
                    path=work/f'representative-{n}-{variant}.json';path.write_text(json.dumps(representatives[(n,variant)]));paths.append(path)
                for repeat in range(PLAN['paired_repetitions']):
                    versions=[('baseline',base),('candidate',candidate)]
                    if repeat%2:versions.reverse()
                    for variant,binary in versions:
                        measured('diff',variant,binary,['diff',*paths],n,min(32,n),'fast',repeat)
                        measured('summarize4',variant,binary,['summarize',*paths,*paths],n,min(32,n),'fast',repeat)
            print('Scale complete:',n,flush=True)
        for fixture in ['compensated','barrier','scheduler']:
            for seed in PLAN['paired_seeds']:
                for repeat in range(PLAN['seed_repetitions']):
                    pace(512)
                    metric,document,diag=command(candidate,['reduce','--fixture',fixture,'--seed',seed]);seq+=1
                    if fixture=='scheduler' and metric['exit']==4:metric['expected_exit']=4
                    metric.update(id=seq,stage='reduce',variant='candidate',fixture=fixture,seed=seed,repeat=repeat)
                    record(log,metric,document,diag,work);rows.append(metric)
                    path=work/f'reduce-{fixture}-{seed}-{repeat}.json';path.write_text(json.dumps(document))
                    if document and document['status']=='reproduced':
                        pace(36)
                        replay,rdoc,diag=command(candidate,['reduce','--replay',path]);seq+=1
                        if fixture=='scheduler' and replay['exit']==4:replay['expected_exit']=4
                        replay.update(id=seq,stage='reduce-replay',variant='candidate',fixture=fixture,seed=seed,repeat=repeat)
                        record(log,replay,rdoc,diag,work);rows.append(replay)
                        (work/f'replay-{fixture}-{seed}-{repeat}.json').write_text(json.dumps(rdoc))
                        if replay['exit']==0:
                            assert rdoc['original']==document['reduced'];assert rdoc['predicate']==document['predicate'];assert not rdoc['one_minimal']
    from collections import defaultdict
    buckets=defaultdict(list)
    for row in rows:
        if row['stage'] in ['plan','run','diff','summarize4','gate','gate-import'] and row['concurrency'] in PLAN['repeated_concurrency']:
            buckets[(row['stage'],row['n'],row['concurrency'],row['kind'],row['variant'])].append(row)
    summary=[];triage=[]
    for key,samples in sorted(buckets.items()):
        fields={f:round(statistics.median(r[f] for r in samples if r.get(f) is not None),3) for f in ['wall_ms','rss_bytes','bytes','execution_client_ms','observation_ms'] if any(r.get(f) is not None for r in samples)}
        summary.append(dict(zip(['stage','n','concurrency','kind','variant'],key),samples=len(samples),**fields))
        if key[-1]=='candidate' and (*key[:-1],'baseline') in buckets:
            old=statistics.median(r['wall_ms'] for r in buckets[(*key[:-1],'baseline')]);new=fields['wall_ms'];t=PLAN['triage']
            if new>old*(1+t['cli_median_relative_increase']) and new-old>=t['cli_median_absolute_increase_ms']:triage.append({'stage':key[0],'n':key[1],'concurrency':key[2],'kind':key[3],'baseline_ms':old,'candidate_ms':new})
    (work/'scale-summary.json').write_text(json.dumps({'rows':summary,'triage':triage,'samples':len(rows),'anomalies':[r for r in rows if r.get('anomaly') or r.get('unexpected_observation')]},indent=2)+'\n')
    if any(r.get('anomaly') or r.get('unexpected_observation') for r in rows):raise SystemExit('Unexpected cost-run outcome; anomalies retained')


def components(baseline_root,work):
    shutil.copy2(ROOT/'internal/report/qualification_bench_test.go',baseline_root/'internal/report/qualification_bench_test.go')
    for repeat in range(PLAN['component_benchmark_repetitions']):
        versions=[('baseline',baseline_root),('candidate',ROOT)]
        if repeat%2:versions.reverse()
        for variant,path in versions:
            output=work/f'component-{variant}-{repeat}.txt'
            with output.open('w') as log:
                subprocess.run(['go','test','-run','^$','-bench','^BenchmarkQualification$','-benchtime',f"{PLAN['component_bench_time_ms']}ms",'-count=1','-benchmem','./internal/report'],cwd=path,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=180)
    from collections import defaultdict
    results=defaultdict(list)
    for path in work.glob('component-*.txt'):
        variant=path.name.split('-')[1]
        for line in path.read_text().splitlines():
            if line.startswith('BenchmarkQualification/'):
                fields=line.split();key=fields[0].rsplit('-',1)[0];results[(key,variant)].append((float(fields[2]),int(fields[4]),int(fields[6])))
    rows=[];flagged=[]
    for (key,variant),samples in sorted(results.items()):
        metrics=[statistics.median(column) for column in zip(*samples)]
        rows.append({'workload':key,'variant':variant,'samples':len(samples),'ns_op':metrics[0],'bytes_op':metrics[1],'allocations_op':metrics[2]})
        if variant=='candidate':
            old=statistics.median(x[1] for x in results[(key,'baseline')]);t=PLAN['triage']
            if metrics[1]>old*(1+t['component_allocation_relative_increase']) and metrics[1]-old>=t['component_allocation_absolute_increase_bytes']:flagged.append({'workload':key,'baseline_bytes':old,'candidate_bytes':metrics[1]})
    (work/'component-summary.json').write_text(json.dumps({'rows':rows,'allocation_triage':flagged},indent=2)+'\n')


def main():
    parser=argparse.ArgumentParser();parser.add_argument('baseline',type=Path);parser.add_argument('candidate',type=Path);parser.add_argument('baseline_source',type=Path);parser.add_argument('evidence',type=Path);args=parser.parse_args()
    run_scale(args.baseline.resolve(),args.candidate.resolve(),args.evidence.resolve());components(args.baseline_source.resolve(),args.evidence.resolve())


if __name__=='__main__':main()
