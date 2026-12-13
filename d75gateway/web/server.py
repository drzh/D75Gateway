"""Authenticated local HTTP server and dashboard rendering."""

from http.server import BaseHTTPRequestHandler
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs
from urllib.parse import urlsplit
import json
import re
import secrets
import sqlite3
import threading

from d75gateway import __version__
from d75gateway.platform_io import IS_WINDOWS
from d75gateway.history import csv_export, adif_export

class LimitedHTTPServer(ThreadingHTTPServer):
    daemon_threads = True
    block_on_close = False
    def __init__(self, *args):
        self.slots = threading.BoundedSemaphore(8)
        super().__init__(*args)
    def process_request(self, request, client_address):
        if not self.slots.acquire(False):
            self.shutdown_request(request); return
        try: super().process_request(request,client_address)
        except BaseException:
            self.slots.release(); raise
    def process_request_thread(self, request, client_address):
        try: super().process_request_thread(request,client_address)
        finally: self.slots.release()


def serve_web(control, bind, port, token):
    local = bind == '127.0.0.1'
    demo_prefix = '/api/demo/v1/'
    demo = local and getattr(control, 'demo', False)

    class Handler(BaseHTTPRequestHandler):
        protocol_version = 'HTTP/1.0'
        def setup(self):
            self.request.settimeout(5); super().setup()
        def log_message(self, *args): pass
        def reply(self, status, obj, html=False, csv=False, attachment=None, truncated=False, adif=False):
            raw = obj.encode('utf-8') if html or csv or adif else json.dumps(obj,ensure_ascii=False).encode('utf-8')
            self.send_response(status)
            self.send_header('Content-Type','text/html; charset=utf-8' if html else 'text/csv; charset=utf-8' if csv else 'text/plain; charset=us-ascii' if adif else 'application/json; charset=utf-8')
            if attachment:
                self.send_header('Content-Disposition', 'attachment; filename="' + attachment + '"')
                self.send_header('X-History-Truncated', 'true' if truncated else 'false')
            self.send_header('Cache-Control','no-store')
            self.send_header('X-Content-Type-Options','nosniff')
            self.send_header('X-Frame-Options','DENY')
            self.send_header('Referrer-Policy','no-referrer')
            self.send_header('Content-Security-Policy',"default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
            self.send_header('Content-Length',str(len(raw))); self.end_headers()
            if self.command != 'HEAD':
                self.wfile.write(raw)
        def authorized(self):
            got = self.headers.get('Authorization','').encode('utf-8')
            if not secrets.compare_digest(got, ('Bearer '+token).encode('ascii')):
                self.reply(401,dict(error='authorization required')); return False
            origin = self.headers.get('Origin')
            if origin and origin != 'http://'+self.headers.get('Host',''):
                self.reply(403,dict(error='cross-origin request denied')); return False
            return True
        def do_HEAD(self):
            self.do_GET()
        def do_GET(self):
            parsed = urlsplit(self.path)
            if parsed.path=='/':
                # The public login page exposes only a two-value UI preference,
                # never configuration, tokens, callsign or other private state.
                language = control.dashboard_language() if hasattr(control, 'dashboard_language') else 'zh_CN'
                html = WEB_HTML
                if language == 'en_US':
                    html = html.replace('<html lang="zh-CN" data-ui-language="zh_CN">',
                                        '<html lang="en" data-ui-language="en_US">', 1)
                self.reply(200, html, True); return
            if demo and parsed.path.startswith(demo_prefix):
                if not self.authorized(): return
                try:
                    self.reply(200, control.demo_api(parsed.path[len(demo_prefix):]))
                except ValueError:
                    self.reply(404, dict(error='Unknown demo endpoint'))
                return
            if parsed.path not in ('/api/status','/api/hosts','/api/history','/api/history/last-heard',
                                   '/api/history/stats','/api/history/links','/api/history/export','/api/history/recent',
                                   '/api/config','/api/devices','/api/host-overrides'):
                self.reply(404,dict(error='not found')); return
            if not self.authorized(): return
            if parsed.path=='/api/status': self.reply(200,control.status()); return
            if parsed.path in ('/api/config', '/api/devices', '/api/host-overrides'):
                method = getattr(control, {'/api/config':'configuration', '/api/devices':'devices', '/api/host-overrides':'overrides'}[parsed.path], None)
                if method is None:
                    self.reply(404, dict(error='Managed launcher is not enabled')); return
                try:
                    self.reply(200, method())
                except (OSError, ValueError, RuntimeError) as exc:
                    self.reply(503, dict(error=str(exc)[:300]))
                return
            if parsed.path.startswith('/api/history'):
                self.history_request(parsed); return
            q = parse_qs(parsed.query).get('q',[''])[0].upper()[:6]
            hosts = control.hosts.snapshot() if hasattr(control.hosts, 'snapshot') else control.hosts
            prefix = parse_qs(parsed.query).get('protocol',[''])[0].upper()
            if prefix not in ('','REF','XRF','DCS','XLX'):
                self.reply(400,dict(error='Invalid protocol filter')); return
            names = [dict(name=n,protocol=hosts[n][0]) for n in sorted(hosts) if q in n and n.startswith(prefix)]
            try:
                offset = int(parse_qs(parsed.query).get('offset',['0'])[0])
                if not 0 <= offset <= 100000: raise ValueError()
            except ValueError:
                self.reply(400,dict(error='Invalid offset')); return
            self.reply(200,dict(hosts=names[offset:offset+80], total=len(names), offset=offset))
        def history_request(self, parsed):
            history = getattr(control, 'history', None)
            if history is None:
                self.reply(503, dict(error='Persistent history is disabled or unavailable')); return
            try:
                if len(parsed.query) > 2048:
                    raise ValueError('History query too long')
                parsed_query = parse_qs(parsed.query, keep_blank_values=True)
                if any(len(v) != 1 for v in parsed_query.values()):
                    raise ValueError('Duplicate history filter')
                query = {k: v[0] for k, v in parsed_query.items()}
                if parsed.path == '/api/history/recent':
                    if set(query) - {'favorites'}:
                        raise ValueError('Invalid recent link filter')
                    data = history.recent_links()
                    if 'favorites' in query:
                        data['favorites'] = history.favorite_activity(query['favorites'].split(',') if query['favorites'] else [])
                    self.reply(200, data)
                elif parsed.path == '/api/history/export':
                    fmt = query.pop('format', 'csv')
                    if fmt not in ('csv', 'json', 'adi'):
                        raise ValueError('Export format must be csv, json or adi')
                    if fmt == 'adi':
                        # TX metadata has no known remote correspondent. Never invent one.
                        if query.get('direction') == 'TX':
                            raise ValueError('ADIF exports RX observations only; choose RX or all directions')
                        query['direction'] = 'RX'
                    data = history.page(query, export=True)
                    if fmt == 'csv':
                        self.reply(200, csv_export(data['rows']), csv=True,
                                   attachment='d75gateway-history.csv', truncated=data['has_more'])
                    elif fmt == 'adi':
                        self.reply(200, adif_export(data['rows']), adif=True,
                                   attachment='d75gateway-history.adi', truncated=data['has_more'])
                    else:
                        self.reply(200, data, attachment='d75gateway-history.json',
                                   truncated=data['has_more'])
                elif parsed.path == '/api/history/stats':
                    self.reply(200, history.stats(query))
                elif parsed.path == '/api/history/last-heard':
                    self.reply(200, history.last_heard(query))
                else:
                    self.reply(200, history.page(query, links=parsed.path.endswith('/links')))
            except (TypeError, ValueError) as exc:
                self.reply(400, dict(error=str(exc)))
            except (OSError, sqlite3.Error):
                self.reply(503, dict(error='History storage is unavailable; retry later'))
        def do_POST(self):
            demo_post = demo and self.path.startswith(demo_prefix)
            audio_post = local and self.path in ('/api/audio/control', '/api/audio/read')
            if not (demo_post or audio_post) and self.path not in ('/api/command','/api/settings','/api/config','/api/lifecycle','/api/bootstrap'):
                self.reply(404,dict(error='not found')); return
            bootstrap = self.path == '/api/bootstrap'
            if bootstrap:
                # A launch ticket is only valid on the managed loopback listener.
                # Requiring the exact origin also prevents a cross-origin POST.
                origin = 'http://127.0.0.1:' + str(self.server.server_port)
                if (bind != '127.0.0.1' or self.client_address[0] != '127.0.0.1' or
                    self.headers.get('Host') != origin.split('://', 1)[1] or
                    self.headers.get('Origin') != origin or not hasattr(control, 'consume_ticket')):
                    self.reply(403, dict(error='Local launch required')); return
            elif not self.authorized(): return
            try:
                if self.headers.get_content_type()!='application/json': raise ValueError('JSON required')
                n = int(self.headers.get('Content-Length','0'))
                if not 0 < n <= (262144 if self.path == '/api/command' else 131072 if self.path == '/api/settings' else 32768): raise ValueError('invalid body size')
                data=json.loads(self.rfile.read(n).decode('utf-8'))
                if n > 32768 and not (isinstance(data, dict) and ((self.path == '/api/command' and data.get('action') == 'host_import') or
                    (self.path == '/api/settings' and 'favorites' in data and 'favorites_expected' in data))):
                    raise ValueError('invalid body size')
                if demo_post:
                    if not isinstance(data, dict):
                        raise ValueError('JSON object required')
                    self.reply(200, control.demo_api(self.path[len(demo_prefix):], data))
                elif audio_post:
                    audio = getattr(getattr(control, 'control', control), 'audio', None)
                    if audio is None:
                        self.reply(409, dict(error='Gateway stopped'))
                    elif self.path.endswith('/read'):
                        self.reply(200, audio.read())
                    else:
                        self.reply(200, audio.configure(data))
                elif bootstrap:
                    if (not isinstance(data, dict) or set(data) != {'ticket'} or
                        not control.consume_ticket(data['ticket'])):
                        self.reply(401, dict(error='Invalid or expired launch ticket')); return
                    self.reply(200, dict(token=token))
                elif self.path in ('/api/config', '/api/lifecycle'):
                    method = getattr(control, 'save_configuration' if self.path == '/api/config' else 'lifecycle', None)
                    if method is None:
                        self.reply(404, dict(error='Managed launcher is not enabled')); return
                    self.reply(200 if self.path == '/api/config' else 202, method(data))
                elif self.path=='/api/settings':
                    self.reply(200,control.change_settings(data))
                else:
                    result = control.enqueue(data)
                    self.reply(202, result or dict(queued=True))
            except (ValueError,TypeError,UnicodeError) as exc:
                self.reply(400,dict(error=str(exc)))
            except (OSError, RuntimeError) as exc:
                self.reply(503,dict(error=str(exc)[:300]))
    server=LimitedHTTPServer((bind,port),Handler)
    thread=threading.Thread(target=server.serve_forever,daemon=True); thread.start()
    return server,thread


def load_web_token(path):
    p=Path(path)
    # NTFS uses ACLs, not the POSIX permission bits returned by stat().
    # The Windows launcher stores its token in the per-user LOCALAPPDATA directory.
    if not IS_WINDOWS and p.stat().st_mode & 0o077:
        raise ValueError('Web token file must be private (chmod 600)')
    token=p.read_text(encoding='ascii').strip()
    if not re.fullmatch(r'[A-Za-z0-9_-]{32,128}',token):
        raise ValueError('Web token must contain 32-128 URL-safe characters')
    return token


def render_dashboard():
    """Inline separately maintained assets without changing the v0.7 HTTP contract."""
    assets = Path(__file__).with_name('assets')
    html = (assets / 'dashboard.html').read_text(encoding='utf-8')
    html = html.replace('@@VERSION@@', __version__)
    for name in ('dashboard.css', 'i18n.js', 'dashboard.js', 'favorites.js', 'operations.js', 'reflector_combo.js', 'diagnostics.js', 'monitor.js', 'management.js'):
        marker = '@@' + name.upper() + '@@'
        if html.count(marker) != 1:
            raise ValueError('Missing or duplicate dashboard asset marker: ' + name)
        html = html.replace(marker, (assets / name).read_text(encoding='utf-8'))
    return html


WEB_HTML = render_dashboard()
