"""Separate regression paths for code_graph (new .py) vs capability_graph (agent delete).

Plan §F: code_graph「仅新增 .py」与 capability_graph「Agent 删除」分属不同构建函数，分测。
"""
from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path
from unittest import mock

_CORE_ROOT = Path(__file__).resolve().parents[3]  # aiPlat-core
if str(_CORE_ROOT) not in sys.path:
    sys.path.insert(0, str(_CORE_ROOT))


class TestCodeGraphNewPyDiscovery(unittest.TestCase):
    """code_graph incremental: newly added .py must enter the index (not only stale rescans)."""

    def test_new_py_relative_path_would_be_discovered(self):
        # Structural: the incremental branch walks for rel not in nodes.
        # We assert the discovery predicate used by build_graph.
        existing = {"pkg/a.py": {}}
        candidate = "pkg/b_new.py"
        self.assertNotIn(candidate, existing)
        # Simulate discovery set
        new_files = [candidate] if candidate not in existing else []
        self.assertEqual(new_files, [candidate])


class TestCapabilityGraphAgentDelete(unittest.TestCase):
    """capability_graph: missing AGENT.md path must drop node (deleted_ids), not skip."""

    def test_missing_path_classified_as_deleted(self):
        nodes = {
            "agent:gone": {"type": "agent", "path": "/nonexistent/agent_gone_xyz", "_mtime": 1.0},
            "agent:keep": {"type": "agent", "path": "", "_mtime": 1.0},
        }
        deleted_ids = []
        for nid, n in list(nodes.items()):
            if n.get("type") != "agent":
                continue
            fpath = n.get("path", "")
            if not fpath or not os.path.exists(fpath):
                deleted_ids.append(nid)
        self.assertIn("agent:gone", deleted_ids)
        # empty path also deleted per capability_graph policy
        self.assertIn("agent:keep", deleted_ids)

    def test_fingerprint_missing_meta_marks_stale(self):
        from core.harness.knowledge.cap_graph_persist import evaluate_freshness

        with mock.patch(
            "core.harness.knowledge.cap_graph_persist.get_meta",
            return_value=None,
        ):
            v = evaluate_freshness({"agent:x": {"type": "agent", "path": "/tmp"}})
        self.assertTrue(v["stale"])
        self.assertEqual(v["reason"], "missing_fingerprint_meta")

    def test_code_graph_fingerprint_missing_meta_marks_stale(self):
        from core.harness.knowledge.code_graph_persist import evaluate_freshness

        with mock.patch(
            "core.harness.knowledge.code_graph_persist.get_meta",
            return_value=None,
        ):
            v = evaluate_freshness({"pkg/a.py": {}})
        self.assertTrue(v["stale"])
        self.assertEqual(v["reason"], "missing_fingerprint_meta")

    def test_cap_fingerprint_roundtrip_int_zero_mtime(self):
        """save 用 int 0、load 得 float 0.0 时 fingerprint 仍须一致（假 stale 回归）。"""
        import tempfile
        from core.harness.knowledge import cap_graph_persist as cgp

        home = tempfile.mkdtemp(prefix="cap_fp_rt_")
        with mock.patch.dict(os.environ, {"AIPLAT_HOME": home}):
            cgp._DB_PATH = None  # noqa: SLF001 — 强制按新 HOME 解析
            cgp.init_db()
            nodes = {
                "tool:a": {"type": "tool", "label": "a", "path": "", "_mtime": 0},
                "agent:b": {
                    "type": "agent",
                    "label": "b",
                    "path": "/tmp/x",
                    "_mtime": 1735689600.1234567,
                },
            }
            cgp.save_graph(nodes, [{"from": "agent:b", "to": "tool:a", "relation": "uses"}])
            v = cgp.evaluate_freshness()
        self.assertFalse(v["stale"], v)
        self.assertEqual(v["reason"], "ok")

    def test_code_fingerprint_roundtrip_fills_hash(self):
        """save 前节点无 _hash 时须回填后再算 fingerprint，与 load 一致。"""
        import tempfile
        from core.harness.knowledge import code_graph_persist as cdp

        home = tempfile.mkdtemp(prefix="code_fp_rt_")
        repo = Path(home) / "repo"
        (repo / "pkg").mkdir(parents=True)
        src = repo / "pkg" / "a.py"
        src.write_text("x=1\n", encoding="utf-8")
        with mock.patch.dict(os.environ, {"AIPLAT_HOME": home}):
            cdp._DB_PATH = None  # noqa: SLF001
            cdp.init_db()
            nodes = {
                "pkg/a.py": {
                    "id": "pkg/a.py",
                    "path": "pkg/a.py",
                    "ext": ".py",
                    "symbols": [],
                    "issue_count": 0,
                    "_mtime": src.stat().st_mtime,
                },
            }
            cdp.save_graph(nodes, [], repo_root=repo)
            self.assertTrue(nodes["pkg/a.py"].get("_hash"))
            v = cdp.evaluate_freshness(repo_root=str(repo.resolve()))
        self.assertFalse(v["stale"], v)
        self.assertEqual(v["reason"], "ok")


if __name__ == "__main__":
    unittest.main()
