import json
import secrets
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from engine import valid_url

class BrowserBridge:
    def __init__(self, directory, callback, port=48173, capture=None):
        self.callback=callback
        self.capture=capture
        self.port=port
        token_path=directory/'browser-token'
        if not token_path.exists():
            token_path.write_text(secrets.token_urlsafe(24),encoding='utf-8')
        self.token=token_path.read_text(encoding='utf-8').strip()
        self.server=None

    def start(self):
        bridge=self
        class Handler(BaseHTTPRequestHandler):
            def log_message(self,*args): pass
            def do_POST(self):
                if self.path not in ('/download','/capture') or not secrets.compare_digest(self.headers.get('X-FetchFlow-Token',''),bridge.token):
                    self.send_error(403)
                    return
                try:
                    length=int(self.headers.get('Content-Length','0'))
                    if not 0<length<=16384:raise ValueError()
                    url=json.loads(self.rfile.read(length))['url']
                    if not isinstance(url,str) or not valid_url(url):raise ValueError()
                except (ValueError,KeyError,TypeError):
                    self.send_error(400)
                    return
                if self.path=='/capture':
                    if not bridge.capture or not bridge.capture(url):
                        self.send_error(503)
                        return
                else:bridge.callback(url)
                self.send_response(204)
                self.end_headers()
        try:self.server=ThreadingHTTPServer(('127.0.0.1',self.port),Handler)
        except OSError:return
        threading.Thread(target=self.server.serve_forever,daemon=True).start()
    def close(self):
        if self.server:
            self.server.shutdown()
            self.server.server_close()
