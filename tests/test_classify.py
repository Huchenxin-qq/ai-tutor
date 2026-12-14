from __future__ import annotations

import unittest

from app import classify


class ClassifyTest(unittest.TestCase):
    def test_rule_hits_subject(self):
        result = classify.classify("我高数极限学不会")
        self.assertEqual(result["source"], "rule")
        self.assertEqual(result["category"], "subject")
        self.assertIn("高数", result["tags"])
        self.assertIn("极限", result["tags"])

    def test_space_in_c_language(self):
        # 「C 语言」中间有空格也要命中词表，不能退化成模型或默认大类
        result = classify.classify("C 语言指针总是搞不清")
        self.assertEqual(result["source"], "rule")
        self.assertIn("C语言", result["tags"])

    def test_empty_text_falls_back(self):
        result = classify.classify("")
        self.assertEqual(result["source"], "default")
        self.assertEqual(result["category"], "subject")
        self.assertEqual(result["tags"], [])


if __name__ == "__main__":
    unittest.main()
