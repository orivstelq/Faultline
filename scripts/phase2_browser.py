#!/usr/bin/env python3
"""Static inspector parity and local file-open timing on installed browsers."""
import argparse
from contextlib import contextmanager
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import statistics
import subprocess
import tempfile
import threading
import time
import traceback
import sys

from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[1]


class Handler(SimpleHTTPRequestHandler):
    def log_message(self,*_): pass


class StaticServer(ThreadingHTTPServer):
    def handle_error(self,request,address):
        if not isinstance(sys.exc_info()[1],(BrokenPipeError,ConnectionResetError)):
            super().handle_error(request,address)


@contextmanager
def static_site():
    with tempfile.TemporaryDirectory(prefix='faultline-static-') as temp:
        (Path(temp)/'faultline').symlink_to(ROOT/'site/dist', target_is_directory=True)
        server=StaticServer(('127.0.0.1',0),partial(Handler,directory=temp))
        thread=threading.Thread(target=server.serve_forever,kwargs={'poll_interval':0.02});thread.start()
        try: yield f'http://127.0.0.1:{server.server_port}/faultline/inspector/'
        finally: server.shutdown();thread.join();server.server_close()


def cli(binary,*args):
    result=subprocess.run([binary,*map(str,args)],capture_output=True,text=True,timeout=10)
    return result.returncode,json.loads(result.stdout) if result.stdout else None


def open_report(page,path,verdict):
    page.locator('#file').set_input_files(str(path))
    page.locator("#cancel").wait_for(state="hidden"); page.locator("#report").wait_for(state="visible")
    assert page.locator('#verdict').inner_text()==verdict


