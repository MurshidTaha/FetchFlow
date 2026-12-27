from __future__ import annotations
import sys, os, json, uuid, threading, time, subprocess
from pathlib import Path
from PySide6.QtCore import Qt,QTimer,QObject,Signal
from PySide6.QtGui import QFont,QDesktopServices
from PySide6.QtWidgets import *
from engine import *
from browser_bridge import BrowserBridge
from advanced import discover, synchronize, release_info, fetch_update, VERSION, DEFAULT_TYPES
from PySide6.QtGui import QAction

APPDIR=Path(os.environ.get('LOCALAPPDATA',str(Path.home())))/'FetchFlow'
APPDIR.mkdir(parents=True,exist_ok=True)
STORE=APPDIR/'queue.json'
def human(n):
    n=float(n or 0)
    for unit in ['B','KB','MB','GB','TB']:
        if n<1024 or unit=='TB': return f'{n:.1f} {unit}'
        n/=1024

class Bridge(QObject):
    progress=Signal(str,dict)
    done=Signal(str,str,str)
    advanced=Signal(str,object)
    capture=Signal(str,object)

class AddDialog(QDialog):
    def __init__(self,parent,url=''):
        super().__init__(parent); self.setWindowTitle('New download'); self.resize(550,440)
        layout=QVBoxLayout(self); form=QFormLayout()
        self.url=QLineEdit(url); self.url.setPlaceholderText('https://…'); form.addRow('URL',self.url)
        self.mode=QComboBox(); self.mode.addItems(['Auto','Direct file','Media']); form.addRow('Download type',self.mode)
        self.folder=QLineEdit(str(Path.home()/'Downloads')); browse=QPushButton('Browse'); row=QHBoxLayout(); row.addWidget(self.folder); row.addWidget(browse); form.addRow('Save to',row); browse.clicked.connect(self.pick)
        self.format=QComboBox(); self.format.addItems(['MP4 / original','MP3']); form.addRow('Media format',self.format)
        self.quality=QComboBox(); self.quality.addItems(['Best','2160','1080','720','480','360']); form.addRow('Maximum resolution',self.quality)
        self.connections=QSpinBox(); self.connections.setRange(1,12); self.connections.setValue(4); form.addRow('Connections / fragments',self.connections)
        self.limit=QSpinBox(); self.limit.setRange(0,100000); self.limit.setSuffix(' KB/s'); self.limit.setSpecialValueText('Unlimited'); form.addRow('Speed limit',self.limit)
        self.browser=QComboBox(); self.browser.addItems(['None','chrome','edge','firefox']); form.addRow('Authorized browser session',self.browser)
        self.sync=QSpinBox(); self.sync.setRange(0,10080); self.sync.setSuffix(' min'); self.sync.setSpecialValueText('Off'); form.addRow('Refresh interval (direct files)',self.sync)
        self.delay=QSpinBox(); self.delay.setRange(0,1440); self.delay.setSuffix(' min'); self.delay.setSpecialValueText('Now'); form.addRow('Start after',self.delay)
        layout.addLayout(form); note=QLabel('Use public or authorized links. Media sites may require sign-in or change their download support. Watermark-free source availability varies.'); note.setWordWrap(True); note.setStyleSheet('color:#64748b'); layout.addWidget(note)
        buttons=QDialogButtonBox(QDialogButtonBox.Ok|QDialogButtonBox.Cancel); buttons.button(QDialogButtonBox.Ok).setText('Add to queue'); buttons.accepted.connect(self.validate); buttons.rejected.connect(self.reject); layout.addWidget(buttons)
    def pick(self):
        d=QFileDialog.getExistingDirectory(self,'Download folder',self.folder.text())
        if d:self.folder.setText(d)
    def validate(self):
        if not valid_url(self.url.text().strip()): QMessageBox.warning(self,'Invalid link','Enter an HTTP or HTTPS URL.'); return
        if not self.folder.text().strip(): QMessageBox.warning(self,'Folder required','Choose a download folder.'); return
        self.accept()
    def job(self):
        url=self.url.text().strip(); mode=self.mode.currentText()
        if mode=='Auto':
            host=urlparse(url).hostname.lower()
            media_domains=('tiktok.com','facebook.com','fb.watch','instagram.com','youtube.com','youtu.be','vimeo.com','dailymotion.com','x.com','twitter.com','reddit.com','t.me','telegram.me','twitch.tv')
            mode='Media' if any(host==d or host.endswith('.'+d) for d in media_domains) else 'Direct file'
        return dict(id=uuid.uuid4().hex,url=url,mode=mode,folder=self.folder.text(),format='MP3' if self.format.currentText()=='MP3' else 'MP4',quality=self.quality.currentText(),connections=self.connections.value(),limit=self.limit.value(),browser=self.browser.currentText(),start_at=time.time()+self.delay.value()*60,sync_interval=self.sync.value()*60 if mode=='Direct file' else 0,name=urlparse(url).path.split('/')[-1] or urlparse(url).hostname,status='Queued',received=0,total=0,speed=0,output='',error='')

