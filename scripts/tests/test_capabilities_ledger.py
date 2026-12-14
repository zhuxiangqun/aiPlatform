"""CAPABILITIES 插入锚点：不写叙事表、缺表不插、自动行不是 ✅。"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

from capabilities_ledger import (  # noqa: E402
    AUTO_RECEIPT_STATUS,
    PIPE_SAFE,
    RECEIPTS_FILENAME,
    capability_table_has_name,
    check_receipts_export_ok,
    ensure_capability_separators,
    export_receipts_file,
    fix_swapped_note_impl,
    insert_capability_row,
    iter_capability_row_issues,
    load_capabilities_text,
    move_receipts_to_appendix,
    parse_cap_cells,
    pending_row,
    relabel_auto_receipt_status,
    rewrite_basename_paths,
    sanitize_capability_pipes,
)


class TestCapabilitiesLedger(unittest.TestCase):
    def test_ensure_seps_only_on_cap_tables(self):
        src = (
            "### 三层结构\n"
            "| 层级 | 作用 | 实现 |\n"
            "| :--- | :--- | :--- |\n"
            "| Wiki | 知识 | Graph |\n"
            "\n"
            "## 一、Harness 执行引擎\n"
            "| 能力 | 位置 | 状态 | 说明 | 实施状态 |\n"
            "| foo | `a.py` | ✅ | x | 已合入 |\n"
        )
        new, n = ensure_capability_separators(src)
        self.assertEqual(n, 1)
        self.assertIn("| :--- | :--- | :--- | :--- | :--- |", new)
        self.assertIn("| Wiki | 知识 | Graph |", new)

    def test_insert_after_header_not_into_narrative(self):
        src = (
            "## 系统架构：三层 + 三循环\n"
            "| 层级 | 作用 | 实现 |\n"
            "| :--- | :--- | :--- |\n"
            "| Wiki | 知识 | Graph |\n"
            "\n"
            "## 一、Harness 执行引擎\n"
            "| 能力 | 位置 | 状态 | 说明 | 实施状态 |\n"
            "| old | `a.py` | ✅ | x | 已合入 |\n"
            "\n"
            "## 二、记忆子系统\n"
            "| 能力 | 位置 | 状态 | 说明 | 实施状态 |\n"
            "| mem | `m.py` | ✅ | x | 已合入 |\n"
        )
        new, st = insert_capability_row(
            src, heading="## 一、Harness 执行引擎", name="renew_x", path="core/x.py"
        )
        self.assertEqual(st, "inserted")
        harness = new.split("## 二、")[0]
        self.assertIn("| renew_x |", harness)
        self.assertNotIn("| renew_x |", new.split("## 系统架构")[1].split("## 一、")[0])
        self.assertIn("待确认章节与接线", new)
        self.assertNotIn("| renew_x | `core/x.py` | ✅ |", new)

    def test_refuse_narrative_heading(self):
        src = "## 系统架构：三层 + 三循环\n| 层级 | 作用 | 实现 |\n"
        new, st = insert_capability_row(
            src, heading="## 系统架构：三层 + 三循环", name="leak", path="x.py"
        )
        self.assertEqual(st, "no_heading")
        self.assertEqual(new, src)

    def test_no_table_no_insert(self):
        src = "## 一、Harness 执行引擎\n\n散文。\n"
        new, st = insert_capability_row(
            src, heading="## 一、Harness 执行引擎", name="x", path="x.py"
        )
        self.assertEqual(st, "no_table")
        self.assertEqual(new, src)

    def test_table_has_name_exact_cell_not_substring(self):
        src = (
            "## 一、Harness 执行引擎\n"
            "| 能力 | 位置 | 状态 | 说明 | 实施状态 |\n"
            "| :--- | :--- | :--- | :--- | :--- |\n"
            "| rate_limit | `a.py` | ✅ | x | 已合入 |\n"
            "散文里写 gate 和 rate。\n"
        )
        self.assertTrue(capability_table_has_name(src, "rate_limit"))
        self.assertFalse(capability_table_has_name(src, "rate"))
        self.assertFalse(capability_table_has_name(src, "gate"))

    def test_missing_stdin_cli(self):
        from capabilities_ledger import main as ledger_main
        import tempfile

        src = (
            "## 一、Harness 执行引擎\n"
            "| 能力 | 位置 | 状态 | 说明 | 实施状态 |\n"
            "| :--- | :--- | :--- | :--- | :--- |\n"
            "| rate_limit | `a.py` | ✅ | x | 已合入 |\n"
        )
        with tempfile.NamedTemporaryFile("w+", suffix=".md", delete=False) as fh:
            fh.write(src)
            fh.flush()
            path = fh.name
        from io import StringIO
        from unittest.mock import patch
        from contextlib import redirect_stdout

        buf = StringIO("rate_limit|a.py\ngate|g.py\n")
        out = StringIO()
        with patch("sys.stdin", buf), redirect_stdout(out):
            rc = ledger_main(["missing-stdin", "--file", path])
        self.assertEqual(rc, 0)
        self.assertIn("gate|g.py", out.getvalue())
        self.assertNotIn("rate_limit", out.getvalue())

    def test_relabel_auto_receipt_only(self):
        src = (
            "## 一、Harness 执行引擎\n"
            "| 能力 | 位置 | 状态 | 说明 | 实施状态 |\n"
            "| :--- | :--- | :--- | :--- | :--- |\n"
            "| keep | `a.py` | ✅ | 人工确认过 | 已合入 |\n"
            "\n"
            "| dump | `b.py` | ✅ | 自动同步 | 已合入 |\n"
            "\n"
            "| later | `c.py` | ✅ | 自动同步 | 已合入 |\n"
        )
        new, n = relabel_auto_receipt_status(src)
        self.assertEqual(n, 2)
        self.assertIn(f"| dump | `b.py` | {AUTO_RECEIPT_STATUS} | 自动同步 |", new)
        self.assertIn(f"| later | `c.py` | {AUTO_RECEIPT_STATUS} | 自动同步 |", new)
        self.assertIn("| keep | `a.py` | ✅ | 人工确认过 |", new)
        again, n2 = relabel_auto_receipt_status(new)
        self.assertEqual(n2, 0)
        self.assertEqual(again, new)

    def test_pending_row_not_checkmark(self):
        row = pending_row("sym", "core/a.py")
        self.assertIn("⚠️", row)
        self.assertNotIn("✅", row)

    def test_parse_and_sanitize_pipes(self):
        line = (
            "| subject_suite_profiles | `a.py` | ✅ | "
            "smoke|regression|benchmark | 本批 |"
        )
        cells = parse_cap_cells(line)
        self.assertIsNotNone(cells)
        assert cells is not None
        self.assertEqual(len(cells), 5)
        self.assertIn("smoke", cells[3])
        src = (
            "## 一、Harness 执行引擎\n"
            "| 能力 | 位置 | 状态 | 说明 | 实施状态 |\n"
            "| :--- | :--- | :--- | :--- | :--- |\n"
            f"{line}\n"
        )
        new, n = sanitize_capability_pipes(src)
        self.assertGreaterEqual(n, 1)
        self.assertIn(PIPE_SAFE, new)
        self.assertEqual(list(iter_capability_row_issues(new)), [])

    def test_move_receipts_to_appendix(self):
        src = (
            "## 一、Harness 执行引擎\n"
            "| 能力 | 位置 | 状态 | 说明 | 实施状态 |\n"
            "| :--- | :--- | :--- | :--- | :--- |\n"
            "| keep | `a.py` | ✅ | 人工确认过 | 已合入 |\n"
            "| dump | `b.py` | 回执 | 自动同步 | 已合入 |\n"
            "| pend | `c.py` | ⚠️ | 待确认 | 待确认 |\n"
            "\n"
            "## 统计\n"
            "<!-- AUTO-STATS:BEGIN -->\n"
            "x\n"
            "<!-- AUTO-STATS:END -->\n"
        )
        new, n = move_receipts_to_appendix(src)
        self.assertEqual(n, 1)
        body = new.split("## 附录")[0]
        self.assertIn("| keep |", body)
        self.assertIn("| pend |", body)
        self.assertNotIn("| dump |", body.split("## 统计")[0])
        self.assertIn("## 附录、自动回执", new)
        self.assertIn("### 一、Harness 执行引擎", new)
        self.assertIn("| dump |", new.split("## 附录")[1])
        again, n2 = move_receipts_to_appendix(new)
        self.assertEqual(n2, 0)
        self.assertIn("| dump |", again)

    def test_export_receipts_and_load_bundle(self):
        import tempfile
        from pathlib import Path

        src = (
            "## 一、Harness 执行引擎\n"
            "| 能力 | 位置 | 状态 | 说明 | 实施状态 |\n"
            "| :--- | :--- | :--- | :--- | :--- |\n"
            "| keep | `a.py` | ✅ | 人工确认过 | 已合入 |\n"
            "| dump | `b.py` | 回执 | 自动同步 | 已合入 |\n"
            "\n"
            "## 统计\n"
            "<!-- AUTO-STATS:BEGIN -->\n"
            "x\n"
            "<!-- AUTO-STATS:END -->\n"
        )
        with tempfile.TemporaryDirectory() as td:
            main = Path(td) / "AIPLAT_CAPABILITIES.md"
            main.write_text(src, encoding="utf-8")
            new_main, receipts, n = export_receipts_file(main)
            self.assertEqual(n, 1)
            self.assertIn(RECEIPTS_FILENAME, new_main)
            self.assertNotIn("| dump |", new_main.split("## 统计")[0])
            self.assertIn("| dump |", receipts)
            main.write_text(new_main, encoding="utf-8")
            (Path(td) / RECEIPTS_FILENAME).write_text(receipts, encoding="utf-8")
            bundle = load_capabilities_text(main)
            self.assertTrue(capability_table_has_name(bundle, "dump"))
            self.assertTrue(capability_table_has_name(bundle, "keep"))
            self.assertIn("| dump |", bundle)
            self.assertEqual(check_receipts_export_ok(main), [])
            # 删掉回执文件 → 硬失败线索
            (Path(td) / RECEIPTS_FILENAME).unlink()
            errs = check_receipts_export_ok(main)
            self.assertTrue(errs)
            self.assertIn(RECEIPTS_FILENAME, errs[0])
            # 已有外置文件再 export 不得叠 frontmatter
            main.write_text(new_main, encoding="utf-8")
            (Path(td) / RECEIPTS_FILENAME).write_text(receipts, encoding="utf-8")
            _, receipts2, _ = export_receipts_file(main)
            (Path(td) / RECEIPTS_FILENAME).write_text(receipts2, encoding="utf-8")
            _, receipts3, _ = export_receipts_file(main)
            self.assertEqual(receipts2, receipts3)
            self.assertEqual(receipts3.count("doc_type: capability_receipts"), 1)
            self.assertEqual(receipts3.count("# 自动回执清单"), 1)
            # 历史叠头文件也能剥干净
            stacked = receipts + "\n" + receipts
            (Path(td) / RECEIPTS_FILENAME).write_text(stacked, encoding="utf-8")
            _, cleaned, _ = export_receipts_file(main)
            self.assertEqual(cleaned.count("doc_type: capability_receipts"), 1)
            self.assertIn("| dump |", cleaned)

    def test_fix_swapped_note_impl(self):
        src = (
            "| 能力 | 位置 | 状态 | 说明 | 实施状态 |\n"
            "| :--- | :--- | :--- | :--- | :--- |\n"
            "| a | `a.py` | ✅ | 本批 | 真实接线说明：含调用方 |\n"
            "| b | `b.py` | ✅ | Wilson 95% CI | 已合入 |\n"
        )
        new, n = fix_swapped_note_impl(src)
        self.assertEqual(n, 1)
        self.assertIn("| 真实接线说明：含调用方 | 本批 |", new)
        self.assertIn("| Wilson 95% CI | 已合入 |", new)

    def test_rewrite_basename_paths(self):
        src = (
            "| 能力 | 位置 | 状态 | 说明 | 实施状态 |\n"
            "| :--- | :--- | :--- | :--- | :--- |\n"
            "| probe | `schemas_builder.py` | ✅ | ok | 已合入 |\n"
            "| keep | `aiPlat-core/core/server.py` | ✅ | ok | 已合入 |\n"
        )
        mapping = [
            ("probe", "schemas_builder.py", "aiPlat-core/core/schemas_builder.py"),
        ]
        new, n = rewrite_basename_paths(src, mapping)
        self.assertEqual(n, 1)
        self.assertIn("`aiPlat-core/core/schemas_builder.py`", new)
        self.assertIn("`aiPlat-core/core/server.py`", new)


if __name__ == "__main__":
    unittest.main()
