from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import re, threading
from urllib.parse import urlsplit
from . import folder, history, info, dump, np, Path

lock = threading.Lock()


def movie(i, seed):
    from projects.hand.visualization.video import video

    src = folder(i) / f"{seed}.npz"
    if not src.is_file():
        raise FileNotFoundError("no trace")
    dest = src.with_suffix(".mp4")
    with lock:
        if not dest.exists():
            tmp = src.with_suffix(".tmp.mp4")
            tmp.unlink(missing_ok=True)
            video(src, tmp)
            tmp.replace(dest)
    return dest


def trace(i, seed):
    with np.load(folder(i) / f"{seed}.npz") as f:
        n = len(f["time"])
        return dict(
            time=f["time"],
            q=f["q"],
            target=f["target"][np.minimum(np.arange(n) // 4, len(f["target"]) - 1)],
        )


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.headers.get("Host", "").split(":")[0] not in ("localhost", "127.0.0.1"):
            return self.send_error(403)
        path = urlsplit(self.path).path
        try:
            if path == "/live.js":
                return self.reply(
                    Path(__file__).with_name("live.js").read_bytes(), "text/javascript"
                )
            if path == "/":
                return self.reply(
                    Path(__file__).with_name("index.html").read_bytes(),
                    "text/html; charset=utf-8",
                )
            if path == "/api/sessions":
                from src.runtime import listing

                data = [s for s in listing() if s.get("project") == "hand"]
            elif path == "/api/runs":
                data = history()
            elif match := re.fullmatch(r"/api/runs/(\d+)", path):
                data = info(int(match[1]), True)
            elif match := re.fullmatch(r"/api/(trace|video)/(\d+)/(\d+)", path):
                i, seed = int(match[2]), int(match[3])
                if match[1] == "video":
                    return self.reply(movie(i, seed).read_bytes(), "video/mp4")
                data = trace(i, seed)
            else:
                return self.send_error(404)
            self.reply(dump(data).encode(), "application/json")
        except (ValueError, FileNotFoundError, KeyError):
            self.send_error(404)
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception:
            self.send_error(500)
            raise

    def reply(self, body, mime):
        n = len(body)
        partial = mime == "video/mp4" and re.fullmatch(
            r"bytes=(\d+)-(\d*)", self.headers.get("Range", "")
        )
        if partial:
            a, b = int(partial[1]), min(int(partial[2] or n - 1), n - 1)
            if a > b:
                return self.send_error(416)
            self.send_response(206)
            self.send_header("Content-Range", f"bytes {a}-{b}/{n}")
            body = body[a : b + 1]
        else:
            self.send_response(200)
        self.send_header("Content-Type", mime)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def serve(port):
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print(f"http://127.0.0.1:{port}", flush=True)
    server.serve_forever()
