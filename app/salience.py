"""信息重要度：决定一条信息进核心层、次要层，还是直接不存。

规则透明，答辩可解释：
- 寒暄、过短、纯语气词 → skip
- 命中目标/心理/约束标签 → 加分
- 例行打卡 → 减分（进次要层，但掌握度仍会统计）
- 与最近条目重复 → 减分
"""

from __future__ import annotations

from . import memory

CORE_TAGS = {"考研", "院校", "就业", "方向", "焦虑", "压力", "失眠", "睡不好", "时间少", "基础差", "家庭", "家里"}
TRIVIAL = {"好", "好的", "谢谢", "嗯", "哦", "收到", "ok", "OK", "行", "可以", "在吗", "哈哈", "哈哈哈", "随便", "都行"}


def _recent_texts(limit: int = 20) -> list[str]:
    entries = memory.all_entries()[-limit:]
    return [e["text"] for e in entries]


def decide(text: str, tags: list[str], source: str = "qa") -> dict:
    content = (text or "").strip()
    if len(content) <= 3 or content in TRIVIAL:
        return {"tier": "skip", "score": 0.0, "reason": "寒暄或过短"}

    score = 0.5
    reasons = []
    if any(tag in CORE_TAGS for tag in tags):
        score += 0.25
        reasons.append("命中关键标签")
    elif tags:
        score += 0.1
        reasons.append("有标签")
    # 12 字以上已算一条完整的问题；分类失败时不能因此被当成寒暄丢掉
    if len(content) >= 12:
        score += 0.1
        reasons.append("信息量足够")
    if len(content) <= 6:
        score -= 0.2
        reasons.append("偏短")
    if not tags:
        score -= 0.2
        reasons.append("无标签")
    if source == "review":
        score -= 0.2
        reasons.append("例行打卡")
    if content in _recent_texts():
        score -= 0.25
        reasons.append("与最近记录重复")

    if score <= 0.3:
        tier = "skip"
    elif score < 0.6:
        tier = "minor"
    else:
        tier = "core"
    return {"tier": tier, "score": round(max(0.0, min(1.0, score)), 2), "reason": "、".join(reasons) or "常规"}
