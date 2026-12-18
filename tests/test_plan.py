from __future__ import annotations

import os
import threading
import unittest
from unittest.mock import patch

from app import plan

from .base import TempData


class PlanTest(TempData):
    def test_version_and_history(self):
        first = plan.save_plan("第一版计划", "初次生成")
        second = plan.save_plan("第二版计划", "打卡复盘")
        self.assertEqual(first["version"], 1)
        self.assertEqual(second["version"], 2)
        self.assertEqual(plan.load_plan(), "第二版计划")
        meta = plan.load_meta()
        self.assertNotIn("text", meta)
        self.assertEqual(meta["reason"], "打卡复盘")
        with open(plan.HISTORY, encoding="utf-8") as fh:
            self.assertEqual(len(fh.read().strip().splitlines()), 2)

    def test_concurrent_save_has_unique_versions(self):
        def work(index: int) -> None:
            plan.save_plan(f"计划 {index}", f"并发 {index}")

        threads = [threading.Thread(target=work, args=(i,)) for i in range(12)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()

        with open(plan.HISTORY, encoding="utf-8") as fh:
            lines = [line for line in fh.read().splitlines() if line.strip()]
        self.assertEqual(len(lines), 12)
        versions = [plan._read()["version"]]
        self.assertEqual(versions, [12])
        self.assertTrue(os.path.exists(plan.PLAN))

    def test_started_stays_fixed_across_replans(self):
        first = plan.save_plan("第一版计划", "初次生成")
        second = plan.save_plan("重排后的计划", "按最近提问重排")
        self.assertTrue(first["started"])
        self.assertEqual(second["started"], first["started"])
        self.assertEqual(plan.load_meta()["started"], first["started"])
        self.assertNotEqual(second["updated"], "")

    def test_qa_seen_is_read_back_for_auto_replan(self):
        plan.save_plan("第一版计划", "初次生成", qa_seen=10)
        self.assertEqual(plan._read()["qa_seen"], 10)
        with patch.object(plan, "qa_count", return_value=11):
            self.assertFalse(plan.question_replan_due(3))
        with patch.object(plan, "qa_count", return_value=12):
            self.assertFalse(plan.question_replan_due(3))
        with patch.object(plan, "qa_count", return_value=13):
            self.assertTrue(plan.question_replan_due(3))


if __name__ == "__main__":
    unittest.main()
