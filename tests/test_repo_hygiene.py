"""
仓库卫生测试（test_repo_hygiene.py）

动机（2026-12-05 五问审计实测）：
README 里有 10 处测试口径数字，分散在开头 TL;DR、能力声明、命令注释、目录树和
live-check 表里，改一处忘一处就会自相矛盾 —— 实测当时 6 处仍写 `195`，
而套件已经是 199 条、测试文件是 8 个。

更严重的一处不是「过期」而是「引用在撒谎」：live-check 表把
`Report header test count = 195/195` 的出处指向 `docs/system-report.md:3`，
而那一行实际写的是 `189/189`。读者顺着指路牌去核对，只会看到反证
（AGENTS.md 铁律 1：数字必须能从落盘证据重算）。

本测试不抄数字，每次运行都按代码库重算，再做**双向**断言：
1. README 里描述**当前套件**的条数/文件数声明 == 实际；
2. README 里描述**历史报告**的条数声明 == `docs/system-report.md` 表头真写着的那个数；
3. README 里任何 `path:line` 引用所声称的值，必须真的出现在那一行。

判定「历史」的口径写在 `_is_historical_claim`：同一行里出现 `历史` / `historical`
或某个 `YYYY-MM-DD` 日期。这不是给测试开后门，而是承认「历史数字本来就该是旧值」；
但历史值只允许等于被引文件里的那个旧值，不许自己编一个。
"""

import ast
import glob
import os
import re
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
REPORT = PROJECT_ROOT / "docs" / "system-report.md"


def _count_test_functions(path: str) -> int:
    """数一个测试文件里 test_ 开头的函数（与实际被 unittest 收集的口径一致）。"""
    tree = ast.parse(Path(path).read_text(encoding="utf-8"))
    return sum(
        1
        for node in ast.walk(tree)
        if isinstance(node, ast.FunctionDef) and node.name.startswith("test_")
    )


def _actual_suite() -> tuple[int, int]:
    """返回 (测试文件数, 测试函数总数)，每次调用都从磁盘重算。"""
    files = sorted(glob.glob(os.path.join(PROJECT_ROOT, "tests", "test_*.py")))
    return len(files), sum(_count_test_functions(f) for f in files)


def _readme() -> str:
    return (PROJECT_ROOT / "README.md").read_text(encoding="utf-8")


def _report_header_count() -> int:
    """取 docs/system-report.md 表头声明的测试条数（`**测试**：189/189`）。"""
    line = REPORT.read_text(encoding="utf-8").splitlines()[2]
    m = re.search(r"测试\**\s*[：:]\s*(\d+)\s*/\s*(\d+)", line)
    assert m is not None, f"system-report.md:3 的表头里没找到「测试：N/M」：{line!r}"
    assert m.group(1) == m.group(2), f"表头自相矛盾：{line!r}"
    return int(m.group(1))


def _is_historical_claim(line: str) -> bool:
    """同一行带日期或「历史/historical」字样 → 该行的数字描述的是历史报告，不是当前套件。"""
    if "历史" in line or "historical" in line.lower():
        return True
    return re.search(r"\b20\d\d-\d\d-\d\d\b", line) is not None


def _count_claims(text: str) -> list[tuple[int, str, str]]:
    """抽出 README 里所有测试条数声明，返回 [(数字, 原文片段, 所在行)]。"""
    out = []
    patterns = (
        r"(\d+)\s*/\s*\d+\s*通过",   # 「195/195 通过」
        r"(\d+)\s*/\s*(\d+)\s*测试通过",  # 「189/189 测试通过」
        r"(\d+)\s*项单测",            # 「195 项单测」
        r"(\d+)\s*passed",           # 「195 passed」
        r"(\d+)\s*条测试",            # 「195 条测试」
    )
    for line in text.splitlines():
        for pat in patterns:
            for m in re.finditer(pat, line):
                out.append((int(m.group(1)), m.group(0), line))
    return out


