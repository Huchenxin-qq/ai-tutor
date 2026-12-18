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
    updated = data.get("updated") or ""
    return {
        "text": data.get("text") or "",
        "version": data.get("version") or (1 if data.get("text") else 0),
        "reason": data.get("reason") or "",
        "updated": updated,
        # 计划第一次生成的时间；重排只改 updated，不改 started（时间线起点用）
        "started": data.get("started") or updated,
        # 上次按提问重排时已消化的提问数，用于每 N 条才重排一次
        "qa_seen": data.get("qa_seen"),
    }


def save_plan(
    text: str, reason: str = "初次生成", version: int | None = None, qa_seen: int | None = None
) -> dict:
    os.makedirs(DATA, exist_ok=True)
    with lock.file_lock(PLAN + ".lock"):
        old = _read()
        now = datetime.now().strftime("%Y-%m-%d %H:%M")
        if qa_seen is None:
            qa_seen = old.get("qa_seen")
            if qa_seen is None:
                # 首次落盘时以当前问题数为基线，避免把历史提问当成「新变化」
                qa_seen = qa_count()
        payload = {
            "text": text,
            "version": version if version is not None else old.get("version", 0) + 1,
            "reason": reason,
            "updated": now,
            "started": old.get("started") or now,
            "qa_seen": int(qa_seen),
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


def recent_questions(limit: int = 12) -> list[dict]:
    """最近的提问（qa 条目），按时间正序返回，供重排与界面展示。"""
    from . import memory

    qa = [entry for entry in memory.all_entries() if entry["source"] == "qa"]
    qa.sort(key=lambda entry: (entry["date"], entry["id"]))
    return qa[-limit:]


def recent_signals(limit: int = 12) -> list[dict]:
    """最近录入的信息：提问 + 用户主动补充（self），供画像与计划重排使用。"""
    from . import memory

    items = [entry for entry in memory.all_entries() if entry["source"] in {"qa", "self"}]
    items.sort(key=lambda entry: (entry["date"], entry["id"]))
    return items[-limit:]


def qa_count() -> int:
    from . import memory

    return sum(1 for entry in memory.all_entries() if entry["source"] == "qa")


def question_replan_due(threshold: int | None = None) -> bool:
    """新问题是否够触发一次重排；REPLAN_EVERY=0 关闭自动重排。"""
    if threshold is None:
        try:
            threshold = int(os.environ.get("REPLAN_EVERY", "3"))
        except ValueError:
            threshold = 3
    if threshold <= 0:
        return False
    current = qa_count()
    seen = _read().get("qa_seen")
    if seen is None:
        return current >= threshold
    return current - int(seen) >= threshold


def replan_from_questions(
    profile: dict, questions: list[dict], previous: str | None, api_key: str | None = None
) -> str:
    """只根据最近提问重排，不需要打卡。"""
    with open(os.path.join(BASE, "skills", "replan_questions.md"), encoding="utf-8") as fh:
        system = fh.read()
    user = (
        "画像：\n"
        + json.dumps(profile, ensure_ascii=False, indent=2)
        + "\n\n最近提问（只给摘要，控制 token）：\n"
        + "\n".join(f"- {q['date']} {str(q['text'])[:60]}（标签：{','.join(q['tags'])}）" for q in questions)
        + "\n\n原计划（只调整它，不必重复）：\n"
        + (previous or "（无）")[:1500]
    )
    return llm.chat(system, user, temperature=0.4, max_tokens=1200, api_key=api_key)
