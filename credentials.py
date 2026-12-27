"""Windows-protected download credentials."""
import base64
import ctypes
from ctypes import wintypes
import json
import os

class Blob(ctypes.Structure):
    _fields_=[("size",wintypes.DWORD),("data",ctypes.POINTER(ctypes.c_ubyte))]

def _crypt(data, decrypt=False):
    if os.name != "nt":
        raise RuntimeError("Saved credentials require Windows.")
    source=(ctypes.c_ubyte*len(data)).from_buffer_copy(data)
    incoming=Blob(len(data),source)
    outgoing=Blob()
    function=ctypes.windll.crypt32.CryptUnprotectData if decrypt else ctypes.windll.crypt32.CryptProtectData
    if not function(ctypes.byref(incoming),None,None,None,None,1,ctypes.byref(outgoing)):
        raise ctypes.WinError()
    try:return ctypes.string_at(outgoing.data,outgoing.size)
    finally:ctypes.windll.kernel32.LocalFree(outgoing.data)

def protect(username,password,kind):
    return base64.b64encode(_crypt(json.dumps([username,password,kind]).encode())).decode()

def recover(value):
    return json.loads(_crypt(base64.b64decode(value),True)) if value else None

def http_auth(value):
    from requests.auth import HTTPBasicAuth,HTTPDigestAuth
    credentials=recover(value)
    if not credentials:return None
    username,password,kind=credentials
    return (HTTPDigestAuth if kind=="Digest" else HTTPBasicAuth)(username,password)
