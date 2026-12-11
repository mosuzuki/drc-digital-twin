"""Exercise the integrated interface and preserved archive, locally or on Pages."""
import argparse
import functools
import http.server
import json
import threading
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self,*_):pass


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--url')
    p.add_argument('--chromium',default='/usr/bin/chromium')
    p.add_argument('--screenshots',default='/tmp/drc-integrated')
    args=p.parse_args();server=None
    if args.url:url=args.url.rstrip('/')+'/'
    else:
        server=http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(QuietHandler,directory=str(ROOT/'_site')))
        threading.Thread(target=server.serve_forever,daemon=True).start()
        url=f'http://127.0.0.1:{server.server_port}/'
    try:
        with sync_playwright() as pw:
            browser=pw.chromium.launch(headless=True,args=['--no-sandbox'],**({'executable_path':args.chromium} if args.chromium else {}))
            page=browser.new_page(viewport={'width':1440,'height':1000})
            errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
            page.goto(url,wait_until='networkidle',timeout=120000)
            page.locator('#atlas').wait_for(state='visible',timeout=120000)
            page.locator('#experiment-chart svg').wait_for(timeout=30000)
            assert page.locator('nav a').count()==5
            assert page.locator('#lab-tail').count()==0
            assert page.locator('#experiment-summary tbody tr').count()==3
            page.screenshot(path=args.screenshots+'-overview.png')
            page.select_option('#level','zones')
            assert page.locator('#area option').count()==519
            page.select_option('#area',index=10)
            region=page.locator('#area-name').get_attribute('data-region')
            page.select_option('#metric','density')
            assert page.locator('#area-name').get_attribute('data-region')==region
            assert region in page.locator('#python-region').inner_text()
            assert 'People / km²' in page.locator('#regional-profile').inner_text()
            page.select_option('#level','areas')
            assert page.locator('#area option').count()==9720
            assert 'Unavailable' in page.locator('#regional-profile').inner_text()
            assert 'Parent Zone context' in page.locator('#regional-profile').inner_text()
            page.select_option('#level','provinces')
            page.locator('#virtual-drc').scroll_into_view_if_needed()
            page.screenshot(path=args.screenshots+'-atlas.png')
            page.select_option('#ebola-outbreak','COD-equateur-2020')
            assert page.locator('#study-reports tbody tr').count()==3
            assert 'unverified' in page.locator('#study-context').inner_text()
            page.locator('#study-context button').click()
            assert page.locator('#filter').input_value()=='Equateur'
            page.select_option('#experiment-region','SYN-3')
            page.select_option('#experiment-scenario','beta-004')
            assert '400 hypothetical' in page.locator('#experiment-status').inner_text()
            assert 'replay: pass' in page.locator('#experiment-meta').inner_text()
            page.locator('#laboratory').scroll_into_view_if_needed()
            page.screenshot(path=args.screenshots+'-laboratory.png')
            page.set_viewport_size({'width':390,'height':844})
            assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth'),'Mobile overflow'
            page.screenshot(path=args.screenshots+'-mobile.png')
            page.goto(url+'technical-archive.html',wait_until='networkidle',timeout=120000)
            page.locator('#lab-content').wait_for(state='visible')
            page.select_option('#lab-tail','14');page.select_option('#lab-seed','9')
            assert '5,713' in page.locator('#lab-run').inner_text()
            page.locator('#dynamic-run').click()
            assert '10 runs completed' in page.locator('#dynamic-message').inner_text()
            assert not errors,errors
            browser.close()
            print(json.dumps({'url':url,'integrated_atlas':'pass','evidence_context':'pass','external_engine_results':'pass',
                'technical_archive':'pass','mobile':'pass','javascript_errors':errors}))
    finally:
        if server:server.shutdown()


if __name__=='__main__':main()
