"""记忆库读写：优先调用 C 模块，缺失时用纯 Python 等效实现。"""

from __future__ import annotations

import json
import os
import shutil
import subprocess

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, "data")
SEED = os.path.join(DATA, "seed", "experiences.txt")
LIVE = os.path.join(DATA, "experiences.txt")
EXE = os.path.join(BASE, "memory", "mem.exe")


def ensure_data() -> None:
    os.makedirs(DATA, exist_ok=True)
    if not os.path.exists(LIVE):
        shutil.copyfile(SEED, LIVE)


def _parse(line: str) -> dict | None:
    parts = line.rstrip("\r\n").split("|", 6)
    if len(parts) != 7:
        return None
    return {
        "id": int(parts[0]),
        "date": parts[1],
        "source": parts[2],
        "type": parts[3],
        "tags": [t for t in parts[4].split(",") if t],
        "sensitivity": parts[5],
        "text": parts[6],
    }


def _py_all() -> list[dict]:
    with open(LIVE, encoding="utf-8") as fh:
        return [e for e in (_parse(line) for line in fh) if e]


def _call_c(*args: str) -> list[dict] | None:
    if not os.path.exists(EXE):
        return None
    try:
        out = subprocess.run(
            [EXE, *args],
            capture_output=True,
            timeout=10,
            check=True,
        ).stdout.decode("utf-8")
        return json.loads(out)
    except (subprocess.SubprocessError, json.JSONDecodeError, UnicodeDecodeError):
        return None


def all_entries() -> list[dict]:
    ensure_data()
    return _call_c("list", LIVE) or _py_all()


def find(tag: str) -> list[dict]:
    ensure_data()
    return _call_c("find", LIVE, tag) or [e for e in _py_all() if tag in e["tags"]]


def add(source: str, type_: str, tags: list[str], sensitivity: str, text: str) -> dict:
    ensure_data()
    entries = _py_all()
    next_id = max((e["id"] for e in entries), default=0) + 1
    from datetime import date

    entry = {
        "id": next_id,
        "date": date.today().isoformat(),
        "source": source,
        "type": type_,
        "tags": tags,
        "sensitivity": sensitivity,
        "text": text.replace("|", "／").replace("\n", " "),
    }
    with open(LIVE, "a", encoding="utf-8") as fh:
        fh.write(
            f'{entry["id"]}|{entry["date"]}|{entry["source"]}|{entry["type"]}|'
            f'{",".join(entry["tags"])}|{entry["sensitivity"]}|{entry["text"]}\n'
        )
    return entry
