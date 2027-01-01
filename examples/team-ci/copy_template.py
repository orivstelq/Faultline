#!/usr/bin/env python3
"""Copy only the standalone template sources to a new consumer directory."""
import argparse
from pathlib import Path
import shutil


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('destination',type=Path)
    args=parser.parse_args()
    here=Path(__file__).resolve().parent
    args.destination.mkdir(parents=True,exist_ok=False)
    for name in ('run.sh','bootstrap.py','pin.example.json','faultline.yml.example','README.md'):
        shutil.copy2(here/name,args.destination/name)
    fixture=args.destination/'durable-consumer'
    fixture.mkdir()
    for name in ('consumer.py','model.py','migration.sql','pyproject.toml','uv.lock','verify.py','team.py','test_team.py','test_model.py','paired.py'):
        shutil.copy2(here.parent/'durable-consumer'/name,fixture/name)
    print('Consumer template copied')


if __name__=='__main__':
    main()
