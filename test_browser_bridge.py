import json
import tempfile
import unittest
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from browser_bridge import BrowserBridge

class BrowserBridgeTest(unittest.TestCase):
    def test_pairing(self):
        with tempfile.TemporaryDirectory() as directory:
            received=[]
            bridge=BrowserBridge(Path(directory),received.append,port=0)
            bridge.start()
            try:
                address=f"http://127.0.0.1:{bridge.server.server_port}/download"
                def post(url, token):
                    request=Request(address,data=json.dumps({"url":url}).encode(),headers={"X-FetchFlow-Token":token,"Content-Type":"application/json"})
                    with urlopen(request,timeout=4) as response:
                        return response.status
                with self.assertRaises(HTTPError) as error:
                    post("https://example.com/file","wrong")
                self.assertEqual(error.exception.code,403)
                with self.assertRaises(HTTPError) as error:
                    post("file:///C:/Windows",bridge.token)
                self.assertEqual(error.exception.code,400)
                self.assertEqual(post("https://example.com/file",bridge.token),204)
                self.assertEqual(received,["https://example.com/file"])
            finally:
                bridge.close()

if __name__ == "__main__":
    unittest.main()
