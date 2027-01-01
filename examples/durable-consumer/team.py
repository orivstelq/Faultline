"""Consumer-first CI harness. Scenarios stay in a private temporary directory."""
import argparse
from contextlib import ExitStack
import http.client
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time
from urllib.parse import urlsplit
import uuid

import psycopg
from psycopg import sql
from consumer import Cluster, Case, server
from model import EXPECTED, EVENTS
from verify import contract, write_policy, source


class MappedService:
    """Opt-in runner-owned disposable service at a literal loopback port.

    Creates uniquely named databases. Never drops or resets a database.
    The CI runner owns and disposes the service itself.
    """
    def __init__(self):
        self.port = int(os.environ['FAULTLINE_SERVICE_PORT'])
        if not 1 <= self.port <= 65535:
            raise ValueError('invalid service port')
        self.password = os.environ['FAULTLINE_SERVICE_PASSWORD']
        self.database = 'faultline_' + uuid.uuid4().hex

    def connect(self, database=None, autocommit=False):
        return psycopg.connect(host='127.0.0.1', port=self.port, dbname=database or self.database,
                               user='fixture_owner', password=self.password, autocommit=autocommit,
                               connect_timeout=2, options='-c statement_timeout=3000 -c lock_timeout=2000')

    def __enter__(self):
        deadline = time.monotonic() + 15
        while True:
            try:
                with self.connect('postgres', autocommit=True) as conn:
                    conn.execute(sql.SQL('CREATE DATABASE {}').format(sql.Identifier(self.database)))
                return self
            except psycopg.OperationalError:
                if time.monotonic() >= deadline:
                    raise RuntimeError('service readiness deadline') from None
                time.sleep(0.2)

    def __exit__(self, *_):
        pass


def ready(origin):
    url = urlsplit(origin)
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        client = http.client.HTTPConnection(url.hostname, url.port, timeout=1)
        try:
            client.request('GET', '/health')
            response = client.getresponse()
            response.read()
            if response.status == 200:
                return
        except (OSError, http.client.HTTPException):
            pass
        finally:
            client.close()
        time.sleep(0.05)
    raise RuntimeError('consumer readiness deadline')


def safe_status(artifacts, reason, code):
    # This is a runner status, not a fabricated gate decision.
    (artifacts / 'runner-status.json').write_text(json.dumps({'status': {4:'INCONCLUSIVE',130:'CANCELED'}.get(code,'ERROR'), 'reason': reason, 'exit_code': code}) + '\n')
    (artifacts / 'summary.md').write_text(f'## Faultline runner\n\nRequired gate unavailable: `{reason}`.\n\nEvidence: `artifacts/runner-status.json`.\n')
    (artifacts / 'junit.xml').write_text(f'<testsuite name="Faultline runner" tests="1" errors="1"><testcase name="required gate"><error>{reason}</error></testcase></testsuite>\n')
    return code


def execute_gate(binary, policy, artifacts, args):
    destination = artifacts / 'decision.json'
    with destination.open('x') as out, (artifacts / 'gate.log').open('x') as diag:
        process = subprocess.Popen([binary, 'gate', policy], stdout=out, stderr=diag)
        try:
            if args.cancel:
                time.sleep(0.1)
                process.send_signal(signal.SIGINT)
            status = process.wait(timeout=25)
        except BaseException:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
            raise
    meta = []
    for flag, value in (('--base', args.base_commit), ('--candidate', args.candidate_commit)):
        if value:
            meta.extend((flag, value))
    exports = []
    for fmt, name in [('markdown', 'summary.md'), ('junit', 'junit.xml')]:
        with (artifacts / name).open('x') as out:
            result = subprocess.run([binary, 'gate-report', destination, '--format', fmt, *meta], stdout=out, stderr=subprocess.DEVNULL, timeout=10)
        exports.append(result.returncode)
    # Preserve the gate's actual nonzero status even if an exporter succeeds.
    # A zero gate with a broken exporter is also a failed required step.
    if any(code != status for code in exports):
        (artifacts / 'export-status.json').write_text(json.dumps({'gate': status, 'exports': exports})+'\n')
        return status or 1
    document = json.loads(destination.read_text())
    for index, run in enumerate(document['runs']):
        for side in ('candidate', 'baseline'):
            if run[side] is not None:
                name = side if len(document['runs']) == 1 else f'{index+1}-{side}'
                (artifacts / f'{name}.json').write_text(json.dumps(run[side])+'\n')
    print(f'Faultline gate {document["status"]}; exit {status}; evidence in artifacts', flush=True)
    return status


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--binary', type=Path, required=True)
    parser.add_argument('--artifacts', type=Path, default=Path('artifacts'))
    parser.add_argument('--candidate-mode', choices=['correct','compensated','stalled'], default='compensated')
    parser.add_argument('--base-mode', choices=['correct','compensated'], default='correct')
    parser.add_argument('--comparison', choices=['none','advisory','required'], default='required')
    parser.add_argument('--base-commit', default=os.environ.get('FAULTLINE_BASE_COMMIT'))
    parser.add_argument('--candidate-commit', default=os.environ.get('FAULTLINE_CANDIDATE_COMMIT'))
    parser.add_argument('--no-baseline', action='store_true')
    parser.add_argument('--mismatched-contract', action='store_true')
    parser.add_argument('--skip', action='store_true')
    parser.add_argument('--fail-setup', action='store_true')
    parser.add_argument('--cancel', action='store_true')
    parser.add_argument('--mapped-service', action='store_true')
    parser.add_argument('--policy', type=Path, help='Use an existing reviewed private policy against already isolated services')
    args = parser.parse_args()
    args.artifacts.mkdir(parents=True, exist_ok=False)
    artifacts = args.artifacts.resolve()
    binary = str(args.binary.resolve())
    if args.skip:
        return safe_status(artifacts, 'required_suite_skipped', 4)
    try:
        if args.fail_setup:
            raise RuntimeError('controlled setup failure')
        if args.policy:
            return execute_gate(binary, args.policy.resolve(), artifacts, args)
        with tempfile.TemporaryDirectory(prefix='faultline-team-') as private, ExitStack() as stack:
            work = Path(private)
            cluster = stack.enter_context(MappedService() if args.mapped_service else Cluster())
            candidate_case = Case(cluster, 'candidate', EXPECTED)
            origin = stack.enter_context(server(candidate_case, args.candidate_mode, worker_delay=None if args.candidate_mode == 'stalled' or args.cancel else 0.12))
            ready(origin)
            entry = contract(work / 'candidate.json', origin, EVENTS, EXPECTED)
            if args.comparison != 'none' and not args.no_baseline:
                baseline_case = Case(cluster, 'baseline', EXPECTED)
                baseline = stack.enter_context(server(baseline_case, args.base_mode))
                ready(baseline)
                baseline_path = work / 'baseline.json'
                contract(baseline_path, baseline, EVENTS, EXPECTED)
                if args.mismatched_contract:
                    data = json.loads(baseline_path.read_text())
                    data['state_assertions'][2]['equals'] = 3
                    baseline_path.write_text(json.dumps(data))
                entry['baseline'] = source(baseline_path)
            policy = work / 'policy.json'
            write_policy(policy, entry, args.comparison)
            return execute_gate(binary, policy, artifacts, args)
    except KeyboardInterrupt:
        return safe_status(artifacts, 'runner_canceled', 130)
    except (OSError, RuntimeError, ValueError, KeyError, subprocess.SubprocessError, psycopg.Error):
        return safe_status(artifacts, 'setup_or_execution_failed', 1)


if __name__ == '__main__':
    sys.exit(main())
