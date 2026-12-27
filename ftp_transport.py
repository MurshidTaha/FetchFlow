"""FTP and explicit FTPS transfers with resumable partial files."""
import ftplib
import json
import os
import ssl
import time
from pathlib import Path
from urllib.parse import urlsplit,unquote
from credentials import recover

def connect(job):
    url=urlsplit(job["url"])
    client=ftplib.FTP_TLS(context=ssl.create_default_context()) if url.scheme=="ftps" else ftplib.FTP()
    try:
        client.connect(url.hostname,url.port or 21,timeout=30)
        credentials=recover(job.get("credential"))
        client.login(*(credentials[:2] if credentials else ("anonymous","anonymous@")))
        if url.scheme=="ftps":client.prot_p()
        client.voidcmd("TYPE I")
        return client
    except Exception:
        client.close()
        raise

def metadata(client,path):
    try:size=client.size(path) or 0
    except ftplib.error_perm:size=0
    try:modified=client.sendcmd("MDTM "+path)
    except ftplib.error_perm:modified=None
    return size,modified

def download(job,stop,emit):
    from engine import safe_name,available_path,Paused
    url=urlsplit(job["url"])
    path=unquote(url.path)
    if not path or path.endswith("/") or any(c in path for c in "\r\n\x00"):
        raise ValueError("Enter an FTP file URL.")
    folder=Path(job["folder"])
    folder.mkdir(parents=True,exist_ok=True)
    work=folder/(".fetchflow-"+job["id"])
    work.mkdir(exist_ok=True)
    partial=work/"ftp.part"
    state=work/"ftp.json"
    name=safe_name(Path(path).name)
    client=connect(job)
    try:
        size,modified=metadata(client,path)
        signature=[job["url"],size,modified]
        if not modified or not state.exists() or json.loads(state.read_text())!=signature:
            partial.unlink(missing_ok=True)
        state.write_text(json.dumps(signature))
        offset=partial.stat().st_size if partial.exists() else 0
        if size and offset>size:
            partial.unlink()
            offset=0
        if offset and size and offset==size:
            pass
        else:
            def transfer(start):
                downloaded=start
                started=time.monotonic()
                with partial.open("ab" if start else "wb") as file:
                    def receive(chunk):
                        nonlocal downloaded
                        if stop.is_set():raise Paused()
                        file.write(chunk)
                        downloaded+=len(chunk)
                        elapsed=max(.001,time.monotonic()-started)
                        rate=(downloaded-start)/elapsed
                        emit({"name":name,"received":downloaded,"total":size,"speed":rate,"status":"Downloading"})
                        limit=job.get("limit",0)*1024
                        if limit and stop.wait(max(0,(downloaded-start)/limit-elapsed)):raise Paused()
                    client.retrbinary("RETR "+path,receive,blocksize=65536,rest=start if start else None)
            try:transfer(offset)
            except ftplib.error_perm:
                if not offset:raise
                client.close()
                client=connect(job)
                transfer(0)
        if stop.is_set():raise Paused()
        if size and partial.stat().st_size!=size:raise RuntimeError("Incomplete FTP transfer.")
        output=available_path(folder,name)
        while True:
            try:os.rename(partial,output);break
            except FileExistsError:output=available_path(folder,name)
        state.unlink(missing_ok=True)
        work.rmdir()
        return str(output)
    finally:client.close()
