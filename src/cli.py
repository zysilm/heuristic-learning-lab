"""Command-line entry point for the packaged app and source checkout."""

import argparse
import errno
import shutil
import subprocess
import sys
import tomllib

from . import runtime
from .prepare import prepare, setup_arguments


def main():
    parser = argparse.ArgumentParser(
        prog="hl", description="Open the local HL Lab dashboard."
    )
    version = tomllib.loads(
        (runtime.ROOT / "pyproject.toml").read_text(encoding="utf-8")
    )["project"]["version"]
    parser.add_argument("--version", action="version", version=f"HL Lab {version}")
    parser.add_argument(
        "--no-browser",
        action="store_true",
        help="Print the URL without opening a browser",
    )
    parser.add_argument(
        "--port", type=int, default=8765, help="Local port (default 8765)"
    )
    commands = parser.add_subparsers(dest="command")
    export = commands.add_parser("pack", help="Export a stopped session to sessions/<project>/")
    export.add_argument("session")
    export.add_argument("--force", action="store_true", help="Replace a previous export")
    setup = commands.add_parser(
        "setup", help="Prepare built-in projects"
    )
    setup_arguments(setup)
    args = parser.parse_args()
    if not 0 <= args.port <= 65535:
        parser.error("Choose a port from 0 to 65535.")
    try:
        if args.command == "pack":
            from .session_pack import pack

            session = runtime.folder(args.session)
            archive = runtime.HOME / "sessions" / session.parent.name / (session.name + ".zip")
            if archive.exists() and not args.force:
                parser.error(f"{archive} exists. Use --force to replace it.")
            print(pack(session, archive))
            return
        if args.command == "setup":
            if not args.group:
                setup.print_help()
                return
            prepare(args.group)
            print(f"Projects: {runtime.PROJECTS}")
            for tool, purpose in (("codex", "research"), ("ffmpeg", "video replay")):
                if not shutil.which(tool):
                    print(f"Install {tool} for {purpose}.", file=sys.stderr)
            print("Ready. Run hl to open the dashboard.")
            return
        if runtime.INSTALLED and not runtime.projects():
            parser.error(
                "Run 'hl setup' to list environment groups."
            )
        from .server import serve

        serve(args.port, browser=not args.no_browser)
    except KeyboardInterrupt:
        return
    except OSError as exc:
        if exc.errno == errno.EADDRINUSE:
            parser.error(
                f"Port {args.port} is busy. Check http://127.0.0.1:{args.port}/ or choose another port with --port."
            )
        parser.error(str(exc))
    except (ValueError, RuntimeError, subprocess.CalledProcessError) as exc:
        parser.error(str(exc))
