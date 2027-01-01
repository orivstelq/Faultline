#!/usr/bin/env python3
"""Inert workflow example helper: start/stop exactly its owned synthetic demo."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import time


def owner_token(pid):
    result=subprocess.run(['ps','-p',str(pid),'-o','lstart=','-o','command='],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True)
    return hashlib.sha256(result.stdout.encode()).hexdigest() if result.returncode==0 and result.stdout else None


def stop(directory):
    record=directory/'owned-demo.json'
    if not record.exists():return
    data=json.loads(record.read_text());pid=data['pid']
    # Verify a fingerprint of this exact process (start time and command)
    # before signaling it; never act on an arbitrary stale PID.
    if owner_token(pid)==data['token']:
        try:os.kill(pid,signal.SIGTERM)
        except ProcessLookupError:pass
        deadline=time.monotonic()+5
        while time.monotonic()<deadline and owner_token(pid)==data['token']:time.sleep(0.05)
        if owner_token(pid)==data['token']:raise SystemExit('owned demo did not stop cleanly')
    record.unlink()


def main():
    p=argparse.ArgumentParser();p.add_argument('--stop',type=Path);p.add_argument('binary',type=Path,nargs='?');p.add_argument('directory',type=Path,nargs='?');p.add_argument('mode',choices=['balanced','compensated'],nargs='?');args=p.parse_args()
    if args.stop:stop(args.stop);return
    if not(args.binary and args.directory and args.mode):p.error('binary, directory and mode required')
    root=Path(__file__).resolve().parents[2];directory=args.directory.resolve();directory.mkdir(parents=True,exist_ok=True)
    if (directory/'owned-demo.json').exists():raise SystemExit('owned demo record already exists')
    with (directory/'demo.log').open('x') as log:
        process=subprocess.Popen([str(args.binary.resolve()),'demo','--mode',args.mode,'--port','0'],stdout=log,stderr=subprocess.DEVNULL,start_new_session=True)
    try:
        token=owner_token(process.pid)
        if not token:raise RuntimeError('demo owner unavailable')
        (directory/'owned-demo.json').write_text(json.dumps({'pid':process.pid,'token':token}))
        deadline=time.monotonic()+10;origin=None
        while time.monotonic()<deadline and process.poll() is None:
            match=re.search(r'http://127\.0\.0\.1:\d+', (directory/'demo.log').read_text())
            if match:origin=match.group();break
            time.sleep(0.05)
        if not origin:raise RuntimeError('demo readiness deadline')
        raw=(root/'examples/effects.yaml').read_text().replace('http://127.0.0.1:8086',origin);scenario=directory/'scenario.yaml';scenario.write_text(raw)
        policy=json.loads((root/'examples/effects-policy.json').read_text());policy['runs'][0]['candidate']={'path':'scenario.yaml','sha256':hashlib.sha256(raw.encode()).hexdigest()};(directory/'policy.json').write_text(json.dumps(policy))
    except BaseException:
        process.terminate();process.wait(timeout=5);raise


if __name__=='__main__':main()
