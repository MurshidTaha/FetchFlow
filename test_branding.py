import os,tempfile
from pathlib import Path
from unittest.mock import patch
os.environ["QT_QPA_PLATFORM"]="offscreen"
from PySide6.QtWidgets import QApplication,QSplashScreen
from PySide6.QtGui import QPixmap,QIcon
import app
qt=QApplication([])
qt.setStyle("Fusion");qt.setStyleSheet(app.STYLE)
assert not QIcon(str(app.ASSETS/"fetchflow.ico")).isNull()
splash=QSplashScreen(QPixmap(str(app.ASSETS/"splash.png")))
assert splash.pixmap().width()==660
with tempfile.TemporaryDirectory() as directory:
    root=Path(directory)
    with patch.object(app,"APPDIR",root),patch.object(app,"STORE",root/"queue.json"):
        w=app.Window();w.show();qt.processEvents()
        assert not w.windowIcon().isNull()
        assert "Muhammad Taha" in w.windowTitle()
        assert w.grab().save("branding-preview.png")
        w.close()
print("Branding assets and desktop render passed")
