import base64
import ipaddress
import os
import ssl
import tempfile
import threading
import time
import unittest
from datetime import datetime,timedelta,timezone
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch
from credentials import protect,recover
from engine import direct_download,Paused
from scheduler import DEFAULT,eligible,load_queues,save_queues

DATA=bytes(range(256))*8192

class AuthHandler(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def do_GET(self):
        if self.headers.get("Authorization")!="Basic "+base64.b64encode(b"fixture:secret").decode():
            self.send_response(401);self.end_headers();return
        self.send_response(200)
        self.send_header("Content-Length",str(len(DATA)))
        self.send_header("Content-Type","application/octet-stream")
        self.end_headers()
        try:self.wfile.write(DATA)
        except OSError:pass

class ProtocolTests(unittest.TestCase):
    def job(self,url,folder):
        return {"url":url,"folder":str(folder),"id":"test","connections":2,"credential":protect("fixture","secret","Basic")}
    def test_auth_http(self):
        with tempfile.TemporaryDirectory() as directory:
            server=ThreadingHTTPServer(("127.0.0.1",0),AuthHandler)
            threading.Thread(target=server.serve_forever,daemon=True).start()
            try:
                job=self.job(f"http://127.0.0.1:{server.server_port}/file.bin",directory)
                self.assertEqual(recover(job["credential"]),["fixture","secret","Basic"])
                output=direct_download(job,threading.Event(),lambda _:None)
                self.assertEqual(Path(output).read_bytes(),DATA)
            finally:server.shutdown();server.server_close()
    def test_ftp_and_ftps(self):
        from pyftpdlib.authorizers import DummyAuthorizer
        from pyftpdlib.handlers import FTPHandler,TLS_FTPHandler
        from pyftpdlib.servers import FTPServer
        from cryptography import x509
        from cryptography.hazmat.primitives import hashes,serialization
        from cryptography.hazmat.primitives.asymmetric import rsa
        from cryptography.x509.oid import NameOID
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            (root/"server").mkdir()
            (root/"server"/"file.bin").write_bytes(DATA)
            authorizer=DummyAuthorizer()
            authorizer.add_user("fixture","secret",str(root/"server"),perm="elr")
            key=rsa.generate_private_key(public_exponent=65537,key_size=2048)
            subject=x509.Name([x509.NameAttribute(NameOID.COMMON_NAME,"127.0.0.1")])
            now=datetime.now(timezone.utc)
            cert=x509.CertificateBuilder().subject_name(subject).issuer_name(subject).public_key(key.public_key()).serial_number(x509.random_serial_number()).not_valid_before(now-timedelta(days=1)).not_valid_after(now+timedelta(days=1)).add_extension(x509.SubjectAlternativeName([x509.IPAddress(ipaddress.ip_address("127.0.0.1"))]),critical=False).sign(key,hashes.SHA256())
            certfile=root/"cert.pem";keyfile=root/"key.pem"
            certfile.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
            keyfile.write_bytes(key.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.TraditionalOpenSSL,serialization.NoEncryption()))
            for scheme,base in (("ftp",FTPHandler),("ftps",TLS_FTPHandler)):
                with self.subTest(scheme=scheme):
                    handler=type("Handler",(base,),{"authorizer":authorizer})
                    if scheme=="ftps":
                        handler.certfile=str(certfile);handler.keyfile=str(keyfile);handler.tls_control_required=True;handler.tls_data_required=True
                    server=FTPServer(("127.0.0.1",0),handler)
                    thread=threading.Thread(target=server.serve_forever,kwargs={"timeout":.1,"blocking":True,"handle_exit":False},daemon=True);thread.start()
                    try:
                        job=self.job(f"{scheme}://127.0.0.1:{server.socket.getsockname()[1]}/file.bin",root/scheme)
                        stop=threading.Event()
                        with patch.dict(os.environ,{"SSL_CERT_FILE":str(certfile)}):
                            def pause(data):
                                if data["received"]:stop.set()
                            with self.assertRaises(Paused):direct_download(job,stop,pause)
                            partial=Path(job["folder"])/".fetchflow-test"/"ftp.part"
                            self.assertGreater(partial.stat().st_size,0)
                            output=direct_download(job,threading.Event(),lambda _:None)
                        self.assertEqual(Path(output).read_bytes(),DATA)
                    finally:server.close_all();thread.join(2)
    def test_queues(self):
        monday=datetime(2026,1,5,23,30)
        rule=dict(DEFAULT,start="22:00",end="02:00",days=[0])
        self.assertTrue(eligible(rule,monday))
        self.assertTrue(eligible(rule,monday+timedelta(hours=2)))
        self.assertFalse(eligible(rule,monday+timedelta(hours=4)))
        self.assertFalse(eligible(dict(rule,enabled=False),monday))
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/"queues.json"
            save_queues(path,{"Night":rule})
            self.assertEqual(load_queues(path)["Night"],rule)
if __name__=="__main__":unittest.main()
