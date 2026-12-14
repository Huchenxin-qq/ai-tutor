"""阶段计划：生成、复盘重排与版本历史。"""

from __future__ import annotations

import json
import os
from datetime import datetime

from . import llm, lock

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(BASE, "data")
PLAN = os.path.join(DATA, "plan.json")
HISTORY = os.path.join(DATA, "plan_history.jsonl")


def make_plan(profile: dict, api_key: str | None = None) -> str:
    with open(os.path.join(BASE, "skills", "planner.md"), encoding="utf-8") as fh:
        system = fh.read()
    user = "这是我的画像，请给出阶段路线：\n" + json.dumps(profile, ensure_ascii=False, indent=2)
    return llm.chat(system, user, temperature=0.5, api_key=api_key)


def _read() -> dict:
    if not os.path.exists(PLAN):
        return {}
    with open(PLAN, encoding="utf-8") as fh:
        data = json.load(fh)
    return {
        "text": data.get("text") or "",
        "version": data.get("version") or (1 if data.get("text") else 0),
        "reason": data.get("reason") or "",
        "updated": data.get("updated") or "",
    }


def save_plan(text: str, reason: str = "初次生成", version: int | None = None) -> dict:
    os.makedirs(DATA, exist_ok=True)
    with lock.file_lock(PLAN + ".lock"):
        old = _read()
        payload = {
            "text": text,
            "version": version if version is not None else old.get("version", 0) + 1,
            "reason": reason,
            "updated": datetime.now().strftime("%Y-%m-%d %H:%M"),
        }
        tmp = PLAN + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, ensure_ascii=False, indent=2)
        os.replace(tmp, PLAN)
        with open(HISTORY, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(payload, ensure_ascii=False) + "\n")
    return payload


def load_plan() -> str | None:
    text = _read().get("text")
    return text or None


def load_meta() -> dict:
    data = _read()
    data.pop("text", None)
    return data


def replan(profile: dict, checkins: list[dict], previous: str | None, api_key: str | None = None) -> str:
    """根据最近打卡调整计划，只输出变化。"""
    with open(os.path.join(BASE, "skills", "replan.md"), encoding="utf-8") as fh:
        system = fh.read()
    user = (
        "画像：\n"
        + json.dumps(profile, ensure_ascii=False, indent=2)
        + "\n\n最近的打卡：\n"
        + "\n".join(f"- {e['date']} {e['text']}" for e in checkins[-8:])
        + "\n\n原计划（只需调整它，不必重复）：\n"
        + (previous or "（无）")[:3000]
    )
    return llm.chat(system, user, temperature=0.4, max_tokens=2500, api_key=api_key)
