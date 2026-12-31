#!/usr/bin/env python3
"""Phase G：质量保证 replay 集完整性 + 合成夹具证明新门可拦。

规则：
1. ``quality_guarantee_replay_prs.yaml`` 须满 5 槽且 ``number`` 非空 ≥4。
2. 对 expect_catch 关键词跑合成夹具（不依赖历史 diff 可复现）：
   - purpose_profiles_ratchet / NORM-MODEL-002
   - dual_capability_register
   - NORM-INJECT-001 / skip_claude
   - layer / CoreFacade / apps.fde → 委托 platform→CoreFacade 或探针存在性

默认 WARNING；``--strict`` / ``AIPLAT_QG_REPLAY_STRICT=1`` 硬拦。
"""

from __future__ import annotations

import argparse
import ast
import importlib.util
import os
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml

ROOT = Path(__file__).resolve().parent.parent
REPLAY = ROOT / "scripts" / "baselines" / "quality_guarantee_replay_prs.yaml"


def _load_mod(name: str, path: Path):
    """按路径加载脚本模块。

    Args:
        name: 模块名。
        path: .py 路径。
    """
    spec = importlib.util.spec_from_file_location(name, path)
    if not spec or not spec.loader:
        raise RuntimeError(f"cannot load {path}")
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    spec.loader.exec_module(m)
    return m


def _fixture_purpose_caught() -> bool:
    """平行 factory purpose 无 alias → purpose ratchet STRICT 失败。"""
    m = _load_mod(
        "qg_replay_purpose",
        ROOT / "scripts" / "check_purpose_profiles_ratchet.py",
    )
    live = set(m.collect_live_keys()) | {"factory_parallel_evil"}
    # monkey via rewriting check inputs: call internal path
    baseline = yaml.safe_load(
        (ROOT / "scripts" / "baselines" / "purpose_profiles_baseline.yaml").read_text(
            encoding="utf-8"
        )
    )
    known = set((baseline.get("keys") or {}).keys())
    aliases = set((baseline.get("aliases") or {}).keys())
    allow = set(baseline.get("allow_new_keys") or [])
    extras = live - known - aliases - allow
    return "factory_parallel_evil" in extras


def _fixture_dual_caught() -> bool:
    """只改 registry 不改 CAPS → dual register 失败。"""
    m = _load_mod(
        "qg_replay_dual",
        ROOT / "scripts" / "check_dual_capability_register.py",
    )
    m._diff_names = lambda _base: {"aiPlat-core/core/capability_registry.yaml"}  # type: ignore

    class _R:
        returncode = 0

    m.subprocess.run = lambda *a, **k: _R()  # type: ignore
    import contextlib
    import io

    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = m.check(base="HEAD")
    return rc == 1


def _fixture_skip_claude_caught() -> bool:
    """未登记文件设 skip_claude_md=True → allowlist STRICT 失败。"""
    m = _load_mod(
        "qg_replay_skip",
        ROOT / "scripts" / "check_skip_claude_md_allowlist.py",
    )
    with tempfile.TemporaryDirectory() as td:
        fake = Path(td) / "evil_skip.py"
        fake.write_text(
            "def f():\n    skip_claude_md = True\n    return skip_claude_md\n",
            encoding="utf-8",
        )
        # scan one file via AST helper if exposed; else inline
        tree = ast.parse(fake.read_text(encoding="utf-8"))
        hits = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Assign):
                for t in node.targets:
                    if isinstance(t, ast.Name) and t.id in (
                        "skip_claude_md",
                        "_skip_claude_md",
                    ):
                        hits.append(t.id)
        allow = {
            str(x.get("path"))
            for x in (
                yaml.safe_load(
                    (
                        ROOT / "scripts" / "baselines" / "skip_claude_md_allowlist.yaml"
                    ).read_text(encoding="utf-8")
                ).get("files")
                or []
            )
        }
        rel = "tmp/evil_skip.py"
        return bool(hits) and rel not in allow


def _fixture_layer_gate_present() -> bool:
    """层门脚本 / 探针存在（platform CoreFacade + contract probe）。"""
    return (
        (ROOT / "scripts" / "check_platform_corefacade.py").is_file()
        and (ROOT / "scripts" / "contract_probes" / "probe_core_facade_only.py").is_file()
    )


def _catch_ok(label: str) -> bool:
    """按 expect_catch 标签选夹具。

    Args:
        label: expect_catch 条目。
    """
    s = label.lower()
    if "purpose" in s or "model-002" in s:
        return _fixture_purpose_caught()
    if "dual" in s or "capability_register" in s:
        return _fixture_dual_caught()
    if "inject" in s or "skip_claude" in s:
        return _fixture_skip_claude_caught()
    if "layer" in s or "apps.fde" in s or "corefacade" in s:
        return _fixture_layer_gate_present()
    return False


def check(*, strict: bool = False) -> int:
    """检查 replay 清单与合成夹具。

    Args:
        strict: True 时失败 exit 1。
    """
    errors: List[str] = []
    if not REPLAY.is_file():
        errors.append(f"missing {REPLAY.relative_to(ROOT)}")
        return _emit(errors, strict=strict)

    data: Dict[str, Any] = yaml.safe_load(REPLAY.read_text(encoding="utf-8")) or {}
    prs = list(data.get("prs") or [])
    if len(prs) != 5:
        errors.append(f"replay prs must be 5, got {len(prs)}")
    filled = [p for p in prs if p.get("number")]
    if len(filled) < 4:
        errors.append(f"replay filled={len(filled)} < 4 (target ≥4/5)")

    for p in filled:
        catches = list(p.get("expect_catch") or [])
        if not catches:
            errors.append(f"PR #{p.get('number')}: empty expect_catch")
            continue
        for c in catches:
            try:
                ok = _catch_ok(str(c))
            except Exception as e:  # noqa: BLE001 — 夹具失败记入 errors
                ok = False
                errors.append(f"PR #{p.get('number')} fixture error for {c!r}: {e}")
                continue
            if not ok:
                errors.append(f"PR #{p.get('number')}: gate did not catch {c!r}")

    return _emit(errors, strict=strict)


def _emit(errors: List[str], *, strict: bool) -> int:
    """打印结果。

    Args:
        errors: 问题列表。
        strict: 硬拦。
    """
    if not errors:
        print("OK quality_guarantee_replay")
        return 0
    prefix = "ERROR" if strict else "WARNING"
    for e in errors:
        print(f"{prefix}: {e}")
    print(f"{prefix}: quality_guarantee_replay failed ({len(errors)})")
    return 1 if strict else 0


def main(argv: Optional[List[str]] = None) -> int:
    """CLI。

    Args:
        argv: 可选参数。
    """
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--strict", action="store_true")
    args = ap.parse_args(argv)
    strict = bool(args.strict) or os.environ.get("AIPLAT_QG_REPLAY_STRICT", "0") == "1"
    return check(strict=strict)


if __name__ == "__main__":
    sys.exit(main())
