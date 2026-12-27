import tempfile
import unittest
from pathlib import Path
from urllib.request import Request,urlopen
from urllib.error import HTTPError
import json
from browser_bridge import BrowserBridge

class CaptureTests(unittest.TestCase):
    def test_ack_and_rejection(self):
        with tempfile.TemporaryDirectory() as directory:
            received=[]
            def capture(url):
                if url.endswith("reject"):return False
                received.append(url)
                return True
            bridge=BrowserBridge(Path(directory),lambda url:None,port=0,capture=capture)
            bridge.start()
            try:
                def post(url):
                    request=Request(f"http://127.0.0.1:{bridge.server.server_port}/capture",data=json.dumps({"url":url}).encode(),headers={"X-FetchFlow-Token":bridge.token,"Content-Type":"application/json"})
                    return urlopen(request,timeout=5).status
                self.assertEqual(post("https://example.test/file.zip"),204)
                with self.assertRaises(HTTPError) as error:post("https://example.test/reject")
                self.assertEqual(error.exception.code,503)
                self.assertEqual(received,["https://example.test/file.zip"])
            finally:bridge.close()
if __name__=="__main__":unittest.main()
