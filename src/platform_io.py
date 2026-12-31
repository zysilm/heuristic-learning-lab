"""Filesystem and child-process operations with platform-specific implementations."""

import os
import signal
import stat
import subprocess
from pathlib import Path


def invalid_link(path):
    return path.is_symlink() or (os.name == "nt" and path.is_junction())


def open_regular(path, flags=os.O_RDONLY):
    if os.name != "nt":
        return os.open(path, flags | os.O_NOFOLLOW | os.O_NONBLOCK)
    path = Path(path).absolute()
    if path.resolve(strict=True) != path or invalid_link(path):
        raise ValueError("Linked file")
    before = path.lstat()
    if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1:
        raise ValueError("Expected a regular file")
    fd = os.open(path, flags | os.O_BINARY)
    try:
        if (
            not os.path.samestat(before, os.fstat(fd))
            or path.resolve(strict=True) != path
        ):
            raise ValueError("File changed during open")
        return fd
    except BaseException:
        os.close(fd)
        raise


def stop_group(proc, *, interrupt=False):
    if os.name == "nt":
        if proc.poll() is not None:
            return
        subprocess.run(
            ["taskkill.exe", "/T", "/F", "/PID", str(proc.pid)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        if proc.poll() is None:
            proc.kill()
    else:
        os.killpg(proc.pid, signal.SIGINT if interrupt else signal.SIGKILL)


def process_exists(pid):
    if os.name == "nt":
        # os.kill(pid, 0) terminates the process on Windows.
        import ctypes
        from ctypes import wintypes

        api = ctypes.WinDLL("kernel32", use_last_error=True)
        api.OpenProcess.restype = wintypes.HANDLE
        handle = api.OpenProcess(
            0x1000, False, pid
        )  # PROCESS_QUERY_LIMITED_INFORMATION
        if handle:
            api.CloseHandle(wintypes.HANDLE(handle))
            return True
        return ctypes.get_last_error() != 87  # ERROR_INVALID_PARAMETER
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    return True
