"""问卷与画像：字段在此定死。"""

from __future__ import annotations

import json
import os

from . import lock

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
