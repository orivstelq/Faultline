#!/usr/bin/env python3
"""Independent process-wire MCP and separate Go-module smoke checks."""
import argparse
import json
import os
from pathlib import Path
import queue
import shutil
import subprocess
import threading
import time

from phase1_demo import demo, ROOT


class Client:
    def __init__(self, binary, work, *flags):
        self.process = subprocess.Popen([binary, 'mcp', '--workspace', str(work), *flags],
                                        stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                        stderr=subprocess.PIPE, text=True)
        self.messages = queue.Queue()
        self.number = 0
        self.reader = threading.Thread(target=self.read, daemon=True)
        self.reader.start()

    def read(self):
        for line in self.process.stdout:
            self.messages.put(json.loads(line))

    def send(self, method, params=None, notification=False):
        msg = {'jsonrpc': '2.0', 'method': method}
        if params is not None:
            msg['params'] = params
        if not notification:
            self.number += 1
            msg['id'] = self.number
        self.process.stdin.write(json.dumps(msg)+'\n')
        self.process.stdin.flush()
        return msg.get('id')

    def call(self, method, params=None):
        ident = self.send(method, params)
        response = self.messages.get(timeout=8)
        assert response['id'] == ident, response
        return response

    def initialize(self):
        assert 'error' in self.call('tools/list')
        reply = self.call('initialize', {'protocolVersion': '2025-11-25',
                                         'capabilities': {}, 'clientInfo': {'name': 'wire test', 'version': '1'}})
        assert reply['result']['protocolVersion'] == '2025-11-25'
        assert 'tools' in reply['result']['capabilities']
        self.send('notifications/initialized', notification=True)
        return {tool['name'] for tool in self.call('tools/list')['result']['tools']}

    def tool(self, name, **arguments):
        return self.call('tools/call', {'name': name, 'arguments': arguments})['result']

    def close(self):
        self.process.stdin.close()
        try:
            assert self.process.wait(timeout=5) == 0
            assert not self.process.stderr.read()
        finally:
            if self.process.poll() is None:
                self.process.kill()
                self.process.wait()
        self.reader.join(timeout=2)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('binary', type=Path)
    parser.add_argument('evidence', type=Path)
    args = parser.parse_args()
    binary = str(args.binary.resolve())
    work = args.evidence.resolve()
    work.mkdir(parents=True)
    reports = work/'workspace with spaces'
    reports.mkdir()
    for mode, name, status in [('balanced','correct',0),('compensated','compensated',3)]:
        with demo(binary, mode) as origin:
            source = reports/f'{name}.yaml'
            source.write_text((ROOT/'examples/effects.yaml').read_text().replace('http://127.0.0.1:8086',origin))
            result = subprocess.run([binary,'run',str(source),'--format','json'],capture_output=True,timeout=10)
            assert result.returncode == status
            (reports/f'{name}.json').write_bytes(result.stdout)
    (reports/'invalid.json').write_text('{broken')
    (work/'outside.json').write_bytes((reports/'correct.json').read_bytes())
    (reports/'escape.json').symlink_to(work/'outside.json')
    os.mkfifo(reports/'pipe')
    first = Client(binary,reports)
    try:
        assert first.initialize() == {'inspect_report','compare_reports'}
        assert first.tool('inspect_report',path='correct.json')['structuredContent']['exit_code']==0
        assert first.tool('inspect_report',path='compensated.json')['structuredContent']['exit_code']==3
        compared=first.tool('compare_reports',base='correct.json',candidate='compensated.json')['structuredContent']
        expected=subprocess.run([binary,'diff',str(reports/'correct.json'),str(reports/'compensated.json')],capture_output=True,timeout=10)
        assert compared['comparison']==json.loads(expected.stdout)
        assert compared['assertions_total']==len(compared['comparison']['assertions'])
        for name in ['../outside.json','escape.json','pipe','invalid.json','/outside.json','missing.json']:
            assert first.tool('inspect_report',path=name)['isError']
        assert first.tool('run_scenario',path='correct.yaml')['isError']
        assert first.tool('inspect_report',path='correct.json',extra=True)['isError']
        assert 'result' in first.call('ping')
    finally:
        first.close()
    durations={}
    with demo(binary,'balanced') as origin:
        raw=(ROOT/'examples/effects.yaml').read_text().replace('http://127.0.0.1:8086',origin)
        (reports/'approved.yaml').write_text(raw)
        (reports/'slow.yaml').write_text(raw.replace('  schedule: {','  initial_delay: 2s\n  schedule: {'))
        client=Client(binary,reports,'--allow-run','approved.yaml','--allow-run','slow.yaml')
        try:
            assert 'run_scenario' in client.initialize()
            assert client.tool('run_scenario',path='correct.yaml')['isError']
            request=client.send('tools/call',{'name':'run_scenario','arguments':{'path':'slow.yaml'}})
            time.sleep(.1)
            client.send('notifications/cancelled',{'requestId':request},notification=True)
            time.sleep(.15)
            assert 'result' in client.call('ping')
            # Cancel before initial delay; on a fresh service the approved run now passes.
            assert client.tool('run_scenario',path='approved.yaml')['structuredContent']['exit_code']==0
        finally:
            client.close()
    with demo(binary,'compensated') as origin:
        (reports/'faulty.yaml').write_text((ROOT/'examples/effects.yaml').read_text().replace('http://127.0.0.1:8086',origin))
        client=Client(binary,reports,'--allow-run','faulty.yaml')
        try:
            client.initialize()
            result=client.tool('run_scenario',path='faulty.yaml')
            assert result['isError'] and result['structuredContent']['exit_code']==3
        finally:
            client.close()
    module=work/'independent module'
    shutil.copytree(ROOT/'examples/sdk-consumer',module)
    environment={**os.environ,'GOWORK':'off','GOPROXY':'off'}
    started=time.monotonic()
    subprocess.run(['go','mod','edit','-replace',f'github.com/orivstelq/faultline={ROOT}'],cwd=module,env=environment,check=True,timeout=15)
    subprocess.run(['go','build','-mod=readonly','-o','consumer','.'],cwd=module,env=environment,check=True,timeout=120)
    for mode,code in [('balanced',0),('compensated',3)]:
        with demo(binary,mode) as origin:
            scenario=module/f'{mode}.yaml'
            scenario.write_text((ROOT/'examples/effects.yaml').read_text().replace('http://127.0.0.1:8086',origin))
            result=subprocess.run([module/'consumer',scenario],capture_output=True,timeout=10)
            assert result.returncode==code
            report=json.loads(result.stdout)
            assert report['exit_code']==code and report['counts']['reads_completed']==12
            (work/f'sdk-{mode}.json').write_bytes(result.stdout)
            if code==0:durations['sdk_first_result_seconds']=round(time.monotonic()-started,3)
    (work/'summary.json').write_text(json.dumps({'mcp':'PASS','sdk':'PASS',**durations},indent=2)+'\n')
    print('Independent MCP wire client and separate Go module passed')


if __name__=='__main__':main()
