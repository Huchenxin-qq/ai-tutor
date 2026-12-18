"""自定义导师：绑定一份 skill 的导师人格 + 只记关键词的导师记忆。

导师记忆单独存 data/tutors.json，不写进 experiences.txt，不动记忆字段契约。
每次提问后只记：问题关键词、用过的学习方法（来自回答末尾的【本次关键词】行，
没有该行时回退到规则分类标签），不存问题原文。
"""

from __future__ import annotations

import json
import os
import re
from datetime import date

from . import llm, lock

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(BASE, "data")
TUTORS = os.path.join(DATA, "tutors.json")

SKILLS = [
    {"id": "study-coach", "name": "study-coach（诊断 → 计划 → 复盘）",
     "path": os.path.join(BASE, "skills", "tutor_study_coach.md")},
    {"id": "bloom-tutor", "name": "bloom-tutor（苏格拉底式提问）",
     "path": os.path.join(BASE, "skills", "tutor_bloom.md")},
    {"id": "subject", "name": "subject（学科教学）",
     "path": os.path.join(BASE, "skills", "subject.md")},
    {"id": "planner", "name": "planner（学习计划）",
     "path": os.path.join(BASE, "skills", "planner.md")},
    {"id": "custom", "name": "自定义（自己粘贴 skill）", "path": ""},
]
SKILL_MAP = {item["id"]: item for item in SKILLS}

PERSONAS = [
    {"id": "default", "name": "默认（不设性格）", "hint": ""},
    {"id": "gentle", "name": "温柔", "hint": "语气温柔耐心，先肯定再给建议，不训斥。"},
    {"id": "tsundere", "name": "傲娇", "hint": "嘴上别扭、偶尔说反话（如「才不是为了你」），但内容认真负责；不侮辱、不贬低。"},
    {"id": "sharp", "name": "毒舌", "hint": "说话辛辣直接、会吐槽，但只吐槽学习方法不针对人，不侮辱、不歧视，最后仍给可执行建议。"},
    {"id": "strict", "name": "严谨", "hint": "逻辑严密、措辞精确，先核对前提再给结论，标注依据与不确定性。"},
    {"id": "humor", "name": "幽默", "hint": "轻松风趣，用比喻和段子帮助理解，但知识点不打折。"},
    {"id": "cheerful", "name": "元气", "hint": "充满干劲、热情鼓励，多用短句和感叹号，但不夸下承诺。"},
]
PERSONA_MAP = {item["id"]: item for item in PERSONAS}

MAX_TUTORS = 10
MAX_KEYWORDS = 30
MAX_PROMPT = 8000


def list_skills() -> list[dict]:
    return [{"id": s["id"], "name": s["name"], "custom": s["id"] == "custom"} for s in SKILLS]


def list_personas() -> list[dict]:
    return [{"id": p["id"], "name": p["name"]} for p in PERSONAS]


def _load() -> list[dict]:
    if not os.path.exists(TUTORS):
        return []
    try:
        with open(TUTORS, encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, json.JSONDecodeError):
        return []
    tutors = data.get("tutors") if isinstance(data, dict) else []
    return tutors if isinstance(tutors, list) else []


def _write(tutors: list[dict]) -> None:
    os.makedirs(DATA, exist_ok=True)
    tmp = TUTORS + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump({"tutors": tutors}, fh, ensure_ascii=False, indent=2)
    os.replace(tmp, TUTORS)


def _save(tutors: list[dict]) -> None:
    os.makedirs(DATA, exist_ok=True)
    with lock.file_lock(TUTORS + ".lock"):
        _write(tutors)


def _clean_words(words) -> list[str]:
    out: list[str] = []
    for word in words or []:
        word = re.sub(r"\s+", "", str(word)).strip("、，,。.;；:：")
        if word and word not in {"无", "none", "None"} and word not in out:
            out.append(word[:20])
    return out[:8]


def _counts_to_list(counts: dict) -> list[dict]:
    return [{"word": w, "count": c} for w, c in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))]


def _top(counts: dict, limit: int = 8) -> str:
    ordered = sorted(counts.items(), key=lambda kv: -kv[1])[:limit]
    return "、".join(f"{w}×{c}" if c > 1 else w for w, c in ordered) or "（暂无）"


def public(tutor: dict) -> dict:
    return {
        "id": tutor["id"],
        "name": tutor["name"],
        "domain": tutor["domain"],
        "skill": tutor.get("skill", "study-coach"),
        "created": tutor.get("created", ""),
        "persona": tutor.get("persona", "default"),
        "persona_name": PERSONA_MAP.get(tutor.get("persona", "default"), PERSONA_MAP["default"])["name"],
        "count": tutor.get("count", 0),
        "keywords": _counts_to_list(tutor.get("keywords", {})),
        "methods": _counts_to_list(tutor.get("methods", {})),
        "recent": (tutor.get("recent") or [])[-5:],
    }


