import hashlib
import tempfile
import threading
import unittest
from pathlib import Path
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from unittest.mock import Mock
from advanced import discover, synchronize, release_info, fetch_update

class Fixture(BaseHTTPRequestHandler):
    content=b"initial"
    version="1"
    def log_message(self,*args):pass
    def do_GET(self):
        if self.path in ("/","/next"):
            data=(b'<a href="/next">next</a><a href="/file.pdf">file</a><a href="https://example.net/file.pdf">other</a>' if self.path=="/" else b'<a href="/second.zip">zip</a>')
            self.send_response(200)
            self.send_header("Content-Type","text/html")
        else:
            data=self.content
            self.send_response(200)
            self.send_header("Content-Type","application/octet-stream")
            self.send_header("ETag",self.version)
        self.send_header("Content-Length",str(len(data)))
        self.end_headers()
        self.wfile.write(data)

class AdvancedTests(unittest.TestCase):
    def setUp(self):
        self.directory=tempfile.TemporaryDirectory()
        self.root=Path(self.directory.name)
        Fixture.content=b"initial"
        Fixture.version="1"
        self.server=ThreadingHTTPServer(("127.0.0.1",0),Fixture)
        threading.Thread(target=self.server.serve_forever,daemon=True).start()
        self.base=f"http://127.0.0.1:{self.server.server_port}"
    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.directory.cleanup()
    def test_crawler(self):
        self.assertEqual(discover(self.base+"/","pdf,zip"),[self.base+"/file.pdf",self.base+"/second.zip"])
    def test_synchronization(self):
        job={"id":"test","url":self.base+"/file.pdf","folder":str(self.root),"connections":1}
        def emit(data):
            if "sync_signature" in data:job.update(data)
        first=synchronize(job,threading.Event(),emit)
        job["output"]=first
        self.assertEqual(Path(first).read_bytes(),b"initial")
        self.assertEqual(synchronize(job,threading.Event(),emit),first)
        Fixture.content=b"updated data"
        Fixture.version="2"
        self.assertEqual(synchronize(job,threading.Event(),emit),first)
        self.assertEqual(Path(first).read_bytes(),b"updated data")
    def test_release_update(self):
        data=b"fake installer test fixture"
        digest=hashlib.sha256(data).hexdigest()
        session=Mock()
        metadata=Mock()
        metadata.json.return_value={"tag_name":"v9.0.0","assets":[{"name":"FetchFlow-Setup.exe","browser_download_url":self.base+"/update","digest":"sha256:"+digest,"size":len(data)}]}
        session.get.return_value=metadata
        info=release_info(session)
        response=Mock()
        response.__enter__=Mock(return_value=response)
        response.__exit__=Mock(return_value=False)
        response.iter_content.return_value=[data]
        session.get.return_value=response
        result=fetch_update(info,self.root,session)
        self.assertEqual(Path(result).read_bytes(),data)
        with self.assertRaises(RuntimeError):
            fetch_update(dict(info,digest="0"*64),self.root,session)
        self.assertEqual(Path(result).read_bytes(),data)

if __name__=="__main__":unittest.main()
