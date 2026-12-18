from __future__ import annotations

import json
import os
import unittest

from app import tutors

from .base import TempData


class TutorsTest(TempData):
    def setUp(self) -> None:
        super().setUp()
        self._data = tutors.DATA
        self._tutors = tutors.TUTORS
        tutors.DATA = self.dir
        tutors.TUTORS = os.path.join(self.dir, "tutors.json")

    def tearDown(self) -> None:
        tutors.DATA = self._data
        tutors.TUTORS = self._tutors
        super().tearDown()

    def test_create_validate_and_delete(self):
        tutor = tutors.create_tutor("高数教练", "高等数学", "study-coach")
        self.assertEqual(tutor["id"], "t1")
        self.assertEqual(tutor["count"], 0)
        self.assertEqual(len(tutors.list_tutors()), 1)
        with self.assertRaises(ValueError):
            tutors.create_tutor("", "数学")
        with self.assertRaises(ValueError):
            tutors.create_tutor("某人", "数学", "not-a-skill")
        with self.assertRaises(ValueError):
            tutors.create_tutor("某人", "数学", "custom", "太短")
        self.assertTrue(tutors.delete_tutor("t1"))
        self.assertEqual(tutors.list_tutors(), [])

    def test_skills_include_builtin_and_custom(self):
        ids = {item["id"] for item in tutors.list_skills()}
        self.assertTrue({"study-coach", "bloom-tutor", "custom"} <= ids)

    def test_ask_records_only_keywords(self):
        tutor = tutors.create_tutor("高数教练", "高等数学", "study-coach")
        question = "这道极限题用等价无穷小为什么不敢替换？"
        result = tutors.ask_tutor(tutor["id"], question)
        self.assertIn("极限", result["keywords"])
        self.assertTrue(result["methods"])
        self.assertNotIn("【本次关键词】", result["answer"])
        stored = tutors.list_tutors()[0]
        self.assertEqual(stored["count"], 1)
        words = {item["word"]: item["count"] for item in stored["keywords"]}
        self.assertEqual(words.get("极限"), 1)
        with open(tutors.TUTORS, encoding="utf-8") as fh:
            raw = fh.read()
        self.assertNotIn(question, raw)  # 导师记忆里不存问题原文

    def test_second_ask_grows_counts(self):
        tutor = tutors.create_tutor("高数教练", "高等数学", "study-coach")
        tutors.ask_tutor(tutor["id"], "极限 0/0 型怎么约分")
        tutors.ask_tutor(tutor["id"], "洛必达法则什么时候用")
        stored = tutors.list_tutors()[0]
        words = {item["word"]: item["count"] for item in stored["keywords"]}
        self.assertEqual(stored["count"], 2)
        self.assertEqual(words.get("极限"), 2)

    def test_prompt_carries_memory_keywords(self):
        tutor = tutors.create_tutor("高数教练", "高等数学", "study-coach")
        tutors.ask_tutor(tutor["id"], "极限 0/0 型怎么约分")
        stored = tutors._load()[0]
        prompt = tutors.system_prompt(stored)
        self.assertIn("【自定义导师设定】", prompt)
        self.assertIn("问题关键词：极限", prompt)
        self.assertIn("等价无穷小", prompt)
        self.assertIn("高数教练", prompt)

    def test_parse_and_fallback(self):
        words, methods, body = tutors.parse_keywords("正文\n\n【本次关键词】问题：极限、导数；方法：洛必达法则、泰勒展开")
        self.assertEqual(words, ["极限", "导数"])
        self.assertEqual(methods, ["洛必达法则", "泰勒展开"])
        self.assertEqual(body, "正文")
        self.assertEqual(tutors.parse_keywords("没有关键词行")[0], [])
        self.assertIn("极限", tutors.fallback_keywords("高数极限学不会"))


if __name__ == "__main__":
    unittest.main()
