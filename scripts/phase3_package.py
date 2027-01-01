#!/usr/bin/env python3
"""Two clean allowlisted source snapshots, exact matching archive builds."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

from release import ROOT, ASSETS, CANDIDATE_TARGETS


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def source_files():
    listing=subprocess.check_output(['git','ls-files','-z','--cached','--others','--exclude-standard','--','cmd/faultline','internal','sdk','go.mod','go.sum'],cwd=ROOT).split(b'\x00')
    files={os.fsdecode(name) for name in listing if name}
    files.update(ASSETS.values())
    files.update(('scripts/release.py','scripts/inspect_archives.py','scripts/smoke.py'))
    return sorted(files)


def snapshot(destination, files):
    destination.mkdir()
    manifest={}
    for name in files:
        source=ROOT/name
        if not source.is_file() or source.is_symlink():raise ValueError(f'Not a regular source file: {name}')
        target=destination/name;target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(source,target)
        manifest[name]=sha(target)
    return manifest


def main():
    parser=argparse.ArgumentParser();parser.add_argument('evidence',type=Path);args=parser.parse_args()
    evidence=args.evidence.resolve();evidence.mkdir(parents=True,exist_ok=False)
    if shutil.disk_usage(ROOT).free<40*10**9:raise SystemExit('Disk threshold reached before packaging')
    files=source_files();first=evidence/'snapshot-a';second=evidence/'snapshot-b'
    manifest=snapshot(first,files);assert snapshot(second,files)==manifest
    (evidence/'source-manifest.json').write_text(json.dumps(manifest,indent=2,sort_keys=True)+'\n')
    output=evidence/'archives'
    subprocess.run([sys.executable,'scripts/release.py',str(output),'--second-source',str(second),'--minimum-free-gb','40'],cwd=first,check=True,timeout=600)
    subprocess.run([sys.executable,'scripts/inspect_archives.py',str(output)],cwd=first,check=True,timeout=60)
    subprocess.run([sys.executable,'scripts/smoke.py','--archives',str(output)],cwd=first,check=True,timeout=60)
    print('Five target archives, two source snapshots, exact matching bytes and native Darwin smoke')


if __name__=='__main__':main()
