"""掌握度估计：按近 14 天打卡时长与自评粗略估算。

只用于展示与调整计划，不作为成绩或诊断依据。
评分公式（透明、可解释）：
    score = min(100, 分钟数 * 0.6 + 平均自评 * 50)
    自评：稳=1.0，半懂=0.6，不会=0.2
"""

from __future__ import annotations

import re
from datetime import date, timedelta

from . import memory

SUBJECTS = ["数学", "英语", "编程", "其他"]
RATING = {"稳": 1.0, "半懂": 0.6, "不会": 0.2}


def _parse_date(value: str) -> date | None:
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


def recent_checkins(days: int = 14) -> list[dict]:
    cutoff = date.today() - timedelta(days=days)
    out = []
    for entry in memory.all_entries():
        if entry["source"] != "review":
            continue
        day = _parse_date(entry["date"])
        if day and day >= cutoff:
            out.append(entry)
    return out


def stats(days: int = 14) -> list[dict]:
    buckets = {s: {"subject": s, "minutes": 0, "ratings": [], "count": 0} for s in SUBJECTS}
    for entry in recent_checkins(days):
        subject = next((t for t in entry["tags"] if t in SUBJECTS), "其他")
        bucket = buckets[subject]
        match = re.search(r"(\d+)\s*分钟", entry["text"])
        bucket["minutes"] += int(match.group(1)) if match else 0
        bucket["ratings"].append(next((RATING[r] for r in RATING if r in entry["text"]), 0.6))
        bucket["count"] += 1

    result = []
    for bucket in buckets.values():
        avg = sum(bucket["ratings"]) / len(bucket["ratings"]) if bucket["ratings"] else 0
        score = min(100, round(bucket["minutes"] * 0.6 + avg * 50)) if bucket["count"] else 0
        result.append(
            {
                "subject": bucket["subject"],
                "minutes": bucket["minutes"],
                "count": bucket["count"],
                "score": score,
            }
        )
    return result
