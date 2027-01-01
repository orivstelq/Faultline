#!/usr/bin/env python3
"""Validate frozen outcomes and historical report compatibility via binaries."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import signal
import subprocess
import time

ROOT=Path(__file__).resolve().parents[1]
PLAN=json.loads((ROOT/'docs/qualification/phase-3-plan.json').read_text())


def call(binary,*args):
    r=subprocess.run([str(binary),*map(str,args)],capture_output=True,text=True,timeout=15)
    try:doc=json.loads(r.stdout)
    except json.JSONDecodeError:doc=None
    return r.returncode,doc


def compatibility(base,candidate,baseline_source,evidence):
    names=['docs/report-example.json',*[str(p.relative_to(ROOT)) for p in sorted((ROOT/'docs/fixtures').glob('*.json'))]]
    checks=[]
    for name in names+['docs/report-schema-v1.json','docs/report-schema-v2.json','site/demo/capture.json']:
        actual=(ROOT/name).read_bytes();original=(baseline_source/name).read_bytes();assert actual==original,name
        checks.append({'fixture':name,'sha256':hashlib.sha256(actual).hexdigest(),'bytes_unchanged':True})
    for name in names:
        paths=[ROOT/name]
        assert call(base,'summarize',*paths)==call(candidate,'summarize',*paths),name
        for other in names:
            assert call(base,'diff',ROOT/name,ROOT/other)==call(candidate,'diff',ROOT/name,ROOT/other),(name,other)
    assert call(base,'summarize',*[ROOT/n for n in names])==call(candidate,'summarize',*[ROOT/n for n in names])
    (evidence/'compatibility.json').write_text(json.dumps({'fixtures':checks,'pairwise_comparisons':len(names)**2,'summaries':len(names)+1,'status':'PASS'},indent=2)+'\n')


def public_negative(candidate,adoption,evidence):
    source=adoption/'node-cases/double-drop.json';d=json.loads(source.read_text());assert d['status']=='FAIL'
    for name,mutate in [('false-pass',lambda value:value.update(status='PASS',exit_code=0)),('contradictory-count',lambda value:value['runs'][0]['candidate']['counts'].update(reads_completed=0))]:
        data=json.loads(source.read_text());mutate(data);path=evidence/f'{name}.json';path.write_text(json.dumps(data));code,_=call(candidate,'gate-report',path);assert code==1,(name,code)
    code,d=call(candidate,'reduce','--fixture','barrier','--timeout','1ns');assert code==4 and d['status']=='unreproduced'
    (evidence/'reduction-deadline.json').write_text(json.dumps(d)+'\n')
    # The signal is sent only to the owned child; if it completed first, retain
    # the observation and try again. No other process is affected.
    attempts=[]
    for pause in (0.015,0.01,0.02):
        process=subprocess.Popen([str(candidate),'reduce','--fixture','scheduler','--trials','64','--requests','512'],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True)
        time.sleep(pause)
        if process.poll() is None:process.send_signal(signal.SIGINT)
        out,_=process.communicate(timeout=10)
        attempts.append({'exit':process.returncode,'pause_ms':pause*1000})
        if process.returncode==130:
            (evidence/'reduction-interrupted.json').write_text(out);break
    (evidence/'interruption-attempts.json').write_text(json.dumps(attempts,indent=2)+'\n')
    assert any(a['exit']==130 for a in attempts),attempts


def evaluate(adoption,cost,evidence):
    outcomes=[]
    for name,expected in PLAN['mandatory_cases']['postgres'].items():
        d=json.loads((adoption/'postgres-cases'/f'{name}.json').read_text())
        classification='deterministic_fault' if expected=='FAIL' else 'valid_control' if expected=='PASS' else 'incomplete_observation'
        outcomes.append({'pipeline':'postgres','case':name,'expected':expected,'actual':d['status'],'classification':classification})
    observations=json.loads((adoption/'node-cases/matrix.json').read_text())['observations']
    for row in observations:
        wanted=row.get('expected_status','INCONCLUSIVE' if row['name']=='restart-uncertain' else 'PASS')
        outcomes.append({'pipeline':'lifecycle','case':row['name'],'expected':wanted,'actual':row['status'],'classification':row['classification']})
    for name,expected in PLAN['mandatory_cases']['team'].items():
        d=json.loads((adoption/'team-cases'/name/'decision.json').read_text())
        outcomes.append({'pipeline':'team','case':name,'expected':expected,'actual':d['status'],'classification':'deterministic_fault' if expected=='FAIL' else 'valid_control' if expected=='PASS' else 'canceled' if expected=='CANCELED' else 'incomplete_observation'})
    for name,expected in PLAN['mandatory_cases']['runner_without_gate'].items():
        data=json.loads((adoption/'team-cases'/name/'runner-status.json').read_text());assert data['status']==expected['status'] and data['exit_code']==expected['exit_code']
        outcomes.append({'pipeline':'runner','case':name,'expected':expected['status'],'actual':data['status'],'classification':'infrastructure_error' if name=='failed-setup' else 'incomplete_observation'})
    for pipeline,path in [('postgres',adoption/'clean-team/artifacts/decision.json'),('lifecycle',adoption/'node-cases/double-drop.json')]:
        d=json.loads(path.read_text());checks={a['public_id']:a['outcome'] for a in d['runs'][0]['candidate']['verification']['assertions']}
        assert d['status']=='FAIL' and checks['missing-effects']==checks['unexpected-effects']=='mismatch',pipeline
    counts=Counter();failures=[]
    for row in outcomes:
        kind,actual=row['classification'],row['actual']
        if kind=='deterministic_fault':counts['detected_faults' if actual=='FAIL' else 'misses' if actual=='PASS' else 'unresolved_faults']+=1
        if kind=='valid_control':counts['valid_controls_passed' if actual=='PASS' else 'false_blocks']+=1
        if actual=='INCONCLUSIVE':counts['inconclusive']+=1
        if actual=='ERROR':counts['infrastructure_errors']+=1
        if actual=='CANCELED':counts['canceled']+=1
        if kind=='sampling_unobserved':counts['sampling_only_unobserved']+=1
        if actual!=row['expected']:failures.append(row)
    recurrence=defaultdict(lambda:{'matched':0,'trials':0})
    for row in json.loads((adoption/'postgres-paired/matrix.json').read_text()):
        key=f"postgres/{row['mode']}/seed{row['seed']}";recurrence[key]['trials']+=1;recurrence[key]['matched']+=row['status']==('PASS' if row['mode']=='correct' else 'FAIL')
    for row in observations:
        if '-seed' not in row['name']:continue
        key='lifecycle/'+row['name'].rsplit('-r',1)[0];recurrence[key]['trials']+=1;recurrence[key]['matched']+=row['status']==row['expected_status']
    for path in sorted(cost.glob('reduce-*.json')):
        item=json.loads(path.read_text());fixture=item['fixture'];key='reducer/'+fixture+'/seed'+item['seed'];recurrence[key]['trials']+=1;recurrence[key]['matched']+=item['status']=='reproduced'
        if fixture!='scheduler':assert item['status']=='reproduced' and item['reduced']['deliveries']==['A','A'] and item['one_minimal'],path.name
    for path in sorted(cost.glob('replay-*.json')):
        item=json.loads(path.read_text());key='replay/'+item['fixture']+'/seed'+item['seed'];recurrence[key]['trials']+=1;recurrence[key]['matched']+=item['status']=='reproduced'
        if item['fixture']!='scheduler':assert item['status']=='reproduced' and not item['one_minimal'],path.name
    for key,item in recurrence.items():
        if 'scheduler' not in key:assert item['matched']==item['trials'],(key,item)
    report={'version':1,'counts':dict(counts),'outcomes':outcomes,'mismatches':failures,'paired_frequency':dict(recurrence)}
    (evidence/'qualification-matrix.json').write_text(json.dumps(report,indent=2)+'\n')
    print('Qualification:',dict(counts),'mismatches',len(failures))
    assert not failures and not counts['misses'] and not counts['false_blocks']


def main():
    p=argparse.ArgumentParser();p.add_argument('baseline',type=Path);p.add_argument('candidate',type=Path);p.add_argument('baseline_source',type=Path);p.add_argument('adoption',type=Path);p.add_argument('cost',type=Path);p.add_argument('evidence',type=Path);args=p.parse_args()
    evidence=args.evidence.resolve();evidence.mkdir(parents=True,exist_ok=False)
    compatibility(args.baseline.resolve(),args.candidate.resolve(),args.baseline_source,evidence)
    public_negative(args.candidate.resolve(),args.adoption,evidence)
    evaluate(args.adoption,args.cost,evidence)


if __name__=='__main__':main()
