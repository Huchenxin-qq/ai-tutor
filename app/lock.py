"""跨进程文件锁。

Windows 用 msvcrt，其他平台用 fcntl；同一进程内再加线程锁，
保证「两人同时打卡」和「多线程写」都不会丢数据。
"""

from __future__ import annotations

import os
import threading
import time
from contextlib import contextmanager

if os.name == "nt":  # pragma: no cover - 平台分支
    import msvcrt
else:  # pragma: no cover - 平台分支
    import fcntl

_THREAD_LOCKS: dict[str, threading.RLock] = {}
_GUARD = threading.Lock()


def _thread_lock(path: str) -> threading.RLock:
    with _GUARD:
        return _THREAD_LOCKS.setdefault(os.path.abspath(path), threading.RLock())


def _open_lock_file(path: str):
    fd = os.open(path, os.O_RDWR | os.O_CREAT, 0o644)
    if os.name == "nt" and os.fstat(fd).st_size == 0:
        os.write(fd, b"\0")
        os.lseek(fd, 0, os.SEEK_SET)
    return fd


def _try_lock(fd) -> bool:
    try:
        if os.name == "nt":
            msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
        else:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return True
    except OSError:
        return False


def _unlock(fd) -> None:
    try:
        if os.name == "nt":
            os.lseek(fd, 0, os.SEEK_SET)
            msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
        else:
            fcntl.flock(fd, fcntl.LOCK_UN)
    except OSError:
        pass


@contextmanager
def file_lock(path: str, timeout: float = 10.0):
    """阻塞获取锁；超时抛 TimeoutError，而不是静默丢写。"""
    lock = _thread_lock(path)
    acquired = lock.acquire(timeout=timeout)
    if not acquired:
        raise TimeoutError(f"等待写锁超时：{path}")
    fd = None
    try:
        fd = _open_lock_file(path)
        deadline = time.monotonic() + timeout
        while not _try_lock(fd):
            if time.monotonic() >= deadline:
                raise TimeoutError(f"等待文件锁超时：{path}")
            time.sleep(0.05)
        yield
    finally:
        if fd is not None:
            _unlock(fd)
            os.close(fd)
        lock.release()
