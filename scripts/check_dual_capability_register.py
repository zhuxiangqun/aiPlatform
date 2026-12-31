#!/usr/bin/env python3
"""G5：CAPABILITIES 与 capability_registry 同批变更门。

若 PR/工作区 diff 改了其一的「登记面」，则另一侧也必须出现在同一 diff。
再委托 ``auto_register_capability.py --check-only`` 查漏登符号。
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CAPS = "AIPLAT_CAPABILITIES.md"
REG = "aiPlat-core/core/capability_registry.yaml"


def _diff_names(base: str) -> set[str]:
    """相对 base 的改动路径集合。

    Args:
        base: git merge-base 或 ref。
    """
    r = subprocess.run(
        ["git", "-c", "core.quotePath=false", "diff", "--name-only", base],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    if r.returncode != 0:
        r = subprocess.run(
            ["git", "-c", "core.quotePath=false", "diff", "--name-only", "HEAD"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
    return {ln.strip() for ln in (r.stdout or "").splitlines() if ln.strip()}


def check(*, base: str) -> int:
    """执行双写门。

    Args:
        base: diff 基线 ref。
    """
    names = _diff_names(base)
    has_caps = CAPS in names
    has_reg = REG in names or any(n.endswith("capability_registry.yaml") for n in names)
    errors = []
    if has_reg and not has_caps:
        errors.append(f"changed {REG} but not {CAPS} (G5 dual register)")
    if has_caps and not has_reg:
        # CAPS-only 文档润色常见；仅当同 diff 还有 .py 新增 public 时硬拦 → 交给 auto_register
        py_touched = any(n.endswith(".py") for n in names)
        if py_touched:
            errors.append(
                f"changed {CAPS} with .py in same diff but not {REG} (G5 dual register)"
            )
    rc_auto = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "auto_register_capability.py"), "--check-only"],
        cwd=ROOT,
        check=False,
    ).returncode
    if rc_auto != 0:
        errors.append("auto_register_capability.py --check-only failed")
    if errors:
        for e in errors:
            print(f"ERROR: {e}")
        return 1
    print(f"OK dual capability register (base={base})")
    return 0


def main(argv: list[str] | None = None) -> int:
    """CLI。

    Args:
        argv: 可选参数。
    """
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--base",
        default="origin/main",
        help="git diff 基线（默认 origin/main）",
    )
    args = ap.parse_args(argv)
    return check(base=str(args.base))


if __name__ == "__main__":
    sys.exit(main())