def parity(page,binary,work):
    for path in (ROOT/'docs/report-example.json',ROOT/'docs/fixtures/inventory.json',ROOT/'docs/fixtures/stalled.json',work/'large.json'):
        _,summary=cli(binary,'summarize',path)
        open_report(page,path,summary['verdict'] if summary['verdict']!='INCONCLUSIVE' else summary['reports'][0]['verdict'])
        overview=summary['reports'][0]
        assert page.locator('#completeness').inner_text().replace(' ','_')==overview['completeness']
    base=ROOT/'docs/fixtures/inventory.json'; candidate=ROOT/'docs/fixtures/fulfillment.json'
    open_report(page,base,'PASS')
    _,expected=cli(binary,'diff',base,candidate)
    actual=page.evaluate('''async ([a,b])=>JSON.parse((await window.faultlineBrowser.compare(new Blob([a]),new Blob([b]),new AbortController().signal)).text)''',[base.read_text(),candidate.read_text()])
    assert actual==expected
    page.locator('#second').set_input_files(str(candidate));page.locator("#comparison").wait_for(state="visible")
    assert page.locator('#change').inner_text()=='incompatible'
    # File import rejects malformed, unsupported and tampered decision documents.
    for name,message in [('malformed.json','Invalid report.'),('unsupported.json','Unsupported report version.'),('tampered.json','Invalid report.')]:
        page.locator('#file').set_input_files(str(work/name));page.locator("#cancel").wait_for(state="hidden")
        assert message in page.locator('#status').inner_text(),page.locator('#status').inner_text()
    decision=ROOT/'site/inspector/examples/compensated.json'
    code,expected=cli(binary,'gate-report',decision)
    assert code==3
    page.locator('#file').set_input_files(str(decision));page.locator("#cancel").wait_for(state="hidden");page.locator("#policy-result").wait_for(state="visible")
    assert page.locator('#policy-status').inner_text()==expected['status']
    if page.locator('#history-example').count():
        page.locator('#history-example').click()
        page.locator('#policy-result').wait_for(state='visible')
        page.locator('#cancel').wait_for(state='hidden')
        from playwright.sync_api import expect
        expect(page.locator('#identity')).to_have_text('lifecycle-consumer')
        assert page.locator('#policy-status').inner_text()=='FAIL'
        page.locator('#tab-assertions').click()
        row=page.locator('#assertion-rows tr').filter(has_text='history-violations')
        assert 'mismatch' in row.inner_text()
        assert 'matched' in page.locator('#assertion-rows tr').filter(has_text='history-complete').inner_text()
        assert 'matched' in page.locator('#assertion-rows tr').filter(has_text='expected-total').inner_text()
    page.locator('#public-example').click();page.locator("#public-note").wait_for(state="visible")
    assert page.locator('#change').inner_text()=='observed degradation'
    assert '12 / 12' in page.locator('#delta').inner_text()
    assert 'effect-A' in page.locator('#pairs').inner_text() and 'effect-B' in page.locator('#pairs').inner_text()
    assert page.locator('#pairs').inner_text().count('mismatch')==2
    # keyboard navigation and assertion-to-evidence link
    page.locator('#tab-diff').focus();page.keyboard.press('Home');assert page.locator('#tab-deliveries').get_attribute('aria-selected')=='true'
    page.keyboard.press('ArrowRight');assert page.locator('#tab-assertions').get_attribute('aria-selected')=='true'
    page.get_by_role('button',name='Inspect evidence for effect-A').click();assert page.locator('#tab-raw').get_attribute('aria-selected')=='true'
    assert 'effect-A' in page.locator('#raw-source').inner_text()
    for width in (320,768,1280,1920):
        page.set_viewport_size({'width':width,'height':800})
        page.locator('#tab-diff').click()
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1'),width
    page.set_viewport_size({'width':1280,'height':800});page.evaluate('document.documentElement.style.zoom="200%"')
    zoom=page.evaluate('({scroll:document.documentElement.scrollWidth, viewport:innerWidth, client:document.documentElement.clientWidth, rect:document.body.getBoundingClientRect().width})'); print('zoom',zoom,flush=True)
    assert zoom['scroll'] <= zoom['viewport']+1,zoom
    page.evaluate('document.documentElement.style.zoom=""')
    for scheme in ('light','dark'):
        page.emulate_media(color_scheme=scheme)
        ratio=page.evaluate(r'''()=>{const e=document.querySelector('#policy-status');const rgb=x=>getComputedStyle(e).getPropertyValue(x).trim();const lum=x=>{let h=x.replace('#','');let a=[0,2,4].map(i=>parseInt(h.slice(i,i+2),16)/255).map(v=>v<=.04045?v/12.92:((v+.055)/1.055)**2.4);return .2126*a[0]+.7152*a[1]+.0722*a[2]};const text=getComputedStyle(e).color.match(/\d+/g).map(Number);const hex='#'+text.map(v=>v.toString(16).padStart(2,'0')).join('');let a=lum(hex),b=lum(rgb('--surface'));return (Math.max(a,b)+.05)/(Math.min(a,b)+.05)}''')
        assert ratio>=4.5,(scheme,ratio)
    # Reinspect local report bytes with the validator already resident while
    # offline. A cold worker still needs its static assets.
    page.context.set_offline(True)
    try:
        open_report(page,work/'large.json','NOT_EVALUATED')
        offline_comparison=page.evaluate('async ([a,b])=>JSON.parse((await window.faultlineBrowser.compare(new Blob([a]),new Blob([b]),new AbortController().signal)).text)',[base.read_text(),candidate.read_text()])
        assert offline_comparison['change']=='incompatible'
    finally: page.context.set_offline(False)
    assert len(page.workers)==1
    reset_started=time.perf_counter_ns()
    page.locator('#reset').click();assert page.locator('#report').is_hidden() and page.locator('#policy-result').is_hidden()
    for _ in range(50):
        if not page.workers: break
        page.wait_for_timeout(20)
    assert not page.workers
    reset_ms=(time.perf_counter_ns()-reset_started)/1e6
    # Cancellation while the fresh WebAssembly worker is loading.
    page.locator('#file').set_input_files(str(work/'large.json'))
    page.locator('#cancel').click();assert page.locator('#report').is_hidden()
    for _ in range(50):
        if not page.workers:break
        page.wait_for_timeout(20)
    assert not page.workers
    opens=[];renders=[]
    for _ in range(4):
        open_report(page,work/'large.json','NOT_EVALUATED')
        opens.append(page.evaluate('performance.getEntriesByName("faultline-open").at(-1).duration'))
        renders.append(page.evaluate('performance.getEntriesByName("faultline-render").at(-1).duration'))
    assert len(page.workers)==1
    page.locator('#reset').click()
    for _ in range(50):
        if not page.workers:break
        page.wait_for_timeout(20)
    assert not page.workers
    return {'cold_open_ms':round(opens[0],2),'warm_open_median_ms':round(statistics.median(opens[1:]),2),'renderer_median_ms':round(statistics.median(renders),2),'reset_ms':round(reset_ms,2),'retained_workers':len(page.workers),'offline_reinspection':True,'samples':4}


