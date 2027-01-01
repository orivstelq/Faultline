#!/usr/bin/env python3
"""Repeat paired synthetic correct/faulty contracts under predeclared seeds."""
import argparse
import json
from pathlib import Path
import tempfile
from consumer import Cluster, Case, server
from model import EVENTS, EXPECTED
from verify import contract, write_policy, check


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--binary',type=Path,required=True)
    parser.add_argument('--evidence',type=Path,required=True)
    args=parser.parse_args();binary=str(args.binary.resolve());evidence=args.evidence.resolve()
    evidence.mkdir(exist_ok=False,parents=True);observations=[]
    with tempfile.TemporaryDirectory(prefix='faultline-paired-') as temp,Cluster() as cluster:
        work=Path(temp)
        for seed in (7,42,99):
            for repeat in range(2):
                cases=[('correct',0),('compensated',3)]
                if repeat%2:cases.reverse()
                for mode,code in cases:
                    alias=f'{mode}-seed{seed}-r{repeat+1}'
                    state=Case(cluster,alias,EXPECTED)
                    with server(state,mode,worker_delay=0.12) as origin:
                        entry=contract(work/f'{alias}.json',origin,EVENTS,EXPECTED,seed=seed)
                        policy=work/f'{alias}-policy.json';write_policy(policy,entry)
                        result=check(binary,['gate',policy],code,evidence/f'{alias}.json')
                        report=result['runs'][0]['candidate'];assert report['counts']['reads_completed']==12
                        assertion={a['public_id']:a['outcome'] for a in report['verification']['assertions']}
                        if mode=='compensated':assert assertion['missing-effects']==assertion['unexpected-effects']=='mismatch'
                        observations.append({'case':alias,'mode':mode,'seed':seed,'status':result['status'],'expected_exit':code,'reads':12,'peak_client_in_flight':report['peak_client_in_flight']})
    (evidence/'matrix.json').write_text(json.dumps(observations,indent=2)+'\n')


if __name__=='__main__':main()
