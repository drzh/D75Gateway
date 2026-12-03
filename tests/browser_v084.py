"""Optional Chromium smoke test with synthetic HTTP replies (requires Playwright)."""
import argparse
import json
from playwright.sync_api import sync_playwright
from d75gateway.web.control import WebControl
from d75gateway.web.server import WEB_HTML
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--browser', help='Chromium executable; otherwise use Playwright installed Chromium')
args=parser.parse_args()
c=WebControl({}, {}, 'en_US', None, 'N0CALL', lambda _:None, ui_language='en_US')
records=[dict(target='REF{:03d}C'.format(n), note='Example favorite '+str(n), group='A' if n%2==0 else 'B') for n in range(12)]
records[0]['target']='XLX002A'; c.change_settings({'favorites':records})
status=c.status()
# Synthetic backend only: the browser's real HTML/CSS/JS runs in an isolated document.
mock='''<script>
const stores={};for(const k of ['localStorage','sessionStorage']) { const m=new Map();Object.defineProperty(window,k,{value:{getItem:n=>m.get(n)||null,setItem:(n,v)=>m.set(n,String(v)),removeItem:n=>m.delete(n)},configurable:true}); }
const fixture=STATUS;
window.fetch=async (path,opt={})=>{let data={},code=200;if(path==='/api/status')data=fixture;else if(path==='/api/settings'){const body=JSON.parse(opt.body);if(body.favorites_expected&&JSON.stringify(body.favorites_expected)!==JSON.stringify(fixture.settings.favorites)){code=400;data={error:'Conflict'}}else{delete body.favorites_expected;Object.assign(fixture.settings,body);data={settings:fixture.settings,saved:true};}}else if(path.startsWith('/api/hosts'))data={hosts:[],offset:0,total:0};else if(path==='/api/host-overrides')data={records:{}};else data={rows:[],favorites:[]};return new Response(JSON.stringify(data),{status:code,headers:{'Content-Type':'application/json'}})};
</script>'''.replace('STATUS',json.dumps(status,ensure_ascii=False))
html=WEB_HTML.replace('<head>','<head>'+mock,1)
with sync_playwright() as p:
 b=p.chromium.launch(executable_path=args.browser,headless=True,args=['--no-sandbox','--disable-dev-shm-usage'])
 page=b.new_page(viewport={'width':1366,'height':768}); errors=[];page.on('pageerror',lambda e: errors.append(str(e)))
 page.set_content(html);page.locator('#token').fill('testtoken'*4);page.locator('#login').click();page.locator('#favs [data-target]').first.wait_for(timeout=5000)
 def order(): return page.locator('#favs [data-target]').evaluate_all('(rows)=>rows.map(x=>x.dataset.target)')
 assert order()==[r['target'] for r in records],order()
 def metrics():
  return page.evaluate('''()=>({width:document.documentElement.scrollWidth,height:document.documentElement.scrollHeight,viewport:innerWidth,rows:[...document.querySelectorAll('#favs .favorite-row')].filter(x=>{const a=x.getBoundingClientRect(),b=document.querySelector('#favs').getBoundingClientRect();return a.top>=Math.max(0,b.top)&&a.bottom<=Math.min(innerHeight,b.bottom)}).length,card:document.querySelector('#favoritesPanel').getBoundingClientRect().toJSON(),reflector:document.querySelector('#reflectorPanel').getBoundingClientRect().toJSON()})''')
 compact=metrics();assert compact['width']<=1366,compact
 assert compact['card']['x']>compact['reflector']['x'],compact
 page.locator('#density').select_option('comfortable');comfortable=metrics();assert comfortable['rows']<=compact['rows'],(compact,comfortable)
 page.locator('#density').select_option('compact');page.locator('[data-target="REF001C"] [data-move="top"]').click();page.wait_for_function("document.querySelector('#favs [data-target]').dataset.target==='REF001C'");assert order()[0]=='REF001C'
 page.wait_for_timeout(2400);assert order()[0]=='REF001C'
 saved=order();page.locator('#favSort').select_option('asc');assert order()==sorted(saved);page.locator('#favSort').select_option('manual');assert order()==saved
 page.locator('#favGroupFilter').select_option('group:A');visible=order();page.locator('[data-target="'+visible[-1]+'"] [data-move="top"]').click();page.wait_for_function("document.querySelector('#favs [data-target]').dataset.target===%s"%json.dumps(visible[-1]));page.locator('#favGroupFilter').select_option('all');assert [x for x in order() if x not in visible]==[x for x in saved if x not in visible]
 page.locator('#favSearch').fill('REF001');assert page.locator('#favs [data-move]').count()==0;page.locator('#favSearch').fill('');before=order();page.locator('#favs [data-target]').nth(1).locator('.favorite-grip').drag_to(page.locator('#favs [data-target]').first);page.wait_for_function("document.querySelector('#favs [data-target]').dataset.target===%s"%json.dumps(before[1]),timeout=5000);assert order()[0]==before[1]
 page.locator('#favtarget').fill('REF001C');page.locator('#note').fill('Edited note');before=order();page.locator('#add').click();page.wait_for_function("document.querySelector('[data-target=REF001C]').textContent.includes('Edited note')");assert order()==before
 page.locator('#ui').select_option('zh_CN');page.wait_for_function("document.documentElement.lang==='zh-CN'");assert '手动排序' in page.locator('#favSort').inner_text()
 print('desktop compact visible rows',compact['rows'],'comfortable',comfortable['rows']);print('desktop compact page height',compact['height'],'comfortable',comfortable['height'])
 page.set_viewport_size({'width':390,'height':844});page.wait_for_timeout(100)
 for name in ['dashboard','heard','history','hosts','system','settings']:
  page.locator('[data-page="'+name+'"]').click(); m=page.evaluate('''()=>({width:document.documentElement.scrollWidth,viewport:innerWidth})'''); print('mobile',name,m);assert m['width']<=m['viewport'],(name,m)
 page.locator('[data-page="dashboard"]').click();assert not errors,errors
 b.close()
print('PASS: rendered browser UI with simulated HTTP responses; drag, sort, density, group, edit, language, mobile widths')
