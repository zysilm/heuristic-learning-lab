import json
import re
import time
from urllib.parse import urlsplit, parse_qs
from projects.hand.evaluation import web as hand
from . import inspector
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from . import runtime as lab


class Handler(BaseHTTPRequestHandler):
    def reply(self, obj, code=200, mime=None):
        html = isinstance(obj, bytes)
        content = obj if html else json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header(
            "Content-Type",
            (mime or ("text/html" if html else "application/json")) + "; charset=utf-8",
        )
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Frame-Options", "DENY")
        self.end_headers()
        self.wfile.write(content)

    def local(self):
        port = self.server.server_port
        return self.headers.get("Host") in (f"127.0.0.1:{port}", f"localhost:{port}")

    def stream(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Accel-Buffering", "no")
        self.end_headers()
        previous = None
        heartbeat = 0
        while True:
            snapshot = json.dumps(
                dict(
                    projects=lab.projects(), sessions=lab.listing(), runs=hand.history()
                ),
                ensure_ascii=False,
            )
            if snapshot != previous:
                self.wfile.write(("data: " + snapshot + "\n\n").encode())
                previous = snapshot
            elif time.monotonic() > heartbeat:
                self.wfile.write(b": alive\n\n")
            else:
                time.sleep(1)
                continue
            self.wfile.flush()
            heartbeat = time.monotonic() + 12
            time.sleep(1)

    def do_GET(self):
        if not self.local():
            return self.send_error(403)
        target = urlsplit(self.path)
        path = target.path
        src = Path(__file__).parent
        try:
            if path == "/":
                return self.reply((src / "index.html").read_bytes())
            if path in ("/app.js", "/app.css"):
                return self.reply(
                    (src / "dist" / path[1:]).read_bytes(),
                    mime="text/javascript" if path.endswith(".js") else "text/css",
                )
            if path == "/hand":
                self.send_response(302)
                self.send_header("Location", "http://127.0.0.1:8766/")
                self.end_headers()
                return
            if m := re.fullmatch(r"/api/report/([a-zA-Z0-9_-]+)", path):
                from . import analyst

                return self.reply(analyst.read(m[1]))
            if m := re.fullmatch(
                r"/api/preview/([a-zA-Z0-9_-]+)/(\d{1,8})(?:/(\d{13}-[a-f0-9]{16})[.]mp4)?",
                path,
            ):
                from projects.hand.evaluation import preview

                d = lab.folder(m[1])
                n = int(m[2])
                if m[3]:
                    return self.reply(
                        (lab.turn_dir(d, n) / "clips" / (m[3] + ".mp4")).read_bytes(),
                        mime="video/mp4",
                    )
                turns = (
                    lab.metadata(d)["turns"] if (d / "session.json").exists() else []
                )
                if not 1 <= n <= max(1, len(turns)):
                    raise ValueError("轮次无效")
                live = bool(
                    turns
                    and n == len(turns)
                    and turns[-1]["status"] in ("running", "pausing")
                )
                return self.reply(preview.latest(d, n, live))
            if path == "/api/projects":
                return self.reply(lab.projects())
            if path == "/api/sessions":
                return self.reply(lab.listing())
            if path == "/api/stream":
                return self.stream()
            if path == "/api/runs":
                return self.reply(hand.history())
            if m := re.fullmatch(r"/api/runs/([0-9]{1,16})", path):
                return self.reply(hand.info(int(m[1]), True))
            if m := re.fullmatch(
                r"/api/(video|trace)/([0-9]{1,16})/([0-9]{1,19})", path
            ):
                i, seed = int(m[2]), int(m[3])
                if m[1] == "video":
                    return hand.Handler.reply(
                        self, hand.movie(i, seed).read_bytes(), "video/mp4"
                    )
                return self.reply(
                    hand.dump(hand.trace(i, seed)).encode(), mime="application/json"
                )
            if m := re.fullmatch(r"/api/files/([^/]+)", path):
                return self.reply(inspector.files(m[1]))
            if m := re.fullmatch(r"/api/file/([^/]+)", path):
                return self.reply(
                    inspector.preview(m[1], parse_qs(target.query)["path"][0])
                )
            self.send_error(404)
        except (BrokenPipeError, ConnectionResetError):
            return
        except (ValueError, KeyError, OSError):
            self.reply({"error": "文件或记录不可用"}, 404)

    def do_POST(self):
        if (
            not self.local()
            or self.headers.get("Origin") != "http://" + self.headers["Host"]
            or self.headers.get("X-HL-Action") != "project"
        ):
            return self.send_error(403)
        try:
            n = int(self.headers.get("Content-Length", 0))
            if not 0 < n <= 32768:
                raise ValueError("请求长度无效")
            o = json.loads(self.rfile.read(n))
            if not isinstance(o, dict) or not all(
                isinstance(v, str) for v in o.values()
            ):
                raise ValueError("请求格式无效")
            if self.path == "/api/report":
                from . import analyst

                sid = o["id"]
                if not re.fullmatch(r"[a-zA-Z0-9_-]+", sid):
                    raise ValueError("会话无效")
                analyst.start(sid)
                return self.reply(analyst.read(sid))
            if self.path == "/api/create":
                return self.reply(lab.create(o))
            if self.path == "/api/start":
                return self.reply(
                    lab.start(o["project"], o.get("name", ""), o.get("note", ""))
                )
            if self.path == "/api/resume":
                return self.reply(lab.resume(o["id"], o.get("note", "")))
            if self.path == "/api/rename":
                return self.reply(lab.edit(o["id"], name=o["name"]))
            if self.path in ("/api/archive", "/api/restore"):
                return self.reply(
                    lab.edit(o["id"], archived=self.path == "/api/archive")
                )
            if self.path == "/api/turn":
                return self.reply(lab.history(o["id"], int(o["turn"])))
            if self.path == "/api/stop":
                lab.stop(o["id"])
                return self.reply({})
            self.send_error(404)
        except (ValueError, OSError, KeyError) as e:
            self.reply(dict(error=str(e)), 400)


def serve():
    with ThreadingHTTPServer(("127.0.0.1", 8765), Handler) as server:
        lab.recover()
        lab.index()
        print("HL Lab http://127.0.0.1:8765", flush=True)
        try:
            server.serve_forever()
        finally:
            lab.stop()