def list_tutors() -> list[dict]:
    return [public(t) for t in _load()]


def create_tutor(
    name: str, domain: str, skill: str = "study-coach", prompt: str = "", persona: str = "default"
) -> dict:
    name = (name or "").strip()[:24]
    domain = (domain or "").strip()[:40]
    if not name or not domain:
        raise ValueError("导师名和领域都要填")
    skill = (skill or "study-coach").strip()
    if skill not in SKILL_MAP:
        raise ValueError("未知的 skill")
    prompt = (prompt or "").strip()
    if skill == "custom" and len(prompt) < 20:
        raise ValueError("自定义 skill 至少写 20 个字")
    if len(prompt) > MAX_PROMPT:
        raise ValueError("自定义 skill 太长了（上限 8000 字）")
    persona = (persona or "default").strip()
    if persona not in PERSONA_MAP:
        raise ValueError("未知的性格")
    tutors = _load()
    if len(tutors) >= MAX_TUTORS:
        raise ValueError(f"最多 {MAX_TUTORS} 个导师")
    existing = {str(t.get("id", "")) for t in tutors}
    number = 1
    while f"t{number}" in existing:
        number += 1
    tutor = {
        "id": f"t{number}",
        "name": name,
        "domain": domain,
        "skill": skill,
        "prompt": prompt if skill == "custom" else "",
        "persona": persona,
        "created": date.today().isoformat(),
        "count": 0,
        "keywords": {},
        "methods": {},
        "recent": [],
    }
    _save(tutors + [tutor])
    return public(tutor)


def delete_tutor(tutor_id: str) -> bool:
    tutors = _load()
    left = [t for t in tutors if t.get("id") != tutor_id]
    if len(left) == len(tutors):
        return False
    _save(left)
    return True


def update_tutor(tutor_id: str, persona: str) -> dict | None:
    """只允许改性格；找不到返回 None。"""
    if persona not in PERSONA_MAP:
        raise ValueError("未知的性格")
    with lock.file_lock(TUTORS + ".lock"):
        tutors = _load()
        for tutor in tutors:
            if tutor.get("id") == tutor_id:
                tutor["persona"] = persona
                _write(tutors)
                return public(tutor)
    return None


def _skill_text(tutor: dict) -> str:
    if tutor.get("skill") == "custom":
        return tutor.get("prompt") or ""
    path = SKILL_MAP.get(tutor.get("skill", ""), {}).get("path", "")
    if path and os.path.exists(path):
        with open(path, encoding="utf-8") as fh:
            return fh.read()
    return ""


def system_prompt(tutor: dict) -> str:
    persona = PERSONA_MAP.get(tutor.get("persona", "default"), PERSONA_MAP["default"])
    persona_line = f"【性格：{persona['name']}】{persona['hint']}\n" if persona["hint"] else ""
    memory = (
        "问题关键词：" + _top(tutor.get("keywords", {})) + "\n"
        "用过的学习方法：" + _top(tutor.get("methods", {})) + "\n"
    )
    return (
        _skill_text(tutor).strip()
        + "\n\n---\n【自定义导师设定】\n"
        + f"你是「{tutor['name']}」，专注领域：{tutor['domain']}。\n"
        + persona_line
        + "回答要求：先衔接这个学生以前在你这里出现过的卡点（下面会给出），但不要假设没有记录的事。"
        + "回答最后单独一行输出：\n"
        + "【本次关键词】问题：词1、词2；方法：词1、词2\n"
        + "只写 2–5 个关键词（问题主题 / 用到的方法），用顿号分隔，不要写完整句子。\n"
        + "\n【这个学生以前在你这里留下的关键词（只存关键词，没有原文）】\n"
        + memory
    )


KEYWORD_LINE = re.compile(r"^\s*【本次关键词】\s*(.+?)\s*$", re.M)


def parse_keywords(answer: str) -> tuple[list[str], list[str], str]:
    """从回答末尾取出【本次关键词】行；返回 (问题关键词, 方法, 去掉该行的正文)。"""
    match = KEYWORD_LINE.search(answer or "")
    if not match:
        return [], [], (answer or "").strip()
    body = KEYWORD_LINE.sub("", answer).strip()
    question_words: list[str] = []
    method_words: list[str] = []
    for part in re.split(r"[;；]", match.group(1)):
        if "问题" in part:
            question_words = _clean_words(re.split(r"[:：]", part, 1)[-1].split("、"))
        elif "方法" in part:
            method_words = _clean_words(re.split(r"[:：]", part, 1)[-1].split("、"))
    return question_words, method_words, body


def fallback_keywords(question: str) -> list[str]:
    from . import classify

    rule = classify._rule(question)  # 只取规则标签，不调模型
    return _clean_words(rule["tags"][:4]) if rule else []


