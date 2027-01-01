"""Run the provider-neutral template with isolated services, including error paths."""
import hashlib
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tarfile

from consumer import Cluster


def run(binary, work, name, expected, *args, env=None):
    destination=work/name
    result=subprocess.run([sys.executable, str(Path(__file__).with_name('team.py')), '--binary',str(binary),'--artifacts',str(destination),*args],env=env,timeout=45)
    assert result.returncode==expected,(name,result.returncode,expected)
    assert (destination/'summary.md').stat().st_size > 0
    assert (destination/'junit.xml').stat().st_size > 0
    print(name, 'exit', result.returncode, flush=True)
    return destination


def main():
    binary, work, bootstrap=map(Path,sys.argv[1:])
    work.mkdir(parents=True,exist_ok=False)
    failing=run(binary,work,'failing',3,'--candidate-mode','compensated','--base-commit','1'*40,'--candidate-commit','2'*40)
    assert 'missing-effects' in (failing/'summary.md').read_text()
    assert '1'*40 in (failing/'summary.md').read_text()
    run(binary,work,'correct',0,'--candidate-mode','correct')
    run(binary,work,'required-no-baseline',4,'--candidate-mode','correct','--no-baseline')
    run(binary,work,'advisory-no-baseline',0,'--candidate-mode','correct','--comparison','advisory','--no-baseline')
    run(binary,work,'mismatched',4,'--candidate-mode','correct','--mismatched-contract')
    run(binary,work,'skipped',4,'--skip')
    run(binary,work,'failed-setup',1,'--fail-setup')
    run(binary,work,'canceled',130,'--candidate-mode','correct','--cancel')
    # Simulate an exporter which writes the correct views but returns success.
    wrapper=work/'exporter-returns-zero'
    wrapper.write_text('#!'+sys.executable+'\nimport subprocess,sys\nr=subprocess.run(['+repr(str(binary))+',*sys.argv[1:]])\nsys.exit(0 if sys.argv[1]=="gate-report" else r.returncode)\n')
    wrapper.chmod(0o700)
    run(wrapper,work,'export-cannot-mask',3,'--candidate-mode','compensated')
    # A newly initialized native cluster substitutes for the runner-host mapped
    # service. No Docker, existing service, database, or host port is modified.
    with socket.socket() as reservation:
        reservation.bind(('127.0.0.1',0)); port=reservation.getsockname()[1]
    with Cluster(tcp_port=port):
        env={**os.environ,'FAULTLINE_SERVICE_PORT':str(port),'FAULTLINE_SERVICE_PASSWORD':'fixture-only'}
        run(binary,work,'mapped-service',0,'--candidate-mode','correct','--mapped-service',env=env)
    # Archive-shaped synthetic fixture using the native local binary; exercises
    # checksum/member/version logic without claiming a Linux release exists.
    version=subprocess.check_output([binary,'version'],text=True).split()[-1]
    archive=work/f'faultline_{version}_linux_amd64.tar.gz'
    with tarfile.open(archive,'w:gz') as package:
        package.add(binary,arcname=archive.name.removesuffix('.tar.gz')+'/faultline')
    pin=work/'pin.json'
    digest=hashlib.sha256(archive.read_bytes()).hexdigest()
    pin.write_text(json.dumps({'version':version,'asset':archive.name,'sha256':digest}))
    command=[sys.executable,str(bootstrap),'--pin',str(pin),'--archive',str(archive),'--output',str(work/'verified-binary')]
    subprocess.run(command,check=True,timeout=15)
    pin.write_text(json.dumps({'version':version,'asset':archive.name,'sha256':'0'*64}))
    rejected=subprocess.run(command[:-1]+[str(work/'rejected-binary')],timeout=15)
    assert rejected.returncode!=0 and not (work/'rejected-binary').exists()
    print('archive checksum acceptance and tamper refusal passed')


if __name__=='__main__':
    main()
