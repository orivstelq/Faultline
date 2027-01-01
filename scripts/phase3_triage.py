#!/usr/bin/env python3
"""Repeat only predeclared cost flags with the same workloads, retaining noise."""
import argparse
import json
from pathlib import Path
import statistics
import tempfile
import time
from phase3_bench import Fixture,scenario,command,PLAN


def main():
    p=argparse.ArgumentParser();p.add_argument('baseline',type=Path);p.add_argument('candidate',type=Path);p.add_argument('cost',type=Path);p.add_argument('evidence',type=Path);args=p.parse_args()
    out=args.evidence;out.mkdir(parents=True,exist_ok=False);flags=json.loads((args.cost/'scale-summary.json').read_text())['triage'];all_rows=[];findings=[]
    with tempfile.TemporaryDirectory(prefix='faultline-triage-') as temp:
        path=Path(temp)/'scenario.json';since=0
        for flag in flags:
            if flag['stage']!='run':
                findings.append({'flag':flag,'status':'unresolved_nonrun'});continue
            n,c=flag['n'],flag['concurrency'];delay=PLAN['delayed_worker_ms']/1000 if flag['kind']=='delayed' else 0;rows=[]
            for repeat in range(5):
                versions=[('baseline',args.baseline.resolve()),('candidate',args.candidate.resolve())]
                if repeat%2:versions.reverse()
                for variant,binary in versions:
                    if since+n>4000:time.sleep(10);since=0
                    since+=n
                    with Fixture(n,delay) as origin:
                        scenario(origin,n,c,path);row,report,diag=command(binary,['run',path,'--format','json'])
                        row.update(variant=variant,repeat=repeat,n=n,concurrency=c,kind=flag['kind'])
                        if report and report.get('evidence'):
                            last=max(d['completion_offset_ns'] for d in report['deliveries'])/1e6;sample=report['evidence']['last_sample_ns'];row.update(execution_client_ms=last,observation_ms=sample/1e6-last if sample is not None else None,reads=report['counts']['reads_completed'])
                        rows.append(row);all_rows.append(row)
                        if row['exit'] or row.get('reads')!=n:(out/f'failed-{len(all_rows)}.json').write_text(json.dumps({'row':row,'report':report,'diagnostic':diag}))
            a=statistics.median(r['wall_ms'] for r in rows if r['variant']=='baseline');b=statistics.median(r['wall_ms'] for r in rows if r['variant']=='candidate');triage=PLAN['triage'];status='not_reproduced' if not (b>a*(1+triage['cli_median_relative_increase']) and b-a>=triage['cli_median_absolute_increase_ms']) else 'unresolved_regression'
            if any(r['exit'] or r.get('reads')!=n for r in rows):status='infrastructure_or_observation_error'
            findings.append({'flag':flag,'status':status,'baseline_median_ms':a,'candidate_median_ms':b,'pairs':5})
    (out/'samples.json').write_text(json.dumps(all_rows,indent=2)+'\n');(out/'summary.json').write_text(json.dumps(findings,indent=2)+'\n');print('Cost triage:',findings,flush=True)
    if any(f['status']=='infrastructure_or_observation_error' for f in findings):raise SystemExit(1)


if __name__=='__main__':main()