def main():
    parser=argparse.ArgumentParser();parser.add_argument('binary',type=Path);parser.add_argument('evidence',type=Path);parser.add_argument('--engines',nargs='+',default=['chromium','firefox','webkit']);args=parser.parse_args()
    work=args.evidence;work.mkdir(parents=True,exist_ok=False)
    raw=(ROOT/'examples/duplicate-fixed.yaml').read_text().replace('request_count: 2','request_count: 1000')
    (work/'large.yaml').write_text(raw)
    code,large=cli(args.binary.resolve(),'plan',work/'large.yaml');assert code==0 and large['counts']['planned']==1000
    (work/'large.json').write_text(json.dumps(large))
    (work/'malformed.json').write_text('{"schema_version":1,"schema_version":1}')
    large['schema_version']=999;(work/'unsupported.json').write_text(json.dumps(large))
    decision=json.loads((ROOT/'site/inspector/examples/compensated.json').read_text());decision['status']='PASS';decision['exit_code']=0;(work/'tampered.json').write_text(json.dumps(decision))
    results={}
    with static_site() as origin,sync_playwright() as playwright:
        for engine in args.engines:
            browser=None
            try:
                browser_type=getattr(playwright,engine)
                if engine=='chromium':
                    chrome=Path('/Applications/Google Chrome.app/Contents/MacOS/Google Chrome')
                    browser=browser_type.launch(executable_path=str(chrome) if chrome.exists() else None,headless=True)
                else:
                    cache=Path.home()/'Library/Caches/ms-playwright'
                    if engine=='webkit': executables=sorted(cache.glob('webkit-*/pw_run.sh'))
                    else: executables=sorted(cache.glob('firefox-*/firefox/Nightly.app/Contents/MacOS/firefox'))
                    kwargs={}
                    if executables: kwargs['executable_path']=str(executables[-1])
                    if engine=='firefox':
                        isolated=work/'firefox-home'
                        (isolated/'Library/Application Support/Firefox/Profiles').mkdir(parents=True,exist_ok=True)
                        (isolated/'Library/Caches/Firefox').mkdir(parents=True,exist_ok=True)
                        kwargs['env']={**os.environ,'CFFIXED_USER_HOME':str(isolated)}
                    browser=browser_type.launch(headless=True,**kwargs)
            except Exception as exc:
                results[engine]={'status':'BLOCKED','stage':'browser launch','message':str(exc).split('\n')[0][:200]};print(engine,results[engine],flush=True);continue
            try:
                page=browser.new_page(viewport={'width':1280,'height':800});page.set_default_timeout(15000);page.on('pageerror',lambda error: print('browser page error:',str(error)[:200],flush=True))
                network=[];page.on('request',lambda r:network.append((r.method,r.url)))
                page.goto(origin,wait_until='load');measurement=parity(page,args.binary.resolve(),work)
                deep=browser.new_page();deep.set_default_timeout(15000);deep.goto(origin+'#public-example',wait_until='load');deep.locator('#public-note').wait_for(state='visible');assert deep.locator('#change').inner_text()=='observed degradation';deep.close()
                assert all(method=='GET' and url.startswith(origin) for method,url in network),network
                results[engine]={'status':'PASS','version':browser.version,**measurement};print(engine,results[engine],flush=True)
                page.screenshot(path=str(work/f'{engine}.png'))
            except Exception as exc:
                results[engine]={'status':'FAIL','message':str(exc)[:400]};print(engine,results[engine],flush=True);traceback.print_exc()
                try: page.screenshot(path=str(work/f'{engine}-failure.png'))
                except Exception: pass
            finally: browser.close()
    (work/'results.json').write_text(json.dumps(results,indent=2)+'\n')
    if not any(x['status']=='PASS' for x in results.values()) or any(x['status']=='FAIL' for x in results.values()):raise SystemExit(1)


if __name__=='__main__':main()
