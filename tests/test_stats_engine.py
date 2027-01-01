"""
测试统计引擎的 APA 表述与效应量边界（test_stats_engine.py）

回归背景（2026-12-05）：run_test() 的 t 检验 apa_text 两个分支都拼「无显著」，
p=0.000 的显著结果也被写成「无显著组间差异」，生成的正文会自相矛盾。
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.stats_engine import StatsEngine


class TestTTestApaText(unittest.TestCase):
    def setUp(self):
        self.engine = StatsEngine()

    def test_significant_result_says_significant(self):
        # 两组差异极大：p≈0，必须写「存在显著」
        data = [[1.0, 10.0], [1.1, 10.2], [0.9, 10.1], [1.05, 9.8]]
        r = self.engine.run_test(data, ["x", "y"], "ttest", "x", "y")
        self.assertLess(r["p_value"], 0.05)
        self.assertIn("存在显著", r["apa_text"])
        self.assertNotIn("无显著", r["apa_text"])
        self.assertIn("t(6)", r["apa_text"])

    def test_nonsignificant_result_says_nonsignificant(self):
        # 两组几乎重合：p≈0.94，必须写「无显著」
        data = [[1, 1.1], [2, 2.2], [3, 2.9], [4, 4.1]]
        r = self.engine.run_test(data, ["x", "y"], "ttest", "x", "y")
        self.assertGreater(r["p_value"], 0.05)
        self.assertIn("无显著", r["apa_text"])
        self.assertNotIn("存在显著", r["apa_text"])


class TestCohensD(unittest.TestCase):
    def test_zero_variance_returns_zero(self):
        # 两组都是常数且相等 → 合并标准差 0，不能返回 inf/nan
        r = StatsEngine().run_test([[5, 5], [5, 5], [5, 5], [5, 5]],
                                   ["x", "y"], "ttest", "x", "y")
        self.assertEqual(r["cohens_d"], 0.0)


if __name__ == "__main__":
    unittest.main()
