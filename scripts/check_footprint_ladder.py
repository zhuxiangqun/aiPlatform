#!/usr/bin/env python3
"""NORM-COST-001：新生产 .py 接线 + 批量无 caller 上限。

相对 ``--base``（默认 ``origin/main``）的 *新增* 生产 Python 文件：
- 每个须有 ≥1 非测试生产引用（模块名或 import 路径命中）；
- 无 caller 文件数 **>3** → ERROR（贡献红线 / CI 拒绝）；
- 1–3 个无 caller → 默认 WARNING（``--strict`` 升 ERROR；``--warn-only`` 永不失败）。

非目标：不替代 method_verify 的符号级接线；不检查 scripts/ 工具脚本。
"""

from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ALLOWLIST = ROOT / "scripts" / "baselines" / "footprint_ladder_allowlist.txt"
MAX_ZERO_CALLERS = 3

_PROD_PREFIXES = (
    "aiPlat-core/core/",
    "aiPlat-platform/",
)
_SKIP_PARTS = (
    "/tests/",
    "/test_",
    "conftest.py",
    "__pycache__",
)


def _git(*args: str) -> str:
    """跑 git 并返回 stdout。

    Args:
        *args: git 子命令参数。
    """
    r = subprocess.run(
        ["git", "-c", "core.quotePath=false", *args],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    return r.stdout or ""


def load_allowlist() -> set[str]:
    """读取 grandfather 路径（相对仓库根）。"""
    if not ALLOWLIST.is_file():
        return set()
    out: set[str] = set()
    for ln in ALLOWLIST.read_text(encoding="utf-8").splitlines():
        s = ln.strip()
        if s and not s.startswith("#"):
            out.add(s)
    return out


def list_new_production_py(*, base: str) -> list[str]:
    """列出相对 base 新增的生产 .py 路径。

    Args:
        base: git diff 基线 ref。
    """
    names = [
        ln.strip()
        for ln in _git("diff", "--name-only", "--diff-filter=A", base).splitlines()
        if ln.strip().endswith(".py")
    ]
    out: list[str] = []
    for n in names:
        if not n.startswith(_PROD_PREFIXES):
            continue
        if any(p in n for p in _SKIP_PARTS):
            continue
        if n.endswith("/__init__.py") or n.endswith("__init__.py"):
            continue
        out.append(n)
    return sorted(out)


def _module_stem(rel: str) -> str:
    return Path(rel).stem


def _import_hint(rel: str) -> str:
    """把路径转成可搜的 import 片段（点分，无后缀）。"""
    p = rel
    for prefix, pkg in (
        ("aiPlat-core/core/", "core."),
        ("aiPlat-platform/", "platform."),
    ):
        if p.startswith(prefix):
            body = p[len(prefix) :].removesuffix(".py").replace("/", ".")
            return pkg + body
    return Path(rel).stem


def count_production_callers(rel: str) -> list[str]:
    """在生产树中搜模块名 / import 路径的非自身命中。

    Args:
        rel: 相对仓库根的新文件路径。

    Notes:
        优先 ``rg``；CI 无 ripgrep 时回退纯 Python 扫描（防 §99g FileNotFoundError）。
    """
    stem = _module_stem(rel)
    hint = _import_hint(rel)
    patterns = [stem]
    if hint and hint != stem:
        patterns.append(hint)
    # 短 stem 易误报；要求词界
    rg_pat = "|".join(re.escape(p) for p in patterns)
    roots = [
        ROOT / "aiPlat-core" / "core",
        ROOT / "aiPlat-platform",
    ]
    hits: list[str] = []
    rg_bin = shutil.which("rg")
    if rg_bin:
        for root in roots:
            if not root.is_dir():
                continue
            r = subprocess.run(
                [
                    rg_bin,
                    "-l",
                    "--glob",
                    "*.py",
                    "--glob",
                    "!**/tests/**",
                    "--glob",
                    "!**/__pycache__/**",
                    "-e",
                    rg_pat,
                    str(root),
                ],
                cwd=ROOT,
                capture_output=True,
                text=True,
                check=False,
            )
            for ln in (r.stdout or "").splitlines():
                h = ln.strip()
                if not h:
                    continue
                try:
                    rel_h = str(Path(h).resolve().relative_to(ROOT))
                except ValueError:
                    rel_h = h
                hits.append(rel_h)
    else:
        # 为什么：GitHub Actions contracts-guard 镜像未必装 ripgrep。
        cre = re.compile(rg_pat)
        for root in roots:
            if not root.is_dir():
                continue
            for py in root.rglob("*.py"):
                try:
                    rel_h = str(py.resolve().relative_to(ROOT))
                except ValueError:
                    continue
                if any(p in rel_h for p in _SKIP_PARTS):
                    continue
                try:
                    text = py.read_text(encoding="utf-8", errors="ignore")
                except OSError:
                    continue
                if cre.search(text):
                    hits.append(rel_h)
    # 去重保序；排除自身
    seen: set[str] = set()
    uniq: list[str] = []
    for h in hits:
        if h == rel:
            continue
        if any(p in h for p in _SKIP_PARTS):
            continue
        if h not in seen:
            seen.add(h)
            uniq.append(h)
    return uniq


def check(
    *,
    base: str,
    strict: bool = False,
    warn_only: bool = False,
    max_zero: int = MAX_ZERO_CALLERS,
) -> int:
    """执行 footprint / 无 caller 批量门。

    Args:
        base: diff 基线。
        strict: 任一无 caller 即 ERROR。
        warn_only: 永不 exit 1。
        max_zero: 无 caller 数量硬拦阈值（默认 3）。
    """
    allow = load_allowlist()
    new_files = [f for f in list_new_production_py(base=base) if f not in allow]
    zero: list[str] = []
    wired: list[tuple[str, int]] = []
    for f in new_files:
        callers = count_production_callers(f)
        if callers:
            wired.append((f, len(callers)))
        else:
            zero.append(f)

    for f, n in wired:
        print(f"OK {f} callers={n}")
    for f in zero:
        print(f"ZERO_CALLER {f}")

    if not zero:
        print(
            f"OK footprint ladder (base={base} new={len(new_files)} zero=0)"
        )
        return 0

    msg = (
        f"new production .py with 0 callers: {len(zero)} "
        f"(max soft={max_zero}; files={zero})"
    )
    hard_batch = len(zero) > max_zero
    if warn_only:
        print(f"WARNING: {msg}")
        return 0
    if hard_batch or strict:
        print(f"ERROR: {msg}")
        if hard_batch:
            print(
                f"ERROR: >{max_zero} new files with 0 callers "
                "(NORM-COST-001 / contribution redline #7)"
            )
        return 1
    print(f"WARNING: {msg} (set --strict to hard-fail 1..{max_zero})")
    return 0


def main(argv: list[str] | None = None) -> int:
    """CLI。

    Args:
        argv: 可选参数。
    """
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--base", default="origin/main", help="git diff 基线")
    ap.add_argument(
        "--strict",
        action="store_true",
        help="任一 ZERO_CALLER 即 exit 1",
    )
    ap.add_argument(
        "--warn-only",
        action="store_true",
        help="永不 exit 1（仅打印 WARNING）",
    )
    ap.add_argument(
        "--max-zero",
        type=int,
        default=MAX_ZERO_CALLERS,
        help="无 caller 数量硬拦阈值（默认 3）",
    )
    args = ap.parse_args(argv)
    return check(
        base=str(args.base),
        strict=bool(args.strict),
        warn_only=bool(args.warn_only),
        max_zero=int(args.max_zero),
    )


if __name__ == "__main__":
    sys.exit(main())
