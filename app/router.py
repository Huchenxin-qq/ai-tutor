"""角色路由、隐私切片、汇总仲裁。"""

from __future__ import annotations

import json
import os
import re
from datetime import date

from . import hotness, llm, memory, tutors

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROLE_ORDER = {"subject": 1, "career": 2, "psychology": 3}
ROLE_NAMES = {"subject": "学科教学", "career": "职业规划", "psychology": "心理支持"}

KEYWORDS = {
    "subject": ["数学", "高数", "极限", "导数", "积分", "英语", "编程", "C语言", "题", "复习", "考试"],
    "career": ["考研", "就业", "实习", "方向", "简历", "面试", "职业", "院校", "报录比"],
    "psychology": ["焦虑", "压力", "失眠", "情绪", "难受", "坚持不下去", "睡不好"],
}


def _normalize(text: str) -> str:
    """去掉空白，让「C 语言」和「C语言」按同一个词匹配。"""
    return re.sub(r"\s+", "", text or "")


def route(question: str) -> list[str]:
    probe = _normalize(question)
    hits = [role for role, words in KEYWORDS.items() if any(w in probe for w in words)]
    return sorted(hits, key=lambda r: ROLE_ORDER[r])


def tags_for(question: str, roles: list[str]) -> list[str]:
    probe = _normalize(question)
    tags = sorted({w for words in KEYWORDS.values() for w in words if w in probe})
    return tags or roles


def context_for(
    question: str,
    consent_sensitive: bool = False,
    extra_tags: list[str] | None = None,
    limit: int = 6,
) -> list[dict]:
    """检索可用经历。extra_tags 传分类标签，避免规则词表漏掉同义说法。"""
    probe = _normalize(question)
    wanted = {w for words in KEYWORDS.values() for w in words if w in probe}
    if extra_tags:
        wanted |= {t for t in extra_tags if t}
    recent = hotness.tag_counts()
    today = date.today()

    scored: list[tuple[float, dict, list[str]]] = []
    for entry in memory.all_entries():
        matched = wanted & set(entry["tags"])
        if not matched:
            continue
        if not consent_sensitive and entry["sensitivity"] == "sensitive":
            continue
        score = 2.0 if entry.get("tier") != "minor" else 1.0
        score += 0.5 * sum(recent.get(tag, 0) for tag in matched)
        if entry["type"] in {"goal", "psychology", "constraint"}:
            score += 0.5
        try:
            days = (today - date.fromisoformat(entry["date"])).days
        except ValueError:
            days = 999
        score += max(0.0, 1.0 - days / 60.0)
        scored.append((score, entry, sorted(matched)))

    scored.sort(key=lambda item: (item[0], item[1]["date"]), reverse=True)

    # 核心层够 3 条就不让次要层占上下文
    cores = [s for s in scored if s[1].get("tier") != "minor"]
    pool = cores if len(cores) >= 3 else scored
    picked: list[dict] = []
    seen: set[str] = set()
    for score, entry, matched in pool:
        if entry["text"] in seen:
            continue
        seen.add(entry["text"])
        item = dict(entry)
        item["matched"] = matched
        item["score"] = round(score, 2)
        picked.append(item)
        if len(picked) >= max(1, limit):
            break
    return picked


ROLE_TYPES = {
    "subject": {"subject", "method", "ability", "constraint"},
    "career": {"goal", "constraint", "ability", "method"},
    "psychology": {"psychology", "goal", "constraint", "ability"},
}


def context_for_role(role: str, context: list[dict], limit: int = 3) -> list[dict]:
    """给某个下级导师的切片：只留和它职责相关的类型，再截到 limit 条。"""
    allowed = ROLE_TYPES.get(role)
    if not allowed:
        return list(context)[:limit]
    picked = [entry for entry in context if entry.get("type") in allowed]
    return (picked or context)[:limit]


def role_prompt(
    role: str, question: str, summary: str, task: str, context: list[dict], extra_text: str = ""
) -> tuple[str, str]:
    """内置下级导师的 system / user 提示词（ask_role 与流式调用共用）。"""
    with open(os.path.join(BASE, "skills", f"{role}.md"), encoding="utf-8") as fh:
        system = fh.read()
    system += (
        "\n\n回答要求：先衔接这个学生以前在本模块出现过的卡点（下面会给出），但不要假设没有记录的事。"
        "\n回答最后单独一行输出：【本次关键词】问题：词1、词2；方法：词1、词2"
        "\n只写 2–5 个关键词（问题主题 / 用到的方法），用顿号分隔；没有就用「无」。"
    )
    memory = tutors.role_memory_text(role)
    if memory:
        system += "\n\n---\n【你在本科目带过的关键词（只存关键词）】\n" + memory
    ctx = "\n".join(f"#{e['id']} {e['text'][:80]}" for e in context)
    user = (
        f"【任务】{task or '根据简报回答，只做本职，末尾标注依据。'}\n"
        f"【简报】{summary}\n"
        f"【可用经历】\n{ctx or '（无）'}\n"
        f"【用户问题】{question}"
    )
    if extra_text:
        user += extra_text
    return system, user


def ask_role(
    role: str,
    question: str,
    summary: str,
    task: str,
    context: list[dict],
    api_key: str | None = None,
    attachments: list[dict] | None = None,
    extra_text: str = "",
) -> str:
    system, user = role_prompt(role, question, summary, task, context, extra_text=extra_text)
    return llm.chat(system, user, max_tokens=2200, api_key=api_key, attachments=attachments)


def aggregate(results: dict[str, str], names: dict[str, str] | None = None) -> str:
    names = names or {}
    parts = [
        f"### {ROLE_NAMES.get(role) or names.get(role) or role}\n{results[role]}"
        for role in sorted(results, key=lambda r: ROLE_ORDER.get(r, 9))
    ]
    parts.append("### 主导师说明\n按「学科事实 > 规划建议 > 心理安抚」排序汇总；冲突时以上位为准，不原样堆叠。")
    return "\n\n".join(parts)