class LogoDialog(QDialog):
    def __init__(self,parent):
        super().__init__(parent); self.setWindowTitle('Video logo editor'); self.resize(520,350)
        layout=QVBoxLayout(self); hint=QLabel('Select a local video you own or are authorized to edit. Choose the logo rectangle in pixels from the top-left of the frame. Results depend on the location and background.'); hint.setWordWrap(True); layout.addWidget(hint)
        self.path=QLineEdit(); self.path.setReadOnly(True); b=QPushButton('Select video'); b.clicked.connect(self.pick); row=QHBoxLayout(); row.addWidget(self.path); row.addWidget(b); layout.addLayout(row); self.info=QLabel('No video selected'); layout.addWidget(self.info)
        form=QFormLayout(); self.coords=[]
        for label,value in [('X',10),('Y',10),('Width',100),('Height',40)]:
            sp=QSpinBox(); sp.setRange(0,10000); sp.setValue(value); self.coords.append(sp); form.addRow(label,sp)
        self.mode=QComboBox(); self.mode.addItems(['Cover logo','Black rectangle']); form.addRow('Method',self.mode); layout.addLayout(form)
        self.run=QPushButton('Export edited MP4'); self.run.clicked.connect(self.start); layout.addWidget(self.run); self.status=QLabel(''); self.status.setWordWrap(True); layout.addWidget(self.status); self.bridge=Bridge(); self.bridge.done.connect(self.finish); self.stop=threading.Event(); self.busy=False
    def pick(self):
        path,_=QFileDialog.getOpenFileName(self,'Select video','','Videos (*.mp4 *.mkv *.mov *.webm *.avi)')
        if not path:return
        self.path.setText(path)
        try:
            probe=tool('ffprobe'); res=subprocess.check_output([probe,'-v','error','-select_streams','v:0','-show_entries','stream=width,height','-of','csv=p=0',path],creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0)).decode().strip()
            w,h=map(int,res.split(',')); self.info.setText(f'Frame: {w} × {h} pixels'); self.coords[0].setMaximum(w-2); self.coords[1].setMaximum(h-2); self.coords[2].setMaximum(w); self.coords[3].setMaximum(h); self.frame=(w,h)
        except Exception:self.info.setText('Could not read frame dimensions'); self.frame=None
    def start(self):
        if not self.path.text():return
        values=[s.value() for s in self.coords]
        if getattr(self,'frame',None) and (values[0]+values[2]>=self.frame[0] or values[1]+values[3]>=self.frame[1]):
            self.status.setText('Rectangle must fit inside the video frame.');return
        output,_=QFileDialog.getSaveFileName(self,'Export video',str(Path(self.path.text()).with_name(Path(self.path.text()).stem+'-edited.mp4')),'MP4 (*.mp4)')
        if not output:return
        path=self.path.text()
        if Path(output).resolve()==Path(path).resolve(): self.status.setText('Choose a different output path.');return
        mode=self.mode.currentText(); self.busy=True; self.run.setEnabled(False); self.status.setText('Processing video…'); self.stop.clear()
        def worker():
            try:self.bridge.done.emit('',process_video(path,output,*values,mode,self.stop),'')
            except Exception as e:self.bridge.done.emit('','',str(e))
        threading.Thread(target=worker,daemon=True).start()
    def finish(self,_,output,error):
        self.busy=False; self.run.setEnabled(True); self.status.setText(error or f'Exported: {output}')
    def reject(self):
        if self.busy:self.stop.set(); self.status.setText('Cancelling…'); return
        super().reject()

