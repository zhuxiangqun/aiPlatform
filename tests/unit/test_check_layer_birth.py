"""层出生守卫：新内核顶层包 / 错放包新文件必须失败。"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "check_layer_birth.py"


@pytest.fixture(scope="module")
def birth():
    spec = importlib.util.spec_from_file_location("check_layer_birth", SCRIPT)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_allowlist_passes_current_tree(birth):
    cfg = birth._load(birth.DEFAULT_ALLOWLIST)
    assert birth.check(cfg, birth.WORKSPACE) == []


def test_new_harness_package_fails(birth, tmp_path: Path):
    harness = tmp_path / "h"
    (harness / "execution").mkdir(parents=True)
    (harness / "brand_new_product").mkdir()
    cfg = {
        "harness_root": "h",
        "infra_root": "missing_infra",
        "engine_root": "missing_engine",
        "harness_packages": ["execution"],
        "infra_packages": [],
        "engine_packages": [],
        "frozen_no_new_files": [],
    }
    errs = birth.check(cfg, tmp_path)
    assert any("brand_new_product" in e for e in errs)


def test_frozen_new_file_fails(birth, tmp_path: Path):
    pkg = tmp_path / "pkg"
    pkg.mkdir()
    (pkg / "old.py").write_text("x\n", encoding="utf-8")
    (pkg / "new_feature.py").write_text("y\n", encoding="utf-8")
    cfg = {
        "harness_root": "nope",
        "infra_root": "nope",
        "engine_root": "nope",
        "harness_packages": [],
        "infra_packages": [],
        "engine_packages": [],
        "frozen_no_new_files": [
            {"path": "pkg", "reason": "misplaced product", "files": ["old.py"]},
        ],
    }
    errs = birth.check(cfg, tmp_path)
    assert any("new_feature.py" in e for e in errs)
