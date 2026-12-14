"""接口回归检查（不调模型，配合 LLM_MOCK=1 起服务使用）。

用法：python scripts/check_api.py [base]
检查：分类标签参与检索、sensitive 当次同意、SSE 事件完整。
"""

from __future__ import annotations

import json
import sys
import urllib.request

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8010"


def post(path: str, payload: dict, timeout: int = 60):
    req = urllib.request.Request(
        BASE + path,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json; charset=utf-8"},
        method="POST",
    )
    return urllib.request.urlopen(req, timeout=timeout)


def ask(question: str, consent: bool = False) -> dict:
    with post("/api/ask", {"question": question, "consent_sensitive": consent}) as resp:
        return json.loads(resp.read().decode("utf-8"))


def check_recall() -> bool:
    data = ask("C 语言指针总是搞不清，链表题也写不出来")
    ids = [entry["id"] for entry in data["context"]]
    print("召回：", [(e["id"], e["text"][:18], e["tags"]) for e in data["context"]])
    return 5 in ids


def check_sensitive() -> bool:
    without = ask("最近睡不好，家里压力大", False)
    with_consent = ask("最近睡不好，家里压力大", True)
    ids_off = {e["id"] for e in without["context"]}
    ids_on = {e["id"] for e in with_consent["context"]}
    print("未同意：", sorted(ids_off), " 同意后：", sorted(ids_on))
    return 4 not in ids_off and 4 in ids_on


def check_sse() -> bool:
    events = []
    with post("/api/ask_stream", {"question": "高数极限学不会"}) as resp:
        for raw in resp:
            line = raw.decode("utf-8").strip()
            if line.startswith("event:"):
                events.append(line.split(":", 1)[1].strip())
    print("SSE 事件：", events)
    return events[:2] == ["stage", "brief"] and events[-1] == "done" and "role" in events


def main() -> None:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass
    results = {
        "分类标签参与检索": check_recall(),
        "sensitive 单独同意": check_sensitive(),
        "SSE 事件完整": check_sse(),
    }
    print(json.dumps(results, ensure_ascii=False, indent=2))
    if not all(results.values()):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
