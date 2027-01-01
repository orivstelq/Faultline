"""Loopback-only webhook fixture using a fresh PostgreSQL cluster."""
import contextlib
import json
import logging
from pathlib import Path
import shutil
import socket
import subprocess
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import psycopg
from psycopg import sql
from model import observe

MIGRATION = Path(__file__).with_name('migration.sql').read_text()


class Cluster:
    """Owns a newly initialized cluster. Never accepts a database connection URL."""
    def __init__(self, tcp_port=None):
        self.tcp_port = tcp_port

    def __enter__(self):
        self.temp = tempfile.TemporaryDirectory(prefix='fl-pg-', dir='/tmp')
        self.root = Path(self.temp.name).resolve()
        self.data = self.root / 'data'
        self.socket = self.root / 'sock'
        self.socket.mkdir(mode=0o700)
        self.started = False
        try:
            self.command('initdb', '-D', str(self.data), '-A', 'trust', '-U', 'fixture_owner', '--no-locale', '-E', 'UTF8')
            listener = "-c listen_addresses=''" if self.tcp_port is None else f'-c listen_addresses=127.0.0.1 -c port={int(self.tcp_port)}'
            self.command('pg_ctl', '-D', str(self.data), '-l', str(self.root / 'server.log'),
                         '-o', f"{listener} -c unix_socket_directories='{self.socket}' -c unix_socket_permissions=0700 -c max_connections=32",
                         '-w', 'start')
            self.started = True
            with self.connect('postgres', autocommit=True) as conn:
                conn.execute('CREATE DATABASE faultline_fixture')
            return self
        except BaseException:
            self.__exit__(None, None, None)
            raise

    def command(self, name, *args):
        executable = shutil.which(name)
        if not executable:
            raise RuntimeError('PostgreSQL executable unavailable')
        subprocess.run([executable, *args], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30)

    def __exit__(self, *exc):
        if getattr(self, 'started', False) or (self.data / 'postmaster.pid').exists():
            self.command('pg_ctl', '-D', str(self.data), '-m', 'fast', '-w', 'stop')
        self.temp.cleanup()

    def connect(self, database='faultline_fixture', autocommit=False):
        # Only a private Unix socket in our own newly initialized data directory.
        return psycopg.connect(host=str(self.socket), dbname=database, user='fixture_owner', port=self.tcp_port or 5432,
                               autocommit=autocommit, connect_timeout=2, options='-c statement_timeout=3000 -c lock_timeout=2000')


class Case:
    def __init__(self, cluster, name, expectations):
        self.cluster, self.name = cluster, name
        # Duplicate names intentionally fail; no DROP, TRUNCATE or reset operation.
        with cluster.connect() as conn:
            conn.execute(sql.SQL('CREATE SCHEMA {}').format(sql.Identifier(name)))
            self.select_schema(conn)
            conn.execute(MIGRATION)
            with conn.cursor() as cur:
                cur.executemany('INSERT INTO expectations VALUES (%s,%s,%s,%s)', expectations)

    def select_schema(self, conn):
        conn.execute(sql.SQL('SET LOCAL search_path TO {}').format(sql.Identifier(self.name)))

    @contextlib.contextmanager
    def transaction(self, readonly=False):
        with self.cluster.connect() as conn:
            if readonly:
                conn.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
            self.select_schema(conn)
            yield conn

    def deliver(self, event, mode='correct'):
        tenant, identity, operation, amount, accepted = (event[k] for k in ('tenant', 'event', 'operation', 'amount', 'accepted'))
        with self.transaction() as conn:
            conn.execute('INSERT INTO deliveries DEFAULT VALUES')
            receipt_tenant = 'global' if mode == 'tenant-collision' else tenant
            fresh = conn.execute('INSERT INTO receipts VALUES (%s,%s) ON CONFLICT DO NOTHING RETURNING event', (receipt_tenant, identity)).fetchone()
            if mode == 'compensated' and operation == 'B':
                return 200
            duplicate_a = mode == 'compensated' and operation == 'A' and not fresh
            if not fresh and not duplicate_a:
                return 200
            new_operation = conn.execute('INSERT INTO decisions VALUES (%s,%s) ON CONFLICT DO NOTHING RETURNING operation', (tenant, operation)).fetchone()
            if not new_operation and not duplicate_a:
                return 200
            if new_operation:
                conn.execute('INSERT INTO settlements(tenant,operation,accepted) VALUES (%s,%s,%s)', (tenant, operation, accepted))
            if not accepted:
                return 200  # valid business rejection, no reservation or job
            if mode == 'wrong-amount' and operation == 'A':
                amount += 1
            if mode == 'substitute' and operation == 'B':
                operation = 'X'
            reservation = conn.execute('INSERT INTO reservations(tenant,operation,amount) VALUES (%s,%s,%s) RETURNING id', (tenant, operation, amount)).fetchone()[0]
            conn.execute('UPDATE stock SET remaining=remaining-%s', (amount,))
            if mode != 'missing-job' or operation != 'A':
                conn.execute('INSERT INTO jobs(reservation,tenant,operation,amount) VALUES (%s,%s,%s,%s)', (reservation, tenant, operation, amount))
        return 201

    def work(self):
        with self.transaction() as conn:
            conn.execute('UPDATE jobs SET finished=true WHERE NOT finished')

    def state(self):
        with self.transaction(readonly=True) as conn:
            expected = conn.execute('SELECT tenant,operation,amount,accepted FROM expectations').fetchall()
            effects = conn.execute('SELECT tenant,operation,amount FROM reservations').fetchall()
            settlements = conn.execute('SELECT tenant,operation,accepted FROM settlements').fetchall()
            jobs = conn.execute('SELECT tenant,operation,amount,finished FROM jobs').fetchall()
            wrong_links = conn.execute('''SELECT count(*) FROM jobs j JOIN reservations r ON j.reservation=r.id
                WHERE (j.tenant,j.operation,j.amount) IS DISTINCT FROM (r.tenant,r.operation,r.amount)''').fetchone()[0]
            balance = conn.execute('SELECT remaining FROM stock').fetchone()[0]
            received = conn.execute('SELECT count(*) FROM deliveries').fetchone()[0]
        result = observe(expected, effects, settlements, jobs, balance, received)
        result['job_errors'] += wrong_links
        return result


