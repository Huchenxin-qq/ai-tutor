"""模型抽象层：默认 mock，配置了 LLM_API_KEY 才发真实请求。"""

from __future__ import annotations

import json
import os
import re
import threading
import urllib.error
import urllib.request

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_MODEL = "deepseek-chat"
USAGE = {
    "calls": 0, "prompt_tokens": 0, "completion_tokens": 0,
    "cache_hit_tokens": 0, "cache_miss_tokens": 0,
}
_LOCK = threading.Lock()


def usage_snapshot() -> dict:
    return dict(USAGE)


def usage_delta(before: dict) -> dict:
    return {key: USAGE[key] - before.get(key, 0) for key in USAGE}


def load_env(path: str | None = None) -> None:
    """读取项目根目录 .env（不覆盖已有环境变量）。"""
    path = path or os.path.join(BASE, ".env")
    if not os.path.exists(path):
        return
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def base_url() -> str:
    return os.environ.get("LLM_BASE_URL", "https://api.deepseek.com/v1").rstrip("/")


def model_name() -> str:
    return os.environ.get("LLM_MODEL", DEFAULT_MODEL)


def live_ready(api_key: str | None = None) -> bool:
    if os.environ.get("LLM_MOCK") == "1":
        return False
    return bool(api_key or _server_key())


def _server_key() -> str | None:
    if os.environ.get("ALLOW_SERVER_KEY") == "0":
        return None
    return os.environ.get("LLM_API_KEY")


def _messages(system: str, user: str, attachments: list[dict] | None = None) -> list[dict]:
    """构造 messages；有图片/文件附件时 user content 用 OpenAI 兼容的块数组。"""
    content: object = user
    if attachments:
        content = [{"type": "text", "text": user}, *attachments]
    return [{"role": "system", "content": system}, {"role": "user", "content": content}]


