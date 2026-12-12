"""Real Chromium UI with synthetic status; no public radio/HTTP traffic."""
import argparse
import json
from playwright.sync_api import sync_playwright
from d75gateway.web.control import WebControl
from d75gateway.web.server import WEB_HTML

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--browser')
args=parser.parse_args()
fixture=WebControl({}, {}, 'en_US',None,'N0CALL',lambda _:None).status()
fixture.update(bluetooth=True, activity='rx', current_station=dict(direction='RX',callsign='W1AW',suffix='TEST',destination='CQCQCQ',rpt1='W1AW   B',rpt2='REF030 C',reflector='REF030C',protocol='dplus',started_at=1700000000,elapsed_seconds=18.4,voice_frames=920), heard=[dict(callsign='N1ABC',target='REF030C',time=1700000000)])
mock='''<script>
for(const k of ['localStorage','sessionStorage']){const m=new Map();Object.defineProperty(window,k,{value:{getItem:n=>m.get(n)||null,setItem:(n,v)=>m.set(n,String(v)),removeItem:n=>m.delete(n)},configurable:true});}
const fixture=FIXTURE;let failed=false;
window.fetch=async(path,opt={})=>{let data={};if(path==='/api/status'){if(failed)throw Error('Offline');data=fixture;}else if(path==='/api/settings'){Object.assign(fixture.settings,JSON.parse(opt.body));data={settings:fixture.settings,saved:true};}else if(path.startsWith('/api/hosts'))data={hosts:[],offset:0,total:0};else data={rows:[],favorites:[],records:{}};return new Response(JSON.stringify(data),{status:200,headers:{'Content-Type':'application/json'}});};
</script>'''.replace('FIXTURE',json.dumps(fixture,ensure_ascii=False))
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=args.browser,headless=True,args=['--no-sandbox','--disable-dev-shm-usage'])
    page=browser.new_page(viewport={'width':1366,'height':768})
    errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    page.set_content(WEB_HTML.replace('<head>','<head>'+mock,1))
    page.locator('#token').fill('testtoken'*4);page.locator('#login').click()
    page.wait_for_function("document.querySelector('#talkCall').textContent==='W1AW'")
    assert page.locator('#talkSuffix').inner_text()=='TEST'
    assert page.locator('#talkDuration').inner_text()=='0:18'
    assert page.locator('#talkFrames').inner_text()=='920'
    assert 'N1ABC' in page.locator('#talkLast').inner_text()
    page.locator('#lang-en').click();page.wait_for_function("!languageBusy && fixture.settings.ui_language==='en_US'")
    assert page.locator('#nowTalking h2').inner_text()=='Now Talking'
    page.evaluate("fixture.current_station={...fixture.current_station,direction:'TX',callsign:'N0CALL',suffix:'',voice_frames:5};fixture.activity='tx';void refresh()")
    page.wait_for_function("document.querySelector('#talkCall').textContent==='N0CALL'")
    assert page.locator('#talkMode').inner_text().startswith('TX')
    page.evaluate("fixture.activity='idle';fixture.current_station=null;void refresh()")
    page.wait_for_function("document.querySelector('#talkCall').textContent==='—'")
    assert page.locator('#talkMode').inner_text()=='Idle'
    page.evaluate("fixture.activity='rx';fixture.current_station={direction:'RX',callsign:'<img src=x>',elapsed_seconds:1,voice_frames:2};void refresh()")
    page.wait_for_function("document.querySelector('#talkCall').textContent==='<img src=x>'")
    assert page.locator('#nowTalking img').count()==0
    page.evaluate('failed=true;void refresh()')
    page.wait_for_function("document.querySelector('#talkMode').textContent==='Status unavailable'")
    assert page.locator('#talkCall').inner_text()=='—'
    page.set_viewport_size({'width':390,'height':844})
    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
    assert not errors,errors
    browser.close()
print('PASS: live RX/TX/idle, suffix/elapsed/frame count, bilingual display, stale-state clearing, safe text and mobile layout')
