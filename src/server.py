import json
import os
import re
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from . import inspector, media, playgrounds
from . import runtime as lab


class DashboardServer(ThreadingHTTPServer):
    # Windows permits two live listeners to bind the same port with SO_REUSEADDR.
    allow_reuse_address = os.name != "nt"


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

    def send_video(self, video):
        size = os.fstat(video.fileno()).st_size
        start, end = 0, size - 1
        byte_range = re.fullmatch(r"bytes=(\d+)-(\d*)", self.headers.get("Range", ""))
        if byte_range:
            start = int(byte_range[1])
            end = min(end, int(byte_range[2] or end))
            if start > end:
                return self.send_error(416)
        self.send_response(206 if byte_range else 200)
        if byte_range:
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.send_header("Content-Type", "video/mp4")
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Cache-Control", "no-cache")
        remaining = end - start + 1
        self.send_header("Content-Length", str(remaining))
        self.end_headers()
        video.seek(start)
        while remaining:
            chunk = video.read(min(remaining, 256 * 1024))
            if not chunk:
                break
            self.wfile.write(chunk)
            remaining -= len(chunk)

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
            sessions = lab.listing()
            for item in sessions:
                item["videos"] = media.listing(
                    lab.DATA / "sessions" / item["project"] / item["id"]
                )
            snapshot = json.dumps(
                {
                    "projects": lab.projects(),
                    "sessions": sessions,
                    "parallel": True,
                    "interfaceOptions": True,
                },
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

    def log_request(self, code="-", size="-"):
        # Playground URLs include a private per-view capability.
        if not getattr(self, "path", "").startswith("/playground/"):
            super().log_request(code, size)

    def playground(self, target):
        match = re.fullmatch(r"/playground/([a-zA-Z0-9_-]{32})/(.*)", target.path)
        if (
            not self.local()
            or not match
            or self.headers.get("Origin") not in (None, "null")
        ):
            return self.send_error(403)
        if self.command == "POST" and self.headers.get("Origin") != "null":
            return self.send_error(403)
        token, path = match.groups()
        try:
            if self.command == "OPTIONS":
                code, mime, body = 204, "text/plain", b""
            else:
                size = int(self.headers.get("Content-Length", 0))
                if not 0 <= size <= playgrounds.MAX_BODY:
                    raise ValueError("Invalid request size")
                code, mime, body = playgrounds.request(
                    token,
                    self.command,
                    path,
                    target.query,
                    self.headers.get("Content-Type", ""),
                    self.rfile.read(size),
                )
        except (ValueError, OSError) as exc:
            code = 404 if isinstance(exc, FileNotFoundError) else 400
            mime = "application/json"
            body = json.dumps(
                {
                    "error": "Playground request failed. Check the selection or reopen the playground."
                }
            ).encode()
        # The opaque iframe can only make requests to its own unguessable prefix.
        prefix = f"http://{self.headers['Host']}/playground/{token}/"
        self.send_response(code)
        self.send_header(
            "Content-Security-Policy",
            "sandbox allow-scripts; default-src 'none'; base-uri 'none'; form-action 'none'; "
            f"frame-ancestors 'self'; connect-src {prefix}; script-src 'unsafe-inline' {prefix}; "
            f"style-src 'unsafe-inline' {prefix}; img-src data: blob: {prefix}; "
            f"font-src {prefix}; media-src blob: {prefix}",
        )
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Access-Control-Allow-Origin", "null")
        self.send_header("Access-Control-Allow-Methods", "GET, POST")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, X-HL-Action")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self):
        return self.playground(urlsplit(self.path))

    def do_GET(self):
        if not self.local():
            return self.send_error(403)
        target = urlsplit(self.path)
        path = target.path
        src = Path(__file__).parent
        try:
            if path.startswith("/playground/"):
                return self.playground(target)
            if m := re.fullmatch(r"/api/playground/([a-zA-Z0-9_-]+)", path):
                try:
                    return self.reply(playgrounds.choices(m[1]))
                except ValueError as exc:
                    return self.reply({"error": str(exc)}, 400)
            if path == "/":
                return self.reply((src / "index.html").read_bytes())
            if path in ("/app.js", "/app.css"):
                return self.reply(
                    (src / "dist" / path[1:]).read_bytes(),
                    mime="text/javascript" if path.endswith(".js") else "text/css",
                )
            if m := re.fullmatch(r"/api/report/([a-zA-Z0-9_-]+)", path):
                from . import analyst

                return self.reply(analyst.read(m[1]))
            if m := re.fullmatch(
                r"/api/media/([a-zA-Z0-9_-]+)(?:/([0-9a-f]{24})[.]mp4)?", path
            ):
                d = lab.folder(m[1])
                if not m[2]:
                    return self.reply(media.listing(d))
                with media.open_video(d, m[2]) as video:
                    return self.send_video(video)
            if match := re.fullmatch(
                r"/api/artifacts/([a-zA-Z0-9_-]+)/(\d+)([.]zip)?", path
            ):
                import shutil

                from . import artifacts

                archive = artifacts.archive_path(match[1], int(match[2]))
                if match[3]:
                    with archive.open("rb") as stream:
                        self.send_response(200)
                        self.send_header("Content-Type", "application/zip")
                        self.send_header(
                            "Content-Disposition",
                            f'attachment; filename="{match[1]}-round-{match[2]}.zip"',
                        )
                        self.send_header(
                            "Content-Length", str(os.fstat(stream.fileno()).st_size)
                        )
                        self.end_headers()
                        shutil.copyfileobj(stream, self.wfile)
                    return
                idx = parse_qs(target.query).get("file")
                return self.reply(
                    artifacts.preview(archive, int(idx[0]) if idx else None)
                )
            if path == "/api/models":
                try:
                    return self.reply(lab.models())
                except ValueError as exc:
                    return self.reply({"error": str(exc)}, 503)
            if path == "/api/projects":
                return self.reply(lab.projects())
            if path == "/api/sessions":
                return self.reply(lab.listing())
            if path == "/api/stream":
                return self.stream()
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
        if self.path.startswith("/playground/"):
            return self.playground(urlsplit(self.path))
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
            if self.path == "/api/playground":
                if o.get("trust") != "confirmed":
                    raise ValueError("Confirm that you trust this project")
                return self.reply(playgrounds.launch(o["id"], o["turn"]))
            if self.path == "/api/playground/close":
                playgrounds.close(o["token"])
                return self.reply({})
            if self.path == "/api/create":
                if o.get("template") != "codex":
                    raise ValueError("Use Codex to create a project.")
                return self.reply(lab.create(o))
            settings = {"model": o.get("model", ""), "effort": o.get("effort", "")}
            if self.path == "/api/start":
                return self.reply(
                    lab.start(
                        o["project"], o.get("name", ""), o.get("note", ""), **settings
                    )
                )
            if self.path == "/api/resume":
                return self.reply(lab.resume(o["id"], o.get("note", ""), **settings))
            if self.path == "/api/rename":
                return self.reply(lab.edit(o["id"], name=o["name"]))
            if self.path in ("/api/archive", "/api/restore"):
                return self.reply(
                    lab.edit(o["id"], archived=self.path == "/api/archive")
                )
            if self.path == "/api/turn":
                if "page" in o:
                    from . import history

                    return self.reply(
                        history.page(
                            o["id"], int(o["turn"]), int(o["page"]), o.get("order", "newest")
                        )
                    )
                return self.reply(lab.history(o["id"], int(o["turn"])))
            if self.path == "/api/stop":
                lab.stop(o["id"])
                return self.reply({})
            self.send_error(404)
        except (ValueError, OSError, KeyError) as e:
            self.reply({"error": str(e)}, 400)


def serve(port=8765, *, browser=False):
    with DashboardServer(("127.0.0.1", port), Handler) as server:
        lab.recover()
        lab.index()
        url = f"http://127.0.0.1:{server.server_port}/"
        print(f"HL Lab  {url}", flush=True)
        print(f"Workspace  {lab.HOME}  ·  Ctrl+C to stop", flush=True)
        if browser:
            import webbrowser
            import threading
            threading.Thread(target=webbrowser.open, args=(url,), daemon=True).start()
        try:
            server.serve_forever()
        finally:
            lab.stop()
            playgrounds.shutdown()
