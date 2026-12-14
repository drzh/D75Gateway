"""Playwright regression against the actual loopback server. Optional silent video."""
import argparse
import secrets
from playwright.sync_api import sync_playwright, expect
from d75gateway.demo import Demo
from d75gateway.web.server import serve_web

parser = argparse.ArgumentParser()
parser.add_argument('--browser')
parser.add_argument('--video-dir')
args = parser.parse_args()
demo = Demo(manual=True)
token = secrets.token_urlsafe(36)
server, worker = serve_web(demo, "127.0.0.1", 0, token)
url = 'http://127.0.0.1:{}'.format(server.server_port)
try:
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=args.browser)
        for width, height, language in [(1366, 768, 'en'), (390, 844, 'zh')]:
            size = dict(width=width,height=height)
            context = browser.new_context(viewport=size, record_video_dir=args.video_dir,
                                          record_video_size=size if args.video_dir else None)
            page = context.new_page()
            errors = []
            page.on('pageerror', lambda e: errors.append(str(e)))
            demo.demo_api('reset', {})
            # Only a synthetic session is ever passed to the video context.
            page.goto(url+'/')
            page.evaluate("(t)=>sessionStorage.setItem('d75token',t)", token)
            page.reload()
            expect(page.get_by_test_id('demo-banner')).to_be_visible()
            page.locator('#lang-'+language).click()
            page.wait_for_function(
                "() => !languageBusy && !refreshing"
            )
            page.locator('#demoScene').select_option('qso')
            page.locator('#demoRun').click()
            expect(page.get_by_test_id('current-callsign')).to_have_text('N0CALL')
            page.get_by_test_id('rx-monitor').click()
            expect(page.get_by_test_id('rx-monitor')).to_have_attribute('aria-pressed','true')
            for ms, call in [(500, 'N0CALL'), (9000,'N0DEMO'), (9000,'N0XYZ')]:
                reply = context.request.post(url+'/api/demo/v1/advance', data={'ms':ms},
                                             headers={'Authorization':'Bearer '+token})
                assert reply.ok
                expect(page.get_by_test_id('current-callsign')).to_have_text(call, timeout=6000)
            page.get_by_test_id('rx-monitor').click()
            expect(page.get_by_test_id('rx-monitor')).to_have_attribute('aria-pressed','false')
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1')
            assert not errors, errors
            context.close()
        browser.close()
finally:
    demo.audio.close()
    server.shutdown()
    server.server_close()
    worker.join(2)
