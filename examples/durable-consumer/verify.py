#!/usr/bin/env python3
"""Executable synthetic integration tests using a built standalone Faultline."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from consumer import Cluster, Case, server
from model import EVENTS, EXPECTED


def check(binary, args, expected, destination):
    result = subprocess.run([binary, *map(str, args)], capture_output=True, text=True, timeout=20)
    destination.write_text(result.stdout)
    if result.returncode != expected:
        detail = json.loads(result.stdout) if result.stdout else {}
        for run in detail.get("runs", []):
            report = run.get("candidate") or {}
            print("first failure:", report.get("execution_reason"), report.get("verification", {}).get("reason"), report.get("counts"), flush=True)
        raise AssertionError(f'{args[0]}: expected {expected}, got {result.returncode}: {result.stderr}')
    document = json.loads(result.stdout)
    print(f'{destination.stem}: exit {result.returncode}, {document.get("status", document.get("verification", {}).get("verdict"))}', flush=True)
    return document


def contract(path, origin, events, expected, count=None, aggregate=False, seed=None):
    # JSON is accepted by the strict YAML 1 parser. This is synthetic input.
    checks = [('deliveries', 'received', count if count is not None else len(events)),
              ('reservations', 'reservations', sum(accepted for _, _, _, accepted in expected)),
              ('balance', 'remaining', 8 - sum(amount for _, _, amount, accepted in expected if accepted))]
    if not aggregate:
        checks += [(name.replace('_', '-'), name, 0) for name in ('missing_effects', 'unexpected_effects', 'settlement_errors', 'job_errors')]
    assertions = [{'public_id': name, 'path': '/' + field, 'equals': value} for name, field, value in checks]
    if not aggregate:
        assertions.append({'public_id': 'settled', 'role': 'completion', 'path': '/settled', 'equals': True})
    scenario = {'version': 1, 'public_scenario': 'durable-consumer', 'target': origin,
                'request': {'method': 'POST', 'path': '/events', 'expected_statuses': [200, 201],
                            'headers': {'Content-Type': 'application/json'}, 'event_bodies': [json.dumps(e) for e in events]},
                'execution': {'request_count': len(events), 'concurrency': min(6, len(events)),
                              'limits': {'request_timeout': '2s', 'overall_timeout': '5s', 'max_response_bytes': 4096}},
                'verification': {'path': '/state'}, 'state_assertions': assertions}
    if seed is not None:
        scenario['execution']['schedule'] = {'order': 'listed', 'seed': seed, 'max_jitter': '2ms'}
    if not aggregate:
        scenario['verification']['settle'] = {'interval': '45ms', 'deadline': '1s'}
    path.write_text(json.dumps(scenario, indent=2))
    return {'id': 'durable-consumer', 'revision': 'fixture-v1', 'candidate': source(path), 'request_count': len(events),
            'assertions': [{'id': a['public_id'], 'role': a.get('role', 'invariant'), 'operator': 'equals'} for a in assertions]}


def source(path):
    return {'path': path.name, 'sha256': hashlib.sha256(path.read_bytes()).hexdigest()}


def write_policy(path, entry, comparison='none'):
    path.write_text(json.dumps({'version': 1, 'comparison': comparison, 'runs': [entry]}, indent=2))


def gate(binary, work, name, origin, events, expected, code, count=None):
    entry = contract(work / f'{name}.json', origin, events, expected, count)
    policy = work / f'{name}-policy.json'
    write_policy(policy, entry)
    return check(binary, ['gate', policy], code, work / f'{name}-decision.json')


def suite(binary, work):
    with Cluster() as cluster:
        for mode, expected_exit in [('correct', 0), ('compensated', 3), ('wrong-amount', 3), ('substitute', 3), ('missing-job', 3)]:
            case = Case(cluster, mode, EXPECTED)
            with server(case, mode, worker_delay=0.12) as origin:
                result = gate(binary, work, mode, origin, EVENTS, EXPECTED, expected_exit)
                report = result['runs'][0]['candidate']
                assert report['counts']['reads_completed'] == 12 and report['counts']['status_mismatches'] == 0
                assert report['verification']['verdict'] == ('PASS' if not expected_exit else 'FAIL')
                if mode == 'correct':
                    assert report['evidence']['samples'] >= 2, report['evidence']
                if mode == 'compensated':
                    assert all(a['outcome'] == 'matched' for a in report['verification']['assertions'][:3])
                    assert case.state()['missing_effects'] == case.state()['unexpected_effects'] == 1
        for mode in ('correct', 'compensated'):
            case = Case(cluster, 'aggregate-' + mode, EXPECTED)
            with server(case, mode) as origin:
                path = work / f'aggregate-{mode}.json'
                contract(path, origin, EVENTS, EXPECTED, aggregate=True)
                old = check(binary, ['run', path, '--format', 'json'], 0, work / f'aggregate-{mode}-report.json')
                assert old['counts']['reads_completed'] == 12 and old['counts']['assertions']['matched'] == 3
        case = Case(cluster, 'stalled', EXPECTED)
        with server(case, worker_delay=None) as origin:
            result = gate(binary, work, 'stalled', origin, EVENTS, EXPECTED, 4)
            assert result['runs'][0]['candidate']['verification']['reason'] == 'sample_limit'
        # Same event identity across tenants; distinct events for one operation;
        # a valid rejected operation and its duplicate.
        expected = [('tenant-1', 'A', 1, True), ('tenant-2', 'A', 2, True), ('tenant-1', 'rejected', 1, False)]
        events = [dict(EVENTS[0]), dict(EVENTS[0], tenant='tenant-2', amount=2),
                  dict(EVENTS[0], event='another-event'), dict(EVENTS[0], event='rejection-event', operation='rejected', accepted=False)]
        events = events * 2
        case = Case(cluster, 'identity', expected)
        with server(case) as origin:
            gate(binary, work, 'identity', origin, events, expected, 0)
        collision_expected = expected[:2]
        collision_events = events[:2] * 2
        case = Case(cluster, 'tenant-collision', collision_expected)
        with server(case, 'tenant-collision') as origin:
            gate(binary, work, 'tenant-collision', origin, collision_events, collision_expected, 3)
            assert case.state()['missing_effects'] == 1
        # Lose the response after commit, then restart the HTTP consumer on the
        # same durable namespace. Two deliveries still have one business effect.
        case = Case(cluster, 'restart', EXPECTED[:1])
        with server(case, worker_delay=None, lose_ack=True) as origin:
            result = gate(binary, work, 'uncertain', origin, EVENTS[:1], EXPECTED[:1], 4)
            assert result['runs'][0]['candidate']['deliveries'][0]['http_status'] == 0
            assert case.state()['reservations'] == 1
        with server(case) as origin:
            gate(binary, work, 'restart', origin, EVENTS[:1], EXPECTED[:1], 0, count=2)
        print('PostgreSQL cases complete: durable effects, business rejection, tenant isolation, restart and delayed completion')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--binary', type=Path, required=True)
    parser.add_argument('--evidence', type=Path)
    parser.add_argument('--mode', choices=('correct', 'compensated', 'wrong-amount', 'substitute', 'missing-job', 'stalled'))
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix='faultline-consumer-') as temp:
        work = Path(temp).resolve()
        binary = str(args.binary.resolve())
        if args.mode:
            with Cluster() as cluster:
                case = Case(cluster, 'standalone', EXPECTED)
                with server(case, args.mode, worker_delay=None if args.mode == 'stalled' else 0.12) as origin:
                    entry = contract(work / 'scenario.json', origin, EVENTS, EXPECTED)
                    policy = work / 'policy.json'
                    write_policy(policy, entry)
                    # Preserve the gate status for a real required CI consumer.
                    result = subprocess.run([binary, 'gate', policy], timeout=20)
                    return result.returncode
        suite(binary, work)
        if args.evidence:
            args.evidence.mkdir(parents=True, exist_ok=False)
            for path in work.glob('*-decision.json'):
                (args.evidence / path.name).write_bytes(path.read_bytes())
            for path in work.glob('*-report.json'):
                (args.evidence / path.name).write_bytes(path.read_bytes())


if __name__ == '__main__':
    sys.exit(main())
