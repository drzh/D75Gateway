"""Task completion, host overrides, and no-console entry regressions."""
from pathlib import Path
import io
import json
import sys
import tempfile
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

from d75gateway.audio import VoiceBank
from d75gateway.controller import ManagedController
from d75gateway.host_overrides import edit, read
from d75gateway.host_update import HostCatalog, HostUpdater
from d75gateway.hosts import load_multi_hosts
from d75gateway.launcher.windowed_entry import standard_streams
from d75gateway.launcher.windows_preferences import check_version, parse_version
from d75gateway.platform_io import monotonic
from d75gateway.resolver import AsyncIPv4Resolver
from d75gateway.state import LinkStateStore
from d75gateway.tasks import TaskBook
from d75gateway.web.control import WebControl
from d75gateway.web.session import WebSession
from d75gateway.managed_app import application
from tests.run_offline import write_synthetic_bank
from tests.v082 import BASE, fake_radio, request, wait_for


class TaskTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name)
        write_synthetic_bank(self.path, 'en_US', 7)
        bank = VoiceBank(self.path, 'en_US')
        self.hosts = {'REF030':('dplus','127.0.0.1',20001), 'XLX002':('dcs','127.0.0.1',30051)}
        self.web = WebControl(self.hosts, {'en_US':bank}, 'en_US', None, 'N0CALL', lambda _:None)
        self.store = LinkStateStore(None,'N0CALL','C',None,self.hosts,lambda _:None)
        self.resolver = AsyncIPv4Resolver(); self.addCleanup(self.resolver.close)
        self.sent = []
        self.s = WebSession(self.web, bank, 'N0CALL', self.sent.append, lambda _:None,
                            self.hosts,self.store,self.resolver,False,False,'C')
        self.addCleanup(self.s.shutdown, monotonic())
        self.web.publish(self.store,self.s,monotonic(),True)

    def issue(self, action, **fields):
        return self.web.enqueue(dict(action=action, **fields))['task_id']

    def state(self, task): return self.web.tasks.get(task)['state']

    def test_link_requires_matching_ack_and_records_read_only(self):
        task = self.issue('link',target='REF030C')
        self.assertEqual(self.state(task),'queued')
        self.web.process(self.store,self.s,monotonic())
        self.assertEqual(self.state(task),'running')
        self.assertEqual(self.s.link.state,'waiting')
        # Simulate the same authenticated state callback used by protocol parsers.
        self.s.link._state('ro',monotonic())
        self.web.process(self.store,self.s,monotonic())
        self.assertEqual(self.state(task),'completed')
        self.assertIn('(ro)',self.web.tasks.get(task)['detail'])

    def test_refused_and_overlapping_links(self):
        first = self.issue('link',target='REF030C')
        self.web.process(self.store,self.s,monotonic())
        second = self.issue('link',target='XLX002A')
        self.web.process(self.store,self.s,monotonic())
        self.assertEqual(self.state(first),'cancelled')
        self.assertEqual(self.state(second),'running')
        self.s.link.fail('Server NAK',monotonic(),retry=False)
        self.web.process(self.store,self.s,monotonic())
        self.assertEqual(self.state(second),'failed')
        self.assertIn('Server NAK',self.web.tasks.get(second)['detail'])

    def test_disconnected_intent_is_not_reported_as_linked(self):
        task = self.issue('link',target='REF030C')
        self.web.process(self.store,None,monotonic())
        self.assertEqual(self.state(task),'running')
        self.assertEqual(self.store.desired,'REF030C')
        unlink = self.issue('unlink')
        self.web.process(self.store,None,monotonic())
        self.assertEqual(self.state(task),'cancelled')
        self.assertEqual(self.state(unlink),'completed')
        self.assertIsNone(self.store.desired)

    def test_queue_expires_while_busy_without_executing(self):
        task = self.issue('link',target='REF030C')
        self.s.receiving = True
        with patch('d75gateway.tasks.monotonic',return_value=monotonic()+31):
            self.web.process(self.store,self.s,monotonic())
            self.assertEqual(self.state(task),'timeout')
        self.s.receiving = False
        self.web.process(self.store,self.s,monotonic())
        self.assertIsNone(self.store.desired)

    def test_confirmation_timeout_is_terminal(self):
        task = self.issue('link',target='REF030C')
        self.web.process(self.store,None,monotonic())
        with patch('d75gateway.tasks.monotonic',return_value=monotonic()+61):
            self.assertEqual(self.state(task),'timeout')
        self.assertFalse(self.web.tasks.set(task,'completed'))
        self.assertEqual(self.state(task),'timeout')

    def test_preview_only_completes_after_last_frame(self):
        task = self.issue('preview',voice_language='en_US',voice_mode='short')
        now = monotonic(); self.web.process(self.store,self.s,now)
        self.assertEqual(self.state(task),'running')
        self.assertTrue(self.s.queued)
        expected = self.s.queued[0][:]
        for i in range(1000):
            self.s.tick(now+i*.02)
            if not self.s.queued and not self.s.playing: break
        self.assertEqual(self.sent,expected)
        self.assertEqual(self.state(task),'completed')

    def test_preview_interrupted_and_muted_info(self):
        task = self.issue('preview',voice_language='en_US',voice_mode='full')
        self.web.process(self.store,self.s,monotonic())
        self.s.stop_audio()
        self.assertEqual(self.state(task),'cancelled')
        self.web.change_settings(dict(voice_mode='off'))
        task = self.issue('info'); self.web.process(self.store,self.s,monotonic())
        self.assertEqual(self.state(task),'failed')

    def test_stop_cancels_queued_and_active_link(self):
        active = self.issue('link',target='REF030C')
        self.web.process(self.store,None,monotonic())
        queued = self.issue('unlink'); self.web.close_tasks()
        self.assertEqual(self.state(active),'cancelled')
        self.assertEqual(self.state(queued),'cancelled')
        with self.assertRaises(ValueError): self.issue('unlink')

    def test_bounded_task_book_keeps_pending(self):
        book = TaskBook(limit=2); a=book.create('a'); b=book.create('b')
        with self.assertRaises(ValueError): book.create('c')
        book.set(a,'completed'); c=book.create('c')
        self.assertIsNone(book.get(a)); self.assertIsNotNone(book.get(b)); self.assertIsNotNone(book.get(c))


class HostTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup); self.path=Path(self.tmp.name)
        (self.path/'dplus.txt').write_text('REF030 127.0.0.1\n')
        (self.path/'dextra.txt').write_text('XRF002 127.0.0.1\n')
        (self.path/'dcs.txt').write_text('DCS002 127.0.0.1\nXLX002 127.0.0.1\n')
        self.override=dict(action='host_set',name='XLX002',protocol='dextra',address='example.org')

    def test_override_add_delete_reverts_baseline_and_leaves_tables_unchanged(self):
        original=(self.path/'dcs.txt').read_bytes()
        edit(self.path,self.override)
        self.assertEqual(load_multi_hosts(self.path)['XLX002'],('dextra','example.org',30001))
        self.assertEqual((self.path/'dcs.txt').read_bytes(),original)
        edit(self.path,dict(action='host_delete',name='XLX002'))
        self.assertEqual(load_multi_hosts(self.path)['XLX002'],('dcs','127.0.0.1',30051))
        with self.assertRaises(ValueError): edit(self.path,dict(action='host_delete',name='XLX002'))

    def test_merge_import_and_invalid_protocol_are_atomic(self):
        edit(self.path,self.override)
        edit(self.path,dict(action='host_import',records={'REF999':dict(protocol='dplus',address='127.0.0.2')}))
        before=read(self.path)
        with self.assertRaises(ValueError): edit(self.path,dict(self.override,protocol='dplus'))
        self.assertEqual(read(self.path),before)
        self.assertEqual(len(before),2)

    def test_worker_reports_completion_only_after_catalog_applied(self):
        catalog=HostCatalog(load_multi_hosts(self.path))
        updater=HostUpdater(self.path,'auto',0,lambda _:None,allow_download=False)
        self.addCleanup(updater.close)
        web=WebControl(catalog,{},'en_US',None,'N0CALL',lambda _:None,updater=updater)
        task=web.enqueue(self.override)['task_id']
        updater.worker.join(3)
        self.assertEqual(web.tasks.get(task)['state'],'running')
        self.assertEqual(catalog['XLX002'][0],'dcs')
        updater.tick(catalog,monotonic())
        self.assertEqual(web.tasks.get(task)['state'],'completed')
        self.assertEqual(catalog['XLX002'][0],'dextra')
        with self.assertRaises(ValueError): web.enqueue(dict(action='hosts_update'))

    def test_refresh_failure_does_not_claim_success(self):
        def fail(_): raise OSError('injected HTTP 403')
        catalog=HostCatalog(load_multi_hosts(self.path)); before=catalog.snapshot()
        updater=HostUpdater(self.path,'auto',0,lambda _:None,fetch=fail)
        self.addCleanup(updater.close)
        web=WebControl(catalog,{},'en_US',None,'N0CALL',lambda _:None,updater=updater)
        task=web.enqueue(dict(action='hosts_update'))['task_id']
        updater.worker.join(3); updater.tick(catalog,monotonic())
        self.assertEqual(web.tasks.get(task)['state'],'failed')
        self.assertIn('403',web.tasks.get(task)['detail']); self.assertEqual(catalog.snapshot(),before)


