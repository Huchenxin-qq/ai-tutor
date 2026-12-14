"""并发写压力测试：N 个线程或 N 个进程同时往记忆库追加，检查不丢、不重号。

用法：
    python scripts/stress_write.py threads 20 10
    python scripts/stress_write.py procs 4 10
"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import memory  # noqa: E402

SEED = "1|2026-01-01|self|method|打卡|normal|core|初始条目\n"


def _write_one(index: int) -> None:
    memory.add("qa", "subject", ["并发"], "normal", f"并发写入 {index}")


def _child(path: str, start: int, count: int) -> None:
    memory.LIVE = path
    for i in range(count):
        _write_one(start + i)


def main() -> None:
    mode = sys.argv[1] if len(sys.argv) > 1 else "threads"
    workers = int(sys.argv[2]) if len(sys.argv) > 2 else 20
    per = int(sys.argv[3]) if len(sys.argv) > 3 else 10
    tmp = Path(tempfile.mkdtemp(prefix="ai-tutor-lock-")) / "experiences.txt"
    tmp.write_text(SEED, encoding="utf-8")

    if mode == "threads":
        memory.LIVE = str(tmp)
        threads = [threading.Thread(target=_write_one, args=(i,)) for i in range(workers * per)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
    else:
        children = [
            subprocess.Popen([sys.executable, __file__, "child", str(tmp), str(i * per), str(per)])
            for i in range(workers)
        ]
        codes = [proc.wait() for proc in children]
        if any(codes):
            raise SystemExit(f"子进程失败：{codes}")

    lines = [line for line in tmp.read_text(encoding="utf-8").splitlines() if line.strip()]
    ids = [int(line.split("|", 1)[0]) for line in lines]
    expected = 1 + workers * per
    print(f"写入 {workers * per} 条，实际 {len(lines)} 行，期望 {expected} 行")
    print(f"id 唯一：{len(ids) == len(set(ids))}，范围 {min(ids)}–{max(ids)}")
    if len(lines) != expected or len(ids) != len(set(ids)):
        raise SystemExit(1)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "child":
        _child(sys.argv[2], int(sys.argv[3]), int(sys.argv[4]))
    else:
        main()
