"""Optional Chromium integration test; synthetic HTTP responses, real DOM events."""
import argparse
import json
from playwright.sync_api import sync_playwright
from d75gateway.web.control import WebControl
from d75gateway.web.server import WEB_HTML

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--browser', help='Chromium executable')
args = parser.parse_args()
c = WebControl({}, {}, 'en_US', None, 'N0CALL', lambda _: None, ui_language='en_US')
c.change_settings({'favorites': [{'target': 'XLX002C', 'note': 'Example', 'group': ''}]})
status = c.status()
status.update(host_revision='first', recent_links=[{'target': 'REF030C', 'time': 1234}],
              managed={'configured': True, 'phase': 'stopped', 'config': {'callsign': 'N0CALL', 'address': '00:11:22:33:44:55', 'reflector': '', 'history_days': 90, 'hosts_hours': 24}})
mock = '''<script>
for(const k of ['localStorage','sessionStorage']) {const m=new Map();Object.defineProperty(window,k,{value:{getItem:n=>m.get(n)||null,setItem:(n,v)=>m.set(n,String(v)),removeItem:n=>m.delete(n)},configurable:true});}
const fixture=STATUS;
let catalog=[...Array.from({length:99},(_,i)=>({name:'REF'+String(i+1).padStart(3,'0'),protocol:'dplus'})),{name:'XLX002',protocol:'dcs'},{name:'XLX078',protocol:'dextra'},{name:'DCS002',protocol:'dcs'},{name:'XRF002',protocol:'dextra'}];
let commands=[], requests=[], failed=false;
window.fetch=async (path,opt={})=>{let data={},code=200;
 if(path==='/api/status')data=fixture;
 else if(path.startsWith('/api/hosts?')){const p=new URLSearchParams(path.split('?')[1]);const q=p.get('q')||'',offset=Number(p.get('offset')||0);requests.push(q);const matches=catalog.filter(x=>x.name.includes(q)).sort((a,b)=>a.name.localeCompare(b.name));data={hosts:matches.slice(offset,offset+80),total:matches.length,offset};if(q==='REF')await new Promise(r=>setTimeout(r,550));if(failed){code=503;data={error:'offline'}}}
 else if(path==='/api/command'){commands.push(JSON.parse(opt.body));data={queued:true,task_id:'demo'}}
 else if(path==='/api/settings'){const body=JSON.parse(opt.body);Object.assign(fixture.settings,body);data={settings:fixture.settings,saved:true};}
 else if(path==='/api/host-overrides')data={records:{}};else data={rows:[],favorites:[]};
 return new Response(JSON.stringify(data),{status:code,headers:{'Content-Type':'application/json'}});};
</script>'''.replace('STATUS', json.dumps(status, ensure_ascii=False))
html = WEB_HTML.replace('<head>', '<head>'+mock, 1)
with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=args.browser, headless=True, args=['--no-sandbox','--disable-dev-shm-usage'])
    page = browser.new_page(viewport={'width':1366, 'height':768})
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.set_content(html)
    page.locator('#token').fill('testtoken'*4); page.locator('#login').click()
    page.locator('#app').wait_for(state='visible')
    dest = page.locator('#dest')
    popup = page.locator('#dest-options')
    def rows():
        return popup.locator('[role=option] strong').all_text_contents()
    def wait_row(text):
        popup.get_by_text(text, exact=True).wait_for(timeout=5000)
    dest.fill('')
    dest.click(); wait_row('XLX002C'); wait_row('REF030C'); wait_row('REF001A')
    assert rows()[:2] == ['XLX002C','REF030C'], rows()
    assert len(rows()) <= 104
    page.locator('#dest').locator('..').locator('.combo-pages button').last.click()
    wait_row('REF080A')
    dest.fill('REF'); page.wait_for_timeout(200); dest.fill('xlx'); wait_row('XLX078A')
    page.wait_for_timeout(700)
    assert all(x.startswith('XLX') for x in rows()), rows()
    dest.fill('002'); wait_row('DCS002A'); wait_row('XRF002A'); wait_row('REF002A')
    dest.fill('xlx002b'); wait_row('XLX002B'); assert rows()==['XLX002B'],rows()
    page.locator('#dest-module').select_option('D'); wait_row('XLX002D'); assert dest.input_value()=='XLX002D'
    dest.press('ArrowDown'); dest.press('Enter'); assert dest.input_value()=='XLX002D';assert dest.get_attribute('aria-expanded')=='false'
    assert page.evaluate('commands.length')==0
    dest.fill('XLX999Z');page.wait_for_function("document.querySelector('#dest-info').textContent.includes('No match')");assert dest.input_value()=='XLX999Z'
    dest.press('Escape');assert dest.get_attribute('aria-expanded')=='false'
    page.evaluate("fixture.managed.phase='running';refresh()")
    page.locator('#link').wait_for();page.wait_for_function("!document.querySelector('#link').disabled")
    page.locator('#link').click();assert page.evaluate('commands[0].target')=='XLX999Z'
    dest.fill('XLX');wait_row('XLX078Z');page.evaluate("catalog=catalog.map(x=>x.name==='XLX078'?{name:'XLX777',protocol:'dcs'}:x);fixture.host_revision='second';refresh()")
    wait_row('XLX777Z');assert 'XLX078Z' not in rows()
    page.evaluate('failed=true');dest.fill('REF0');page.wait_for_function("document.querySelector('#dest-info').textContent.includes('Hosts unavailable')");assert dest.input_value()=='REF0'
    page.evaluate('failed=false');dest.press('Escape')
    page.locator('#favtarget').fill('DCS002C');page.locator('#favtarget-options').get_by_text('DCS002C',exact=True).click();assert page.locator('#favtarget').input_value()=='DCS002C';assert page.evaluate('commands.length')==1
    page.evaluate("fixture.managed.phase='stopped';refresh()")
    page.locator('[data-page=settings]').click();page.wait_for_function("!document.querySelector('#stationTarget').disabled")
    station=page.locator('#stationTarget');station.fill('REF030');page.locator('#stationTarget-module').select_option('C');page.locator('#stationTarget-options').get_by_text('REF030C',exact=True).click();assert station.input_value()=='REF030C'
    page.wait_for_timeout(2300);assert station.input_value()=='REF030C'
    page.locator('#ui').select_option('zh_CN');page.wait_for_function("document.documentElement.lang==='zh-CN'")
    page.set_viewport_size({'width':390,'height':844})
    for name,field in [('dashboard','dest'),('dashboard','favtarget'),('settings','stationTarget')]:
        page.locator('[data-page='+name+']').click();el=page.locator('#'+field);el.fill('002');page.locator('#'+field+'-options').get_by_text('REF002'+('Z' if field=='dest' else 'C'),exact=True).wait_for(timeout=5000)
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'), field
        el.press('Escape')
    page.evaluate("fixture.managed.phase='running';fixture.bluetooth=true;fixture.network_metrics={buffer_depth:3,jitter_ms:1.2,overruns:0};refresh()")
    page.locator('[data-page=system]').click();page.wait_for_timeout(2300)
    page.evaluate("fixture.network_metrics.buffer_depth=7;fixture.network_metrics.jitter_ms=2.4;refresh()")
    page.locator('#bufferChart svg').wait_for(timeout=5000)
    with page.expect_download() as download:
        page.locator('#diagnosticExport').click()
    report=json.loads(download.value.path().read_text())
    assert report['network']['buffer_depth']==7
    assert len(report['quality_samples'])>=2
    assert 'N0CALL' not in json.dumps(report) and '00:11:22:33:44:55' not in json.dumps(report)
    assert not errors,errors
    browser.close()
print('PASS: real Chromium DOM, all three editable pickers, shortcuts, paging, stale replies, exact modules, keyboard, manual link, catalog changes, failure and mobile width')
