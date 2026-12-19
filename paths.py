"""运行期路径与浏览器启动（源码运行 / PyInstaller 打包两种模式共用）。

- resource_path(relative): 只读资源（web/、skills/、data/seed、data/taxonomy.json）。
  打包后资源被解包到 sys._MEIPASS；源码运行时就是本文件所在的项目根。
- data_dir(): 可写的运行数据目录（profile / plan / experiences / tutors / role_memory ...）。
  打包后是 exe 同目录下的 data/（onefile 的 sys.executable 指向 exe）；
  源码运行时是项目根下的 data/。目录不存在时自动创建。
- open_browser(url): 后台线程延迟 1.2 秒后打开浏览器（双击 exe 时自动打开页面）。

只使用标准库。
"""

from __future__ import annotations

import sys
import threading
import time
import webbrowser
from pathlib import Path


def _resource_root() -> Path:
    """只读资源根：打包后在临时解包目录，源码运行时在本文件所在目录。"""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)
    return Path(__file__).resolve().parent


def _writable_root() -> Path:
    """可写根：打包后在 exe 所在目录，源码运行时在本文件所在目录。"""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


def resource_path(relative: str | Path) -> Path:
    """读取只读资源（web/、skills/、data/seed、data/taxonomy.json）。"""
    return _resource_root() / relative


def data_dir() -> Path:
    """可写 data/ 目录（不存在则创建）。"""
    path = _writable_root() / "data"
    path.mkdir(parents=True, exist_ok=True)
    return path


def open_browser(url: str) -> None:
    """后台线程延迟 1.2 秒打开浏览器，不阻塞服务启动。"""

    def _open() -> None:
        time.sleep(1.2)
        try:
            webbrowser.open(url)
        except Exception:  # noqa: BLE001 - 打不开浏览器不应影响服务
            pass

    threading.Thread(target=_open, daemon=True).start()
