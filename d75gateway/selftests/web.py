"""HTTP and dashboard regression checks (10)."""

from pathlib import Path
import json
import secrets
import tempfile
import time

from d75gateway.audio import announcement, web_announcement, web_banks
from d75gateway.mmdvm import EOT, SILENCE, SYNC, frame, make_header, validate
from d75gateway.resolver import AsyncIPv4Resolver
from d75gateway.selftests.common import test_header
from d75gateway.state import LinkStateStore
from d75gateway.platform_io import IS_WINDOWS
from d75gateway.web.control import WebControl
from d75gateway.web.server import load_web_token, serve_web
from d75gateway.web.session import WebSession


def web_self_test(bank, callsign, local_module, audio_dir, language):
    import urllib.request
    import urllib.error
    checks=[]; logs=[]
    hosts={'REF030':('dplus','127.0.0.1',20001),'XLX002':('dcs','127.0.0.1',30051)}
    with tempfile.TemporaryDirectory() as d:
        base=Path(d); settings=base/'web.json'; state=base/'state.json'
        banks=web_banks(audio_dir,None,bank,language,logs.append)
        # Optional real Chinese banks were validated on load. Keep the fallback
        # test independent of whether the operator has installed them.
        banks={name:voice for name,voice in banks.items() if not name.startswith('zh_')}
        fallback_lang='en_US' if 'en_US' in banks else 'en_GB'
        web=WebControl(hosts,banks,language,settings,callsign,logs.append)
        token=secrets.token_urlsafe(32)
        tokenpath=base/'token'; tokenpath.write_text(token); tokenpath.chmod(0o600)
        assert load_web_token(tokenpath)==token
        if not IS_WINDOWS:
            tokenpath.chmod(0o644)
            try: load_web_token(tokenpath); raise AssertionError('public token accepted')
            except ValueError: pass
            tokenpath.chmod(0o600)
        server,worker=serve_web(web,'127.0.0.1',0,token)
        addr='http://127.0.0.1:'+str(server.server_address[1])
        def req(path,body=None,auth=True,origin=None):
            headers={'Authorization':'Bearer '+token} if auth else {}
            if origin: headers['Origin']=origin
            if body is not None: headers['Content-Type']='application/json'
            r=urllib.request.Request(addr+path, None if body is None else json.dumps(body).encode(),headers)
            try:
                with urllib.request.urlopen(r,timeout=3) as resp:
                    raw=resp.read(); return resp.status,raw if path=='/' else json.loads(raw)
            except urllib.error.HTTPError as exc:
                return exc.code,json.loads(exc.read())
        try:
            code,html=req('/',auth=False)
            assert code==200 and '简体中文'.encode() in html and b'English' in html
            assert req('/api/status',auth=False)[0]==401
            assert req('/api/command',{'action':'unlink'},auth=False)[0]==401 and web.commands.empty()
            assert req('/api/status',origin='http://evil.invalid')[0]==403
            assert req('/api/status',origin=addr)[0]==200
            checks.append('Actual HTTP dashboard, bearer auth, private token and cross-origin rejection')
            assert req('/api/hosts?q=XLX')[1]['hosts']==[{'name':'XLX002','protocol':'dcs'}]
            assert req('/api/command',{'action':'link','target':'XLX999A'})[0]==400
            assert req('/api/command',{'action':'transmit'})[0]==400
            assert req('/api/command',{'action':'info'})[0]==400
            checks.append('Host search and strict control validation; no web PTT or offline Info')
            fav=[dict(target='XLX002A',note='安徽反射器 <script>')]
            code,r=req('/api/settings',{'ui_language':'en_US','voice_language':'zh_CN','favorites':fav})
            assert code==200 and r['saved'] and r['effective_voice']==fallback_lang
            if not IS_WINDOWS:
                assert settings.stat().st_mode & 0o077==0
            restored=WebControl(hosts,banks,'en_US',settings,callsign,logs.append)
            assert restored.settings['favorites']==fav and restored.settings['ui_language']=='en_US'
            assert req('/api/settings',{'favorites':fav+fav})[0]==400
            assert req('/api/settings',{'enable_tx':True})[0]==400
            assert req('/api/settings',{'voice_language':'../bad'})[0]==400
            checks.append('Bilingual preferences, Unicode favorites, atomic persistence and safe English fallback')
            store=LinkStateStore(str(state),callsign,local_module,None,hosts,logs.append)
            assert req('/api/command',{'action':'link','target':'XLX002A'})[0]==202 and store.desired is None
            now=time.monotonic(); web.process(store,None,now); store.flush(now)
            assert store.desired=='XLX002A' and json.loads(state.read_text())['desired']=='XLX002A'
            assert req('/api/command',{'action':'unlink'})[0]==202
            web.process(store,None,time.monotonic()); store.flush(time.monotonic())
            assert store.desired is None
            checks.append('Web link/unlink queued; offline intent saved by gateway, not HTTP thread')
            sent=[]; resolver=AsyncIPv4Resolver()
            s=WebSession(web,bank,callsign,sent.append,logs.append,hosts,store,resolver,False,False,local_module)
            s.start(time.monotonic()); web.publish(store,s,time.monotonic(),True)
            s.feed(test_header(callsign,'       E')+frame(0x11,SILENCE+SYNC),time.monotonic())
            assert req('/api/command',{'action':'link','target':'REF030C'})[0]==202
            web.process(store,s,time.monotonic()); assert store.desired is None and web.commands.qsize()==1
            now=time.monotonic(); s.feed(EOT,now)
            for i in range(1000):
                s.tick(now+i*.02)
                if not s.queued and not s.playing: break
            assert sent==[make_header(callsign,local_module),frame(0x11,SILENCE+SYNC),EOT]
            web.process(store,s,time.monotonic()); assert store.desired=='REF030C'
            s.shutdown(time.monotonic())
            checks.append('Web changes defer during PTT and Echo; no change to verified local audio bytes')
            req('/api/settings',{'voice_mode':'off'}); sent.clear()
            s.say('notlinked',None,time.monotonic()); assert not s.queued and not sent
            req('/api/settings',{'voice_mode':'short','voice_language':language})
            s.say('linked','XLX002A',time.monotonic()); packets,tokens=web_announcement(bank,language,'linked','XLX002A','short',callsign,local_module)
            assert tokens==['linked'] and s.queued[0]==packets
            s.stop_audio()
            req('/api/settings',{'voice_mode':'full'})
            s.say('linked','XLX002A',time.monotonic()); assert s.queued[0]==announcement(bank,'linked','XLX002A',callsign,local_module)[0]
            s.stop_audio()
            checks.append('Full, short and muted announcements; full English remains byte identical')
            # Synthetic fixture only: verifies Chinese token order, never claims Chinese audio.
            class Fixture:
                index=dict(bank.index, XLX=(0,1))
                def word(self,word): return bank.word(word) if word!='XLX' else [SILENCE]
            zh=Fixture(); packets,tokens=web_announcement(zh,'zh_CN','linked','XLX002A','full',callsign,local_module)
            assert tokens==['linked','XLX','0','0','2','A']; validate(packets)
            web.banks['zh_CN']=zh; req('/api/settings',{'voice_language':'zh_CN'})
            assert req('/api/status')[1]['effective_voice']=='zh_CN'
            s.say('linked','XLX002A',time.monotonic()); assert s.queued[0]==packets
            s.stop_audio(); del web.banks['zh_CN']
            assert web.voice()[0]==fallback_lang
            checks.append('Chinese token assembly and dynamic language selection using synthetic fixture only')
            web.record('Network RX start: W1AW via XLX002A'); web.record('Example log')
            data=req('/api/status')[1]; assert data['heard'][0]['callsign']=='W1AW' and data['logs'][-1]['message']=='Example log'
            assert data['bluetooth'] and not data['tx_allowed']
            web.publish(store,None,time.monotonic(),True); assert not req('/api/status')[1]['bluetooth']
            checks.append('Actual status snapshots, bounded logs, Last Heard and disconnected state')
            for i in range(8): assert req('/api/command',{'action':'unlink'})[0]==202
            assert req('/api/command',{'action':'unlink'})[0]==400
            while not web.commands.empty(): web.commands.get_nowait()
            web.commands.put((time.monotonic()-1,'unlink',None)); web.process(store,None,time.monotonic())
            assert store.desired=='REF030C'
            checks.append('Bounded queue and stale command expiration')
            broken=WebControl(hosts,banks,'en_US',base/'missing'/'settings.json',callsign,logs.append)
            result=broken.change_settings({'ui_language':'en_US'})
            assert result['saved'] is False and broken.settings['ui_language']=='en_US'
            settings.write_text('bad json')
            assert WebControl(hosts,banks,'en_US',settings,callsign,logs.append).saved is False
            assert settings.read_text()=='bad json'
            checks.append('Unwritable/corrupt web settings do not stop gateway or overwrite corrupt file at startup')
        finally:
            server.shutdown(); server.server_close(); worker.join(2)
    for c in checks: print('PASS: '+c)
    print('{} web checks passed using local HTTP and synthetic radio only.'.format(len(checks)))
