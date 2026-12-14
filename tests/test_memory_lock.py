from __future__ import annotations

import threading
import unittest

from app import memory

from .base import TempData


class MemoryLockTest(TempData):
    def test_concurrent_add_keeps_every_entry(self):
        with open(memory.LIVE, "w", encoding="utf-8") as fh:
            fh.write("1|2026-12-01|self|method|打卡|normal|core|初始条目\n")

        threads = [
            threading.Thread(
                target=memory.add,
                args=("qa", "subject", ["并发"], "normal", f"并发写入 {i}"),
            )
            for i in range(30)
        ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()

        entries = memory.all_entries()
        self.assertEqual(len(entries), 31)
        self.assertEqual(len({entry["id"] for entry in entries}), 31)
        self.assertEqual(len({entry["text"] for entry in entries}), 31)


if __name__ == "__main__":
    unittest.main()
