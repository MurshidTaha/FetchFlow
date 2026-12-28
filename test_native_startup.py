import json,struct,subprocess,tempfile,threading,time
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
csc=r"C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe"
with tempfile.TemporaryDirectory() as directory:
    root=Path(directory);token=root/"token";marker=root/"started";seen=[]
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):pass
        def do_POST(self):
            seen.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
            self.send_response(204);self.end_headers()
    server=ThreadingHTTPServer(("127.0.0.1",0),Handler)
    port=server.server_port
    # Close the reserved port until the stand-in desktop application starts.
    server.server_close()
    source=Path("NativeHost.cs").read_text(encoding="utf-8-sig").replace("48173",str(port)).replace('Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"FetchFlow","browser-token")','@"'+str(token)+'"')
    (root/"host.cs").write_text(source)
    (root/"stub.cs").write_text('class Stub { static void Main(){System.IO.File.WriteAllText(@"'+str(marker)+'","started");}}')
    subprocess.run([csc,"/nologo","/target:exe","/reference:System.Web.Extensions.dll","/out:"+str(root/"host.exe"),str(root/"host.cs")],check=True)
    subprocess.run([csc,"/nologo","/target:winexe","/out:"+str(root/"FetchFlow.exe"),str(root/"stub.cs")],check=True)
    def start_fixture():
        deadline=time.time()+12
        while not marker.exists() and time.time()<deadline:time.sleep(.05)
        if not marker.exists():print("Stub did not start",flush=True);return
        server=ThreadingHTTPServer(("127.0.0.1",port),Handler)
        token.write_text("fixture");print("Stub started and fixture listening",flush=True)
        server.handle_request()
        server.server_close()
    thread=threading.Thread(target=start_fixture,daemon=True);thread.start()
    data=json.dumps({"url":"https://example.test/test.zip","capture":False}).encode()
    result=subprocess.run([str(root/"host.exe")],input=struct.pack("<I",len(data))+data,capture_output=True,check=True,timeout=60)
    assert marker.exists()
    assert json.loads(result.stdout[4:])["ok"],result.stdout
    assert seen==[{"url":"https://example.test/test.zip"}]
    print("Cold-start launcher and subsequent delivery passed")

