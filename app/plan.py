"""阶段计划：生成与持久化。"""

from __future__ import annotations

import json
import os

from . import llm

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(BASE, "data")
PLAN = os.path.join(DATA, "plan.json")


def make_plan(profile: dict) -> str:
    with open(os.path.join(BASE, "skills", "planner.md"), encoding="utf-8") as fh:
        system = fh.read()
    user = "这是我的画像，请给出阶段路线：\n" + json.dumps(profile, ensure_ascii=False, indent=2)
    return llm.chat(system, user)


def save_plan(text: str) -> None:
    os.makedirs(DATA, exist_ok=True)
    with open(PLAN, "w", encoding="utf-8") as fh:
        json.dump({"text": text}, fh, ensure_ascii=False, indent=2)


def load_plan() -> str | None:
    if not os.path.exists(PLAN):
        return None
    with open(PLAN, encoding="utf-8") as fh:
        return json.load(fh).get("text")
