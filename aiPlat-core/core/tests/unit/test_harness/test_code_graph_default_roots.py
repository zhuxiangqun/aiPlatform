"""CG-7：code_graph.default_roots 扩根与 AIPLAT_CODE_GRAPH_ROOTS 覆盖。"""

from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path
from unittest import mock

_CORE_ROOT = Path(__file__).resolve().parents[3]
if str(_CORE_ROOT) not in sys.path:
    sys.path.insert(0, str(_CORE_ROOT))


class TestDefaultRootsCg7(unittest.TestCase):
    """default_roots 含 packages 等扩根；env 可整表覆盖。"""

    def test_default_includes_packages_and_scripts(self):
        from core.harness.knowledge.code_graph import default_roots

        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("AIPLAT_CODE_GRAPH_ROOTS", None)
            roots = default_roots()
        for name in (
            "aiPlat-core",
            "packages",
            "scripts",
            "aiplat-sdk",
            "aiplat-vscode",
        ):
            self.assertIn(name, roots)

    def test_env_override_replaces_list(self):
        from core.harness.knowledge.code_graph import default_roots

        with mock.patch.dict(os.environ, {"AIPLAT_CODE_GRAPH_ROOTS": "packages, scripts"}):
            self.assertEqual(default_roots(), ["packages", "scripts"])


if __name__ == "__main__":
    unittest.main()
