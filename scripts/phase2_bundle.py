#!/usr/bin/env python3
"""Create a redacted public synthetic comparison bundle from fresh local runs."""
import argparse
import json
from pathlib import Path
import subprocess
import tempfile
from phase1_demo import suite


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('binary',type=Path)
    parser.add_argument('destination',type=Path)
    args=parser.parse_args()
    binary=str(args.binary.resolve())
    with tempfile.TemporaryDirectory(prefix='faultline-public-bundle-') as temp:
        work=Path(temp)
        suite(binary,work)
        args.destination.mkdir(parents=True,exist_ok=False)
        for name,mode,code in [('correct','balanced',0),('compensated','compensated',3)]:
            path=work/f'{mode}-decision.json'
            result=subprocess.run([binary,'gate-report',path],capture_output=True,text=True,timeout=10)
            assert result.returncode==code
            decision=json.loads(result.stdout)
            assert decision['runs'][0]['candidate']['counts']['reads_completed']==12
            (args.destination/f'{name}.json').write_text(result.stdout)


if __name__=='__main__':main()
