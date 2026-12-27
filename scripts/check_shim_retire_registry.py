#!/usr/bin/env python3
"""校验 harness shim 退役登记表字段、路径与零生产 caller 纪律。

用法::
    python3 scripts/check_shim_retire_registry.py
    python3 scripts/check_shim_retire_registry.py --strict-overdue
    python3 scripts/check_shim_retire_registry.py --check-callers
    python3 scripts/check_shim_retire_registry.py --allow-compat-resurrect

退出码：缺字段/路径不存在 → 1；``--strict-overdue`` 且超过 retire_by → 1；
``--check-callers`` 且 ``retire_ready``/``warn`` shim 出现非测试生产 import → 1；
默认还扫描 harness 是否复活 ``Compat shim`` 叶文件头标记 → 1。
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from datetime import date
from pathlib import Path

try:
    import yaml
except ImportError:  # pragma: no cover
    yaml = None  # type: ignore

ROOT = Path(__file__).resolve().parents[1]
REG = ROOT / "aiPlat-core/docs/harness/shim_retire_registry.yaml"
HARNESS_ROOT = ROOT / "aiPlat-core" / "core" / "harness"
REQUIRED = ("id", "path", "shim_for", "added", "retire_by", "retire_when", "owner", "status")
_SEARCH_ROOTS = (
    ROOT / "aiPlat-core" / "core",
    ROOT / "aiPlat-platform",
)
# 防 F2 Compat 叶 shim 复活：模块头再写这些标记即失败（shim_deprecation 本身除外）
_COMPAT_MARKER = re.compile(
    r"Compat\s+shim|薄\s*Compat|prefer\s+core\.apps\.",
    re.IGNORECASE,
)
_COMPAT_ALLOWLIST = frozenset(
    {
        "aiPlat-core/core/harness/shim_deprecation.py",
    }
)
_SHIM_KEYS = (
    "id",
    "path",
    "shim_for",
    "f2",
    "added",
    "retire_by",
    "retire_when",
    "owner",
    "status",
    "notes",
)


def _load_registry(text: str) -> dict:
    """加载登记表；无 PyYAML 时用本表专用最小解析。"""
    if yaml is not None:
        return yaml.safe_load(text) or {}
    # 为什么：CI/本机可能只有系统 python 无 PyYAML；登记表结构固定，勿因依赖缺席假失败。
    shims: list = []
    cur = None  # type: ignore[var-annotated]
    in_shims = False
    for raw in text.splitlines():
        line = raw.rstrip()
        if line.startswith("shims:"):
            in_shims = True
            continue
        if line.startswith("god_files:"):
            if cur:
                shims.append(cur)
                cur = None
            in_shims = False
            continue
        if not in_shims:
            continue
        m = re.match(r"^  - id:\s*(.+)$", line)
        if m:
            if cur:
                shims.append(cur)
            cur = {"id": m.group(1).strip().strip('"').strip("'")}
            continue
        if cur is None:
            continue
        for key in _SHIM_KEYS:
            if key == "id":
                continue
            m2 = re.match(rf"^    {re.escape(key)}:\s*(.+)$", line)
            if m2:
                val = m2.group(1).strip()
                if (val.startswith('"') and val.endswith('"')) or (
                    val.startswith("'") and val.endswith("'")
                ):
                    val = val[1:-1]
                cur[key] = val
                break
    if cur:
        shims.append(cur)
    return {"shims": shims}


def _import_patterns(shim_id: str) -> list[str]:
    """从 ``harness.document`` 生成 import 匹配串。"""
    # harness.document → core.harness.document
    dotted = "core." + shim_id.replace("-", ".")
    if not dotted.startswith("core.harness."):
        dotted = "core.harness." + shim_id.split(".", 1)[-1]
    return [
        f"from {dotted}",
        f"import {dotted}",
    ]


def _count_production_callers(shim_id: str) -> list[str]:
    """返回命中生产 import 的文件路径（排除 tests）。"""
    patterns = _import_patterns(shim_id)
    hits: list[str] = []
    for base in _SEARCH_ROOTS:
        if not base.is_dir():
            continue
        for pat in patterns:
            try:
                proc = subprocess.run(
                    [
                        "rg",
                        "-l",
                        "--glob",
                        "*.py",
                        "-g",
                        "!**/tests/**",
                        "-g",
                        "!**/test_*.py",
                        "-g",
                        "!**/__init__.py",
                        pat,
                        str(base),
                    ],
                    capture_output=True,
                    text=True,
                    check=False,
                )
            except FileNotFoundError:
                # fallback: python walk
                return _count_production_callers_py(shim_id)
            for line in (proc.stdout or "").splitlines():
                line = line.strip()
                if not line:
                    continue
                # shim 包自身不算 caller
                if "/harness/" + shim_id.split(".", 1)[-1].replace(".", "/") in line.replace("\\", "/"):
                    continue
                if line not in hits:
                    hits.append(line)
    return hits


def _count_production_callers_py(shim_id: str) -> list[str]:
    dotted = "core.harness." + shim_id.split(".", 1)[-1]
    rx = re.compile(
        rf"(?:from|import)\s+{re.escape(dotted)}(?:\.|\s|$)"
    )
    hits: list[str] = []
    for base in _SEARCH_ROOTS:
        if not base.is_dir():
            continue
        for path in base.rglob("*.py"):
            sp = str(path)
            if "/tests/" in sp or path.name.startswith("test_"):
                continue
            if f"/harness/{shim_id.split('.', 1)[-1]}/" in sp.replace("\\", "/"):
                continue
            try:
                text = path.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            if rx.search(text):
                hits.append(sp)
    return hits


def _rel_workspace(path: Path) -> str:
    """相对工作区根的 POSIX 路径。"""
    try:
        return str(path.resolve().relative_to(ROOT)).replace("\\", "/")
    except ValueError:
        return str(path).replace("\\", "/")


def find_compat_shim_resurrects(head_lines: int = 40) -> list[str]:
    """扫描 harness 是否又出现 Compat 叶 shim 头标记。

    Args:
        head_lines: 只读文件前 N 行（标记通常在模块 docstring）。

    Returns:
        违规相对路径列表（已排序）。
    """
    if not HARNESS_ROOT.is_dir():
        return []
    hits: list[str] = []
    for path in HARNESS_ROOT.rglob("*.py"):
        rel = _rel_workspace(path)
        if rel in _COMPAT_ALLOWLIST:
            continue
        sp = rel.replace("\\", "/")
        if "/tests/" in sp or path.name.startswith("test_"):
            continue
        try:
            lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            continue
        head = "\n".join(lines[: max(1, head_lines)])
        if _COMPAT_MARKER.search(head):
            hits.append(rel)
    return sorted(hits)


def main() -> int:
    """校验 shim 退役登记表并按开关检查生产 caller。

    Returns:
        0 通过；非 0 表示登记缺失、过期或仍有生产引用。
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--strict-overdue",
        action="store_true",
        help="retire_by 已过期且 status 非 retired 时失败",
    )
    parser.add_argument(
        "--check-callers",
        action="store_true",
        default=True,
        help="retire_ready/warn 若出现生产 import 则失败（默认开）",
    )
    parser.add_argument(
        "--no-check-callers",
        action="store_true",
        help="关闭生产 caller 检查",
    )
    parser.add_argument(
        "--forbid-compat-resurrect",
        action="store_true",
        default=True,
        help="禁止 harness 再出现 Compat 叶 shim 头标记（默认开）",
    )
    parser.add_argument(
        "--allow-compat-resurrect",
        action="store_true",
        help="关闭 Compat 复活扫描（仅调试）",
    )
    args = parser.parse_args()
    check_callers = bool(args.check_callers) and not bool(args.no_check_callers)
    forbid_compat = bool(args.forbid_compat_resurrect) and not bool(
        args.allow_compat_resurrect
    )

    if not REG.is_file():
        print(f"FAIL: missing {REG}", file=sys.stderr)
        return 1

    data = _load_registry(REG.read_text(encoding="utf-8"))
    shims = data.get("shims") or []
    if not isinstance(shims, list) or not shims:
        print("FAIL: shims list empty", file=sys.stderr)
        return 1

    errors: list[str] = []
    today = date.today()
    for i, row in enumerate(shims):
        if not isinstance(row, dict):
            errors.append(f"shims[{i}] not a mapping")
            continue
        for key in REQUIRED:
            if not str(row.get(key) or "").strip():
                errors.append(f"{row.get('id', i)}: missing {key}")
        rel = str(row.get("path") or "")
        status = str(row.get("status") or "")
        # retired：路径可已物理删除；其它状态必须仍存在（防漏登）
        if rel and status != "retired" and not (ROOT / rel).exists():
            errors.append(f"{row.get('id')}: path not found: {rel}")
        if args.strict_overdue and status != "retired":
            try:
                rb = date.fromisoformat(str(row.get("retire_by")))
            except ValueError:
                errors.append(f"{row.get('id')}: bad retire_by")
                continue
            if rb < today:
                errors.append(
                    f"{row.get('id')}: overdue retire_by={rb} "
                    f"(extend in registry or delete shim)"
                )
        if check_callers and status in ("warn", "retire_ready", "retired"):
            sid = str(row.get("id") or "")
            callers = _count_production_callers(sid)
            if callers:
                errors.append(
                    f"{sid}: expected 0 production callers for status={status}, "
                    f"found {len(callers)}: {callers[:5]}"
                )

    if forbid_compat:
        for rel in find_compat_shim_resurrects():
            errors.append(
                f"compat-resurrect: {rel} "
                f"(删叶或改走 apps；勿再写 Compat shim 头)"
            )

    if errors:
        print("FAIL: shim retire registry")
        for e in errors:
            print(f"  - {e}")
        return 1
    print(f"PASS: shim retire registry ({len(shims)} shims)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
