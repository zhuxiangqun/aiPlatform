"""cap check 不写盘、未知域失败、域名表对齐 registry。"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import auto_register_capability as ar  # noqa: E402


class TestDomainMap(unittest.TestCase):
    def test_map_keys_exist_in_registry(self):
        errors = ar.validate_domain_map()
        self.assertEqual(errors, [], msg=errors)

    def test_no_extension_plugins_fallback(self):
        self.assertIsNone(ar.map_file_to_domain("tmp/unmapped_xyz.py"))
        self.assertEqual(
            ar.map_file_to_domain("aiPlat-core/core/harness/knowledge/retriever.py"),
            "knowledge-infrastructure",
        )
        self.assertEqual(
            ar.map_file_to_domain("aiPlat-core/core/harness/syscalls/llm.py"),
            "harness-execution-engine",
        )

    def test_check_only_does_not_write(self):
        before = ar.REGISTRY.read_bytes()
        with patch.object(ar, "get_new_files", return_value=[]):
            rc = ar.main(["--check-only"])
        self.assertEqual(rc, 0)
        self.assertEqual(ar.REGISTRY.read_bytes(), before)

    def test_check_exits_1_when_unregistered(self):
        rel = "aiPlat-core/core/apps/digital_human/service/consult_clarify.py"
        sym = ar.Symbol("TotallyFakeCapSymbolZzz", "function", "x", rel)
        with patch.object(ar, "get_new_files", return_value=[rel]):
            with patch.object(ar, "extract_python_symbols", return_value=[sym]):
                rc = ar.main(["--check"])
        self.assertEqual(rc, 1)


class TestGateScriptsDoNotSwallow(unittest.TestCase):
    def test_quick_guard_does_not_soft_doc_sync(self):
        text = (ROOT / "scripts" / "architecture_guard.sh").read_text(encoding="utf-8")
        self.assertNotIn("verify_doc_sync.sh --ci 2>/dev/null || true", text)
        self.assertIn("doc-sync skipped in --quick", text)

    def test_consumers_check3_not_true_swallowed(self):
        text = (ROOT / "scripts" / "verify_capability_consumers.sh").read_text(encoding="utf-8")
        self.assertNotIn('" || true\n', text)
        self.assertIn("os.environ.get('BLOCK_CAPABILITY_GAP'", text)


if __name__ == "__main__":
    unittest.main()
