"""主导师综合简报：压缩上下文、决定派给谁、下发任务。

下级只拿简报和任务卡，不拿完整画像与原文，用来节省 token。
模型失败时回退到规则版，保证主链路不断。
"""

from __future__ import annotations

import json
import os
import re

from . import llm, router

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _fallback(question: str, profile: dict, entries: list[dict]) -> dict:
    roles = router.route(question) or ["subject"]
    summary = (
        f"目标：{'/'.join(profile.get('goals') or []) or '未填'}；"
        f"水平：{profile.get('level', '未填')}；"
        f"每周：{profile.get('weekly_hours', '未填')}；"
        f"卡点：{profile.get('weak', '未填')}；相关经历 {len(entries)} 条。"
    )
    tasks = {role: "根据简报回答，只做本职，末尾标注依据。" for role in roles}
    return {"summary": summary, "roles": roles, "tasks": tasks, "source": "fallback"}


def _parse(text: str, profile: dict, entries: list[dict], allowed_roles: list[str] | None = None) -> dict | None:
    summary = ""
    roles: list[str] = []
    tasks: dict[str, str] = {}
    allowed = set(router.ROLE_ORDER) | set(allowed_roles or [])
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("【简报】"):
            summary = line[len("【简报】"):].strip()
            continue
        if line.startswith("【派给】"):
            raw = line[len("【派给】"):].strip()
            roles = [r for r in re.split(r"[,，、\s]+", raw) if r in allowed]
            continue
        sep = "：" if "：" in line else (":" if ":" in line else "")
        if sep:
            key, _, value = line.partition(sep)
            key = key.strip()
            if key in allowed and value.strip():
                tasks[key] = value.strip()

    if not summary:
        return None
    if not roles and "none" not in text.lower():
        roles = router.route(summary)
    for role in roles:
        tasks.setdefault(role, "根据简报回答，只做本职，末尾标注依据。")
    return {"summary": summary, "roles": roles, "tasks": tasks, "source": "model"}


def build(
    question: str,
    profile: dict,
    entries: list[dict],
    api_key: str | None = None,
    tutor_options: list[dict] | None = None,
    attachments: list[dict] | None = None,
    extra_text: str = "",
) -> dict:
    with open(os.path.join(BASE, "skills", "brief.md"), encoding="utf-8") as fh:
        system = fh.read()
    tutor_options = tutor_options or []
    slim = [
        {"id": e["id"], "date": e["date"], "type": e["type"], "tags": e["tags"], "text": e["text"][:120]}
        for e in entries
    ]
    # 把不常变的画像放最前面，问题放最后：更利于 DeepSeek 的前缀缓存命中
    user = (
        f"画像：\n{json.dumps(profile, ensure_ascii=False)}\n\n"
        f"可用经历：\n{json.dumps(slim, ensure_ascii=False)}"
    )
    if tutor_options:
        user += "\n\n可派给的自定义导师（id：名字（领域），只在问题与领域相关时才派）：\n" + "\n".join(
            f"- {t['id']}：{t['name']}（{t.get('domain', '')}）" for t in tutor_options
        )
    user += f"\n\n用户问题：{question}"
    if extra_text:
        user += extra_text
    try:
        text = llm.chat(
            system, user, temperature=0.2, max_tokens=500, api_key=api_key, attachments=attachments
        )
        return _parse(text, profile, entries, [t["id"] for t in tutor_options]) or _fallback(question, profile, entries)
    except Exception:  # noqa: BLE001
        return _fallback(question, profile, entries)
