"""问卷与画像：字段在此定死。"""

from __future__ import annotations

import json
import os
import re

from . import llm, lock

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(BASE, "data")
SEED = os.path.join(DATA, "seed")
PROFILE = os.path.join(DATA, "profile.json")


def load_questionnaire() -> list[dict]:
    path = os.path.join(SEED, "questionnaire.json")
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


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
        field = q["maps"]
        value = answers[q["id"]]
        if field.endswith("[]"):
            profile.setdefault(field[:-2], []).append(value)
        else:
            profile[field] = value
    return profile


def save_profile(profile: dict) -> None:
    os.makedirs(DATA, exist_ok=True)
    with lock.file_lock(PROFILE + ".lock"):
        tmp = PROFILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(profile, fh, ensure_ascii=False, indent=2)
        os.replace(tmp, PROFILE)


def load_profile() -> dict | None:
    if not os.path.exists(PROFILE):
        return None
    with open(PROFILE, encoding="utf-8") as fh:
        return json.load(fh)


def clear_profile() -> None:
    with lock.file_lock(PROFILE + ".lock"):
        if os.path.exists(PROFILE):
            os.remove(PROFILE)


LIST_FIELDS = {"goals", "constraints", "subjects", "notes"}


def field_options() -> dict[str, list[str]]:
    """从问卷取每个字段的合法取值；notes 这类自由字段为空列表。"""
    options: dict[str, list[str]] = {}
    for question in load_questionnaire():
        field = question["maps"].removesuffix("[]")
        options.setdefault(field, question.get("options") or [])
    return options


def _parse_json(raw: str) -> dict:
    text = re.sub(r"^```(?:json)?|```$", "", (raw or "").strip(), flags=re.M).strip()
    return json.loads(text)


def update_from_text(profile: dict, text: str, api_key: str | None = None) -> dict:
    """用模型从一段新信息里抽取画像更新，只落在既有字段与既有取值上。"""
    with open(os.path.join(BASE, "skills", "profile_update.md"), encoding="utf-8") as fh:
        system = fh.read()
    user = "当前画像：\n" + json.dumps(profile, ensure_ascii=False, indent=2) + "\n\n新信息：" + text
    try:
        data = _parse_json(llm.chat(system, user, temperature=0, max_tokens=800, api_key=api_key))
    except Exception as exc:  # noqa: BLE001
        return {"profile": profile, "changes": [], "reason": f"画像未更新：{exc}", "source": "fallback"}

    updates = data.get("updates") if isinstance(data, dict) else None
    if not isinstance(updates, dict):
        return {"profile": profile, "changes": [], "reason": "画像未更新：返回格式异常", "source": "fallback"}

    options = field_options()
    changes: list[dict] = []
    for field, value in updates.items():
        if field not in options:
            continue
        allowed = options[field]
        before = profile.get(field)

        if field in LIST_FIELDS:
            values = value if isinstance(value, list) else [value]
            current = list(before or [])
            for item in values:
                item = str(item).strip()
                if not item:
                    continue
                if allowed and item not in allowed:
                    continue
                if item not in current:
                    current.append(item)
            if current != (before or []):
                profile[field] = current
                changes.append({"field": field, "before": before or [], "after": current})
        else:
            item = str(value).strip()
            if not item or (allowed and item not in allowed):
                continue
            if item != before:
                profile[field] = item
                changes.append({"field": field, "before": before, "after": item})

    if changes:
        save_profile(profile)
    reason = data.get("reason") or ("已更新画像" if changes else "无可更新信息")
    return {"profile": profile, "changes": changes, "reason": reason, "source": "model"}
