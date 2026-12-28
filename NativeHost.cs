using System;
using System.IO;
using System.Net;
using System.Text;
using System.Threading;
using System.Diagnostics;
using System.Collections.Generic;
using System.Web.Script.Serialization;
class FetchFlowHost {
    static JavaScriptSerializer Json=new JavaScriptSerializer();
    static void Main() {
        var input=new BinaryReader(Console.OpenStandardInput());
        var output=new BinaryWriter(Console.OpenStandardOutput());
        try {
            int length=input.ReadInt32();
            if(length<=0||length>16384)throw new Exception("Invalid request");
            var message=Json.Deserialize<Dictionary<string,object>>(Encoding.UTF8.GetString(input.ReadBytes(length)));
            var url=(string)message["url"];
            Uri uri;
            if(!Uri.TryCreate(url,UriKind.Absolute,out uri)||(uri.Scheme!="http"&&uri.Scheme!="https")||uri.UserInfo!="")throw new Exception("Invalid URL");
            bool capture=message.ContainsKey("capture")&&Convert.ToBoolean(message["capture"]);
            string exe=Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"FetchFlow.exe");
            string token=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"FetchFlow","browser-token");
            bool started=false;
            for(int i=0;i<30;i++){
                try {
                    var request=(HttpWebRequest)WebRequest.Create("http://127.0.0.1:48173/"+(capture?"capture":"download"));
                    request.Proxy=null;request.Method="POST";request.Timeout=10000;
                    request.Headers["X-FetchFlow-Token"]=File.ReadAllText(token).Trim();
                    request.ContentType="application/json";
                    byte[] body=Encoding.UTF8.GetBytes(Json.Serialize(new {url=url}));
                    request.ContentLength=body.Length;
                    using(var stream=request.GetRequestStream())stream.Write(body,0,body.Length);
                    using(var response=(HttpWebResponse)request.GetResponse()){
                        if(response.StatusCode==HttpStatusCode.NoContent){Reply(output,new {ok=true});return;}
                    }
                } catch(WebException e){
                    if(e.Response!=null){e.Response.Close();throw new Exception("FetchFlow rejected the handoff. Check the running app.");}
                    if(e.Status==WebExceptionStatus.Timeout)throw;
                } catch(FileNotFoundException){} catch(DirectoryNotFoundException){}
                if(!started){Process.Start(exe);started=true;}
                Thread.Sleep(350);
            }
            throw new Exception("FetchFlow could not be started or connected.");
        } catch(Exception e){Reply(output,new {ok=false,error=e.Message});}
    }
    static void Reply(BinaryWriter output,object result){byte[] data=Encoding.UTF8.GetBytes(Json.Serialize(result));output.Write(data.Length);output.Write(data);output.Flush();}
}
