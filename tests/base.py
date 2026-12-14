"""测试公共夹具：把运行期数据重定向到临时目录，不碰 data/。"""

from __future__ import annotations

import os
import shutil
import tempfile
import unittest

from app import memory, plan, profile


class TempData(unittest.TestCase):
    def setUp(self) -> None:
        os.environ["LLM_MOCK"] = "1"
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.dir = self._tmp.name

        self._live = memory.LIVE
        self._data = plan.DATA
        self._plan = plan.PLAN
        self._history = plan.HISTORY
        self._profile = profile.PROFILE

        memory.LIVE = os.path.join(self.dir, "experiences.txt")
        plan.DATA = self.dir
        plan.PLAN = os.path.join(self.dir, "plan.json")
        plan.HISTORY = os.path.join(self.dir, "plan_history.jsonl")
        profile.PROFILE = os.path.join(self.dir, "profile.json")
        shutil.copyfile(memory.SEED, memory.LIVE)

    def tearDown(self) -> None:
        memory.LIVE = self._live
        plan.DATA = self._data
        plan.PLAN = self._plan
        plan.HISTORY = self._history
        profile.PROFILE = self._profile
