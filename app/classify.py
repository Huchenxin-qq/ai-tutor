"""信息分类：先定大类（学习/目标/能力/心理/约束/方法），再打标签。

规则优先（零成本），规则命中不了才调用模型；模型失败回退默认大类。
"""

from __future__ import annotations

import json
import os
import re

from . import llm

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TAXONOMY = os.path.join(BASE, "data", "taxonomy.json")

_CACHE: dict | None = None


def taxonomy() -> list[dict]:
    global _CACHE
    if _CACHE is None:
        with open(TAXONOMY, encoding="utf-8") as fh:
            _CACHE = json.load(fh)["categories"]
    return _CACHE


def names() -> dict[str, str]:
    return {c["key"]: c["name"] for c in taxonomy()}


def _tag_home() -> dict[str, str]:
    return {tag: c["key"] for c in taxonomy() for tag in c["tags"]}


def _compact(text: str) -> str:
    """去掉空白，避免「C 语言」这类写法漏掉词表命中。"""
    return re.sub(r"\s+", "", text or "")


def _rule(text: str, recent: dict[str, int] | None = None) -> dict | None:
    recent = recent or {}
    home = _tag_home()
    probe = _compact(text)
    hits: list[tuple[str, str]] = []
    for category in taxonomy():
        for tag in category["tags"]:
            if tag in probe:
                hits.append((category["key"], tag))
    if not hits:
        return None
    counts: dict[str, int] = {}
    first_pos: dict[str, int] = {}
    hot_cat: dict[str, int] = {}
    for key, tag in hits:
        counts[key] = counts.get(key, 0) + 1 + 0.5 * recent.get(tag, 0)
        pos = probe.find(tag)
        first_pos[key] = min(first_pos.get(key, pos), pos)
    for tag, count in recent.items():
        key = home.get(tag)
        if key:
            hot_cat[key] = hot_cat.get(key, 0) + count
    # 命中数相同时，取近期更热的大类；再相同则取文中先出现的
    best = max(counts, key=lambda k: (counts[k], hot_cat.get(k, 0), -first_pos[k]))
    tags: list[str] = []
    for key, tag in hits:
        if key == best and tag not in tags:
            tags.append(tag)
    boosted = {t: recent[t] for t in tags if recent.get(t)}
    return {"category": best, "tags": tags[:6], "source": "rule", "hot": boosted}


def _model(text: str, recent: dict[str, int] | None = None, api_key: str | None = None) -> dict:
    hot = "、".join(f"{tag}×{count}" for tag, count in sorted((recent or {}).items(), key=lambda kv: -kv[1])[:8])
    system = (
        "你是信息分类器。给定一段用户信息，从下面的大类里选一个，并打 2-5 个标签。\n"
        + json.dumps(
            [{"key": c["key"], "name": c["name"], "tags": c["tags"]} for c in taxonomy()],
            ensure_ascii=False,
        )
        + (f"\n用户近期关注：{hot}。若本次信息确实相关，优先使用这些标签。" if hot else "")
        + '\n只输出 JSON：{"category":"大类key","tags":["标签"]}，不要解释。'
    )
    raw = llm.chat(system, text, temperature=0, max_tokens=500, api_key=api_key)
    raw = re.sub(r"^```(?:json)?|```$", "", raw.strip(), flags=re.M).strip()
    data = json.loads(raw)
    keys = {c["key"] for c in taxonomy()}
    category = data.get("category")
    if category not in keys:
        raise ValueError("无效大类")
    tags = [str(t) for t in data.get("tags", [])][:6]
    return {"category": category, "tags": tags, "source": "model"}


def classify(text: str, recent: dict[str, int] | None = None, api_key: str | None = None) -> dict:
    text = (text or "").strip()
    result = _rule(text, recent)
    if not result and len(text) >= 8:
        try:
            result = _model(text, recent, api_key)
        except Exception:  # noqa: BLE001
            result = None
    if not result:
        result = {"category": "subject", "tags": [], "source": "default"}
    result["name"] = names().get(result["category"], result["category"])
    return result
