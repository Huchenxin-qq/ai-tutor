"""AI 个人学习导师：窄链路演示（问卷 → 画像 → 计划 → 下级 → 汇总 → 回写）。"""

from __future__ import annotations

import json
import os
import sys

from app import brief as brief_mod
from app import llm, memory, plan, profile, router

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, "data")
SEED = os.path.join(DATA, "seed")
PROFILE = os.path.join(DATA, "profile.json")

ROLE_ORDER = {"subject": 1, "career": 2, "psychology": 3}

KEYWORDS = {
    "subject": ["数学", "高数", "极限", "导数", "积分", "英语", "编程", "C语言", "题", "复习", "考试"],
    "career": ["考研", "就业", "实习", "方向", "简历", "面试", "职业", "院校", "报录比"],
    "psychology": ["焦虑", "压力", "失眠", "情绪", "难受", "坚持不下去", "睡不好"],
}


def load_json(path: str, default=None):
    if not os.path.exists(path):
        return default
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def load_questionnaire() -> list[dict]:
    return load_json(os.path.join(SEED, "questionnaire.json"), [])


def skip_question(q: dict, answers: dict) -> bool:
    rule = q.get("skip_if")
    if not rule:
        return False
    return any(answers.get(k) in v for k, v in rule.items())


def build_profile(answers: dict) -> dict:
    profile = {"goals": [], "constraints": [], "subjects": [], "notes": []}
    for q in load_questionnaire():
        if q["id"] not in answers or skip_question(q, answers):
            continue
        field, value = q["maps"], answers[q["id"]]
        if field.endswith("[]"):
            profile.setdefault(field[:-2], []).append(value)
        else:
            profile[field] = value
    return profile


def save_profile(profile: dict) -> None:
    os.makedirs(DATA, exist_ok=True)
    with open(PROFILE, "w", encoding="utf-8") as fh:
        json.dump(profile, fh, ensure_ascii=False, indent=2)


def make_plan(profile: dict) -> str:
    system = open(os.path.join(BASE, "skills", "planner.md"), encoding="utf-8").read()
    user = "这是我的画像，请给出阶段路线：\n" + json.dumps(profile, ensure_ascii=False, indent=2)
    return llm.chat(system, user)


def route(question: str) -> list[str]:
    hits = [role for role, words in KEYWORDS.items() if any(w in question for w in words)]
    return sorted(hits, key=lambda r: ROLE_ORDER[r])


def context_for(question: str, consent_sensitive: bool = False) -> list[dict]:
    tags = {role: [w for w in words if w in question] for role, words in KEYWORDS.items()}
    wanted = {t for group in tags.values() for t in group}
    entries = memory.all_entries()
    picked = [e for e in entries if wanted & set(e["tags"])]
    if not consent_sensitive:
        picked = [e for e in picked if e["sensitivity"] != "sensitive"]
    return picked[:6]


def ask_role(role: str, question: str, context: list[dict]) -> str:
    skill = open(os.path.join(BASE, "skills", f"{role}.md"), encoding="utf-8").read()
    ctx = json.dumps(context, ensure_ascii=False, indent=2)
    return llm.chat(skill, f"用户问题：{question}\n\n可用的经历切片：\n{ctx}")


def aggregate(results: dict[str, str]) -> str:
    order = sorted(results, key=lambda r: ROLE_ORDER[r])
    parts = []
    for role in order:
        name = {"subject": "学科教学", "career": "职业规划", "psychology": "心理支持"}[role]
        parts.append(f"### {name}\n{results[role]}")
    parts.append("### 主导师说明\n按「学科事实 > 规划建议 > 心理安抚」排序汇总；冲突时以上位为准，不原样堆叠。")
    return "\n\n".join(parts)


def writeback(question: str, roles: list[str]) -> dict:
    tags = sorted({w for words in KEYWORDS.values() for w in words if w in question}) or roles
    return memory.add("qa", roles[0], tags, "normal", question)


def block(title: str, text: str) -> None:
    print(f"\n{'=' * 8} {title} {'=' * 8}")
    print(text)


def demo() -> None:
    answers = {
        "q_goal": "考研",
        "q_subject": "数学",
        "q_level": "学过但忘",
        "q_hours": "6-10 小时",
        "q_style": "先做题",
        "q_constraint": "时间少",
        "q_weak": "概念",
        "q_basics": "极限",
        "q_deadline": "1 个月",
        "q_pref_time": "晚上",
        "q_assess": "每周小测",
        "q_psych": "很焦虑",
        "q_support": "需要",
        "q_target": "没定",
        "q_note": "高数极限部分总是卡住",
    }
    p = profile.build_profile(answers)
    profile.save_profile(p)
    block("1. 冷启动画像", json.dumps(p, ensure_ascii=False, indent=2))

    block("2. 阶段计划", plan.make_plan(p))

    question = "高数极限学不会，还担心考研方向，最近很焦虑睡不好"
    roles = router.route(question)
    block("3. 路由结果", f"命中角色：{roles}")

    ctx = router.context_for(question)
    block("4. 隐私切片", json.dumps(ctx, ensure_ascii=False, indent=2))

    brief = brief_mod.build(question, p, ctx)
    results = {role: router.ask_role(role, question, brief["summary"], brief["tasks"].get(role, ""), ctx) for role in roles}
    block("5. 汇总（含仲裁）", router.aggregate(results))

    entry = memory.add("qa", roles[0], router.tags_for(question, roles), "normal", question)
    block("6. 回写记忆", json.dumps(entry, ensure_ascii=False, indent=2))

    block("7. 记忆检索（C 模块）", json.dumps(memory.find("数学"), ensure_ascii=False, indent=2))

    if not llm.live_ready():
        print("\n提示：当前是 mock 模式（未设置 LLM_API_KEY），输出为固定模板。")


def cmd_ask(question: str) -> None:
    roles = router.route(question) or ["subject"]
    ctx = router.context_for(question)
    brief = brief_mod.build(question, profile.load_profile() or {}, ctx)
    results = {role: router.ask_role(role, question, brief["summary"], brief["tasks"].get(role, ""), ctx) for role in roles}
    print(router.aggregate(results))
    memory.add("qa", roles[0], roles, "normal", question)
    print("\n已回写一条经历。")


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__)
        return 1
    cmd = sys.argv[1]
    if cmd == "demo":
        demo()
    elif cmd == "ask" and len(sys.argv) > 2:
        cmd_ask(" ".join(sys.argv[2:]))
    elif cmd == "mem" and len(sys.argv) > 3 and sys.argv[2] == "find":
        print(json.dumps(memory.find(sys.argv[3]), ensure_ascii=False, indent=2))
    else:
        print(__doc__)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
