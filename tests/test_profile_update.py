from __future__ import annotations

import json
import unittest
from unittest.mock import patch

from app import profile

from .base import TempData

CURRENT = {
    "goals": ["考研"],
    "constraints": ["时间少"],
    "subjects": ["数学"],
    "notes": [],
    "level": "学过但忘",
    "weekly_hours": "6-10 小时",
    "target": "没定",
}


class ProfileUpdateTest(TempData):
    def setUp(self) -> None:
        super().setUp()
        profile.save_profile(dict(CURRENT))

    def test_updates_only_allowed_fields(self):
        reply = json.dumps(
            {
                "updates": {
                    "weekly_hours": "3-6 小时",
                    "goals": ["考研", "就业"],
                    "bad_field": "忽略我",
                },
                "reason": "时间变少",
            },
            ensure_ascii=False,
        )
        with patch.object(profile.llm, "chat", return_value=reply):
            result = profile.update_from_text(dict(CURRENT), "每天只有一小时，也在考虑就业")
        fields = {item["field"] for item in result["changes"]}
        self.assertEqual(fields, {"weekly_hours", "goals"})
        self.assertEqual(result["profile"]["weekly_hours"], "3-6 小时")
        self.assertEqual(result["profile"]["goals"], ["考研", "就业"])
        self.assertNotIn("bad_field", result["profile"])
        self.assertEqual(profile.load_profile()["weekly_hours"], "3-6 小时")

    def test_invalid_value_is_ignored(self):
        reply = json.dumps({"updates": {"target": "火星", "weekly_hours": "99 小时"}}, ensure_ascii=False)
        with patch.object(profile.llm, "chat", return_value=reply):
            result = profile.update_from_text(dict(CURRENT), "随便说说")
        self.assertEqual(result["changes"], [])
        self.assertEqual(result["profile"]["target"], "没定")

    def test_bad_json_falls_back(self):
        with patch.object(profile.llm, "chat", return_value="不是 JSON"):
            result = profile.update_from_text(dict(CURRENT), "今天天气不错")
        self.assertEqual(result["changes"], [])
        self.assertEqual(result["source"], "fallback")

    def test_list_deduplicates(self):
        current = dict(CURRENT, goals=["考研"])
        reply = json.dumps({"updates": {"goals": ["考研", "就业"]}}, ensure_ascii=False)
        with patch.object(profile.llm, "chat", return_value=reply):
            result = profile.update_from_text(current, "也在看就业")
        self.assertEqual(result["profile"]["goals"], ["考研", "就业"])


if __name__ == "__main__":
    unittest.main()
