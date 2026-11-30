"""Authenticated local HTTP server and dashboard rendering."""

from http.server import BaseHTTPRequestHandler
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs
from urllib.parse import urlsplit
import json
import re
import secrets
import threading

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
    class Handler(BaseHTTPRequestHandler):
        protocol_version = 'HTTP/1.0'
        def setup(self):
            self.request.settimeout(5); super().setup()
        def log_message(self, *args): pass
        def reply(self, status, obj, html=False):
            raw = obj.encode('utf-8') if html else json.dumps(obj,ensure_ascii=False).encode('utf-8')
            self.send_response(status)
            self.send_header('Content-Type','text/html; charset=utf-8' if html else 'application/json; charset=utf-8')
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
            if parsed.path=='/': self.reply(200,WEB_HTML,True); return
            if parsed.path not in ('/api/status','/api/hosts'):
                self.reply(404,dict(error='not found')); return
            if not self.authorized(): return
            if parsed.path=='/api/status': self.reply(200,control.status()); return
            q = parse_qs(parsed.query).get('q',[''])[0].upper()[:6]
            hosts = control.hosts.snapshot() if hasattr(control.hosts, 'snapshot') else control.hosts
            names = [dict(name=n,protocol=hosts[n][0]) for n in sorted(hosts) if q in n][:80]
            self.reply(200,dict(hosts=names))
        def do_POST(self):
            if self.path not in ('/api/command','/api/settings'):
                self.reply(404,dict(error='not found')); return
            if not self.authorized(): return
            try:
                if self.headers.get_content_type()!='application/json': raise ValueError('JSON required')
                n = int(self.headers.get('Content-Length','0'))
                if not 0 < n <= 32768: raise ValueError('invalid body size')
                data=json.loads(self.rfile.read(n).decode('utf-8'))
                if self.path=='/api/settings':
                    self.reply(200,control.change_settings(data))
                else:
                    control.enqueue(data); self.reply(202,dict(queued=True))
            except (ValueError,TypeError,UnicodeError) as exc:
                self.reply(400,dict(error=str(exc)))
    server=LimitedHTTPServer((bind,port),Handler)
    thread=threading.Thread(target=server.serve_forever,daemon=True); thread.start()
    return server,thread


def load_web_token(path):
    p=Path(path)
    if p.stat().st_mode & 0o077:
        raise ValueError('Web token file must be private (chmod 600)')
    token=p.read_text(encoding='ascii').strip()
    if not re.fullmatch(r'[A-Za-z0-9_-]{32,128}',token):
        raise ValueError('Web token must contain 32-128 URL-safe characters')
    return token


def render_dashboard():
    """Inline separately maintained assets without changing the v0.7 HTTP contract."""
    assets = Path(__file__).with_name('assets')
    html = (assets / 'dashboard.html').read_text(encoding='utf-8')
    for name in ('dashboard.css', 'dashboard.js'):
        marker = '@@' + name.upper() + '@@'
        if html.count(marker) != 1:
            raise ValueError('Missing or duplicate dashboard asset marker: ' + name)
        html = html.replace(marker, (assets / name).read_text(encoding='utf-8'))
    return html


WEB_HTML = render_dashboard()