def chat(
    system: str,
    user: str,
    temperature: float = 0.6,
    max_tokens: int = 3000,
    api_key: str | None = None,
    attachments: list[dict] | None = None,
) -> str:
    """调用模型；推理模型的 reasoning 也计入 max_tokens，正文为空时自动加倍重试一次。"""
    key = api_key or _server_key()
    if not key or os.environ.get("LLM_MOCK") == "1":
        return mock_reply(system, user)

    budget = max_tokens
    for attempt in range(2):
        payload = {
            "model": model_name(),
            "messages": _messages(system, user, attachments),
            "temperature": temperature,
            "max_tokens": budget,
            "stream": False,
        }
        effort = os.environ.get("LLM_REASONING_EFFORT", "").strip()
        if effort:
            payload["reasoning_effort"] = effort
        req = urllib.request.Request(
            base_url() + "/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": "Bearer " + key,
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", "replace")[:300]
            raise RuntimeError(f"模型接口返回 {exc.code}：{body}") from exc
        except urllib.error.URLError as exc:
            raise RuntimeError(f"连不上模型接口（{base_url()}）：{exc.reason}") from exc

        try:
            choice = data["choices"][0]
            content = (choice["message"].get("content") or "").strip()
            finish = choice.get("finish_reason")
        except (KeyError, IndexError, TypeError) as exc:
            raise RuntimeError(f"模型返回格式异常：{str(data)[:300]}") from exc
        usage = data.get("usage") or {}
        _record_usage(usage)
        # 被截断也当作失败，加倍预算重来一次（推理模型的 reasoning 也占额度）
        if content and finish != "length":
            return content
        if attempt == 0 and budget < 8000:
            budget = min(8000, budget * 2)
            continue
        if content:
            return content
        break
    raise RuntimeError("模型没有返回正文（推理 token 耗尽了上限），请重试或调高 max_tokens")


def _record_usage(usage: dict) -> None:
    """累加一次调用的用量（DeepSeek 的缓存命中/未命中也计入）。"""
    usage = usage or {}
    with _LOCK:
        USAGE["calls"] += 1
        USAGE["prompt_tokens"] += usage.get("prompt_tokens") or 0
        USAGE["completion_tokens"] += usage.get("completion_tokens") or 0
        USAGE["cache_hit_tokens"] += usage.get("prompt_cache_hit_tokens") or 0
        USAGE["cache_miss_tokens"] += usage.get("prompt_cache_miss_tokens") or 0


def chat_stream(
    system: str,
    user: str,
    temperature: float = 0.6,
    max_tokens: int = 3000,
    api_key: str | None = None,
    attachments: list[dict] | None = None,
):
    """流式调用：逐段 yield 正文；mock 也按小段 yield。

    用 OpenAI 兼容的 stream + stream_options.include_usage；
    DeepSeek 在 [DONE] 前的最后一块给出 usage（可能不带新增正文）。
    """
    key = api_key or _server_key()
    if not key or os.environ.get("LLM_MOCK") == "1":
        text = mock_reply(system, user)
        for i in range(0, len(text), 12):
            yield text[i:i + 12]
        return

    payload = {
        "model": model_name(),
        "messages": _messages(system, user, attachments),
        "temperature": temperature,
        "max_tokens": max_tokens,
        "stream": True,
        "stream_options": {"include_usage": True},
    }
    effort = os.environ.get("LLM_REASONING_EFFORT", "").strip()
    if effort:
        payload["reasoning_effort"] = effort
    req = urllib.request.Request(
        base_url() + "/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": "Bearer " + key,
        },
        method="POST",
    )
    usage: dict = {}
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            for raw in resp:
                line = raw.decode("utf-8", "replace").strip()
                if not line.startswith("data:"):
                    continue
                chunk = line[5:].strip()
                if chunk == "[DONE]":
                    break
                try:
                    obj = json.loads(chunk)
                except json.JSONDecodeError:
                    continue
                if obj.get("usage"):
                    usage = obj["usage"]
                for choice in obj.get("choices") or []:
                    delta = choice.get("delta") or {}
                    content = delta.get("content")
                    if content:
                        yield content
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", "replace")[:300]
        raise RuntimeError(f"模型接口返回 {exc.code}：{body}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"连不上模型接口（{base_url()}）：{exc.reason}") from exc
    _record_usage(usage)


def mock_reply(system: str, user: str) -> str:
    if "【随附材料】" in user:
        return (
            "（mock 导师）已收到随附的图片/文档；真实模型会结合材料内容作答，这里给 mock 示例："
            "先复述材料里的关键信息 → 给一个最小步骤 → 留一道自测。\n\n"
            "【本次关键词】问题：图文材料、关键条件；方法：先复述再拆步"
        )
    if "【自定义导师设定】" in system:
        tone = ""
        if "【性格：傲娇】" in system:
            tone = "才、才不是特意为你讲的呢。\n"
        elif "【性格：毒舌】" in system:
            tone = "（敲黑板）这题卡在这儿，可别怪题目。\n"
        elif "【性格：温柔】" in system:
            tone = "别着急，我们一点点来。\n"
        elif "【性格：严谨】" in system:
            tone = "先核对前提，再下结论。\n"
        elif "【性格：幽默】" in system:
            tone = "来，把这题当成一个待拆的快递。\n"
        elif "【性格：元气】" in system:
            tone = "冲呀！今天也拿下它！\n"
        return (
            tone + "（mock 导师）先抓住你问题里的卡点：把它复述一遍 → 给一个最小步骤 → 留一道自测。\n\n"
            "【本次关键词】问题：极限、约分；方法：等价无穷小、洛必达法则"
        )
    if "画像更新 + 计划重排" in system:
        updates = {}
        if "时间" in user:
            updates["weekly_hours"] = "3-6 小时"
        if "两所" in user:
            updates["target"] = "两三个"
        return json.dumps(
            {
                "profile_updates": updates,
                "profile_reason": "mock 模式：按关键词模拟画像更新",
                "plan_change": "【观察】最近录入提到时间或院校变化。\n【调整】本周任务改为隔天 20–25 分钟一个单元。\n【下次检查】新问题是否仍在同一卡点。",
            },
            ensure_ascii=False,
        )
    if "画像更新" in system:
        updates = {}
        if "时间" in user:
            updates["weekly_hours"] = "3-6 小时"
        if "两所" in user:
            updates["target"] = "两三个"
        return json.dumps(
            {"updates": updates, "reason": "mock 模式：按关键词模拟画像更新"}, ensure_ascii=False
        )
    if "问题驱动重排" in system:
        return (
            "【观察】最近的提问仍集中在极限与考研方向，和原计划假设一致。\n"
            "【调整】维持主线；本周练习缩到 20–25 分钟一个单元，优先处理约分与等价无穷小判定。\n"
            "【下次检查】新问题是否还卡在同一处，自评是否从「不会」升到「半懂」。"
        )
    if "主导师（综合简报与派活）" in system:
        match = re.search(r"^- (t\d+)：(.+?)（", user, re.M)
        if match and "可派给的自定义导师" in user:
            tid = match.group(1)
            return (
                "【简报】目标：考研；卡点：极限相关概念；约束：每周 6–10 小时。\n"
                f"【派给】subject, {tid}\n"
                "subject：只讲概念与方法，不做心理判断。\n"
                f"{tid}：按你的 skill 讲清一个最小步骤，并标注依据。"
            )
        return (
            "【简报】目标：考研；卡点：概念；约束：时间少。\n"
            "【派给】subject\n"
            "subject：只讲概念与方法，不做心理判断。"
        )
    if "计划引擎" in system:
        return (
            "【四阶段路线】\n"
            "1. 第 1–2 周：补齐极限与导数的概念，每天 40 分钟，先看例题再复述。\n"
            "2. 第 3 周：专项做题 30 道，按错因归类，不追求数量。\n"
            "3. 第 4 周：每周一次小测，用「讲给别人听」检验掌握度。\n"
            "4. 第 5 周起：按复盘结果重排，薄弱点优先，已掌握的降频。\n"
            "【为什么这样排】依据画像：目标=考研、每周 6–10 小时、卡点在概念、近期压力偏高。"
        )
    if "苏格拉底" in system or "学科教学" in system:
        return (
            "【学科诊断】极限卡住多半不是计算问题，而是「ε-δ 语言」没建立直觉。\n"
            "【建议】先用图像和数列极限的例子建立直觉，再做 3 道标准题，最后口述定义。\n"
            "【边界】只讲方法与知识，不做心理判断。"
        )
    if "职业" in system:
        return (
            "【方向建议】目标院校还没定时，先按「专业实力 / 报录比 / 地域」三维度各列 2 所，两周内收窄。\n"
            "【下一步】把选择标准写进画像，后续计划按目标院校的科目要求调整。\n"
            "【边界】不了解你的完整背景，只给方法，不替你拍板。"
        )
    if "心理" in system:
        return (
            "【倾听】一边补基础一边担心方向，压力叠在一起确实容易睡不好。\n"
            "【方法】把「担心院校」和「学不会极限」分开写，每天只处理一件；睡前 10 分钟不做题。\n"
            "【边界】我不做诊断和治疗；持续影响睡眠请找学校心理中心或医生。"
        )
    return "【主导师】收到。我会先检索你的经历文档，按标签切片后再决定交给谁。"
