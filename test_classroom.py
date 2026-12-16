import tempfile
import unittest
import json
import subprocess
import time
from pathlib import Path
from urllib.request import Request, urlopen

from openpyxl import Workbook, load_workbook
from classroom import Classroom


def sheet(path, rows):
    book = Workbook()
    for row in rows:
        book.active.append(row)
    book.save(path)


class Tests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.db = Classroom(self.home)
        self.file = self.home / "学生名单.xlsx"
        self.rows = [["班级", "姓名", "积分"], ["A", "Demo", 3]]
        sheet(self.file, self.rows)

    def test_roster(self):
        self.db.sync()
        s = self.db.read()
        s["students"][0]["pts"] = 7
        self.db.save(s)
        sheet(self.file, [self.rows[0], ["B", "Test", 0]])
        self.db.sync()
        self.assertEqual([i["pts"] for i in self.db.read()["students"]], [7, 0])
        self.assertTrue(self.db.restore()["ok"])
        self.assertEqual(self.db.read(), s)

    def test_bad_save(self):
        self.db.sync()
        before = self.db.file.read_bytes()
        with self.assertRaises(ValueError):
            self.db.save({})
        self.assertEqual(self.db.file.read_bytes(), before)

    def test_export(self):
        self.db.sync()
        path = self.home / "导出" / self.db.export()["file"]
        self.assertEqual(load_workbook(path).active["C2"].value, 3)

    def test_quiz(self):
        sheet(self.home/"题库.xlsx", [["题目", "答案", "所属课"], ["Q", "A", "Unit"]])
        self.assertEqual(self.db.quiz()["items"][0]["a"], "A")


def desktop_smoke():
    """Exercise a freshly built copy with temporary synthetic data only."""
    import shutil
    import socket
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)/"demo"
        shutil.copytree("dist/DaoFaClassroom", root)
        sheet(root/"学生名单.xlsx", [["班级", "姓名"], ["A", "Demo"]])
        url = "http://127.0.0.1:8741"
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 8741))
        process = subprocess.Popen([root/"DaoFaClassroom.exe", "--no-browser"], cwd=root)
        def api(name, payload=None):
            req = Request(url+"/api/"+name, payload, {"Origin": url})
            with urlopen(req, timeout=5) as reply:
                return json.load(reply)
        try:
            for _ in range(60):
                if process.poll() is not None:
                    raise RuntimeError("Startup failed")
                try:
                    info = api("diag")
                    break
                except OSError:
                    time.sleep(.3)
            else:
                raise TimeoutError()
            assert Path(info["data"]) == root/"data/store.json"
            assert api("resync", b"")["sync"]["added"] == 1
            state = api("state")
            state["pickLog"] = {"A": [state["students"][0]["id"]]}
            assert api("state", json.dumps(state).encode())["ok"]
            assert api("state") == state
            assert api("clock")["phase"] == "ready"
            assert api("clock", b"set:120000")["ms"] == 120000
            assert api("clock", b"toggle")["phase"] == "running"
            time.sleep(1)
            assert api("clock", b"toggle")["ms"] < 120000
            assert api("export", b"")["ok"]
            api("quit", b"")
            assert process.wait(timeout=6) == 0
            print("Desktop smoke OK")
        finally:
            if process.poll() is None:
                process.terminate()
                process.wait()
