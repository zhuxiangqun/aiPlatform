"""CG-6 / DEF-08：图谱读路径内存 TTL（AIPLAT_GRAPH_TTL）early-hit 与 clear。"""

from __future__ import annotations

import os
import sys
import time
import unittest
from pathlib import Path
from unittest import mock

_CORE_ROOT = Path(__file__).resolve().parents[3]
if str(_CORE_ROOT) not in sys.path:
    sys.path.insert(0, str(_CORE_ROOT))


class TestGraphMemoryTtlSeconds(unittest.TestCase):
    """graph_memory_ttl_seconds 解析 env。"""

    def test_default_is_60(self):
        from core.harness.knowledge.graph_sync import graph_memory_ttl_seconds

        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("AIPLAT_GRAPH_TTL", None)
            self.assertEqual(graph_memory_ttl_seconds(), 60.0)

    def test_zero_disables(self):
        from core.harness.knowledge.graph_sync import graph_memory_ttl_seconds

        with mock.patch.dict(os.environ, {"AIPLAT_GRAPH_TTL": "0"}):
            self.assertEqual(graph_memory_ttl_seconds(), 0.0)

    def test_invalid_falls_back_to_default(self):
        from core.harness.knowledge.graph_sync import graph_memory_ttl_seconds

        with mock.patch.dict(os.environ, {"AIPLAT_GRAPH_TTL": "nope"}):
            self.assertEqual(graph_memory_ttl_seconds(), 60.0)


class TestCapabilityGraphTtlEarlyHit(unittest.TestCase):
    """build_capability_graph TTL 内不二次扫盘；clear 后失效。"""

    def test_early_hit_skips_sqlite_path(self):
        import core.harness.knowledge.capability_graph as cg
        from core.harness.knowledge.capability_graph import CapabilityGraphResult

        sentinel = CapabilityGraphResult(
            created_at=1.0,
            nodes={"tool:x": {"id": "tool:x", "type": "tool"}},
            edges=[],
        )
        with mock.patch.dict(os.environ, {"AIPLAT_GRAPH_TTL": "120"}):
            with mock.patch.object(cg, "_CAP_CACHE", sentinel):
                with mock.patch.object(cg, "_CAP_CACHE_TS", time.time()):
                    # 若 early-hit 失效会进 has_cache/load_nodes
                    with mock.patch(
                        "core.harness.knowledge.cap_graph_persist.has_cache",
                        side_effect=AssertionError("should not touch sqlite"),
                    ):
                        out = cg.build_capability_graph()
        self.assertIs(out, sentinel)

    def test_clear_invalidates_ttl(self):
        import core.harness.knowledge.capability_graph as cg
        from core.harness.knowledge.capability_graph import CapabilityGraphResult

        sentinel = CapabilityGraphResult(created_at=1.0, nodes={}, edges=[])
        cg._CAP_CACHE = sentinel
        cg._CAP_CACHE_TS = time.time()
        cg.clear_capability_cache()
        self.assertIsNone(cg._CAP_CACHE)
        self.assertEqual(cg._CAP_CACHE_TS, 0.0)


class TestCodeGraphTtlEarlyHit(unittest.TestCase):
    """build_graph TTL 内直接返回内存缓存。"""

    def test_early_hit_returns_cached_tuple(self):
        import core.harness.knowledge.code_graph as cgraph

        nodes = {"a.py": {"id": "a.py"}}
        edges: list = []
        issues: list = []
        roots = [Path("/tmp/cg6_ttl_roots_xyz")]
        roots_key = ";".join(str(r) for r in roots)
        with mock.patch.dict(os.environ, {"AIPLAT_GRAPH_TTL": "120"}):
            with mock.patch.object(
                cgraph,
                "_CACHE",
                {"nodes": nodes, "edges": edges, "issues": issues, "_ts": time.time()},
            ):
                with mock.patch.object(cgraph, "_CACHE_ROOTS", roots_key):
                    with mock.patch(
                        "core.harness.knowledge.code_graph_persist.has_cache",
                        side_effect=AssertionError("should not touch sqlite"),
                    ):
                        n, e, i = cgraph.build_graph(Path("/tmp"), roots)
        self.assertIs(n, nodes)
        self.assertIs(e, edges)
        self.assertIs(i, issues)


if __name__ == "__main__":
    unittest.main()
