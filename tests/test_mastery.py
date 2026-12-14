from __future__ import annotations

import unittest
from datetime import date

from app import mastery, memory

from .base import TempData


class MasteryTest(TempData):
    def setUp(self) -> None:
        super().setUp()
        today = date.today().isoformat()
        lines = [
            f"1|{today}|review|subject|数学|normal|core|学习 数学 40 分钟（半懂）",
            f"2|{today}|review|subject|数学|normal|minor|学习 数学 20 分钟（半懂）",
        ]
        with open(memory.LIVE, "w", encoding="utf-8") as fh:
            fh.write("\n".join(lines) + "\n")

    def test_formula(self):
        stats = {item["subject"]: item for item in mastery.stats()}
        # 60 分钟 × 0.6 + 0.6 × 50 = 66
        self.assertEqual(stats["数学"]["minutes"], 60)
        self.assertEqual(stats["数学"]["count"], 2)
        self.assertEqual(stats["数学"]["score"], 66)
        self.assertEqual(stats["英语"]["score"], 0)

    def test_cap_at_hundred(self):
        self.assertLessEqual(mastery.stats()[0]["score"], 100)


if __name__ == "__main__":
    unittest.main()
