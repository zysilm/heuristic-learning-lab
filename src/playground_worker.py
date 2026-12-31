"""Serve one WSGI request without importing a project's code into the dashboard."""

import runpy
import sys
from pathlib import Path
from wsgiref.handlers import BaseCGIHandler


def main():
    script, method, path, query, content_type, length = sys.argv[1:]
    if sys.platform != "win32":
        import resource
        resource.setrlimit(resource.RLIMIT_FSIZE, (64 * 1024**2, 64 * 1024**2))
    env = {
        "REQUEST_METHOD": method,
        "SCRIPT_NAME": "",
        "PATH_INFO": path.encode().decode("latin-1"),
        "QUERY_STRING": query,
        "CONTENT_TYPE": content_type,
        "CONTENT_LENGTH": length,
        "SERVER_NAME": "localhost",
        "SERVER_PORT": "80",
        "SERVER_PROTOCOL": "HTTP/1.1",
    }
    output = sys.stdout.buffer
    sys.stdout = sys.stderr
    sys.path[:0] = [str(Path(script).parent), str(Path.cwd())]
    application = runpy.run_path(script)["application"]
    handler = BaseCGIHandler(
        sys.stdin.buffer, output, sys.stderr, env, multithread=False, multiprocess=True
    )
    handler.run(application)


if __name__ == "__main__":
    main()
