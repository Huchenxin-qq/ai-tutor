"""真实模型冒烟测试（会花钱，只跑 1 次，别当回归测试用）。

用法：
    python scripts/smoke_live.py ask "C 语言指针总是搞不清，链表题也写不出来"
    python scripts/smoke_live.py plan

需要先在不设 LLM_MOCK 的情况下启动 server.py，并确认 /api/state 返回 mock=false。
"""

from __future__ import annotations

import json
import sys
import time
import urllib.request

BASE = "http://127.0.0.1:8010"


def post(path: str, payload: dict, timeout: int = 240) -> dict:
    req = urllib.request.Request(
        BASE + path,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json; charset=utf-8"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def ask(question: str) -> None:
    start = time.time()
    data = post("/api/ask", {"question": question})
    elapsed = time.time() - start
    brief = data.get("brief") or {}
    usage = data.get("usage") or {}
    print(f"耗时 {elapsed:.1f}s")
    print(f"角色 {data.get('roles')}  简报来源 {brief.get('source')}")
    print(f"分类 {data.get('classification', {}).get('name')} / {data.get('classification', {}).get('tags')} 来源 {data.get('classification', {}).get('source')}")
    print(f"重要性 {data.get('salience')}")
    print(f"召回 {len(data.get('context') or [])} 条：{[(e['id'], e.get('score')) for e in data.get('context') or []]}")
    for role, text in (data.get("answers") or {}).items():
        print(f"--- {role} ({len(text)} 字) ---")
        print(text[:600])
    print(f"usage {usage}")
    print(f"回写条目 {(data.get('entry') or {}).get('id')}")
    if usage.get("calls", 0) == 0:
        raise SystemExit("没有真实调用，检查服务是否 mock")
    if not data.get("answers"):
        raise SystemExit("没有任何角色回答")


def plan() -> None:
    start = time.time()
    data = post("/api/plan", {})
    elapsed = time.time() - start
    text = (data.get("plan") or {}).get("text") or ""
    print(f"耗时 {elapsed:.1f}s  版本 {data.get('plan', {}).get('version')}")
    print(f"字数 {len(text)}")
    print(text[:800])
    if len(text) < 100:
        raise SystemExit("计划过短，可能被截断")


def main() -> None:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    mode = sys.argv[1]
    if mode == "ask":
        ask(sys.argv[2] if len(sys.argv) > 2 else "C 语言指针总是搞不清，链表题也写不出来")
    elif mode == "plan":
        plan()
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