def _file_count_claims(text: str) -> list[tuple[int, str, str]]:
    """抽出 README 里所有「tests/ 下有几个测试文件」的声明。"""
    out = []
    for line in text.splitlines():
        for m in re.finditer(r"(\d+)\s*个测试文件", line):
            out.append((int(m.group(1)), m.group(0), line))
        m = re.search(r"\|\s*Test files under `tests/`\s*\|\s*(\d+)\s*\|", line)
        if m:
            out.append((int(m.group(1)), m.group(0).strip(), line))
    return out


class TestReadmeTestCountsMatchSuite(unittest.TestCase):
    """README 声明的测试口径必须与代码库/历史报告实际一致"""

    def test_current_suite_claims_match_reality(self):
        """非历史行上的每一种条数声明都要等于实际条数"""
        _, total = _actual_suite()
        claims = _count_claims(_readme())
        self.assertTrue(claims, "README 里应至少有一处测试条数声明，否则本测试无对象")
        current = [(n, s) for n, s, line in claims if not _is_historical_claim(line)]
        self.assertTrue(current, "README 里应至少有一处描述当前套件的条数声明")
        bad = [(n, s) for n, s in current if n != total]
        self.assertEqual(
            bad,
            [],
            f"README 声明的当前测试条数与实际不符：{bad}，实际 {total} 条。"
            f"新增/删除测试后必须同步 README、eval/cases.jsonl 的 TST-01 与 TST 快照。",
        )

    def test_historical_claims_match_the_cited_report(self):
        """历史行上的条数声明必须等于 system-report 表头真写着的那个数"""
        header = _report_header_count()
        claims = _count_claims(_readme())
        hist = [(n, s) for n, s, line in claims if _is_historical_claim(line)]
        self.assertTrue(hist, "README 里应至少有一处引用历史测试口径，否则本测试无对象")
        bad = [(n, s) for n, s in hist if n != header]
        self.assertEqual(
            bad,
            [],
            f"README 的历史测试口径与 docs/system-report.md:3 表头的 {header}/… 不符：{bad}。"
            f"历史数字只允许等于被引文件里的旧值，不许自己编。",
        )

    def test_file_count_claims_match_reality(self):
        """README 里「N 个测试文件」/「N files」要等于实际文件数"""
        files, _ = _actual_suite()
        claims = _file_count_claims(_readme())
        self.assertTrue(claims, "README 里应至少有一处测试文件数声明")
        bad = [(n, s) for n, s, _ in claims if n != files]
        self.assertEqual(
            bad, [], f"README 声明的测试文件数与实际不符：{bad}，实际 {files} 个"
        )


class TestReadmeCitationsAreHonest(unittest.TestCase):
    """README 里的 path:line 引用，被引用的那一行必须真的支持该声明"""

    def test_cited_report_header_line_contains_the_claimed_number(self):
        """README 声称「报告表头测试数 = X」并引用 docs/system-report.md:LINE，
        那一行必须真的出现 X。"""
        text = _readme()
        m = re.search(
            r"\|\s*Report header test count\s*\|\s*`?([\d/]+)`?\s*\|\s*"
            r"`([^`:]+):(\d+)`\s*\|",
            text,
        )
        self.assertIsNotNone(
            m, "README 的 live-check 表里应有「Report header test count」一行并带 path:line 引用"
        )
        claimed_value, cited_path, cited_line = m.group(1), m.group(2), int(m.group(3))
        target = PROJECT_ROOT / cited_path
        self.assertTrue(target.is_file(), f"README 引用了不存在的文件：{cited_path}")
        lines = target.read_text(encoding="utf-8").splitlines()
        self.assertLessEqual(cited_line, len(lines), f"{cited_path} 只有 {len(lines)} 行")
        actual = lines[cited_line - 1]
        self.assertIn(
            claimed_value,
            actual,
            f"README 声称 {cited_path}:{cited_line} 写的是 {claimed_value}，"
            f"但该行实际是：{actual!r}",
        )


if __name__ == "__main__":
    unittest.main()
