import unittest, tempfile, threading, hashlib, time, subprocess, os
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from engine import *

DATA=bytes(range(256))*16384
class Handler(BaseHTTPRequestHandler):
    def log_message(self,*a):pass
    def do_GET(self):
        if self.path=='/media.mp4':
            data=Path(self.server.video).read_bytes(); mime='video/mp4'
        else: data=DATA; mime='application/octet-stream'
        header=self.headers.get('Range'); start=0; end=len(data)-1
        if header:
            start,end=map(int,header.removeprefix('bytes=').split('-')); end=min(end,len(data)-1)
            self.send_response(206); self.send_header('Content-Range',f'bytes {start}-{end}/{len(data)}')
        else:self.send_response(200)
        self.send_header('Content-Length',str(end-start+1)); self.send_header('Content-Type',mime); self.send_header('ETag','"test-v1"'); self.end_headers()
        try:
            for pos in range(start,end+1,65536):
                self.wfile.write(data[pos:min(pos+65536,end+1)]); time.sleep(.004)
        except (BrokenPipeError,ConnectionResetError):pass
    def do_HEAD(self):
        if self.path=='/media.mp4':
            self.send_response(200);self.send_header('Content-Type','video/mp4');self.send_header('Content-Length',str(Path(self.server.video).stat().st_size));self.end_headers()
        else:self.send_response(200);self.send_header('Content-Length',str(len(DATA)));self.end_headers()

class Tests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.folder=Path(self.temp.name)
        self.server=ThreadingHTTPServer(('127.0.0.1',0),Handler); threading.Thread(target=self.server.serve_forever,daemon=True).start()
        self.base=f'http://127.0.0.1:{self.server.server_port}'
    def tearDown(self):
        self.server.shutdown();self.server.server_close();self.temp.cleanup()
    def job(self,url,id='test'):
        return {'id':id,'url':url,'folder':str(self.folder),'connections':4,'limit':0,'quality':'Best','format':'MP4','browser':'None'}
    def test_parallel(self):
        output=direct_download(self.job(self.base+'/file.bin'),threading.Event(),lambda _:None)
        self.assertEqual(Path(output).read_bytes(),DATA)
    def test_pause_resume(self):
        stop=threading.Event()
        def progress(data):
            if data['received']>0:stop.set()
        job=self.job(self.base+'/file.bin'); job['limit']=1024
        with self.assertRaises(Paused):direct_download(job,stop,progress)
        self.assertTrue(list((self.folder/'.fetchflow-test').glob('part-*')))
        job['limit']=0
        output=direct_download(job,threading.Event(),lambda _:None)
        self.assertEqual(Path(output).read_bytes(),DATA)
    def test_video(self):
        source=self.folder/'synthetic.mp4'
        subprocess.run([tool('ffmpeg'),'-hide_banner','-loglevel','error','-f','lavfi','-i','testsrc2=size=320x240:rate=10','-t','1','-c:v','libx264',str(source)],check=True)
        self.server.video=source
        edited=self.folder/'edited.mp4'; process_video(source,edited,20,20,50,30,'Cover logo')
        self.assertGreater(edited.stat().st_size,0)
        output=media_download(self.job(self.base+'/media.mp4','media'),threading.Event(),lambda _:None)
        self.assertTrue(Path(output).is_file())
    def test_validation(self):
        self.assertFalse(valid_url('file:///etc/passwd')); self.assertFalse(valid_url('https://user:pass@example.com'));self.assertEqual(safe_name('CON'),'_CON')
if __name__=='__main__':unittest.main()
