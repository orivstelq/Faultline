#!/usr/bin/env python3
"""Reproduce released scenarios and the compensated example on fresh demos."""
import argparse
from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]


@contextmanager
def demo(binary, mode):
    process = subprocess.Popen([binary, 'demo', '--mode', mode, '--port', '0'], stdout=subprocess.PIPE, text=True)
    try:
        line = process.stdout.readline()
        assert 'listening on http://127.0.0.1:' in line
        yield line.split()[-1]
    finally:
        process.terminate()
        process.wait(timeout=5)


def command(binary, args, code, output):
    run = subprocess.run([binary, *map(str, args)], capture_output=True, text=True, timeout=15)
    assert run.returncode == code, (args[0], run.returncode, run.stderr)
    output.write_text(run.stdout)
    return json.loads(run.stdout)


def suite(binary, work):
    reports = {}
    for mode, example, code in [('inventory', 'inventory', 0), ('oversell', 'inventory', 3),
                                 ('fulfillment', 'fulfillment', 0), ('stalled', 'fulfillment', 1),
                                 ('balanced', 'inventory', 0), ('compensated', 'inventory', 0)]:
        with demo(binary, mode) as origin:
            path = work / f'{mode}.yaml'
            raw = (ROOT / 'examples' / f'{example}.yaml').read_text()
            path.write_text(raw.replace('http://127.0.0.1:8084' if example == 'inventory' else 'http://127.0.0.1:8085', origin))
            report = command(binary, ['run', path, '--format', 'json'], code, work / f'{mode}.json')
            reports[mode] = report
            print(mode, code, report['counts']['reads_completed'], report['counts']['assertions'])
    assert reports['inventory']['plan'] == reports['oversell']['plan']
    assert reports['inventory']['counts']['reads_completed'] == reports['oversell']['counts']['reads_completed'] == 12
    assert reports['oversell']['counts']['assertions']['mismatch'] == 3
    assert reports['balanced']['counts'] == reports['compensated']['counts'] == reports['inventory']['counts']
    for mode, code in [('balanced', 0), ('compensated', 3)]:
        with demo(binary, mode) as origin:
            path = work / f'{mode}-strict.yaml'
            raw = (ROOT / 'examples/effects.yaml').read_text().replace('http://127.0.0.1:8086', origin)
            path.write_text(raw)
            policy = json.loads((ROOT / 'examples/effects-policy.json').read_text())
            policy['runs'][0]['candidate'] = {'path': path.name, 'sha256': hashlib.sha256(path.read_bytes()).hexdigest()}
            policy_path = work / f'{mode}-policy.json'
            policy_path.write_text(json.dumps(policy))
            decision = command(binary, ['gate', policy_path], code, work / f'{mode}-decision.json')
            report = decision['runs'][0]['candidate']
            assert report['counts']['reads_completed'] == 12 and report['counts']['status_mismatches'] == 0
            assert all(row['outcome'] == 'matched' for row in report['verification']['assertions'][:5])
            assert report['counts']['assertions']['mismatch'] == (0 if mode == 'balanced' else 2)
            print(mode, 'strict', decision['status'], code)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('binary', type=Path)
    parser.add_argument('evidence', type=Path)
    args = parser.parse_args()
    args.evidence.mkdir(parents=True, exist_ok=False)
    suite(str(args.binary.resolve()), args.evidence.resolve())


if __name__ == '__main__':
    main()
