#!/usr/bin/env python3
"""Install/reinstall a verified native candidate in an isolated consumer directory."""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import shutil
import subprocess
import tarfile
import time

from release import ASSETS,ROOT,version


def measure(work,name,args,expected=0,env=None,cwd=None):
    started=time.perf_counter_ns()
    with (work/f'{name}.log').open('x') as log:
        result=subprocess.run(list(map(str,args)),cwd=cwd,env=env,stdout=log,stderr=subprocess.STDOUT,timeout=120)
    row={'case':name,'exit':result.returncode,'expected_exit':expected,'wall_ms':(time.perf_counter_ns()-started)/1e6}
    with (work/'adoption-costs.jsonl').open('a') as out:out.write(json.dumps(row)+'\n')
    if result.returncode!=expected:raise SystemExit(f'{name}: expected {expected}; received {result.returncode}; see log')
    print(name,result.returncode,round(row['wall_ms'],1),'ms',flush=True)


def candidate_archive(archives):
    release=version();arch={'arm64':'arm64','aarch64':'arm64','x86_64':'amd64'}[platform.machine()]
    os_name={'Darwin':'darwin','Linux':'linux'}[platform.system()]
    base=f'faultline_{release}_{os_name}_{arch}';name=base+'.tar.gz';archive=archives/name
    sums={filename:digest for digest,filename in (line.split() for line in (archives/'SHA256SUMS').read_text().splitlines())}
    assert hashlib.sha256(archive.read_bytes()).hexdigest()==sums[name]
    return archive,base


def extract(archive,base,destination):
    destination.mkdir()
    with tarfile.open(archive) as tar:
        members=tar.getmembers();expected={f'{base}/{name}' for name in ('faultline',*ASSETS)}
        assert {m.name for m in members}==expected and len(members)==len(expected) and all(m.isfile() for m in members)
        tar.extractall(destination,filter='data')
    return destination/base


def main():
    parser=argparse.ArgumentParser();parser.add_argument('archives',type=Path);parser.add_argument('baseline',type=Path);parser.add_argument('evidence',type=Path);args=parser.parse_args()
    import os
    work=args.evidence.resolve();work.mkdir(parents=True,exist_ok=False)
    archive,base=candidate_archive(args.archives.resolve());native=extract(archive,base,work/'install-first');second=extract(archive,base,work/'install-reinstall')
    first=native/'faultline';reinstall=second/'faultline';assert first.read_bytes()==reinstall.read_bytes()
    measure(work,'version-first',[first,'version']);measure(work,'version-reinstalled',[reinstall,'version'])
    assert subprocess.check_output([reinstall,'version'],text=True).strip()==f'faultline {version()}'
    measure(work,'node-model',['node','--test','history.test.mjs'],cwd=native/'examples/lifecycle-consumer')
    measure(work,'node-suite',['node','run.mjs','--binary',reinstall,'--evidence',work/'node-cases','--paired'],cwd=native/'examples/lifecycle-consumer')
    for name,code in [('double-drop',3),('correct',0)]:
        measure(work,f'node-required-{name}',['node','run.mjs','--binary',reinstall,'--case',name],expected=code,cwd=native/'examples/lifecycle-consumer')
    consumer=work/'clean-team';measure(work,'copy-template',['python3',native/'examples/team-ci/copy_template.py',consumer])
    env={**os.environ,'FAULTLINE_BINARY':str(reinstall)}
    measure(work,'postgres-required-failing',[consumer/'run.sh','--candidate-mode','compensated'],expected=3,cwd=consumer,env=env)
    measure(work,'postgres-required-corrected',[consumer/'run.sh','--candidate-mode','correct','--artifacts','corrected'],cwd=consumer,env=env)
    fixture=consumer/'durable-consumer'
    base_uv=['uv','run','--project',fixture,'--locked','--python','3.12','python']
    measure(work,'model-regression',[*base_uv,fixture/'test_model.py'],cwd=consumer)
    measure(work,'postgres-suite',[*base_uv,fixture/'verify.py','--binary',reinstall,'--evidence',work/'postgres-cases'],cwd=consumer)
    measure(work,'postgres-paired',[*base_uv,fixture/'paired.py','--binary',reinstall,'--evidence',work/'postgres-paired'],cwd=consumer)
    measure(work,'team-suite',[*base_uv,fixture/'test_team.py',reinstall,work/'team-cases',consumer/'bootstrap.py'],cwd=consumer)
    # Rollback selects a separately installed source-built audited executable.
    # Never replace global PATH or the user's installed binary.
    rollback=work/'rollback-bin';rollback.mkdir();prior=rollback/'faultline';shutil.copy2(args.baseline.resolve(),prior)
    reverted={**os.environ,'PATH':str(rollback)+os.pathsep+os.environ['PATH']}
    measure(work,'rollback-version',['faultline','version'],env=reverted,cwd=work)
    assert (work/'rollback-version.log').read_text().strip()=='faultline 0.2.0'
    measure(work,'rollback-plan',['faultline','plan',native/'examples/seeded-delays.yaml'],env=reverted,cwd=work)
    measure(work,'rollback-prior-report',['faultline','summarize',ROOT/'docs/fixtures/inventory.json'],env=reverted,cwd=work)
    print('Native installation, reinstall, both consumer pipelines and isolated v0.2.0 rollback complete')


if __name__=='__main__':main()
