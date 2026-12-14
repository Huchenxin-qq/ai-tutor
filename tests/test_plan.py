from __future__ import annotations

import os
import threading
import unittest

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


if __name__ == "__main__":
    unittest.main()
