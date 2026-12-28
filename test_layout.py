import os,tempfile
from pathlib import Path
from unittest.mock import patch
os.environ["QT_QPA_PLATFORM"]="offscreen"
from PySide6.QtWidgets import QApplication
import app
qt=QApplication([])
with tempfile.TemporaryDirectory() as folder:
    root=Path(folder)
    with patch.object(app,"APPDIR",root),patch.object(app,"STORE",root/"queue.json"):
        w=app.Window();w.show();qt.processEvents()
        original=w.size()
        job=w.make_job("https://example.test/"+("x"*10000))
        job.update(status="Failed",error="Failed: "+("very long error "*2000))
        w.jobs.append(job);w.render();w.table.selectRow(0);w.show_details();qt.processEvents()
        assert w.size()==original,(w.size(),original)
        assert w.details.verticalScrollBar().maximum()>0
        assert w.details.height()==100
        w.close()
print("Long error layout regression passed")