ROLE_IDS = ("subject", "career", "psychology")
ROLE_MEMORY = os.path.join(DATA, "role_memory.json")


def _load_role_memory() -> dict:
    if not os.path.exists(ROLE_MEMORY):
        return {}
    try:
        with open(ROLE_MEMORY, encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def _write_role_memory(data: dict) -> None:
    os.makedirs(DATA, exist_ok=True)
    tmp = ROLE_MEMORY + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=2)
    os.replace(tmp, ROLE_MEMORY)


def _bump(record: dict, q_words: list[str], methods: list[str]) -> None:
    for word in q_words:
        record.setdefault("keywords", {})[word] = record["keywords"].get(word, 0) + 1
    for word in methods:
        record.setdefault("methods", {})[word] = record["methods"].get(word, 0) + 1
    for field in ("keywords", "methods"):
        items = sorted(record.get(field, {}).items(), key=lambda kv: (-kv[1], kv[0]))[:MAX_KEYWORDS]
        record[field] = dict(items)
    record["count"] = record.get("count", 0) + 1
    record.setdefault("recent", []).append(
        {"date": date.today().isoformat(), "question": q_words, "methods": methods}
    )
    record["recent"] = record["recent"][-20:]


def role_memory_text(role: str) -> str:
    """内置下级导师（学科/职业/心理）自己的关键词记忆，喂进它的系统提示词。"""
    record = _load_role_memory().get(role) or {}
    if not record.get("keywords") and not record.get("methods"):
        return ""
    return (
        "问题关键词：" + _top(record.get("keywords", {})) + "\n"
        "用过的学习方法：" + _top(record.get("methods", {})) + "\n"
    )


def role_memory_public(role: str) -> dict:
    record = _load_role_memory().get(role) or {}
    return {
        "role": role,
        "count": record.get("count", 0),
        "keywords": _counts_to_list(record.get("keywords", {})),
        "methods": _counts_to_list(record.get("methods", {})),
    }


def absorb_role_answer(role: str, question: str, text: str) -> str:
    """内置下级导师的回答：取【本次关键词】行写入它的记忆，返回去掉该行的正文。"""
    q_words, methods, clean = parse_keywords(text)
    if not q_words and not methods:
        q_words = fallback_keywords(question)
    if q_words or methods:
        with lock.file_lock(ROLE_MEMORY + ".lock"):
            data = _load_role_memory()
            record = data.setdefault(role, {"keywords": {}, "methods": {}, "count": 0, "recent": []})
            _bump(record, q_words, methods)
            _write_role_memory(data)
    return clean


def tutor_prompt(
    tutor_id: str,
    question: str,
    brief: str = "",
    task: str = "",
    context: list[dict] | None = None,
) -> tuple[str, str]:
    """自定义导师的 system / user 提示词（流式与非流式共用）。"""
    tutors = _load()
    tutor = next((t for t in tutors if t.get("id") == tutor_id), None)
    if not tutor:
        raise ValueError("导师不存在")
    question = (question or "").strip()
    if len(question) < 2:
        raise ValueError("问题太短")
    user = question
    if brief or task or context:
        ctx = "\n".join(f"#{e.get('id')} {str(e.get('text', ''))[:80]}" for e in (context or []))
        user = (
            f"【主导师任务】{task or '根据简报回答，只做本职。'}\n"
            f"【主导师简报】{brief}\n"
            f"【可用经历】\n{ctx or '（无）'}\n"
            f"【用户问题】{question}"
        )
    return system_prompt(tutor), user


def finish_tutor_answer(tutor_id: str, question: str, raw: str) -> dict:
    """解析【本次关键词】、写入该导师的记忆，返回去掉关键词行的正文。"""
    question = (question or "").strip()
    q_words, methods, answer = parse_keywords(raw)
    if not q_words:
        q_words = fallback_keywords(question)

    with lock.file_lock(TUTORS + ".lock"):
        tutors = _load()
        tutor = next((t for t in tutors if t.get("id") == tutor_id), None)
        if not tutor:
            raise ValueError("导师不存在")
        _bump(tutor, q_words, methods)
        _write(tutors)
    return {"tutor": public(tutor), "answer": answer, "keywords": q_words, "methods": methods}


def ask_tutor(
    tutor_id: str,
    question: str,
    api_key: str | None = None,
    brief: str = "",
    task: str = "",
    context: list[dict] | None = None,
    attachments: list[dict] | None = None,
    extra_text: str = "",
) -> dict:
    system, user = tutor_prompt(tutor_id, question, brief, task, context)
    if extra_text:
        user += extra_text
    raw = llm.chat(
        system, user, temperature=0.5, max_tokens=2200, api_key=api_key, attachments=attachments
    )
    return finish_tutor_answer(tutor_id, question, raw)
