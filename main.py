"""Windows desktop entry point for DaoFa-Classroom."""
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from classroom import Classroom

VERSION = "2.2.0-dev"
ASSETS = Path(__file__).resolve().parent
HOST = "127.0.0.1"


class Server(ThreadingHTTPServer):
    def __init__(self, root, clock, port=8741):
        self.lock = threading.RLock()
        self.clock = clock
        self.store = Classroom(root)
        self.clock.DATA_DIR = self.store.folder
        self.started = False
        self.exit_job = None
        super().__init__((HOST, port), Page)
        self.url = f"http://{HOST}:{self.server_port}"

    def schedule_exit(self, seconds):
        if self.exit_job:
            self.exit_job.cancel()
        self.clock.close_request.set()
        self.exit_job = threading.Timer(seconds, self.shutdown)
        self.exit_job.daemon = True
        self.exit_job.start()

    def route(self, method, path, body):
        db = self.store
        timer = self.clock
        if method == "GET":
            if path == "/api/state":
                return db.read()
            if path == "/api/version":
                return dict(build=VERSION)
            if path == "/api/diag":
                state = db.read()
                exists = db.file.exists()
                return dict(build=VERSION, data=str(db.file), exists=exists,
                            size=db.file.stat().st_size if exists else 0,
                            students=len(state["students"]), records=len(state["records"]),
                            free_mb=shutil.disk_usage(db.root).free//1048576)
            if path == "/api/quiz":
                return db.quiz()
            if path == "/api/beat":
                return dict(ok=True, roster_changed=db.seen != db.signature())
            if path == "/api/clock":
                if not self.started:
                    timer.open_timer_window()
                    self.started = True
                return timer.clock_state()
        elif method == "POST":
            if path == "/api/state":
                db.save(json.loads(body))
            elif path == "/api/resync":
                return db.sync()
            elif path == "/api/rollback":
                return db.restore()
            elif path == "/api/export":
                return db.export()
            elif path == "/api/timer/open":
                timer.open_timer_window()
                self.started = True
            elif path == "/api/clock":
                cmd = body.decode("ascii")
                if cmd == "preview":
                    threading.Thread(target=timer.bell, daemon=True).start()
                    return timer.clock_state()
                if not re.fullmatch(r"toggle|reset|set:(30000|60000|120000|180000|300000|600000)|add:-?(10000|30000|60000)", cmd):
                    raise ValueError()
                return timer.clock_state(cmd)
            elif path in ("/api/bye", "/api/quit"):
                self.schedule_exit(6 if path == "/api/bye" else .7)
            elif path != "/api/lastpick":
                return None
            return dict(ok=True)


class Page(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, code, data, kind="application/json"):
        if not isinstance(data, bytes):
            data = json.dumps(data, allow_nan=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def serve(self):
        app = self.server
        path = self.path.partition("?")[0]
        if "http://" + self.headers.get("Host", "") != app.url:
            return self.reply(403, {})
        if self.command == "POST" and self.headers.get("Origin") != app.url:
            return self.reply(403, {})
        if self.headers.get("Sec-Fetch-Site") not in (None, "same-origin", "none"):
            return self.reply(403, {})
        try:
            self.connection.settimeout(10)
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 <= size <= 16777216:
                return self.reply(413, {})
            body = self.rfile.read(size)
            with app.lock:
                if path in ("/", "/index.html") and self.command == "GET":
                    if app.exit_job:
                        app.exit_job.cancel()
                        app.exit_job = None
                    return self.reply(200, (ASSETS/"index.html").read_bytes(), "text/html")
                result = app.route(self.command, path, body)
            self.reply(404 if result is None else 200, result or {})
        except Exception:
            self.reply(500, dict(err="操作失败，请检查表格格式、文件权限和可用空间。"))

    do_GET = do_POST = serve


def main():
    import timer
    home = Path(sys.executable).parent if getattr(sys, "frozen", False) else ASSETS
    try:
        app = Server(home, timer)
    except OSError:
        import ctypes
        ctypes.windll.user32.MessageBoxW(0, "请检查目录写入权限，或关闭已运行的课堂程序。", "道法课堂", 0)
        return
    with app:
        if "--no-browser" not in sys.argv:
            for folder in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA"):
                if not os.getenv(folder):
                    continue
                edge = Path(os.environ[folder])/"Microsoft/Edge/Application/msedge.exe"
                if edge.is_file():
                    subprocess.Popen([str(edge), "--app="+app.url])
                    break
            else:
                webbrowser.open(app.url)
        app.serve_forever()


if __name__ == "__main__":
    main()
