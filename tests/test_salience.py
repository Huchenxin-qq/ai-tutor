from __future__ import annotations

import unittest

from app import salience


class SalienceTest(unittest.TestCase):
    def test_trivial_is_skipped(self):
        self.assertEqual(salience.decide("谢谢", [], "qa")["tier"], "skip")

    def test_key_tag_becomes_core(self):
        result = salience.decide("打算考研，目标院校还没定", ["考研", "院校"], "qa")
        self.assertEqual(result["tier"], "core")
        self.assertIn("命中关键标签", result["reason"])

    def test_review_is_downgraded(self):
        result = salience.decide("学习 数学 40 分钟（半懂）", ["数学"], "review")
        self.assertNotEqual(result["tier"], "core")
        self.assertIn("例行打卡", result["reason"])

    def test_substantive_question_without_tags_is_kept(self):
        # 分类失败时没有标签，但这是一条完整问题，不能当寒暄丢掉
        question = "C 语言指针总是搞不清，链表题也写不出来"
        result = salience.decide(question, [], "qa")
        self.assertNotEqual(result["tier"], "skip")
        self.assertEqual(result["tier"], "minor")


if __name__ == "__main__":
    unittest.main()
