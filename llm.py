"""模型抽象层：默认 mock，配置了 LLM_API_KEY 才发真实请求。

接口统一走 OpenAI 兼容格式，换 DeepSeek / 通义 / 智谱 / Kimi 只改环境变量。
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request

DEFAULT_MODEL = "deepseek-chat"


def base_url() -> str:
    return os.environ.get("LLM_BASE_URL", "https://api.deepseek.com/v1").rstrip("/")


def model_name() -> str:
    return os.environ.get("LLM_MODEL", DEFAULT_MODEL)


def live_ready() -> bool:
    return bool(os.environ.get("LLM_API_KEY"))


def chat(system: str, user: str, temperature: float = 0.6, max_tokens: int = 900) -> str:
    """返回模型文本；未配置 key 时走 mock。"""
    if not live_ready():
        return mock_reply(system, user)

    payload = {
        "model": model_name(),
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "temperature": temperature,
        "max_tokens": max_tokens,
        "stream": False,
    }
    req = urllib.request.Request(
        base_url() + "/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": "Bearer " + os.environ["LLM_API_KEY"],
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
        return data["choices"][0]["message"]["content"].strip()
    except (KeyError, IndexError, TypeError) as exc:
        raise RuntimeError(f"模型返回格式异常：{str(data)[:300]}") from exc


def mock_reply(system: str, user: str) -> str:
    """离线演示用：按角色返回结构稳定的占位回答，不联网、不需要 key。"""
    if "计划引擎" in system or "阶段路线" in system:
        return (
            "【四阶段路线】\n"
            "1. 第 1–2 周：补齐极限与导数的概念，每天 40 分钟，先看例题再复述。\n"
            "2. 第 3 周：专项做题 30 道，按错因归类，不追求数量。\n"
            "3. 第 4 周：每周一次小测，用「讲给别人听」检验掌握度。\n"
            "4. 第 5 周起：按复盘结果重排，薄弱点优先，已掌握的降频。\n"
            "【为什么这样排】依据画像：目标=考研、每周 6–10 小时、卡点在概念、近期压力偏高。"
        )
    if "学科" in system:
        return (
            "【学科诊断】极限卡住多半不是计算问题，而是「ε-δ 语言」没建立直觉。\n"
            "【建议】先用图像和数列极限的例子建立直觉，再做 3 道标准题，最后口述定义。\n"
            "【边界】只讲方法与知识，不做心理判断。"
        )
    if "职业" in system:
        return (
            "【方向建议】目标院校还没定时，先按「专业实力 / 报录比 / 地域」三维度各列 2 所，两周内收窄到 2 所。\n"
            "【下一步】用一次复盘把选择标准写进画像，后续计划按目标院校的科目要求调整。\n"
            "【边界】不了解你的完整背景，这里只给方法，不替你拍板。"
        )
    if "心理" in system:
        return (
            "【倾听】一边补基础一边担心方向，压力叠在一起确实容易睡不好。\n"
            "【方法】把「担心院校」和「学不会极限」分开写下来，每天只处理一件；睡前 10 分钟不做题。\n"
            "【边界】我不做诊断和治疗；如果持续影响睡眠或情绪，请联系学校心理中心或医生。"
        )
    return (
        "【主导师】收到。我会先检索你的经历文档，按标签切片后再决定交给谁。\n"
        "【说明】当前是 mock 模式，配置 LLM_API_KEY 后会换成真实模型输出。"
    )