class ManagedAndPackagingTests(unittest.TestCase):
    def test_http_task_feedback_persists_after_stop(self):
        with tempfile.TemporaryDirectory() as folder, fake_radio(), application(folder,0) as (c,url,token):
            self.assertEqual(request(url,token,'/api/config',dict(BASE,hosts_offline=True))[0],200)
            code,res=request(url,token,'/api/lifecycle',dict(action='start')); self.assertEqual(code,202)
            start=res['task_id']; wait_for(lambda:c.tasks.get(start)['state']=='completed')
            wait_for(lambda:c.status()['bluetooth'])
            code,res=request(url,token,'/api/lifecycle',dict(action='stop')); self.assertEqual(code,202)
            stop=res['task_id']; wait_for(lambda:c.tasks.get(stop)['state']=='completed')
            rows={x['id']:x for x in request(url,token)[1]['tasks']}
            self.assertEqual(rows[start]['state'],'completed'); self.assertEqual(rows[stop]['state'],'completed')
            self.assertEqual(c.configuration()['phase'],'stopped')
            self.assertEqual(request(url,None,'/api/host-overrides')[0],401)
            code,res=request(url,token,'/api/command',dict(action='host_set',name='REF999',protocol='dplus',address='example.org'))
            self.assertEqual(code,202); self.assertEqual(c.tasks.get(res['task_id'])['state'],'completed')
            self.assertEqual(request(url,token,'/api/host-overrides')[1]['records']['REF999']['address'],'example.org')

    def test_lifecycle_failure_has_real_failure_status(self):
        def fail(*a,**kw): raise RuntimeError('injected startup failure')
        with tempfile.TemporaryDirectory() as folder:
            c=ManagedController(folder,run=fail)
            try:
                c.save_configuration(BASE); task=c.start()['task_id']
                wait_for(lambda:c.configuration()['phase']=='stopped')
                self.assertEqual(c.tasks.get(task)['state'],'failed')
            finally: c.close()

    def test_missing_standard_streams(self):
        with tempfile.TemporaryDirectory() as folder:
            with patch.object(sys,'stdin',None),patch.object(sys,'stdout',None),patch.object(sys,'stderr',None):
                with standard_streams(folder):
                    self.assertEqual(sys.stdin.read(),''); print('windowed startup')
                    sys.stderr.write('windowed error\n'); sys.stderr.flush()
                self.assertIsNone(sys.stdout); self.assertIsNone(sys.stderr)
            self.assertIn('windowed error',(Path(folder)/'launcher-startup.log').read_text())

    def test_release_check_uses_stable_versions_and_no_station_data(self):
        def opener(req,timeout):
            self.assertEqual(req.full_url,'https://api.github.com/repos/drzh/D75Gateway/releases/latest')
            self.assertEqual(timeout,10)
            return io.BytesIO(json.dumps(dict(tag_name='v0.8.4',draft=False,prerelease=False)).encode())
        self.assertEqual(check_version('0.8.3',opener),('v0.8.4',True))
        self.assertGreater(parse_version('v0.10.0'),parse_version('0.9.9'))
        with self.assertRaises(ValueError): parse_version('v0.8.4-rc1')


if __name__=='__main__': unittest.main()
