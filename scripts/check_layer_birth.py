#!/usr/bin/env python3
"""阻止在 harness/infra/engine 里「出生」新的应用包或往错放包加文件。

判定：新顶层目录不在白名单 → 失败；frozen 包出现白名单外文件 → 失败。
破例须改 layer_birth_allowlist.yaml 并写明为何不是 apps.yaml 模块。

Usage:
  python3 scripts/check_layer_birth.py
  python3 scripts/check_layer_birth.py --allowlist scripts/layer_birth_allowlist.yaml
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any, Dict, List, Set

try:
    import yaml
except ImportError:
    yaml = None  # type: ignore

WORKSPACE = Path(__file__).resolve().parent.parent
DEFAULT_ALLOWLIST = WORKSPACE / "scripts" / "layer_birth_allowlist.yaml"
_SKIP_DIR = {".", "..", "__pycache__", "tests", ".git"}


def _load(path: Path) -> Dict[str, Any]:
    if yaml is None:
        raise RuntimeError("PyYAML required")
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def _pkg_dirs(root: Path) -> Set[str]:
    if not root.is_dir():
        return set()
    names: Set[str] = set()
    for p in root.iterdir():
        if not p.is_dir():
            continue
        if p.name in _SKIP_DIR or p.name.startswith("."):
            continue
        names.add(p.name)
    return names


def _files_rel(pkg: Path) -> Set[str]:
    out: Set[str] = set()
    if not pkg.is_dir():
        return out
    for p in pkg.rglob("*"):
        if not p.is_file():
            continue
        if "__pycache__" in p.parts or p.suffix == ".pyc":
            continue
        out.add(str(p.relative_to(pkg)).replace("\\", "/"))
    return out


def check(cfg: Dict[str, Any], workspace: Path) -> List[str]:
    """返回失败原因列表。

    Args:
        cfg: 白名单 YAML。
        workspace: 仓库根。
    """
    errors: List[str] = []
    harness_root = workspace / str(cfg.get("harness_root") or "aiPlat-core/core/harness")
    infra_root = workspace / str(cfg.get("infra_root") or "aiPlat-infra/infra")
    engine_root = workspace / str(cfg.get("engine_root") or "aiPlat-core/core/engine")

    for label, root, key in (
        ("harness", harness_root, "harness_packages"),
        ("infra", infra_root, "infra_packages"),
        ("engine", engine_root, "engine_packages"),
    ):
        allowed = {str(x) for x in (cfg.get(key) or [])}
        actual = _pkg_dirs(root)
        extra = sorted(actual - allowed)
        if extra:
            errors.append(
                f"{label}: 新增顶层包 {extra} 不在白名单。"
                f"有产品名的能力须先登记 apps.yaml 并落 core/apps/{{id}}；"
                f"确属内核须改 scripts/layer_birth_allowlist.yaml 并写 ADR。"
            )

    for frozen in cfg.get("frozen_no_new_files") or []:
        rel = str(frozen.get("path") or "")
        if not rel:
            continue
        pkg = workspace / rel
        allowed_files = {str(x) for x in (frozen.get("files") or [])}
        actual_files = _files_rel(pkg)
        extra_f = sorted(actual_files - allowed_files)
        if extra_f:
            reason = frozen.get("reason") or "frozen misplaced package"
            errors.append(
                f"{rel}: 禁止新增文件 {extra_f}（{reason}）。"
                f"扩能力走 Skill/Tool 或 apps 模块，或先改 allowlist 基线。"
            )
    return errors


def main(argv: List[str] | None = None) -> int:
    """跑层出生检查，有违规返回 1。

    Args:
        argv: 命令行参数；空则读 sys.argv。
    """
    parser = argparse.ArgumentParser(description="Layer birth ratchet: no new apps in kernel trees")
    parser.add_argument("--allowlist", type=Path, default=DEFAULT_ALLOWLIST)
    args = parser.parse_args(argv)
    cfg = _load(args.allowlist)
    errors = check(cfg, WORKSPACE)
    if errors:
        print("LAYER-BIRTH FAIL:")
        for e in errors:
            print(f"  - {e}")
        return 1
    print("LAYER-BIRTH PASS: no new kernel-top packages; frozen packages have no extra files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
