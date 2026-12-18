from __future__ import annotations

import json
import os
import unittest
from unittest.mock import patch

from app import brief, tutors

from .base import TempData


class TutorsTest(TempData):
    def setUp(self) -> None:
        super().setUp()
        self._data = tutors.DATA
        self._tutors = tutors.TUTORS
        self._role_memory = tutors.ROLE_MEMORY
        tutors.DATA = self.dir
        tutors.TUTORS = os.path.join(self.dir, "tutors.json")
        tutors.ROLE_MEMORY = os.path.join(self.dir, "role_memory.json")

    def tearDown(self) -> None:
        tutors.DATA = self._data
        tutors.TUTORS = self._tutors
        tutors.ROLE_MEMORY = self._role_memory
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

    def test_ask_with_attachments_and_extra_text(self):
        tutor = tutors.create_tutor("高数教练", "高等数学", "study-coach")
        parts = [{"type": "image_url", "image_url": {"url": "data:image/png;base64,xx"}}]
        with patch.object(tutors.llm, "chat", return_value="看清了。\n\n【本次关键词】问题：图像；方法：读图") as fake:
            result = tutors.ask_tutor(
                tutor["id"], "看看这张图", attachments=parts, extra_text="\n\n【随附材料】图片：图.png"
            )
        self.assertEqual(fake.call_args.kwargs.get("attachments"), parts)
        self.assertIn("【随附材料】", fake.call_args.args[1])
        self.assertEqual(result["answer"], "看清了。")

    def test_parse_and_fallback(self):
        words, methods, body = tutors.parse_keywords("正文\n\n【本次关键词】问题：极限、导数；方法：洛必达法则、泰勒展开")
        self.assertEqual(words, ["极限", "导数"])
        self.assertEqual(methods, ["洛必达法则", "泰勒展开"])
        self.assertEqual(body, "正文")
        self.assertEqual(tutors.parse_keywords("没有关键词行")[0], [])
        self.assertIn("极限", tutors.fallback_keywords("高数极限学不会"))

    def test_role_answer_is_absorbed_into_role_memory(self):
        raw = "先看约分这一步。\n\n【本次关键词】问题：极限、约分；方法：等价无穷小、洛必达法则"
        clean = tutors.absorb_role_answer("subject", "高数极限学不会", raw)
        self.assertEqual(clean, "先看约分这一步。")
        memory = tutors.role_memory_text("subject")
        self.assertIn("极限", memory)
        self.assertIn("等价无穷小", memory)
        self.assertEqual(tutors.role_memory_public("subject")["count"], 1)
        self.assertEqual(tutors.role_memory_text("career"), "")

    def test_role_answer_without_line_falls_back(self):
        clean = tutors.absorb_role_answer("subject", "高数极限学不会", "纯文字回答")
        self.assertEqual(clean, "纯文字回答")
        self.assertEqual(tutors.role_memory_public("subject")["count"], 1)
        self.assertIn("极限", tutors.role_memory_text("subject"))

    def test_brief_accepts_custom_tutor_id(self):
        text = "【简报】极限卡点\n【派给】subject, t1\nsubject：讲概念\nt1：用你的方法讲解"
        parsed = brief._parse(text, {}, [], ["t1"])
        self.assertEqual(parsed["roles"], ["subject", "t1"])
        self.assertEqual(parsed["tasks"]["t1"], "用你的方法讲解")
        rejected = brief._parse(text, {}, [], [])
        self.assertEqual(rejected["roles"], ["subject"])

    def test_ask_tutor_receives_brief_and_task(self):
        tutor = tutors.create_tutor("高数教练", "高等数学", "study-coach")
        with patch.object(tutors.llm, "chat", side_effect=lambda system, user, **kw: tutors.llm.mock_reply(system, user)) as fake:
            result = tutors.ask_tutor(
                tutor["id"], "极限 0/0 型怎么约分", brief="卡点在约分", task="只讲约分那一步",
                context=[{"id": 5, "text": "约分还慢"}],
            )
        system, user = fake.call_args[0][0], fake.call_args[0][1]
        self.assertIn("【主导师任务】只讲约分那一步", user)
        self.assertIn("【主导师简报】卡点在约分", user)
        self.assertIn("#5 约分还慢", user)
        self.assertIn("【自定义导师设定】", system)
        self.assertNotIn("【本次关键词】", result["answer"])

    def test_persona_create_update_and_prompt(self):
        self.assertIn("tsundere", {p["id"] for p in tutors.list_personas()})
        tutor = tutors.create_tutor("小傲", "高等数学", "study-coach", persona="tsundere")
        self.assertEqual(tutor["persona"], "tsundere")
        self.assertEqual(tutor["persona_name"], "傲娇")
        prompt = tutors.system_prompt(tutors._load()[0])
        self.assertIn("【性格：傲娇】", prompt)
        reply = tutors.ask_tutor(tutor["id"], "极限怎么算")
        self.assertIn("才、才不是", reply["answer"])
        updated = tutors.update_tutor(tutor["id"], "gentle")
        self.assertEqual(updated["persona_name"], "温柔")
        self.assertIn("【性格：温柔】", tutors.system_prompt(tutors._load()[0]))
        with self.assertRaises(ValueError):
            tutors.create_tutor("x", "y", persona="nope")
        with self.assertRaises(ValueError):
            tutors.update_tutor(tutor["id"], "nope")
        self.assertIsNone(tutors.update_tutor("t999", "gentle"))

    def test_default_persona_has_no_tone_line(self):
        tutor = tutors.create_tutor("小默", "高等数学", "study-coach")
        self.assertEqual(tutor["persona"], "default")
        self.assertNotIn("【性格：", tutors.system_prompt(tutors._load()[0]))


if __name__ == "__main__":
    unittest.main()
