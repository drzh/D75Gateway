"""Measure stable dashboard geometry in Chromium using synthetic snapshots."""
import argparse
import json
from playwright.sync_api import sync_playwright
from d75gateway.config import BASE, OPTIONS
from d75gateway.web.control import WebControl
from d75gateway.web.server import WEB_HTML

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--browser')
args = parser.parse_args()
fixture = WebControl({}, {}, 'en_US', None, 'N0CALL', lambda _: None).status()
fixture.update(bluetooth=True, activity='idle', current_station=None,
               managed=dict(configured=True, phase='running', config=dict(OPTIONS, **BASE), error=''),
               task_epoch='test', tasks=[], heard=[])
mock = '''<script>
for(const k of ['localStorage','sessionStorage']){const m=new Map();Object.defineProperty(window,k,{value:{getItem:n=>m.get(n)||null,setItem:(n,v)=>m.set(n,String(v)),removeItem:n=>m.delete(n)},configurable:true});}
const fixture=FIXTURE;let failed=false;
window.fetch=async(path,opt={})=>{let data={};if(path==='/api/status'){if(failed)throw Error('Offline '+('long error '.repeat(100)));data=fixture;}else if(path==='/api/settings'){Object.assign(fixture.settings,JSON.parse(opt.body));data={settings:fixture.settings,saved:true};}else if(path.startsWith('/api/hosts'))data={hosts:[],offset:0,total:0};else data={rows:[],favorites:[],records:{}};return new Response(JSON.stringify(data),{status:200,headers:{'Content-Type':'application/json'}});};
</script>'''.replace('FIXTURE',json.dumps(fixture,ensure_ascii=False))

with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=args.browser, headless=True,
                                args=['--no-sandbox','--disable-dev-shm-usage'])
    cases = 0
    for width, height in [(1366, 768), (1024, 768), (390, 844), (320, 720)]:
        for language in ('zh','en'):
            for density in ('compact','comfortable'):
                page = browser.new_page(viewport={'width': width,'height': height},
                                        has_touch=width<650,
                                        user_agent='Mozilla/5.0 D75GatewayAndroid/0.8.8' if width<650 else None)
                errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
                page.set_content(WEB_HTML.replace('<head>','<head>'+mock,1))
                page.locator('#token').fill('testtoken'*4);page.locator('#login').click()
                page.locator('#nowTalking').wait_for(state='visible')
                page.locator('#lang-'+language).click()
                page.wait_for_function('!languageBusy && !refreshing')
                page.evaluate("document.documentElement.dataset.density="+json.dumps(density))
                page.evaluate('window.scrollTo(0,0)')
                def geometry():
                    return page.evaluate("""() => Object.fromEntries(['#taskPanel','#nowTalking','.tiles','#reflectorPanel','#favoritesPanel','#dest','#favs'].map(s=>{const r=document.querySelector(s).getBoundingClientRect();return [s,[r.x+scrollX,r.y+scrollY,r.width].map(v=>Math.round(v*100)/100)]}))""")
                original=geometry()
                def check(label):
                    actual=geometry()
                    assert actual==original, (width,language,density,label,original,actual)
                    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),(width,language,density,label,'horizontal overflow')
                def update(js):
                    page.evaluate(js+'; render(fixture)')
                update("fixture.tasks=Array.from({length:30},(_,i)=>({id:'t'+i,state:i%3===0?'failed':i%3===1?'queued':'running',action:'link',target:'REF030C',detail:'detailed error '.repeat(20)}))")
                check('tasks added')
                page.locator('#taskToggle').click();assert page.locator('#taskPopup').is_visible()
                check('task popup open')
                assert page.locator('#taskRows').evaluate('(e)=>e.scrollHeight>e.clientHeight')
                update("fixture.tasks=fixture.tasks.map(t=>({...t,state:'completed'}))")
                check('tasks complete')
                page.evaluate('for(const row of taskRows.values())row.finished=Date.now()-6000;drawTasks()')
                check('tasks expired')
                page.keyboard.press('Escape');assert not page.locator('#taskPopup').is_visible()
                check('popup closed')
                update("fixture.current_station={direction:'RX',callsign:'W1AW',suffix:'TEST',destination:'CQCQCQ',rpt1:'W1AW B',rpt2:'REF030 C',reflector:'REF030C',protocol:'dplus',started_at:1700000000,elapsed_seconds:18.4,voice_frames:920};fixture.activity='rx';fixture.heard=[{callsign:'W1AW',target:'REF030C',time:1700000000}]")
                check('RX')
                update("fixture.current_station={...fixture.current_station,direction:'TX',callsign:'N0CALL',rpt1:'W'.repeat(200),voice_frames:99999999,elapsed_seconds:100000};fixture.activity='tx';fixture.managed.error='Long diagnostic '.repeat(100)")
                check('TX, long strings and managed error')
                page.locator('#talkDetails').click();assert page.locator('#fullDetails').is_visible();assert 'W'*100 in page.locator('#detailsText').inner_text()
                check('details dialog');page.keyboard.press('Escape')
                update("fixture.current_station=null;fixture.activity='idle';fixture.bluetooth=false;fixture.heard=[];fixture.managed.error=''")
                check('idle disconnected')
                page.evaluate("liveStale=true;renderCurrentStation(fixture,true);notice('Long error '.repeat(100))")
                check('stale and notice')
                page.locator('#messageDetails').click();assert page.locator('#fullDetails').is_visible();page.keyboard.press('Escape')
                check('notice details')
                if width<650:
                    # Exercise the exact JS export protocol with a local MessageChannel.
                    result=page.evaluate("""async()=>{const c=new MessageChannel();let done=new Promise(r=>{c.port1.onmessage=e=>r(JSON.parse(e.data))});window.dispatchEvent(new MessageEvent('message',{data:'d75-export-channel-v1',ports:[c.port2]}));await downloadJson('d75gateway-favorites.json',[{target:'REF030C',note:'中文'}]);return await done}""")
                    assert result['name']=='d75gateway-favorites.json' and '中文' in result['text']
                    assert page.evaluate("downloadBlob('d75gateway-history.json',new Blob(['x'.repeat(4*1024*1024+1)]))")==False
                assert not errors,errors
                page.close();cases+=1
    browser.close()
print('PASS: {} viewport/language/density combinations; identical module geometry for task and live-state changes; bounded overflow and Android export-message contract'.format(cases))
