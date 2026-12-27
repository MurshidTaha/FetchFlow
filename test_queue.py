import os
import tempfile
import time
import threading
from scheduler import DEFAULT
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ["QT_QPA_PLATFORM"]="offscreen"
from PySide6.QtWidgets import QApplication
import app

class QueueTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.qt=QApplication.instance() or QApplication([])
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.root=Path(self.temp.name)
        self.store=patch.object(app,"STORE",self.root/"queue.json")
        self.directory=patch.object(app,"APPDIR",self.root)
        self.store.start()
        self.directory.start()
        self.window=app.Window()
        self.window.timer.stop()
    def tearDown(self):
        self.window.close()
        self.store.stop()
        self.directory.stop()
        self.temp.cleanup()
    def add_job(self, **overrides):
        job=dict(id="test",url="https://example.com/file.pdf",mode="Direct file",name="file.pdf",status="Queued",folder=str(self.root),start_at=time.time()+60,received=0,total=0,speed=0,output="",error="")
        job.update(overrides)
        self.window.jobs.append(job)
        self.window.render()
        return job
    def test_schedule_and_queue_controls(self):
        job=self.add_job()
        with patch.object(self.window,"start") as start:
            self.window.tick()
            start.assert_not_called()
            self.window.pause_all()
            self.assertEqual(job["status"],"Paused")
            self.window.resume_all()
            self.window.tick()
            start.assert_called_once_with(job)
    def test_persistence_and_category(self):
        self.add_job()
        self.window.change_filter("Documents")
        self.assertEqual(self.window.table.rowCount(),1)
        self.window.change_filter("Archives")
        self.assertEqual(self.window.table.rowCount(),0)
        self.window.save()
        self.assertIn("file.pdf",app.STORE.read_text())
    def test_independent_queue_priority_and_limit(self):
        self.window.queues["High"]=dict(DEFAULT,priority=5,parallel=1)
        self.window.queues["Low"]=dict(DEFAULT,priority=-2)
        high=self.add_job(id="high",queue="High",start_at=0)
        low=self.add_job(id="low",queue="Low",start_at=0)
        with patch.object(self.window,"start") as start:
            self.window.tick()
            self.assertEqual([call.args[0]["id"] for call in start.call_args_list],["high","low"])
        self.window.running["high"]=threading.Event()
        high["status"]="Downloading"
        self.add_job(id="high-next",queue="High",start_at=0)
        with patch.object(self.window,"start") as start:
            self.window.tick()
            start.assert_called_once_with(low)
        self.window.queues["High"]["enabled"]=False
        with patch.object(self.window,"start"):
            self.window.tick()
        self.assertTrue(self.window.running["high"].is_set())
        self.window.finished("high","","Paused")
        self.assertEqual(high["status"],"Queued")
    def test_transient_retry(self):
        job=self.add_job(status="Starting")
        self.window.finished("test","","Connection reset")
        self.assertEqual(job["status"],"Queued")
        self.assertEqual(job["attempts"],1)
        self.assertGreater(job["start_at"],time.time())

if __name__=="__main__":
    unittest.main()
