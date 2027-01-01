#!/usr/bin/env python3
"""Locally exercise the exact release manifest, installer, Action and layouts."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import signal
import socket
import subprocess
import sys
import time

from phase1_demo import demo, ROOT

ACTION = ROOT/'integrations/action'
sys.path.insert(0,str(ACTION))
from artifacts import Asset, VerificationError, host_target, manifest_assets, verify_archive
from install import install
from runner import validate_and_export


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def command(*args, env=None, code=0, timeout=60):
    result=subprocess.run([str(arg) for arg in args],env=env,capture_output=True,text=True,timeout=timeout)
    assert result.returncode==code, (str(args[0]), result.returncode, result.stdout, result.stderr)
    return result.stdout


def expected_refusal(function):
    try:
        function()
    except (VerificationError,OSError):
        return
    raise AssertionError('invalid install unexpectedly succeeded')


def policy_at(directory, origin, slow=False):
    directory.mkdir()
    raw=(ROOT/'examples/effects.yaml').read_text().replace('http://127.0.0.1:8086',origin)
    if slow:
        raw=raw.replace('  schedule: {','  initial_delay: 2s\n  schedule: {')
    scenario=directory/'scenario.yaml'
    scenario.write_text(raw)
    policy=json.loads((ROOT/'examples/effects-policy.json').read_text())
    policy['runs'][0]['candidate']={'path':scenario.name,'sha256':sha(scenario)}
    path=directory/'policy.json'
    path.write_text(json.dumps(policy))
    return path


def action_case(work, exported, case, policy, local, archive, pin, code, cancel=False):
    workspace=work/f'action {case}'
    workspace.mkdir()
    env={**os.environ,'PYTHONDONTWRITEBYTECODE':'1','GITHUB_WORKSPACE':str(workspace),
         'GITHUB_OUTPUT':str(workspace/'outputs.txt'),'GITHUB_STEP_SUMMARY':str(workspace/'job.md'),
         'FAULTLINE_ARTIFACT_DIR':'gate artifacts','FAULTLINE_POLICY':str(policy),
         'FAULTLINE_VERSION':pin.release,'FAULTLINE_PLATFORM':pin.target,
         'FAULTLINE_SHA256':pin.sha256,'FAULTLINE_LOCAL_BINARY':str(local or ''),
         'FAULTLINE_ARCHIVE':str(archive or '')}
    started=time.monotonic()
    if cancel:
        process=subprocess.Popen([sys.executable,str(exported/'runner.py')],env=env,
                                 stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
        try:
            time.sleep(.6)
            assert process.poll() is None
            process.send_signal(signal.SIGTERM)
            stdout,stderr=process.communicate(timeout=10)
            assert process.returncode==code,(stdout,stderr)
        finally:
            if process.poll() is None:process.kill();process.wait()
    else:
        command(sys.executable,exported/'runner.py',env=env,code=code)
    files=workspace/'gate artifacts'
    outputs=dict(line.split('=',1) for line in (workspace/'outputs.txt').read_text().splitlines())
    assert int(outputs['wrapper-exit-code'])==code
    assert (files/'summary.md').is_file()
    assert (workspace/'job.md').read_text()
    if case in ('pass','violation','unavailable'):
        decision=json.loads((files/'decision.json').read_text())
        assert decision['exit_code']==code and decision['status']==outputs['status']
        assert (files/'junit.xml').is_file()
    if case=='checksum':
        assert not (files/'decision.json').exists() and outputs['status']=='ERROR'
    return {'case':case,'exit':code,'status':outputs['status'],'seconds':round(time.monotonic()-started,3)}


def main():
    p=argparse.ArgumentParser()
    p.add_argument('archives',type=Path)
    p.add_argument('candidate',type=Path)
    p.add_argument('baseline',type=Path)
    p.add_argument('evidence',type=Path)
    a=p.parse_args()
    archives=a.archives.resolve();candidate=a.candidate.resolve();baseline=a.baseline.resolve()
    work=a.evidence.resolve();work.mkdir(parents=True)
    manifest=archives/'RELEASE-MANIFEST.json'
    _,assets=manifest_assets(manifest)
    platform=host_target(); asset=assets[platform]; archive=archives/asset.name
    prefix=work/'isolated install prefix'
    started=time.monotonic()
    installed=install(asset,prefix,archive=archive)
    assert sha(installed)==sha(candidate)
    assert command(installed,'version').strip()==f'faultline {asset.release}'
    assert install(asset,prefix,archive=archive)==installed
    expected_refusal(lambda:install(asset,prefix,archive=work/asset.name))
    wrong=Asset(asset.release,asset.target,'0'*64)
    expected_refusal(lambda:install(wrong,prefix,archive=archive))
    wrong_arch=next(item for name,item in assets.items() if name!=platform)
    expected_refusal(lambda:install(wrong_arch,prefix,archive=archives/wrong_arch.name))
    assert sha(installed)==sha(candidate)
    prior=Asset('0.2.0',platform,sha(baseline))
    install(prior,prefix,binary=baseline)
    assert sha(installed)==sha(baseline)
    assert command(installed,'version').strip()=='faultline 0.2.0'
    install(asset,prefix,archive=archive)
    assert sha(installed)==sha(candidate)
    install_seconds=round(time.monotonic()-started,3)

    exported=work/'dedicated Action export'
    command(sys.executable,ROOT/'distribution/export_action.py',exported)
    command(sys.executable,ROOT/'distribution/export_action.py',exported,'--check')
    command('ruby','-r','yaml','-e','a=YAML.load_file(ARGV[0]);abort unless a["runs"]["using"]=="composite" && a["outputs"].size==4',exported/'action.yml')
    local=Asset(asset.release,platform,sha(candidate))
    outcomes=[]
    for mode,case,code in [('balanced','pass',0),('compensated','violation',3)]:
        with demo(str(candidate),mode) as origin:
            path=policy_at(work/f'policy {case}',origin)
            outcomes.append(action_case(work,exported,case,path,None if code==0 else candidate,archive if code==0 else None,asset if code==0 else local,code))
    with socket.socket() as closed:
        closed.bind(('127.0.0.1',0))
        port=closed.getsockname()[1]
        path=policy_at(work/'policy unavailable',f'http://127.0.0.1:{port}')
        # The unavailable run produces an actual error decision; use its CLI status.
        tested=subprocess.run([candidate,'gate',path],capture_output=True,timeout=10)
        assert tested.returncode in (1,4)
        outcomes.append(action_case(work,exported,'unavailable',path,candidate,None,local,tested.returncode))
    outcomes.append(action_case(work,exported,'checksum',path,candidate,None,wrong,1))
    bad=work/'invalid decision.json';bad.write_text('{"status":"PASS","private":"invalid"}')
    invalid=work/'malformed artifacts';invalid.mkdir()
    assert validate_and_export(str(candidate),bad,0,invalid)==('ERROR',1,1)
    assert not (invalid/'decision.json').exists()
    with demo(str(candidate),'balanced') as origin:
        path=policy_at(work/'policy cancel',origin,slow=True)
        outcomes.append(action_case(work,exported,'cancellation',path,candidate,None,local,130,True))
    command(sys.executable,ROOT/'distribution/export_action.py',exported,'--check')

    formula=work/'Formula/faultline.rb'
    command(sys.executable,ROOT/'distribution/generate_formula.py',manifest,archives,formula)
    command('ruby','-c',formula)
    share=work/'formula share'
    for name,(payload,mode) in verify_archive(archive,asset,all_members=True).items():
        if name.startswith(('examples/','docs/','licenses/')):
            dest=share/name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(payload);dest.chmod(mode)
    formula_env={**os.environ,'FORMULA_OS':platform.split('/')[0],'FORMULA_ARCH':platform.split('/')[1],
                 'FORMULA_BIN':str(installed.parent),'FORMULA_SHARE':str(share),'FORMULA_TEST':'1'}
    result=command('ruby',ROOT/'distribution/formula_fixture.rb',formula,env=formula_env)
    assert json.loads(result.splitlines()[0])['sha256']==asset.sha256
    (work/'formula-test.txt').write_text(result)
    command(sys.executable,ROOT/'distribution/container.py',manifest,archives,work/'oci builds',timeout=120)
    summary={'native_target':platform,'manifest_sha256':sha(manifest),'installer':'PASS','installer_seconds':install_seconds,
             'action':outcomes,'malformed_decision':'PASS','formula_fixture':'PASS','real_homebrew':'BLOCKED',
             'oci_layout':'PASS','container_runtime':'BLOCKED'}
    (work/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    print('Installer, local Action, formula fixture and reproducible OCI layouts passed')


if __name__=='__main__':main()