class Window(QMainWindow):
    def __init__(self):
        super().__init__(); self.setWindowTitle('FetchFlow — Download Manager | Muhammad Taha'); self.resize(1280,760)
        self.jobs=[]; self.running={}; self.paused_queue=False; self.filter='All downloads'; self.bridge=Bridge(); self.bridge.progress.connect(self.update_job); self.bridge.done.connect(self.finished); self.bridge.advanced.connect(self.advanced_result); self.bridge.capture.connect(self.accept_capture)
        try:self.jobs=json.loads(STORE.read_text(encoding='utf-8'))
        except Exception:pass
        for j in self.jobs:
            if j['status'] in ('Downloading','Processing','Starting'):j['status']='Paused'
        root=QWidget(); self.setCentralWidget(root); outer=QVBoxLayout(root); outer.setContentsMargins(0,0,0,0); outer.setSpacing(0)
        bar=QFrame(); bar.setObjectName('top'); top=QHBoxLayout(bar); top.setContentsMargins(22,12,22,12); brand=QLabel('↘  FetchFlow'); brand.setObjectName('brand'); top.addWidget(brand); top.addStretch(); self.summary=QLabel(''); top.addWidget(self.summary); outer.addWidget(bar)
        body=QHBoxLayout(); body.setSpacing(0); outer.addLayout(body,1)
        sidebar=QFrame(); sidebar.setObjectName('sidebar'); sidebar.setFixedWidth(220); side=QVBoxLayout(sidebar); side.setContentsMargins(18,20,18,18)
        self.addbtn=QPushButton('＋  New download'); self.addbtn.setObjectName('primary'); self.addbtn.clicked.connect(self.add); side.addWidget(self.addbtn); side.addSpacing(20)
        self.nav=QListWidget(); self.nav.setObjectName('nav'); self.nav.addItems(['All downloads','Active','Queued','Paused','Completed','Failed','Media','Documents','Archives','Programs','Audio']); self.nav.setCurrentRow(0); self.nav.currentTextChanged.connect(self.change_filter); side.addWidget(self.nav,1)
        edit=QPushButton('Video logo editor'); edit.clicked.connect(lambda:LogoDialog(self).exec()); side.addWidget(edit); self.clip=QCheckBox('Monitor clipboard'); side.addWidget(self.clip); side.addWidget(QLabel('Developed by Muhammad Taha')); body.addWidget(sidebar)
        main=QWidget(); mid=QVBoxLayout(main); mid.setContentsMargins(24,22,24,18); body.addWidget(main,1)
        heading=QHBoxLayout(); self.title=QLabel('All downloads'); self.title.setObjectName('heading'); heading.addWidget(self.title); heading.addStretch(); heading.addWidget(QLabel('Simultaneous downloads')); self.max_active=QSpinBox(); self.max_active.setRange(1,8); self.max_active.setValue(3); heading.addWidget(self.max_active); mid.addLayout(heading)
        actions=QHBoxLayout()
        for label,fn in [('Pause',self.pause),('Resume / retry',self.resume),('Remove',self.remove),('Open file',self.open_file),('Open folder',self.open_folder)]:
            b=QPushButton(label); b.clicked.connect(fn); actions.addWidget(b)
        actions.addStretch(); self.search=QLineEdit(); self.search.setPlaceholderText('Search downloads'); self.search.textChanged.connect(self.render); actions.addWidget(self.search); mid.addLayout(actions)
        self.table=QTableWidget(0,7); self.table.setHorizontalHeaderLabels(['File / URL','Status','Size','Progress','Speed','ETA','Type']); self.table.setSelectionBehavior(QAbstractItemView.SelectRows); self.table.setEditTriggers(QAbstractItemView.NoEditTriggers); self.table.setAlternatingRowColors(True); self.table.verticalHeader().hide(); self.table.horizontalHeader().setSectionResizeMode(0,QHeaderView.Stretch); self.table.horizontalHeader().setSectionResizeMode(3,QHeaderView.Stretch); self.table.setColumnWidth(1,110); self.table.setColumnWidth(2,85); self.table.setColumnWidth(4,90); self.table.setColumnWidth(5,70); self.table.setColumnWidth(6,85); self.table.itemDoubleClicked.connect(lambda _:self.open_file()); mid.addWidget(self.table,1)
        self.details=QLabel('Select a download to view its details.'); self.details.setWordWrap(True); self.table.itemSelectionChanged.connect(self.show_details); mid.addWidget(self.details)
        self.browser_bridge=BrowserBridge(APPDIR,self.bridge_url,capture=self.capture_url)
        menu=self.menuBar().addMenu('Downloads')
        for label,fn in [('Import URLs',self.batch),('Pause all',self.pause_all),('Resume queue',self.resume_all),('Export URL list',self.export_urls),('Browser integration',self.browser_settings),('Website grabber',self.grab_site),('Check for updates',self.check_update)]:
            action=QAction(label,self); action.triggered.connect(fn); menu.addAction(action)
        self.menuBar().addMenu('Help').addAction('About FetchFlow',lambda:QMessageBox.information(self,'About FetchFlow','FetchFlow 1.2 • Developed by Muhammad Taha'))
        self.incoming=[]; self.incoming_lock=threading.Lock()
        self.browser_bridge.start()
        self.update_pending=False; QTimer.singleShot(5000,self.check_update_silent)
        self.timer=QTimer(self); self.timer.timeout.connect(self.tick); self.timer.start(700); self.last_clip=QApplication.clipboard().text(); self.render(); self.save()
    def save(self):
        tmp=STORE.with_suffix('.tmp'); tmp.write_text(json.dumps(self.jobs,indent=2),encoding='utf-8'); os.replace(tmp,STORE)
    def add(self,url=''):
        if not isinstance(url,str):url=''
        dialog=AddDialog(self,url)
        if dialog.exec():self.jobs.insert(0,dialog.job()); self.save(); self.render()
    def bridge_url(self,url):
        with self.incoming_lock:self.incoming.append(url)
    def accept_capture(self,url,request):
        with request['lock']:
            if request['cancelled']:return
            try:
                job=self.make_job(url)
                self.jobs.insert(0,job)
                self.save()
                self.render()
                request['accepted']=True
            except Exception:
                request['accepted']=False
            finally:request['done'].set()
    def capture_url(self,url):
        request={'done':threading.Event(),'lock':threading.Lock(),'accepted':False,'cancelled':False}
        self.bridge.capture.emit(url,request)
        if not request['done'].wait(8):
            with request['lock']:request['cancelled']=True
        return request['accepted']
    def make_job(self,url):
        host=urlparse(url).hostname.lower()
        media=('tiktok.com','facebook.com','fb.watch','instagram.com','youtube.com','youtu.be','vimeo.com','dailymotion.com','x.com','twitter.com','reddit.com','t.me','telegram.me','twitch.tv')
        mode='Media' if any(host==d or host.endswith('.'+d) for d in media) else 'Direct file'
        return dict(id=uuid.uuid4().hex,url=url,mode=mode,folder=str(Path.home()/'Downloads'),format='MP4',quality='Best',connections=4,limit=0,browser='None',start_at=0,name=urlparse(url).path.split('/')[-1] or host,status='Queued',received=0,total=0,speed=0,output='',error='')
    def grab_site(self):
        url,ok=QInputDialog.getText(self,'Website grabber','Website URL')
        if not ok or not valid_url(url):return
        types,ok=QInputDialog.getText(self,'File types','Comma-separated extensions',text=DEFAULT_TYPES)
        if not ok:return
        self.details.setText('Discovering website links…')
        def worker():
            try:self.bridge.advanced.emit('crawl',discover(url,types))
            except Exception as e:self.bridge.advanced.emit('error',str(e))
        threading.Thread(target=worker,daemon=True).start()
    def check_update_silent(self):
        self.check_update(True)
    def check_update(self,silent=False):
        if self.update_pending:return
        self.update_pending=True
        def worker():
            try:self.bridge.advanced.emit('silent-update' if silent else 'update',release_info())
            except Exception as e:self.bridge.advanced.emit('silent-error' if silent else 'update-error',str(e))
        threading.Thread(target=worker,daemon=True).start()
    def advanced_result(self,kind,value):
        if kind=='crawl':
            if not value:QMessageBox.information(self,'Website grabber','No matching files found.');return
            urls,ok=QInputDialog.getMultiLineText(self,'Discovered links','Review and remove unwanted links','\n'.join(value))
            if ok:self.add_urls([url.strip() for url in urls.splitlines() if valid_url(url.strip())])
        elif kind in ('update','silent-update'):
            self.update_pending=False
            if not value:
                if kind=='update':QMessageBox.information(self,'Updates','FetchFlow is up to date.')
                return
            if QMessageBox.question(self,'Update available',f'FetchFlow {value["version"]} is available. Download and install it?')!=QMessageBox.Yes:return
            self.update_pending=True
            def worker():
                try:self.bridge.advanced.emit('installer',fetch_update(value,APPDIR/'updates'))
                except Exception as e:self.bridge.advanced.emit('update-error',str(e))
            threading.Thread(target=worker,daemon=True).start()
        elif kind=='installer':
            self.update_pending=False
            if self.running:
                QMessageBox.information(self,'Update downloaded',f'Finish active transfers, then run {value}')
                return
            subprocess.Popen([value],creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            self.close()
        elif kind.endswith('error'):
            self.update_pending=False
            if kind!='silent-error':QMessageBox.warning(self,'FetchFlow',str(value))
    def browser_settings(self):
        QMessageBox.information(self,'Browser integration',f'Load the included browser-extension folder in Chrome or Edge developer mode. Open its options and enter this pairing code:\n\n{self.browser_bridge.token}\n\nKeep FetchFlow running.')
    def batch(self):
        text,ok=QInputDialog.getMultiLineText(self,'Import URLs','Paste one HTTP(S) URL per line')
        if not ok:return
        urls=list(dict.fromkeys(x.strip() for x in text.splitlines() if valid_url(x.strip())))
        self.add_urls(urls)
    def add_urls(self,urls):
        if not urls:return
        dialog=AddDialog(self,urls[0])
        if dialog.exec():
            base=dialog.job()
            for url in urls:
                job=dict(base,url=url,id=uuid.uuid4().hex,name=urlparse(url).path.split('/')[-1] or urlparse(url).hostname)
                if dialog.mode.currentText()=='Auto':job['mode']=self.make_job(url)['mode']
                if job['mode']!='Direct file':job['sync_interval']=0
                self.jobs.insert(0,job)
            self.save();self.render()
    def export_urls(self):
        path,_=QFileDialog.getSaveFileName(self,'Export URL list','FetchFlow-urls.txt','Text (*.txt)')
        if path:Path(path).write_text('\n'.join(j['url'] for j in self.jobs),encoding='utf-8')
    def pause_all(self):
        self.paused_queue=True
        for stop in self.running.values():stop.set()
        for j in self.jobs:
            if j['status']=='Queued':j['status']='Paused'
        self.save();self.render()
    def resume_all(self):
        self.paused_queue=False
        for j in self.jobs:
            if j['status']=='Paused':j.update(status='Queued',start_at=0)
        self.save();self.render()
    def change_filter(self,name):self.filter=name;self.title.setText(name);self.render()
    def selected(self):
        row=self.table.currentRow()
        if row<0:return None
        item=self.table.item(row,0)
        return next((j for j in self.jobs if j['id']==item.data(Qt.UserRole)),None)
    def render(self):
        selected=self.selected() if hasattr(self,'table') else None; sid=selected['id'] if selected else None
        self.table.setRowCount(0)
        for j in self.jobs:
            if self.filter=='Active' and j['status'] not in ('Starting','Downloading','Processing'):continue
            if self.filter=='Media' and j['mode']!='Media':continue
            categories={'Documents':{'.pdf','.docx','.txt','.xlsx','.pptx'},'Archives':{'.zip','.7z','.rar','.tar','.gz'},'Programs':{'.exe','.msi','.msix'},'Audio':{'.mp3','.wav','.m4a','.flac'}}
            if self.filter in categories:
                if Path(j['name']).suffix.lower() not in categories[self.filter]:continue
            elif self.filter not in ('All downloads','Active','Media') and j['status']!=self.filter:continue
            if self.search.text().lower() not in (j['name']+' '+j['url']).lower():continue
            row=self.table.rowCount(); self.table.insertRow(row); self.table.setRowHeight(row,48)
            total=j.get('total',0); received=j.get('received',0); speed=j.get('speed',0); eta=(total-received)/speed if total and speed else 0
            fields=[j['name'],j['status'],human(total) if total else 'Unknown','',human(speed)+'/s' if speed else '—',f'{int(eta)//60}m {int(eta)%60}s' if eta>0 else '—',j['mode']]
            for col,value in enumerate(fields):
                item=QTableWidgetItem(value)
                if col==0:item.setData(Qt.UserRole,j['id']); item.setToolTip(j['url'])
                self.table.setItem(row,col,item)
            progress=QProgressBar(); progress.setRange(0,100); progress.setValue(100 if j['status']=='Completed' else min(100,int(received*100/total)) if total else 0); progress.setFormat('%p%' if total or j['status']=='Completed' else '—'); self.table.setCellWidget(row,3,progress)
            if sid==j['id']:self.table.selectRow(row)
        self.summary.setText(f'{len(self.running)} active   •   {sum(j["status"]=="Completed" for j in self.jobs)} completed')
    def show_details(self):
        j=self.selected()
        self.details.setText(f'{j["url"]}\n{j.get("error") or j.get("output") or j["folder"]}' if j else 'Select a download to view its details.')
    def tick(self):
        with self.incoming_lock:
            url=self.incoming.pop(0) if self.incoming else None
        if url:self.add(url)
        if self.clip.isChecked():
            value=QApplication.clipboard().text().strip()
            if value!=self.last_clip:
                self.last_clip=value
                if valid_url(value):self.add(value)
        if self.paused_queue:return
        for j in self.jobs:
            if j['status']=='Completed' and j.get('sync_interval',0) and time.time()>=j.get('next_sync',float('inf')):j.update(status='Queued',start_at=0)
        for j in reversed(self.jobs):
            if len(self.running)>=self.max_active.value():break
            if j['status']=='Queued' and time.time()>=j.get('start_at',0):self.start(j)
    def start(self,j):
        stop=threading.Event(); self.running[j['id']]=stop;j.update(status='Starting',error='',speed=0); self.render()
        copy=dict(j)
        def worker():
            try:
                result=(media_download if copy['mode']=='Media' else synchronize if copy.get('sync_interval') else direct_download)(copy,stop,lambda data:self.bridge.progress.emit(copy['id'],data))
                self.bridge.done.emit(copy['id'],result,'')
            except Paused:self.bridge.done.emit(copy['id'],'','Paused')
            except Exception as e:self.bridge.done.emit(copy['id'],'',str(e))
        threading.Thread(target=worker,daemon=True).start()
    def update_job(self,id,data):
        j=next((j for j in self.jobs if j['id']==id),None)
        if j:j.update(data);self.render()
    def finished(self,id,output,error):
        self.running.pop(id,None);j=next((j for j in self.jobs if j['id']==id),None)
        if j:
            j.update(status='Completed' if output else ('Paused' if error=='Paused' else 'Failed'),output=output or (j.get('output','') if j.get('sync_interval') else ''),error='' if error=='Paused' else error,speed=0)
            if error and error!='Paused' and j.get('attempts',0)<2 and any(word in error.lower() for word in ('timeout','connection','temporarily','incomplete transfer')):
                j.update(status='Queued',attempts=j.get('attempts',0)+1,start_at=time.time()+15)
            if output and j.get('sync_interval'):j['next_sync']=time.time()+j['sync_interval']
            if output:j.update(total=Path(output).stat().st_size,received=Path(output).stat().st_size,name=Path(output).name)
            self.save();self.render()
    def pause(self):
        j=self.selected()
        if not j:return
        if j['id'] in self.running:self.running[j['id']].set()
        elif j['status']=='Queued':j['status']='Paused';self.save();self.render()
    def resume(self):
        j=self.selected()
        if j and j['status'] in ('Paused','Failed'):j.update(status='Queued',start_at=0,error='');self.save();self.render()
    def remove(self):
        j=self.selected()
        if not j:return
        if j['id'] in self.running: QMessageBox.information(self,'Pause first','Pause the download before removing it.');return
        if QMessageBox.question(self,'Remove download','Remove this queue entry? Completed files are kept.')==QMessageBox.Yes:
            work=Path(j['folder'])/('.fetchflow-'+j['id'])
            if work.is_dir():shutil.rmtree(work)
            self.jobs.remove(j);self.save();self.render()
    def open_file(self):
        j=self.selected()
        if j and j.get('output') and Path(j['output']).is_file():os.startfile(j['output'])
    def open_folder(self):
        j=self.selected()
        if j and Path(j['folder']).is_dir():os.startfile(j['folder'])
    def closeEvent(self,event):
        self.browser_bridge.close()
        for stop in self.running.values():stop.set()
        for j in self.jobs:
            if j['id'] in self.running:j['status']='Paused'
        self.save();event.accept()

STYLE='''
QWidget{font-family:Segoe UI;font-size:13px;color:#24364b;background:#f5f7fa} QMainWindow{background:#f5f7fa}
QFrame#top{background:#172b43} QFrame#top QLabel{background:transparent;color:#e6edf5} QLabel#brand{font-size:24px;font-weight:800}
QFrame#sidebar{background:#e8eef5;border-right:1px solid #d3dce7} QFrame#sidebar QLabel,QFrame#sidebar QCheckBox{background:transparent;color:#50627a}
QLabel#heading{font-size:26px;font-weight:700} QPushButton{background:white;border:1px solid #ccd6e2;border-radius:6px;padding:9px 13px;font-weight:600} QPushButton:hover{background:#e1ebf6} QPushButton:disabled{color:#a1aab6} QPushButton#primary{background:#1769d2;color:white;border:none;padding:13px} QPushButton#primary:hover{background:#1057af}
QListWidget#nav{background:transparent;border:0;outline:none} QListWidget#nav::item{padding:11px 7px;border-radius:6px;color:#40566e} QListWidget#nav::item:selected{background:#c9def7;color:#154f9a;font-weight:700}
QLineEdit,QComboBox,QSpinBox{background:white;border:1px solid #cbd5e1;border-radius:5px;padding:7px} QTableWidget{background:white;border:1px solid #dce4ee;gridline-color:#e8edf3;alternate-background-color:#f7faff;selection-background-color:#d7e8ff;selection-color:#183c68} QHeaderView::section{background:#eaf0f7;color:#40556f;font-weight:700;border:0;border-bottom:1px solid #d5dfea;padding:10px} QTableWidget::item{padding:6px} QProgressBar{border:0;border-radius:5px;background:#edf1f6;text-align:center;color:#253a51;margin:10px 6px} QProgressBar::chunk{background:#72a9ed;border-radius:5px} QDialog{background:#f5f7fa} 
'''
if __name__=='__main__':
    app=QApplication(sys.argv);app.setApplicationName('FetchFlow');app.setStyle('Fusion');app.setStyleSheet(STYLE);w=Window();w.show();sys.exit(app.exec())