def validate_event(event):
    return (type(event) is dict and set(event) == {'tenant', 'event', 'operation', 'amount', 'accepted'}
            and all(type(event[k]) is str and 0 < len(event[k]) <= 48
                    and all(c.isascii() and (c.isalnum() or c == '-') for c in event[k])
                    for k in ('tenant', 'event', 'operation'))
            and type(event['amount']) is int and 1 <= event['amount'] <= 8 and type(event['accepted']) is bool)


@contextlib.contextmanager
def server(case, mode='correct', worker_delay=0.08, lose_ack=False):
    stop = threading.Event()
    last_delivery = [time.monotonic()]
    lock = threading.Lock()
    lost = [False]
    observed = threading.Event()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def do_POST(self):
            if self.path != '/events':
                self.send_error(404)
                return
            try:
                length = int(self.headers.get('Content-Length', '0'))
                if not 0 < length <= 4096:
                    raise ValueError()
                event = json.loads(self.rfile.read(length))
                if not validate_event(event):
                    raise ValueError()
            except (ValueError, KeyError):
                self.send_error(400)
                return
            try:
                code = case.deliver(event, mode)
            except psycopg.Error:
                self.send_error(503)
                return
            with lock:
                last_delivery[0] = time.monotonic()
                drop = lose_ack and not lost[0]
                lost[0] |= drop
            if drop:
                self.connection.shutdown(socket.SHUT_RDWR)
                self.close_connection = True
                return
            self.send_response(code)
            self.send_header('Content-Length', '0')
            self.end_headers()

        def do_GET(self):
            if self.path == '/health':
                self.send_response(200)
                self.send_header('Content-Length', '0')
                self.end_headers()
                return
            if self.path != '/state':
                self.send_error(404)
                return
            try:
                payload = json.dumps(case.state()).encode()
            except psycopg.Error:
                self.send_error(503)
                return
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
            observed.set()

        def setup(self):
            super().setup()
            self.connection.settimeout(3)

    class HTTPServer(ThreadingHTTPServer):
        daemon_threads = False
        request_queue_size = 64

        def handle_error(self, *_):
            logging.error('fixture request failed')

    httpd = HTTPServer(('127.0.0.1', 0), Handler)
    thread = threading.Thread(target=httpd.serve_forever, kwargs={'poll_interval': 0.02})
    thread.start()

    def worker():
        while not stop.wait(0.01):
            with lock:
                ready = observed.is_set() and worker_delay is not None and time.monotonic() - last_delivery[0] >= worker_delay
            if ready:
                try:
                    case.work()
                    return
                except psycopg.Error:
                    logging.error('fixture worker failed')
                    return

    jobs = threading.Thread(target=worker)
    jobs.start()
    try:
        yield f'http://127.0.0.1:{httpd.server_port}'
    finally:
        stop.set()
        httpd.shutdown()
        thread.join()
        httpd.server_close()
        jobs.join()
