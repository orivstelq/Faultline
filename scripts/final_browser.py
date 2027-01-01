#!/usr/bin/env python3
"""Exercise the static first-use page and its evidence links in three browsers."""
from contextlib import nullcontext
from urllib.request import urlopen
import argparse
import json
import os
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
from phase2_browser import static_site, ROOT, cli


def main():
    p=argparse.ArgumentParser();p.add_argument('binary',type=Path);p.add_argument('evidence',type=Path);p.add_argument('--capture',type=Path);p.add_argument('--url');a=p.parse_args()
    a.evidence.mkdir(parents=True)
    fixtures=ROOT/'site/dist/inspector/examples'
    if a.url:
        if a.url != 'https://faultline.sidbajoji.dev/':
            raise ValueError("Only the existing public production site may be verified")
        fixtures=a.evidence/'public-fixtures';fixtures.mkdir()
        for name in ('correct','compensated','history','sampling'):
            with urlopen(a.url+'inspector/examples/'+name+'.json',timeout=15) as response:
                data=response.read(2*1024*1024+1)
                assert len(data)<=2*1024*1024
            (fixtures/f'{name}.json').write_bytes(data)
    for name,code in [('correct',0),('compensated',3),('history',3),('sampling',0)]:
        actual,decision=cli(str(a.binary.resolve()),'gate-report',fixtures/f'{name}.json')
        assert actual==code and decision['exit_code']==code
    with (nullcontext(a.url+'inspector/') if a.url else static_site()) as inspector,sync_playwright() as playwright:
        home=inspector.removesuffix('inspector/')
        for name in ('chromium','firefox','webkit'):
            browser_type=getattr(playwright,name)
            kwargs={}
            if name=='chromium':
                chrome=Path('/Applications/Google Chrome.app/Contents/MacOS/Google Chrome')
                if chrome.exists():kwargs['executable_path']=str(chrome)
            else:
                cache=Path.home()/'Library/Caches/ms-playwright'
                pattern='webkit-*/pw_run.sh' if name=='webkit' else 'firefox-*/firefox/Nightly.app/Contents/MacOS/firefox'
                executables=sorted(cache.glob(pattern))
                if executables:kwargs['executable_path']=str(executables[-1])
                if name=='firefox':
                    isolated=a.evidence.resolve()/'firefox-home'
                    (isolated/'Library/Application Support/Firefox/Profiles').mkdir(parents=True)
                    (isolated/'Library/Caches/Firefox').mkdir(parents=True)
                    kwargs['env']={**os.environ,'CFFIXED_USER_HOME':str(isolated)}
            browser=browser_type.launch(headless=True,**kwargs)
            context=browser.new_context(color_scheme='light',reduced_motion='reduce',viewport={'width':1200,'height':830})
            page=context.new_page()
            requests=[]
            page.on('request',lambda request:requests.append(request.url))
            page.goto(home,wait_until='networkidle')
            expect(page.locator('h1')).to_have_text('12 successful requests. One lost reservation.')
            expect(page.locator('.case-totals dd')).to_have_text(['12','6','2'])
            expect(page.locator('.correct-effects')).to_be_visible()
            page.locator('#correct-run').focus()
            page.keyboard.press('ArrowRight')
            expect(page.locator('#broken-run')).to_be_checked()
            expect(page.locator('.broken-effects')).to_be_visible()
            expect(page.locator('.correct-effects')).to_be_hidden()
            assert 'effect-A' in page.locator('.broken-effects').inner_text()
            assert 'effect-B' in page.locator('.broken-effects').inner_text()
            assert page.locator('link[rel=canonical]').get_attribute('href').endswith('/')
            if name=='chromium' and a.capture:
                page.set_viewport_size({'width':1200,'height':630})
                page.screenshot(path=str(a.capture),animations='disabled')
            for width in (320,768,1280,1920):
                page.set_viewport_size({'width':width,'height':800})
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1')
            def contrast():
                ratios=page.evaluate("""() => {
                    const colors=getComputedStyle(document.documentElement);
                    const value=name=>colors.getPropertyValue('--'+name).trim();
                    const luminance=hex=>{
                        const rgb=[1,3,5].map(i=>parseInt(hex.slice(i,i+2),16)/255).map(c=>c<=.04045?c/12.92:((c+.055)/1.055)**2.4);
                        return rgb[0]*.2126+rgb[1]*.7152+rgb[2]*.0722;
                    };
                    return ['text','muted','link','pass','fail'].flatMap(fg=>['canvas','surface'].map(bg=>{
                        const a=luminance(value(fg)),b=luminance(value(bg));
                        return (Math.max(a,b)+.05)/(Math.min(a,b)+.05);
                    }));
                }""")
                assert min(ratios)>=4.5,ratios
            contrast()
            page.emulate_media(color_scheme='dark',reduced_motion='reduce')
            contrast()
            expect(page.locator('.broken-effects')).to_be_visible()
            with page.expect_download() as download:
                page.get_by_role('link',name='Sampling decision · PASS').click()
            assert download.value.suggested_filename=='sampling.json'
            assert json.loads(Path(download.value.path()).read_text())['exit_code']==0
            with page.expect_download() as download:
                page.get_by_role('link',name='Download verified reduction evidence').click()
            reduction=json.loads(Path(download.value.path()).read_text())
            assert reduction['reduced']['deliveries']==['A','A'] and reduction['one_minimal']
            for slug in ('duplicate-webhooks','committed-history','required-ci'):
                page.goto(home+'docs/'+slug+'.html')
                assert page.locator('meta[name=description]').get_attribute('content')
            page.goto(home+'#history-and-reduction')
            expect(page.locator('#history-and-reduction')).to_be_visible()
            page.goto(inspector)
            page.locator('#public-example').click()
            expect(page.locator('#public-note')).to_be_visible()
            expect(page.locator('#change')).to_have_text('observed degradation')
            expect(page.locator('#pairs')).to_contain_text('effect-A')
            expect(page.locator('#pairs')).to_contain_text('effect-B')
            page.locator('#history-example').click()
            expect(page.locator('#policy-status')).to_have_text('FAIL')
            assert all(url.startswith(home) for url in requests),requests
            (a.evidence/f'{name}.json').write_text(json.dumps({'status':'PASS','widths':[320,768,1280,1920],'keyboard':True,'local_downloads':True,'contrast':True,'use_case_pages':3,'requests':len(requests)})+'\n')
            context.close();browser.close()
    print('Homepage evidence, keyboard selection, reflow, theme and local downloads passed on three browsers')


if __name__=='__main__':main()
