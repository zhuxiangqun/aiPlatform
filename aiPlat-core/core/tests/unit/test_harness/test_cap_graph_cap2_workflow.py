"""CAP-2：capability_graph workflow 定义态索引 + status 四态收敛。"""

from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path
from unittest import mock

_CORE_ROOT = Path(__file__).resolve().parents[3]
if str(_CORE_ROOT) not in sys.path:
    sys.path.insert(0, str(_CORE_ROOT))


class TestNormalizeCapabilityStatus(unittest.TestCase):
    """LW-1 / CAP-2 status 口径。"""

    def test_aliases_collapse_to_four(self):
        from core.harness.knowledge.capability_graph import normalize_capability_status

        self.assertEqual(normalize_capability_status("ready"), "enabled")
        self.assertEqual(normalize_capability_status("reachable"), "enabled")
        self.assertEqual(normalize_capability_status("unreachable"), "disabled")
        self.assertEqual(normalize_capability_status("draft"), "disabled")
        self.assertEqual(normalize_capability_status("deprecated"), "deprecated")
        self.assertEqual(normalize_capability_status(""), "unknown")
        self.assertEqual(normalize_capability_status("weird"), "unknown")


class TestScanWorkflowsCap2(unittest.TestCase):
    """teams YAML + workflow_templates 产生 workflow 节点；不依赖 active run。"""

    def test_team_and_template_without_active_store(self):
        from core.harness.knowledge import capability_graph as cg

        import tempfile

        with tempfile.TemporaryDirectory() as td:
            home = Path(td)
            teams = home / "teams"
            teams.mkdir()
            (teams / "demo_team.yaml").write_text(
                "team_name: Demo\nstatus: enabled\nstages:\n"
                "  - agent_id: pm_agent\n    skill_name: requirement_analysis\n",
                encoding="utf-8",
            )
            tpl = home / "workflow_templates" / "demo_tpl"
            tpl.mkdir(parents=True)
            (tpl / "workflow.yaml").write_text(
                "---\nname: DemoTpl\nstatus: draft\n---\n"
                '{"name":"DemoTpl","nodes":[{"data":{"config":{"agentId":"architect_agent"}}}]}\n',
                encoding="utf-8",
            )

            nodes: dict = {}
            edges: list = []
            with mock.patch.dict(os.environ, {"AIPLAT_HOME": str(home)}):
                with mock.patch(
                    "core.harness.knowledge.capability_graph._team_workflow_dirs",
                    return_value=[teams],
                ):
                    with mock.patch(
                        "core.harness.knowledge.capability_graph._workflow_template_dirs",
                        return_value=[home / "workflow_templates"],
                    ):
                        with mock.patch(
                            "core.harness.kernel.runtime.get_kernel_runtime",
                            side_effect=RuntimeError("no runtime"),
                        ):
                            cg._scan_workflows(nodes, edges)

            self.assertIn("workflow:team:demo_team", nodes)
            self.assertIn("workflow:tpl:demo_tpl", nodes)
            self.assertEqual(nodes["workflow:team:demo_team"]["source"], "team_yaml")
            self.assertEqual(nodes["workflow:tpl:demo_tpl"]["source"], "workflow_template")
            agent_targets = {e["to"] for e in edges if e["from"].startswith("workflow:")}
            self.assertIn("agent:pm_agent", agent_targets)
            self.assertIn("agent:architect_agent", agent_targets)
            self.assertIn("skill:requirement_analysis", agent_targets)

            cg._finalize(nodes, edges)
            self.assertEqual(nodes["workflow:team:demo_team"]["status"], "enabled")
            self.assertEqual(nodes["workflow:tpl:demo_tpl"]["status"], "disabled")  # draft
            self.assertIn("isolated", nodes["workflow:team:demo_team"])

    def test_expected_workflow_ids_force_rebuild_over_empty_cache(self):
        """旧库无 workflow 节点时，定义态磁盘清单必须触发全量重建（防 CAP-2 假绿）。"""
        from core.harness.knowledge import capability_graph as cg

        import tempfile

        with tempfile.TemporaryDirectory() as td:
            home = Path(td)
            teams = home / "teams"
            teams.mkdir()
            (teams / "cached_miss.yaml").write_text(
                "team_name: Miss\nstages:\n  - agent_id: pm_agent\n",
                encoding="utf-8",
            )
            db = home / "cap_graph.db"
            with mock.patch.dict(os.environ, {"AIPLAT_HOME": str(home), "AIPLAT_GRAPH_TTL": "0"}):
                with mock.patch(
                    "core.harness.knowledge.capability_graph._team_workflow_dirs",
                    return_value=[teams],
                ):
                    with mock.patch(
                        "core.harness.knowledge.capability_graph._workflow_template_dirs",
                        return_value=[],
                    ):
                        with mock.patch(
                            "core.harness.knowledge.cap_graph_persist._db_path",
                            return_value=db,
                        ):
                            # 先写入「无 workflow」的假缓存
                            from core.harness.knowledge import cap_graph_persist as persist

                            persist.init_db()
                            persist.save_graph(
                                {
                                    "agent:pm_agent": {
                                        "id": "agent:pm_agent",
                                        "type": "agent",
                                        "label": "pm",
                                        "path": "",
                                        "_mtime": 0,
                                    }
                                },
                                [],
                            )
                            cg.clear_capability_cache()
                            result = cg.build_capability_graph()
            self.assertIn("workflow:team:cached_miss", result.nodes)
            self.assertEqual(result.nodes["workflow:team:cached_miss"]["source"], "team_yaml")

    def test_expected_workflow_ids_none_forces_rebuild(self):
        """枚举失败返回 None 时必须全量重建，不得把未知当空清单（CAP-2 假绿）。"""
        from core.harness.knowledge import capability_graph as cg

        import tempfile

        with tempfile.TemporaryDirectory() as td:
            home = Path(td)
            teams = home / "teams"
            teams.mkdir()
            (teams / "after_fail.yaml").write_text(
                "team_name: AfterFail\nstages:\n  - agent_id: pm_agent\n",
                encoding="utf-8",
            )
            db = home / "cap_graph.db"
            with mock.patch.dict(os.environ, {"AIPLAT_HOME": str(home), "AIPLAT_GRAPH_TTL": "0"}):
                with mock.patch(
                    "core.harness.knowledge.capability_graph._team_workflow_dirs",
                    return_value=[teams],
                ):
                    with mock.patch(
                        "core.harness.knowledge.capability_graph._workflow_template_dirs",
                        return_value=[],
                    ):
                        with mock.patch(
                            "core.harness.knowledge.cap_graph_persist._db_path",
                            return_value=db,
                        ):
                            from core.harness.knowledge import cap_graph_persist as persist

                            persist.init_db()
                            persist.save_graph(
                                {
                                    "agent:pm_agent": {
                                        "id": "agent:pm_agent",
                                        "type": "agent",
                                        "label": "pm",
                                        "path": "",
                                        "_mtime": 0,
                                    }
                                },
                                [],
                            )
                            cg.clear_capability_cache()
                            with mock.patch(
                                "core.harness.knowledge.capability_graph._expected_workflow_def_ids",
                                return_value=None,
                            ):
                                result = cg.build_capability_graph()
            self.assertIn("workflow:team:after_fail", result.nodes)


if __name__ == "__main__":
    unittest.main()
