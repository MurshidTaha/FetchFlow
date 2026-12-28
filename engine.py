from __future__ import annotations
import concurrent.futures as cf
import json, os, re, shutil, subprocess, sys, threading, time
from pathlib import Path
from urllib.parse import urlparse, unquote
import requests
from credentials import http_auth

class Paused(Exception): pass

def valid_url(url):
    try:
        p = urlparse(url)
        return p.scheme in ('http','https','ftp','ftps') and bool(p.hostname) and not p.username and not p.password and not any(c in url for c in '\r\n\x00')
    except ValueError:return False

def safe_name(value):
    value = re.sub(r'[<>:"/\\|?*\x00-\x1f]', '_', value).strip(' .')
    if not value: value = 'download'
    if value.split('.')[0].upper() in {'CON','PRN','AUX','NUL',*[f'COM{i}' for i in range(1,10)],*[f'LPT{i}' for i in range(1,10)]}: value='_'+value
    return value[:160]

def available_path(folder, name):
    path=Path(folder)/safe_name(name)
    i=1
    while path.exists():
        path=Path(folder)/f'{Path(name).stem} ({i}){Path(name).suffix}'
        i+=1
    return path

def tool(name):
    bundled=Path(getattr(sys,'_MEIPASS',Path(__file__).parent))/'bin'/f'{name}.exe'
    return str(bundled) if bundled.exists() else shutil.which(name)

def direct_info(url, auth=None):
    with requests.get(url,headers={'Range':'bytes=0-0','Accept-Encoding':'identity'},stream=True,timeout=(10,25),auth=auth) as r:
        r.raise_for_status()
        cd=r.headers.get('Content-Disposition','')
        m=re.search(r"filename\*=UTF-8''([^;]+)|filename=\"?([^\";]+)",cd,re.I)
        name=unquote(next((v for v in m.groups() if v),'')) if m else unquote(Path(urlparse(r.url).path).name or Path(urlparse(url).path).name)
        total=int(r.headers.get('Content-Range','/0').split('/')[-1]) if r.status_code==206 else int(r.headers.get('Content-Length','0') or 0)
        return {'name':safe_name(name or 'download'),'size':total,'ranges':r.status_code==206 and total>0,'etag':r.headers.get('ETag') or r.headers.get('Last-Modified'), 'mime':r.headers.get('Content-Type','')}

