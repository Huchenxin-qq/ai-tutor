"""记忆库读写：优先调用 C 模块，缺失时用纯 Python 等效实现。"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from datetime import date

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(BASE, "data")
SEED = os.path.join(DATA, "seed", "experiences.txt")
LIVE = os.path.join(DATA, "experiences.txt")
EXE = os.path.join(BASE, "memory", "mem.exe")


def ensure_data() -> None:
    os.makedirs(DATA, exist_ok=True)
    if not os.path.exists(LIVE):
        shutil.copyfile(SEED, LIVE)


def _parse(line: str) -> dict | None:
    parts = line.rstrip("\r\n").split("|", 7)
    if len(parts) != 8:
        return None
    return {
        "id": int(parts[0]),
        "date": parts[1],
        "source": parts[2],
        "type": parts[3],
        "tags": [t for t in parts[4].split(",") if t],
        "sensitivity": parts[5],
        "tier": parts[6],
        "text": parts[7],
    }


def _py_all() -> list[dict]:
    ensure_data()
    with open(LIVE, encoding="utf-8") as fh:
        return [e for e in (_parse(line) for line in fh) if e]


def _call_c(*args: str) -> list[dict] | None:
    if not os.path.exists(EXE):
        return None
    try:
        out = subprocess.run([EXE, *args], capture_output=True, timeout=10, check=True).stdout
        return json.loads(out.decode("utf-8"))
    except (subprocess.SubprocessError, json.JSONDecodeError, UnicodeDecodeError):
        return None


def all_entries() -> list[dict]:
    ensure_data()
    return _call_c("list", LIVE) or _py_all()


def find(tag: str) -> list[dict]:
    ensure_data()
    return _call_c("find", LIVE, tag) or [e for e in _py_all() if tag in e["tags"]]


def find_category(category: str) -> list[dict]:
    ensure_data()
    return _call_c("cat", LIVE, category) or [e for e in _py_all() if e["type"] == category]


def grouped() -> list[dict]:
    """按「大类 → 标签」两级汇总，供界面浏览。"""
    from . import classify

    entries = all_entries()
    groups = []
    for cat in classify.taxonomy():
        items = sorted(
            (e for e in entries if e["type"] == cat["key"]),
            key=lambda e: e["date"],
            reverse=True,
        )
        counts: dict[str, int] = {}
        for entry in items:
            for tag in entry["tags"]:
                counts[tag] = counts.get(tag, 0) + 1
        groups.append(
            {
                "key": cat["key"],
                "name": cat["name"],
                "desc": cat.get("desc", ""),
                "count": len(items),
                "tags": [{"tag": t, "count": c} for t, c in sorted(counts.items(), key=lambda kv: -kv[1])],
                "entries": items[:20],
            }
        )
    known = {c["key"] for c in classify.taxonomy()}
    rest = [e for e in entries if e["type"] not in known]
    if rest:
        groups.append(
            {
                "key": "other",
                "name": "未分类",
                "desc": "旧数据或未命中分类",
                "count": len(rest),
                "tags": [],
                "entries": rest[:20],
            }
        )
    return groups


def add(source: str, type_: str, tags: list[str], sensitivity: str, text: str, tier: str = "core") -> dict:
    ensure_data()
    entries = _py_all()
    next_id = max((e["id"] for e in entries), default=0) + 1
    entry = {
        "id": next_id,
        "date": date.today().isoformat(),
        "source": source,
        "type": type_,
        "tags": tags,
        "sensitivity": sensitivity,
        "tier": tier,
        "text": text.replace("|", "／").replace("\n", " "),
    }
    with open(LIVE, "a", encoding="utf-8") as fh:
        fh.write(
            f'{entry["id"]}|{entry["date"]}|{entry["source"]}|{entry["type"]}|'
            f'{",".join(entry["tags"])}|{entry["sensitivity"]}|{entry["tier"]}|{entry["text"]}\n'
        )
    return entry
