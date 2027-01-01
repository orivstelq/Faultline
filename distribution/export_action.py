#!/usr/bin/env python3
"""Export the dedicated Action repository's exact locally reviewed source."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil

ROOT=Path(__file__).resolve().parents[1]
FILES=('action.yml','runner.py','artifacts.py','install.py','README.md')


def main():
    p=argparse.ArgumentParser();p.add_argument('destination',type=Path);p.add_argument('--check',action='store_true');args=p.parse_args();dest=args.destination
    sources={name:ROOT/'integrations/action'/name for name in FILES};sources['LICENSE']=ROOT/'LICENSE'
    expected={name:hashlib.sha256(path.read_bytes()).hexdigest() for name,path in sources.items()}
    if args.check:
        actual={name:hashlib.sha256((dest/name).read_bytes()).hexdigest() for name in sources}
        if expected!=actual or set(path.name for path in dest.iterdir())!=set(sources)|{'SOURCE-MANIFEST.json'}:raise SystemExit('Action export differs')
        assert json.loads((dest/'SOURCE-MANIFEST.json').read_text())==expected
        print('Action export synchronized');return
    dest.mkdir(parents=True,exist_ok=False)
    for name,path in sources.items():shutil.copy2(path,dest/name)
    (dest/'SOURCE-MANIFEST.json').write_text(json.dumps(expected,indent=2,sort_keys=True)+'\n')
    print('Dedicated Action export prepared locally')


if __name__=='__main__':main()
