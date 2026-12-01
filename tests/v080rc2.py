"""RC2 network-failure, startup, and management regression tests (offline)."""
import io
import json
import logging
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

from d75gateway.host_update import (download, refresh_hosts, normalize_sources,
                                    HostUpdater, read_refresh_status, HTTPSRedirect)
from d75gateway.hosts import load_multi_hosts
from d75gateway.resource_setup import import_available_hosts
from d75gateway.runner import prepare_hosts
from d75gateway.web.control import WebControl
from d75gateway.audio import VoiceBank
from tests.run_offline import write_synthetic_bank


class Response(io.BytesIO):
    def __init__(self, data, url):
        super().__init__(data)
        self.url = url
    def geturl(self):
        return self.url


class RC2Tests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)
        self.sources = ('https://primary.example/', 'https://secondary.example/')
        self.data = {'DPlus_Hosts.txt': b'REF030 ref.example\n',
                     'DExtra_Hosts.txt': b'XRF002 xrf.example\n',
                     'DCS_Hosts.txt': b'DCS002 dcs.example\nXLX002 xlx.example\n'}

    def test_http_403_fallback_and_agent(self):
        urls = []
        def opener(req, timeout):
            urls.append(req.full_url)
            self.assertTrue(req.get_header('User-agent').startswith('D75Gateway/'))
            if len(urls) == 1:
                raise HTTPError(req.full_url, 403, 'Forbidden', {}, None)
            return Response(self.data['DPlus_Hosts.txt'], req.full_url)
        data, url = download('DPlus_Hosts.txt', self.sources, opener=opener)
        self.assertEqual(len(urls), 2)
        self.assertEqual(url, self.sources[1]+'DPlus_Hosts.txt')
        self.assertEqual(data, self.data['DPlus_Hosts.txt'])

    def test_bodyless_http_error_skips_close(self):
        class BodylessError(HTTPError):
            def __init__(self, url, code, msg, headers, fp):
                super().__init__(url, code, msg, headers, fp)
                self.fp = None  # Newer Python creates an empty BytesIO instead.

            def close(self):
                # Reproduce the Python 3.9 uninitialized-wrapper failure.
                raise KeyError('file')

        def opener(req, timeout):
            if 'primary' in req.full_url:
                raise BodylessError(req.full_url, 403, 'Forbidden', {}, None)
            return Response(self.data['DPlus_Hosts.txt'], req.full_url)
        data, url = download('DPlus_Hosts.txt', self.sources, opener=opener)
        self.assertEqual(data, self.data['DPlus_Hosts.txt'])
        self.assertEqual(url, self.sources[1]+'DPlus_Hosts.txt')

    def test_http_error_response_closed_before_fallback(self):
        body = io.BytesIO(b'Forbidden')

        def opener(req, timeout):
            if 'primary' in req.full_url:
                raise HTTPError(req.full_url, 403, 'Forbidden', {}, body)
            self.assertTrue(body.closed)
            return Response(self.data['DPlus_Hosts.txt'], req.full_url)
        _, url = download('DPlus_Hosts.txt', self.sources, opener=opener)
        self.assertEqual(url, self.sources[1]+'DPlus_Hosts.txt')

    def test_http_error_cleanup_failure_preserves_original_error(self):
        class CloseError(HTTPError):
            def close(self):
                raise OSError('Response cleanup failed')

        def opener(req, timeout):
            raise CloseError(req.full_url, 403, 'Forbidden', {}, io.BytesIO())
        with self.assertRaises(OSError) as exc:
            download('DCS_Hosts.txt', self.sources, opener=opener)
        for base in self.sources:
            self.assertIn(base+'DCS_Hosts.txt', str(exc.exception))
        self.assertIn('403', str(exc.exception))
        self.assertNotIn('Response cleanup failed', str(exc.exception))

    def test_invalid_and_shrunk_response_fallback(self):
        for bad in (b'<html>no</html>', b'REF030 ref.example\n'):
            def opener(req, timeout):
                data = bad if 'primary' in req.full_url else b''.join(
                    ('REF%03d ref.example\n'%i).encode() for i in range(20))
                return Response(data, req.full_url)
            _, url = download('DPlus_Hosts.txt', self.sources, previous_count=20, opener=opener)
            self.assertIn('secondary', url)

    def test_all_errors_show_urls(self):
        def opener(req, timeout):
            raise HTTPError(req.full_url, 403, 'Forbidden', {}, None)
        with self.assertRaises(OSError) as exc:
            download('DCS_Hosts.txt', self.sources, opener=opener)
        for base in self.sources:
            self.assertIn(base+'DCS_Hosts.txt', str(exc.exception))
        self.assertIn('403', str(exc.exception))

    def test_https_only(self):
        for source in ('http://bad.example', 'https://user:pass@bad.example', 'https://bad.example/?token=abc'):
            with self.assertRaises(ValueError): normalize_sources([source])
        with self.assertRaises(ValueError): HTTPSRedirect().redirect_request(None,None,302,'',{},'http://bad.example')

    def args(self, target='XLX002A', enabled=True):
        return SimpleNamespace(hosts_dir=self.path, xlx_protocol='auto', reflector=target,
                               external_hosts=True, host_updates_enabled=enabled, hosts_source=self.sources)

    def test_partial_catalog_starts_without_http(self):
        (self.path/'dcs.txt').write_bytes(self.data['DCS_Hosts.txt'])
        with patch('d75gateway.runner.refresh_hosts',side_effect=AssertionError('must not download')):
            hosts, incomplete = prepare_hosts(self.args(), logging.getLogger('test'))
        self.assertTrue(incomplete); self.assertIn('XLX002', hosts)

    def test_empty_bootstrap_failure_is_actionable(self):
        with patch('d75gateway.runner.refresh_hosts',side_effect=OSError('HTTP 403')):
            with self.assertRaisesRegex(ValueError, 'resource_setup.*HTTP 403'):
                prepare_hosts(self.args(), logging.getLogger('test'))

    def test_missing_target_never_guessed(self):
        (self.path/'dplus.txt').write_bytes(self.data['DPlus_Hosts.txt'])
        with self.assertRaisesRegex(ValueError, 'missing in host files'):
            prepare_hosts(self.args(enabled=False), logging.getLogger('test'))

    def test_local_import_and_override_offline(self):
        original = self.path/'old'; original.mkdir()
        (original/'DCS_Hosts.txt').write_bytes(self.data['DCS_Hosts.txt'])
        dest = self.path/'new'; import_available_hosts(dest,[original])
        (dest/'dcs.local.txt').write_text('XLX002 local.example\n')
        (original/'DCS_Hosts.txt').write_text('XLX002 changed.example\n')
        import_available_hosts(dest,[original])
        self.assertEqual((dest/'dcs.txt').read_bytes(), self.data['DCS_Hosts.txt'])
        self.assertEqual(load_multi_hosts(dest)['XLX002'][1],'local.example')

    def test_success_metadata_survives_restart(self):
        out = refresh_hosts(self.path,fetch=self.data.__getitem__)
        meta = read_refresh_status(self.path)
        self.assertEqual(meta['summary'],out)
        updater = HostUpdater(self.path,'auto',24,lambda msg:None)
        self.assertEqual(updater.status()['last'],meta['last'])
        self.assertEqual(updater.status()['summary'],out)

    def test_runtime_schedule_and_counts(self):
        refresh_hosts(self.path,fetch=self.data.__getitem__)
        updater = HostUpdater(self.path,'auto',24,lambda msg:None)
        write_synthetic_bank(self.path,'en_US',1)
        bank = VoiceBank(self.path,'en_US')
        control = WebControl(load_multi_hosts(self.path), {'en_US':bank}, 'en_US',None,
                             'N0CALL',lambda msg:None, 'en_US',updater=updater)
        self.assertEqual(control.status()['host_counts'],{'REF':1,'XRF':1,'DCS':1,'XLX':1})
        control.enqueue({'action':'hosts_schedule','hours':0})
        self.assertFalse(updater.status()['periodic'])
        self.assertTrue(updater.status()['enabled'])
        control.enqueue({'action':'hosts_schedule','hours':6})
        self.assertEqual(updater.status()['hours'],6)
        for v in (-1,721,True,'6',float('nan')):
            with self.assertRaises(ValueError): control.enqueue({'action':'hosts_schedule','hours':v})
        control.updater=None
        with self.assertRaises(ValueError): control.enqueue({'action':'hosts_schedule','hours':24})

    def test_existing_snapshot_survives_failed_refresh(self):
        refresh_hosts(self.path,fetch=self.data.__getitem__)
        old = {p:p.read_bytes() for p in self.path.rglob('*') if p.is_file()}
        def fail(name): raise OSError('HTTP 403')
        with self.assertRaises(OSError): refresh_hosts(self.path,fetch=fail)
        self.assertEqual(old,{p:p.read_bytes() for p in self.path.rglob('*') if p.is_file()})


if __name__ == '__main__': unittest.main()
