"""
文献检索器测试（test_reference_fetcher.py）

动机（2026-12-05 五问审计实测）：
`core/reference_fetcher.py:35` 的类 docstring 与 `README.md:28/41` 都宣称
「内置 LRU 缓存避免重复 API 请求」，`_cache` 与 `_get_cached`/`_set_cache`
也都写好了 —— 但全仓没有任何一处调用它们（`grep -rn "_get_cached\\|_set_cache"
--include=*.py` 只命中定义本身）。结果是**缓存从未生效**：同一组关键词重复检索
每次都重新打 API，而且每次都要付 `_throttle` 的 ≥3 秒限流等待
（`core/reference_fetcher.py:293-304`，`_min_request_interval = 3.0`）。

本测试不去测网络，而是把「打 API 的那一层」换成计数器，断言：
同一组关键词检索两次，底层只允许被调用一次。

注意：这里刻意不去断言缓存的具体键格式或容量，只断言「重复检索不该再打 API」，
因为那才是 README 承诺给用户的行为。
"""

import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.models import Reference
from core.reference_fetcher import ReferenceFetcher


def _fake_ref(title: str, year: int = 2021) -> Reference:
    return Reference(
        key=f"Test{year}",
        title=title,
        authors=["张三", "李四"],
        year=year,
        venue="测试学报",
        doi="10.0000/test",
        url="https://example.invalid/x",
        abstract=f"{title} 的摘要",
    )


class TestRepeatedQueryUsesCache(unittest.TestCase):
    """同一组关键词重复检索时，不应重复请求上游 API"""

    def setUp(self):
        # 清空类级缓存，避免用例互相污染
        ReferenceFetcher._cache.clear()

    def test_second_identical_query_does_not_hit_api_again(self):
        fetcher = ReferenceFetcher()
        payload = [_fake_ref("卷积网络的特征提取研究")]

        with mock.patch.object(
            ReferenceFetcher, "_search_semantic_scholar", return_value=payload
        ) as spy_ss, mock.patch.object(
            ReferenceFetcher, "_search_crossref", return_value=[]
        ) as spy_cr:
            first = fetcher.fetch_by_keywords(["卷积网络", "特征提取"])
            second = fetcher.fetch_by_keywords(["卷积网络", "特征提取"])

        self.assertEqual(len(first), 1, "第一次检索应返回 1 篇")
        self.assertEqual(
            len(second), 1, "第二次检索应同样返回 1 篇（缓存命中也要还原结果）"
        )
        total_calls = spy_ss.call_count + spy_cr.call_count
        self.assertEqual(
            total_calls,
            1,
            f"同一组关键词检索两次，上游 API 只应被请求 1 次，实际 {total_calls} 次"
            f"（Semantic Scholar {spy_ss.call_count} 次、Crossref {spy_cr.call_count} 次）。"
            f"README 宣称的 LRU 缓存没有生效，每次重复检索还要多等 3 秒限流。",
        )

    def test_different_keywords_are_not_served_from_cache(self):
        """反证：缓存不许把不同关键词的查询合并成一次（否则本测试就是装饰）"""
        fetcher = ReferenceFetcher()

        def fake_ss(query: str, limit: int):
            return [_fake_ref(f"{query} 相关研究")]

        with mock.patch.object(
            ReferenceFetcher, "_search_semantic_scholar", side_effect=fake_ss
        ) as spy:
            a = fetcher.fetch_by_keywords(["卷积网络", "特征提取"])
            b = fetcher.fetch_by_keywords(["知识图谱", "关系推理"])

        self.assertEqual(spy.call_count, 2, "不同关键词必须各自请求一次")
        self.assertNotEqual(a[0].title, b[0].title, "不同关键词不该拿到同一批结果")


if __name__ == "__main__":
    unittest.main()
