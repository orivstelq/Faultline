#!/usr/bin/env python3
"""Compare the common local inspector path on audited and candidate binaries."""
import argparse
from contextlib import contextmanager
import json
from pathlib import Path
import shutil
import statistics
import subprocess
import tempfile
import time
from playwright.sync_api import sync_playwright, expect


@contextmanager
def inspector(binary):
    process=subprocess.Popen([str(binary),'ui','--port','0'],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True)
    try:
        line=process.stdout.readline();origin=line.split()[-1]
        assert origin.startswith('http://127.0.0.1:')
        yield origin
    finally:
        process.terminate();process.wait(timeout=5)


def main():
    p=argparse.ArgumentParser();p.add_argument('baseline',type=Path);p.add_argument('candidate',type=Path);p.add_argument('cost',type=Path);p.add_argument('evidence',type=Path);args=p.parse_args()
    evidence=args.evidence.resolve();evidence.mkdir(exist_ok=False,parents=True);rows=[]
    with sync_playwright() as playwright,tempfile.TemporaryDirectory(prefix='faultline-browser-pairs-') as temp:
        chrome=Path('/Applications/Google Chrome.app/Contents/MacOS/Google Chrome')
        browser=playwright.chromium.launch(executable_path=str(chrome) if chrome.exists() else None,headless=True)
        try:
            for n in (2,100,1000):
                report=args.cost/f'representative-{n}-baseline.json'
                document=json.loads(report.read_text());assert document['counts']['reads_completed']==n
                # Both binaries receive identical validated report bytes.
                with inspector(args.baseline.resolve()) as a,inspector(args.candidate.resolve()) as b:
                    pages={v:browser.new_page(viewport={'width':1360,'height':760}) for v in ('baseline','candidate')}
                    try:
                        pages['baseline'].goto(a,wait_until='load');pages['candidate'].goto(b,wait_until='load')
                        for repeat in range(4):
                            order=['baseline','candidate'] if repeat%2==0 else ['candidate','baseline']
                            for variant in order:
                                page=pages[variant];path=Path(temp)/f'{n}-{variant}-{repeat}.json';shutil.copy2(report,path)
                                started=time.perf_counter_ns();page.locator('#file').set_input_files(str(path));expect(page.locator('#source')).to_have_text(path.name,timeout=15000);expect(page.locator('#verdict')).to_have_text('PASS')
                                page.evaluate('()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)))')
                                elapsed=(time.perf_counter_ns()-started)/1e6
                                render=page.evaluate('''([raw,name])=>{const start=performance.now();showReport(raw,name);void document.body.offsetWidth;return performance.now()-start}''',[report.read_text(),path.name])
                                rows.append({'n':n,'variant':variant,'repeat':repeat,'open_ms':elapsed,'render_layout_ms':render})
                    finally:
                        for page in pages.values():page.close()
                print('Paired local browser',n,flush=True)
        finally:browser.close()
    (evidence/'samples.json').write_text(json.dumps(rows,indent=2)+'\n')
    summary=[]
    for n in (2,100,1000):
        for variant in ('baseline','candidate'):
            samples=[r for r in rows if r['n']==n and r['variant']==variant]
            summary.append({'n':n,'variant':variant,'cold_open_ms':samples[0]['open_ms'],'warm_open_median_ms':statistics.median(r['open_ms'] for r in samples[1:]),'renderer_layout_median_ms':statistics.median(r['render_layout_ms'] for r in samples)})
    (evidence/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')


if __name__=='__main__':main()