def direct_download(job, stop, emit):
    if urlparse(job['url']).scheme in ('ftp','ftps'):
        from ftp_transport import download
        return download(job,stop,emit)
    auth=http_auth(job.get('credential'))
    info=direct_info(job['url'], auth)
    if 'text/html' in info['mime'].lower(): raise RuntimeError('This link returns a webpage. Select Media instead, or supply a direct file URL.')
    folder=Path(job['folder']); folder.mkdir(parents=True,exist_ok=True)
    work=folder/('.fetchflow-'+job['id']); work.mkdir(exist_ok=True)
    state=work/'state.json'
    connections=max(1,min(12,int(job.get('connections',4))))
    count=min(128,max(connections, (info['size']+2*1024*1024-1)//(2*1024*1024)),max(1,info['size']//(512*1024))) if info['ranges'] else 1
    signature={'size':info['size'],'etag':info['etag'],'count':count,'url':job['url']}
    if state.exists() and json.loads(state.read_text())!=signature:
        for p in work.glob('part-*'): p.unlink()
    state.write_text(json.dumps(signature))
    total=info['size']; bounds=[(total*i//count,total*(i+1)//count-1) for i in range(count)]
    if not total: bounds=[(0,None)]
    lock=threading.Lock(); last=[time.monotonic(),0]; transferred=[0]
    rate_limit=max(0,int(job.get('limit',0)))*1024
    started=time.monotonic()
    for i,(start,end) in enumerate(bounds):
        p=work/f'part-{i}'
        if p.exists() and (not info['ranges'] or not info['etag'] or (end is not None and p.stat().st_size>end-start+1)): p.unlink()
    transferred[0]=sum(p.stat().st_size for p in work.glob('part-*'))
    initial=transferred[0]
    def segment(i,start,end):
        part=work/f'part-{i}'; offset=part.stat().st_size if part.exists() else 0
        if end is not None and start+offset>end: return
        headers={'Accept-Encoding':'identity'}
        if info['ranges']:
            headers['Range']=f'bytes={start+offset}-{end}'
            if info['etag']: headers['If-Range']=info['etag']
        with requests.get(job['url'],headers=headers,stream=True,timeout=(10,30),auth=auth) as r:
            r.raise_for_status()
            if info['ranges'] and (r.status_code!=206 or not r.headers.get('Content-Range','').startswith(f'bytes {start+offset}-{end}/')):
                raise RuntimeError('Server changed the file or refused byte ranges. Retry to start a fresh download.')
            with part.open('ab' if offset else 'wb') as out:
                for chunk in r.iter_content(128*1024):
                    if stop.is_set(): raise Paused()
                    if not chunk: continue
                    out.write(chunk)
                    with lock:
                        transferred[0]+=len(chunk)
                        now=time.monotonic()
                        if now-last[0]>.2:
                            emit({'name':info['name'],'received':transferred[0],'total':total,'speed':(transferred[0]-initial)/max(.1,now-started),'status':'Downloading'})
                            last[0]=now
                        delay=(transferred[0]-initial)/rate_limit-(now-started) if rate_limit else 0
                    if delay>0 and stop.wait(delay): raise Paused()
        if end is not None and part.stat().st_size!=end-start+1: raise RuntimeError('Incomplete transfer; resume to retry.')
    with cf.ThreadPoolExecutor(max_workers=min(connections,count)) as pool:
        tasks=[pool.submit(segment,i,*b) for i,b in enumerate(bounds)]
        for task in cf.as_completed(tasks):
            try: task.result()
            except Exception:
                stop.set()
                for other in tasks: other.cancel()
                raise
    if stop.is_set(): raise Paused()
    output=available_path(folder,info['name'])
    tmp=work/'complete'
    with tmp.open('wb') as out:
        for i in range(count):
            with (work/f'part-{i}').open('rb') as part: shutil.copyfileobj(part,out)
    if total and tmp.stat().st_size!=total: raise RuntimeError('Final size mismatch.')
    while True:
        try:os.rename(tmp,output);break
        except FileExistsError:output=available_path(folder,info['name'])
    shutil.rmtree(work)
    return str(output)

def media_download(job,stop,emit):
    import yt_dlp
    folder=Path(job['folder']); folder.mkdir(parents=True,exist_ok=True)
    work=folder/('.fetchflow-'+job['id']); work.mkdir(exist_ok=True)
    def hook(d):
        if stop.is_set(): raise Paused()
        info=d.get('info_dict') or {}
        emit({'caption':info.get('description') or info.get('title') or '', 'name':Path(d.get('filename','Media')).name,'received':d.get('downloaded_bytes',0),'total':d.get('total_bytes') or d.get('total_bytes_estimate') or 0,'speed':d.get('speed') or 0,'status':'Processing' if d['status']=='finished' else 'Downloading'})
    height=job.get('quality','Best')
    fmt='bestaudio/best' if job.get('format')=='MP3' else ('bv*+ba/best' if height=='Best' else f'bv*[height<={height}]+ba/b[height<={height}]')
    opts={'format':fmt,'outtmpl':str(work/'%(description,title,id).150s.%(ext)s'),'noplaylist':True,'windowsfilenames':True,'continuedl':True,'progress_hooks':[hook],'quiet':True,'no_warnings':True,'socket_timeout':25,'retries':3,'concurrent_fragment_downloads':job.get('connections',4),'ratelimit':job.get('limit',0)*1024 or None}
    ff=tool('ffmpeg')
    if ff: opts['ffmpeg_location']=str(Path(ff).parent)
    if job.get('format')=='MP3':
        if not ff: raise RuntimeError('FFmpeg is required for MP3 conversion.')
        opts['postprocessors']=[{'key':'FFmpegExtractAudio','preferredcodec':'mp3','preferredquality':'192'}]
    else: opts['merge_output_format']='mp4'
    if job.get('browser') in ('chrome','edge','firefox'): opts['cookiesfrombrowser']=(job['browser'],)
    try:
        with yt_dlp.YoutubeDL(opts) as downloader: downloader.download([job['url']])
    except Exception as e:
        if stop.is_set(): raise Paused() from e
        raise
    if stop.is_set(): raise Paused()
    files=[p for p in work.iterdir() if p.is_file() and p.suffix.lower() in ('.mp4','.mkv','.webm','.mp3','.m4a','.mov','.ogg','.wav')]
    if not files: raise RuntimeError('No finished media file was produced.')
    source=max(files,key=lambda p:p.stat().st_size)
    target=available_path(folder,source.name)
    while True:
        try:os.rename(source,target);break
        except FileExistsError:target=available_path(folder,source.name)
    shutil.rmtree(work)
    return str(target)

def process_video(path, output, x,y,w,h, mode, stop=None):
    ff=tool('ffmpeg')
    if not ff: raise RuntimeError('FFmpeg is unavailable.')
    if min(x,y)<0 or min(w,h)<2: raise ValueError('Select a valid rectangle.')
    vf=f'delogo=x={x}:y={y}:w={w}:h={h}:show=0' if mode=='Cover logo' else f'drawbox=x={x}:y={y}:w={w}:h={h}:color=black:t=fill'
    temp=Path(output).with_suffix('.working.mp4')
    args=[ff,'-hide_banner','-loglevel','error','-y','-i',str(path),'-vf',vf,'-c:v','libx264','-preset','fast','-crf','20','-c:a','aac',str(temp)]
    p=subprocess.Popen(args,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    while p.poll() is None:
        if stop and stop.wait(.2):
            p.terminate(); p.wait(); p.stderr.close(); temp.unlink(missing_ok=True); raise Paused()
        if not stop: time.sleep(.2)
    with p.stderr:
        error=p.stderr.read().decode(errors='replace')
    if p.returncode: temp.unlink(missing_ok=True); raise RuntimeError(error[-500:] or 'FFmpeg failed')
    os.replace(temp,output)
    return str(output)
