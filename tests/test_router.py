from __future__ import annotations

import unittest
from unittest.mock import patch

from app import memory, router

from .base import TempData

ENTRIES = [
    "1|2026-12-01|self|subject|数学,极限|normal|core|极限基础薄弱，约分慢",
    "2|2026-12-02|self|psychology|睡不好,家里|sensitive|core|家里期望很高，最近睡不好",
    "3|2026-12-03|self|subject|C语言|normal|core|C 语言链表能听懂，指针还迷糊",
    "4|2026-12-04|self|subject|数学,极限|normal|minor|极限 0/0 型练了 3 道",
    "5|2026-12-05|self|subject|数学,极限|normal|minor|极限等价无穷小不敢用",
    "6|2026-12-06|self|subject|数学,极限|normal|minor|极限又做了 5 道",
    "7|2026-12-07|self|subject|数学,极限|normal|core|把极限题按错因归类",
]


class RouterTest(TempData):
    def setUp(self) -> None:
        super().setUp()
        with open(memory.LIVE, "w", encoding="utf-8") as fh:
            fh.write("\n".join(ENTRIES) + "\n")

    def test_route_and_space(self):
        self.assertEqual(router.route("高数极限学不会"), ["subject"])
        self.assertEqual(router.route("C 语言指针"), ["subject"])
        self.assertEqual(router.route("考研方向没定"), ["career"])

    def test_context_matches_spaced_c_language(self):
        ids = [entry["id"] for entry in router.context_for("C 语言指针总是搞不清")]
        self.assertIn(3, ids)

    def test_extra_tags_help_recall(self):
        # 问题里没有词表关键词，靠分类标签补召回
        ids = [entry["id"] for entry in router.context_for("链表看不懂", extra_tags=["C语言"])]
        self.assertIn(3, ids)

    def test_sensitive_needs_consent(self):
        without = {e["id"] for e in router.context_for("最近睡不好")}
        with_consent = {e["id"] for e in router.context_for("最近睡不好", consent_sensitive=True)}
        self.assertNotIn(2, without)
        self.assertIn(2, with_consent)

    def test_context_limit_six(self):
        picked = router.context_for("极限")
        self.assertLessEqual(len(picked), 6)
        self.assertTrue(picked)
        self.assertTrue(all(entry["matched"] for entry in picked))

    def test_context_limit_argument(self):
        self.assertEqual(len(router.context_for("极限", limit=2)), 2)

    def test_role_context_filter(self):
        sample = [
            {"id": 1, "type": "subject"},
            {"id": 2, "type": "psychology"},
            {"id": 3, "type": "goal"},
        ]
        self.assertEqual([e["id"] for e in router.context_for_role("subject", sample, limit=3)], [1])
        self.assertEqual([e["id"] for e in router.context_for_role("theory", sample, limit=2)], [1, 2])
        many = [{"id": i, "type": "subject"} for i in range(5)]
        self.assertEqual(len(router.context_for_role("subject", many, limit=3)), 3)

    def test_role_prompt_extra_text(self):
        _system, user = router.role_prompt(
            "subject", "这题怎么做", "简报", "任务", [], extra_text="\n\n【随附材料】图片：a.png"
        )
        self.assertIn("【随附材料】", user)

    def test_ask_role_passes_attachments(self):
        parts = [{"type": "image_url", "image_url": {"url": "data:image/png;base64,xx"}}]
        with patch.object(router.llm, "chat", return_value="答") as fake:
            out = router.ask_role(
                "subject", "看图", "简报", "任务", [], attachments=parts,
                extra_text="\n\n【随附材料】图片：a.png",
            )
        self.assertEqual(out, "答")
        self.assertEqual(fake.call_args.kwargs.get("attachments"), parts)
        self.assertIn("【随附材料】", fake.call_args.args[1])


if __name__ == "__main__":
    unittest.main()
