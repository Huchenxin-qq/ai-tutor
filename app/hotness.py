"""近期热点：统计最近几次提问的标签与大类，用于分类/检索加权。

只读记忆库里的 qa 条目，不额外存储，避免两份数据不一致。
"""

from __future__ import annotations

from . import memory


def recent_questions(limit: int = 10) -> list[dict]:
    qa = [e for e in memory.all_entries() if e["source"] == "qa"]
    qa.sort(key=lambda e: (e["date"], e["id"]), reverse=True)
    return qa[:limit]


def tag_counts(limit: int = 10) -> dict[str, int]:
    counts: dict[str, int] = {}
    for entry in recent_questions(limit):
        for tag in entry["tags"]:
            counts[tag] = counts.get(tag, 0) + 1
    return counts


def category_counts(limit: int = 10) -> dict[str, int]:
    from . import classify

    home = {tag: c["key"] for c in classify.taxonomy() for tag in c["tags"]}
    counts: dict[str, int] = {}
    for entry in recent_questions(limit):
        for tag in entry["tags"]:
            key = home.get(tag)
            if key:
                counts[key] = counts.get(key, 0) + 1
    return counts
