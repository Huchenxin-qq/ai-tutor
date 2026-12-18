from __future__ import annotations

import socket
import unittest
from unittest.mock import patch

from app import skills_fetch

PUBLIC = [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 443))]
LOOPBACK = [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("127.0.0.1", 443))]


class _Resp:
    def __init__(self, data: bytes, url: str, ctype: str = "text/plain; charset=utf-8"):
        self._data = data
        self._url = url
        self.headers = {"Content-Type": ctype}

    def read(self, n: int = -1) -> bytes:
        return self._data[:n] if n >= 0 else self._data

    def geturl(self) -> str:
        return self._url

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class SkillFetchTest(unittest.TestCase):
    def test_url_validation(self):
        for bad in ["", "file:///c:/x.txt", "ftp://example.com/a", "http://localhost/a", "http://a.local/x"]:
            with self.assertRaises(ValueError):
                skills_fetch._check_url(bad)
        with patch.object(skills_fetch.socket, "getaddrinfo", return_value=LOOPBACK):
            with self.assertRaises(ValueError):
                skills_fetch._check_url("https://evil.example.com/skill.md")

    def test_fetch_text_skill(self):
        text = "# 导师 skill\n" + "每次都先问学生卡在哪一步，再给最小提示。" * 3
        with patch.object(skills_fetch.socket, "getaddrinfo", return_value=PUBLIC), patch.object(
            skills_fetch.urllib.request, "urlopen", return_value=_Resp(text.encode("utf-8"), "https://example.com/skill.md")
        ):
            result = skills_fetch.fetch_skill("https://example.com/skill.md")
        self.assertEqual(result["chars"], len(text.strip()))
        self.assertEqual(result["text"], text.strip())

    def test_too_short_or_too_long(self):
        with patch.object(skills_fetch.socket, "getaddrinfo", return_value=PUBLIC):
            with patch.object(skills_fetch.urllib.request, "urlopen", return_value=_Resp(b"hi", "https://example.com/a")):
                with self.assertRaises(ValueError):
                    skills_fetch.fetch_skill("https://example.com/a")
            long_text = ("长" * (skills_fetch.MAX_CHARS + 10)).encode("utf-8")
            with patch.object(skills_fetch.urllib.request, "urlopen", return_value=_Resp(long_text, "https://example.com/b")):
                with self.assertRaises(ValueError):
                    skills_fetch.fetch_skill("https://example.com/b")

    def test_network_error_becomes_value_error(self):
        with patch.object(skills_fetch.socket, "getaddrinfo", return_value=PUBLIC), patch.object(
            skills_fetch.urllib.request, "urlopen", side_effect=OSError("boom")
        ):
            with self.assertRaises(ValueError):
                skills_fetch.fetch_skill("https://example.com/skill.md")


if __name__ == "__main__":
    unittest.main()
