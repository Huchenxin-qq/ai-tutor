"""角色路由、隐私切片、汇总仲裁。"""

from __future__ import annotations

import json
import os

from . import llm, memory

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROLE_ORDER = {"subject": 1, "career": 2, "psychology": 3}
ROLE_NAMES = {"subject": "学科教学", "career": "职业规划", "psychology": "心理支持"}

KEYWORDS = {
    "subject": ["数学", "高数", "极限", "导数", "积分", "英语", "编程", "C语言", "题", "复习", "考试"],
    "career": ["考研", "就业", "实习", "方向", "简历", "面试", "职业", "院校", "报录比"],
    "psychology": ["焦虑", "压力", "失眠", "情绪", "难受", "坚持不下去", "睡不好"],
}


def route(question: str) -> list[str]:
    hits = [role for role, words in KEYWORDS.items() if any(w in question for w in words)]
    return sorted(hits, key=lambda r: ROLE_ORDER[r])


def tags_for(question: str, roles: list[str]) -> list[str]:
    tags = sorted({w for words in KEYWORDS.values() for w in words if w in question})
    return tags or roles


def context_for(question: str, consent_sensitive: bool = False) -> list[dict]:
    wanted = {w for words in KEYWORDS.values() for w in words if w in question}
    picked = [e for e in memory.all_entries() if wanted & set(e["tags"])]
    if not consent_sensitive:
        picked = [e for e in picked if e["sensitivity"] != "sensitive"]
    # 核心层优先；核心条目够多时，次要层不占上下文
    cores = sorted((e for e in picked if e.get("tier") != "minor"), key=lambda e: e["date"], reverse=True)
    minors = sorted((e for e in picked if e.get("tier") == "minor"), key=lambda e: e["date"], reverse=True)
    if len(cores) >= 3:
        return cores[:6]
    return (cores + minors)[:6]


def ask_role(role: str, question: str, summary: str, task: str, context: list[dict]) -> str:
    with open(os.path.join(BASE, "skills", f"{role}.md"), encoding="utf-8") as fh:
        system = fh.read()
    ctx = "\n".join(f"#{e['id']} {e['text'][:80]}" for e in context)
    user = (
        f"【任务】{task or '根据简报回答，只做本职，末尾标注依据。'}\n"
        f"【简报】{summary}\n"
        f"【可用经历】\n{ctx or '（无）'}\n"
        f"【用户问题】{question}"
    )
    return llm.chat(system, user)


def aggregate(results: dict[str, str]) -> str:
    parts = [f"### {ROLE_NAMES[role]}\n{results[role]}" for role in sorted(results, key=lambda r: ROLE_ORDER[r])]
    parts.append("### 主导师说明\n按「学科事实 > 规划建议 > 心理安抚」排序汇总；冲突时以上位为准，不原样堆叠。")
    return "\n\n".join(parts)
