"""从网址抓取在线 skill（Markdown / 纯文本）。

只允许公网 http(s)，限制大小与超时，拒绝本机/内网地址；抓到的文本交给用户确认后再创建导师。
"""

from __future__ import annotations

import ipaddress
import socket
import urllib.parse
import urllib.request

MAX_BYTES = 200_000
MAX_CHARS = 8000
TIMEOUT = 10
UA = "ai-tutor/1.0 (local learning app)"


def _check_url(url: str) -> str:
    url = (url or "").strip()
    if not url:
        raise ValueError("请填网址")
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise ValueError("只支持 http/https 网址")
    host = parsed.hostname.lower().rstrip(".")
    if host == "localhost" or host.endswith(".local") or host.endswith(".internal"):
        raise ValueError("不允许本机/内网地址")
    port = parsed.port or (443 if parsed.scheme == "https" else 80)
    try:
        infos = socket.getaddrinfo(host, port, proto=socket.IPPROTO_TCP)
    except OSError as exc:
        raise ValueError("域名解析失败") from exc
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast or ip.is_unspecified:
            raise ValueError("不允许本机/内网地址")
    return url


def fetch_skill(url: str) -> dict:
    url = _check_url(url)
    req = urllib.request.Request(
        url, headers={"User-Agent": UA, "Accept": "text/plain, text/markdown, */*"}
    )
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            final_url = resp.geturl()
            raw = resp.read(MAX_BYTES + 1)
    except ValueError:
        raise
    except Exception as exc:  # noqa: BLE001
        raise ValueError(f"抓取失败：{exc}") from exc
    if final_url and final_url != url:
        _check_url(final_url)
    if len(raw) > MAX_BYTES:
        raise ValueError("文件太大（上限约 200KB）")
    text = raw.decode("utf-8", "replace").replace("\r\n", "\n").strip()
    if "\x00" in text or text.count("\ufffd") > max(10, len(text) // 50):
        raise ValueError("这不是文本文件")
    if len(text) < 20:
        raise ValueError("内容太短，不像一份 skill")
    if len(text) > MAX_CHARS:
        raise ValueError(f"skill 太长（{len(text)} 字，上限 {MAX_CHARS} 字）")
    return {"url": url, "text": text, "chars": len(text)}
