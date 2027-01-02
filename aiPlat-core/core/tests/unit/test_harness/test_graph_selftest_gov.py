"""A1 GOV：graph_selftest + AIPLAT_GRAPH_SYNC kill switch。"""

from __future__ import annotations

import asyncio
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

_CORE_ROOT = Path(__file__).resolve().parents[3]
if str(_CORE_ROOT) not in sys.path:
    sys.path.insert(0, str(_CORE_ROOT))


class TestGraphSyncKillSwitch(unittest.TestCase):
    """AIPLAT_GRAPH_SYNC=0 跳过 wire。"""

    def test_graph_sync_enabled_aliases(self):
        from core.harness.knowledge.graph_sync import graph_sync_enabled

        with mock.patch.dict(os.environ, {"AIPLAT_GRAPH_SYNC": "0"}):
            self.assertFalse(graph_sync_enabled())
        with mock.patch.dict(os.environ, {"AIPLAT_GRAPH_SYNC": "off"}):
            self.assertFalse(graph_sync_enabled())
        with mock.patch.dict(os.environ, {"AIPLAT_GRAPH_SYNC": "1"}):
            self.assertTrue(graph_sync_enabled())

    def test_wire_skipped_when_disabled(self):
        from core.harness.knowledge.graph_sync import GraphSyncHandler
        from core.harness.observability.events import EventBus, EventType

        bus = EventBus.get_instance()
        before = len(bus._handlers.get(EventType.RESOURCE_MUTATED, []))
        with mock.patch.dict(os.environ, {"AIPLAT_GRAPH_SYNC": "0"}):
            asyncio.run(GraphSyncHandler.wire())
        after = len(bus._handlers.get(EventType.RESOURCE_MUTATED, []))
        self.assertEqual(before, after)


class TestGraphSelftest(unittest.TestCase):
    """浅检应全 pass（不 deep 建图）。"""

    def test_shallow_ok(self):
        from core.harness.knowledge.graph_selftest import run_graph_selftest

        with mock.patch.dict(os.environ, {"AIPLAT_GRAPH_SYNC": "1"}, clear=False):
            report = run_graph_selftest(deep=False)
        self.assertTrue(report["ok"], report)
        ids = {c["id"] for c in report["checks"]}
        self.assertIn("eventbus_boundary", ids)
        self.assertIn("clear_memory_only", ids)
        self.assertIn("status_taxonomy", ids)
        self.assertIn("code_default_roots", ids)
        self.assertNotIn("workflow_defs", ids)  # deep-only


if __name__ == "__main__":
    unittest.main()
