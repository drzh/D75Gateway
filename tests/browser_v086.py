"""Real Chromium controls and asynchronous language persistence (simulated API)."""
import argparse
import json
from playwright.sync_api import sync_playwright
from d75gateway.web.control import WebControl
from d75gateway.web.server import WEB_HTML
from d75gateway.config import BASE, OPTIONS

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--browser')
args=parser.parse_args()
c=WebControl({}, {}, 'en_US',None,'',lambda _:None)
fixture=c.status()
fixture['managed']={'configured':False,'phase':'stopped','config':dict(OPTIONS,**BASE)}
mock='''<script>
const saved=STORAGE;
for(const k of ['localStorage','sessionStorage']) {const m=new Map(Object.entries(saved[k]||{}));Object.defineProperty(window,k,{value:{getItem:n=>m.get(n)||null,setItem:(n,v)=>m.set(n,String(v)),removeItem:n=>m.delete(n),snapshot:()=>Object.fromEntries(m)},configurable:true});}
const fixture=FIXTURE;fixture.settings.ui_language=localStorage.getItem('fixture-server-language')||'zh_CN';
let writes=[],pollDelay=0,writeDelay=0,failWrite=false;
window.fetch=async (path,opt={})=>{
 let data={},code=200;
 if(path==='/api/status'){data=JSON.parse(JSON.stringify(fixture));if(pollDelay)await new Promise(r=>setTimeout(r,pollDelay));}
 else if(path==='/api/settings'){const body=JSON.parse(opt.body);writes.push(body);if(writeDelay)await new Promise(r=>setTimeout(r,writeDelay));if(failWrite){data={settings:fixture.settings,saved:false};}else{Object.assign(fixture.settings,body);localStorage.setItem('fixture-server-language',fixture.settings.ui_language);data={settings:fixture.settings,saved:true};}}
 else if(path.startsWith('/api/hosts'))data={hosts:[],offset:0,total:0};
 else if(path==='/api/host-overrides')data={records:{}};
 else data={rows:[],favorites:[]};
 return new Response(JSON.stringify(data),{status:code,headers:{'Content-Type':'application/json'}});
};
</script>'''.replace('FIXTURE',json.dumps(fixture,ensure_ascii=False))
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=args.browser,headless=True,args=['--no-sandbox','--disable-dev-shm-usage'])
    errors=[]
    def open_page(old=None):
        # Recreate the document with the same browser-local values; no network
        # navigation is needed. Server persistence is tested separately in v086.py.
        storage=old.evaluate("Object.fromEntries(['localStorage','sessionStorage'].map(k=>[k,window[k].snapshot()]))") if old else {}
        if old: old.close()
        page=browser.new_page(viewport={'width':1366,'height':768})
        page.on('pageerror',lambda e:errors.append(str(e)))
        page.set_content(WEB_HTML.replace('<head>','<head>'+mock.replace('STORAGE',json.dumps(storage)),1))
        return page
    page=open_page()
    assert page.locator('#lang-zh').is_visible() and page.locator('#lang-en').is_visible()
    assert page.locator('#lang-zh').get_attribute('aria-pressed')=='true'
    assert page.locator('#ui select').count()==0
    page.locator('#lang-en').click()
    assert page.locator('html').get_attribute('lang')=='en'
    assert page.evaluate('writes.length')==0 # unauthenticated selection is browser-local
    page=open_page(page);assert page.locator('html').get_attribute('lang')=='en'
    page.locator('#token').fill('testtoken'*4);page.locator('#login').click()
    page.locator('#setupPanel').wait_for(state='visible')
    page.wait_for_function("fixture.settings.ui_language==='en_US' && !languageBusy && !languagePending")
    assert page.locator('#lang-en').get_attribute('aria-pressed')=='true'
    assert page.evaluate('writes[0].ui_language')=='en_US'
    page=open_page(page);page.locator('#setupPanel').wait_for(state='visible')
    page.wait_for_function("document.documentElement.lang==='en'")
    # A captured old poll and slow saves must not undo the user's last click.
    page.evaluate("pollDelay=500;writeDelay=350;void refresh()")
    page.locator('#lang-zh').click();assert page.locator('html').get_attribute('lang')=='zh-CN'
    page.locator('#lang-en').click();assert page.locator('html').get_attribute('lang')=='en'
    page.locator('#lang-zh').click();assert page.locator('html').get_attribute('lang')=='zh-CN'
    page.wait_for_function("fixture.settings.ui_language==='zh_CN' && !languageBusy && !languagePending")
    page.wait_for_timeout(2200);assert page.locator('html').get_attribute('lang')=='zh-CN'
    page.evaluate('pollDelay=0;writeDelay=0;failWrite=true')
    page.locator('#lang-en').click()
    page.wait_for_function("!languageBusy && document.documentElement.lang==='zh-CN'")
    assert '未持久化' in page.locator('#message').inner_text()
    page.evaluate('failWrite=false')
    page.locator('#lang-en').click();page.wait_for_function("fixture.settings.ui_language==='en_US' && !languageBusy")
    page.set_viewport_size({'width':390,'height':844})
    assert page.locator('#lang-zh').is_visible() and page.locator('#lang-en').is_visible()
    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
    assert page.evaluate("fixture.settings.voice_language==='en_US'")
    assert not errors,errors
    browser.close()
print('PASS: visible language buttons, pre-login reload, setup save, authenticated reload, stale poll, rapid switch, failure recovery, mobile and independent voice')
