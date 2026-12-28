import json,struct,subprocess,tempfile,threading,time
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from unittest import TestCase
csc=r"C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe"
with tempfile.TemporaryDirectory() as directory:
    root=Path(directory);token=root/"token";token.write_text("fixture")
    seen=[]
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):pass
        def do_POST(self):
            seen.append((self.path,self.headers.get("X-FetchFlow-Token"),json.loads(self.rfile.read(int(self.headers["Content-Length"])))))
            self.send_response(204);self.end_headers()
    server=ThreadingHTTPServer(("127.0.0.1",0),Handler)
    source=Path("NativeHost.cs").read_text(encoding="utf-8-sig").replace("48173",str(server.server_port)).replace('Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"FetchFlow","browser-token")','@"'+str(token)+'"')
    (root/"host.cs").write_text(source)
    subprocess.run([csc,"/nologo","/target:exe","/reference:System.Web.Extensions.dll","/out:"+str(root/"host.exe"),str(root/"host.cs")],check=True)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    try:
        data=json.dumps({"url":"https://example.test/test.zip","capture":True}).encode()
        result=subprocess.run([str(root/"host.exe")],input=struct.pack("<I",len(data))+data,capture_output=True,check=True,timeout=15)
        assert json.loads(result.stdout[4:])["ok"]
        assert seen==[("/capture","fixture",{"url":"https://example.test/test.zip"})]
        print("Native messaging framing and paired local handoff passed")
    finally:server.shutdown();server.server_close()
