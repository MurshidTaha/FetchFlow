import os,tempfile
from pathlib import Path
from unittest.mock import patch
os.environ['QT_QPA_PLATFORM']='offscreen'
from PySide6.QtWidgets import QApplication,QMessageBox
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
import app
qt=QApplication([])
with tempfile.TemporaryDirectory() as directory:
    root=Path(directory)
    with patch.object(app,'APPDIR',root),patch.object(app,'STORE',root/'queue.json'):
        w=app.Window();w.timer.stop()
        w.settings.update(folder=str(root),quick_add=True)
        w.add('https://example.test/example.zip')
        w.add('https://example.test/second.zip')
        assert len(w.jobs)==2 and w.jobs[0]['folder']==str(root)
        for j in w.jobs:
            f=root/j['name'];f.write_bytes(b'test');j.update(output=str(f),status='Completed')
        w.render();w.table.selectAll();w.render()
        assert len(w.selected_jobs())==2
        w.copy_links();assert 'example.zip' in qt.clipboard().text()
        w.show(); w.activateWindow(); w.table.setFocus(); qt.processEvents()
        with patch.object(QMessageBox,'question',return_value=QMessageBox.No):
            QTest.keyClick(w.table,Qt.Key_Delete);qt.processEvents()
        assert len(w.jobs)==2
        with patch.object(QMessageBox,'question',return_value=QMessageBox.Yes):
            QTest.keyClick(w.table,Qt.Key_Delete);qt.processEvents()
        assert not w.jobs and not (root/'example.zip').exists() and not (root/'second.zip').exists()
        w.close()
print('Default destination, bulk selection, copied URLs and physical deletion passed')
