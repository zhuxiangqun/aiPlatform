#!/usr/bin/env python3
"""check_session_progress_bypass.py — Pipeline 进度写入旁路守卫（Phase B6）。

规则（ratchet）：
  1. 扫描生产代码中对 ``append_run_event`` 的**位置参数**调用
     （``PipelineRunStore.append_run_event(run_id, event_type, ...)`` 签名）。
     ``execution_store`` 为 keyword-only（``run_id=``），不计入。
  2. 允许路径（硬编码）：
     - ``session_events.py``（唯一生产门面写入）
     - ``**/tests/**`` / ``test_*.py``（单测可直写 store）
  3. 其余命中须在 ``scripts/baselines/session_progress_bypass_allowlist.yaml``
     登记，且调用点上方 ≤5 行有 ``# progress-bypass-ok: <id>``。
  4. allowlist 多余 id → WARNING（不阻断）；未登记/未标注 → CI 阻断。

用法：
  python3 scripts/check_session_progress_bypass.py
  python3 scripts/check_session_progress_bypass.py --ci
  python3 scripts/check_session_progress_bypass.py --inventory
"""
from __future__ import annotations

import argparse
import ast
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple

try:
    import yaml
except ImportError:  # pragma: no cover
    yaml = None  # type: ignore

WORKSPACE = Path(__file__).resolve().parents[1]
ALLOWLIST_PATH = WORKSPACE / "scripts/baselines/session_progress_bypass_allowlist.yaml"
SCAN_ROOTS = [
    WORKSPACE / "aiPlat-core",
    WORKSPACE / "aiPlat-platform",
]
BYPASS_RE = re.compile(r"#\s*progress-bypass-ok:\s*([A-Za-z0-9_.-]+)")

# 门面与测试路径豁免（相对 WORKSPACE，posix）
HARD_ALLOW_SUFFIXES = (
    "core/harness/execution/session_events.py",
)


@dataclass
class CallSite:
    """位置参数 append_run_event 调用点。"""

    path: Path
    lineno: int
    stack: List[str]
    bypass_id: Optional[str]


@dataclass
class AllowEntry:
    """Allowlist 条目。"""

    id: str
    file: str
    disposition: str
    reason: str


def _rel(path: Path) -> str:
    try:
        return path.resolve().relative_to(WORKSPACE).as_posix()
    except ValueError:
        return path.as_posix()


def _is_hard_allowed(path: Path) -> bool:
    rel = _rel(path)
    if any(rel.endswith(s) or rel == s for s in HARD_ALLOW_SUFFIXES):
        return True
    parts = path.parts
    if "tests" in parts:
        return True
    if path.name.startswith("test_"):
        return True
    return False


def _load_allowlist(path: Path) -> Dict[str, AllowEntry]:
    if yaml is None:
        raise SystemExit("PyYAML required: pip install pyyaml")
    if not path.is_file():
        return {}
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    entries: Dict[str, AllowEntry] = {}
    for raw in data.get("entries") or []:
        eid = str(raw["id"]).strip()
        entries[eid] = AllowEntry(
            id=eid,
            file=str(raw.get("file") or ""),
            disposition=str(raw.get("disposition") or "migrate"),
            reason=str(raw.get("reason") or ""),
        )
    return entries


def _find_bypass_id(lines: List[str], lineno: int, lookback: int = 5) -> Optional[str]:
    start = max(0, lineno - 1 - lookback)
    end = lineno
    for i in range(end - 1, start - 1, -1):
        m = BYPASS_RE.search(lines[i])
        if m:
            return m.group(1)
    return None


def _is_positional_append(node: ast.Call) -> bool:
    """True if call looks like PipelineRunStore style (positional run_id)."""
    fn = node.func
    name = None
    if isinstance(fn, ast.Name):
        name = fn.id
    elif isinstance(fn, ast.Attribute):
        name = fn.attr
    if name != "append_run_event":
        return False
    # Keyword-only style (execution_store): first meaningful arg is keyword run_id=
    if node.args:
        return True
    return False


def _collect_file(path: Path) -> List[CallSite]:
    try:
        src = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return []
    try:
        tree = ast.parse(src, filename=str(path))
    except SyntaxError:
        return []
    lines = src.splitlines()
    sites: List[CallSite] = []

    class Visitor(ast.NodeVisitor):
        def __init__(self) -> None:
            self.stack: List[str] = []

        def visit_FunctionDef(self, node: ast.FunctionDef) -> None:  # type: ignore[override]
            self.stack.append(node.name)
            self.generic_visit(node)
            self.stack.pop()

        visit_AsyncFunctionDef = visit_FunctionDef  # type: ignore[assignment]

        def visit_Call(self, node: ast.Call) -> None:  # type: ignore[override]
            if _is_positional_append(node):
                # Skip the method definition body in pipeline_run_store itself
                # only if it is the INSERT implementation — still catch self.append
                # calls; definition is FunctionDef not Call.
                sites.append(
                    CallSite(
                        path=path,
                        lineno=node.lineno,
                        stack=list(self.stack),
                        bypass_id=_find_bypass_id(lines, node.lineno),
                    )
                )
            self.generic_visit(node)

    Visitor().visit(tree)
    return sites


def _iter_py_files() -> List[Path]:
    out: List[Path] = []
    for root in SCAN_ROOTS:
        if not root.is_dir():
            continue
        for p in root.rglob("*.py"):
            if any(x in p.parts for x in (".venv", "node_modules", "__pycache__")):
                continue
            out.append(p)
    return out


def check(
    allowlist: Dict[str, AllowEntry],
) -> Tuple[List[str], List[str], List[CallSite]]:
    """Returns (violations, warnings, sites).

    Args:
        allowlist: id → AllowEntry。
    """
    violations: List[str] = []
    warnings: List[str] = []
    all_sites: List[CallSite] = []
    used_ids: set = set()

    for path in _iter_py_files():
        sites = _collect_file(path)
        for site in sites:
            if _is_hard_allowed(site.path):
                continue
            all_sites.append(site)
            rel = _rel(site.path)
            leaf = site.stack[-1] if site.stack else "<module>"
            if not site.bypass_id:
                violations.append(
                    f"{rel}:{site.lineno} in {leaf}(): positional append_run_event "
                    f"outside Session facade — add emit_session_event or "
                    f"# progress-bypass-ok: <id> + allowlist entry"
                )
                continue
            used_ids.add(site.bypass_id)
            entry = allowlist.get(site.bypass_id)
            if entry is None:
                violations.append(
                    f"{rel}:{site.lineno}: progress-bypass-ok id {site.bypass_id!r} "
                    f"not in {ALLOWLIST_PATH.relative_to(WORKSPACE)}"
                )
                continue
            if entry.file and entry.file not in rel and not rel.endswith(entry.file):
                warnings.append(
                    f"{rel}:{site.lineno}: id={site.bypass_id} expected file "
                    f"{entry.file!r}"
                )
            if entry.disposition == "migrate":
                warnings.append(
                    f"{rel}:{site.lineno}: id={site.bypass_id} disposition=migrate — "
                    f"{entry.reason}"
                )

    for eid, entry in allowlist.items():
        if eid not in used_ids:
            warnings.append(
                f"allowlist stale: id={eid!r} ({entry.disposition}) — {entry.reason}"
            )

    return violations, warnings, all_sites


def _print_inventory(sites: List[CallSite], allowlist: Dict[str, AllowEntry]) -> None:
    print(f"{'FILE:LINE':<64}  {'ID':<24}  {'DISP':<10}  STACK")
    print("-" * 120)
    for site in sites:
        eid = site.bypass_id or "?"
        disp = allowlist[eid].disposition if eid in allowlist else "UNLISTED"
        stack = "/".join(site.stack) or "<module>"
        loc = f"{_rel(site.path)}:{site.lineno}"
        print(f"{loc:<64}  {eid:<24}  {disp:<10}  {stack}")


def main(argv: Optional[List[str]] = None) -> int:
    """CLI 入口。

    Args:
        argv: 可选参数列表。
    """
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--ci", action="store_true", help="violations → exit 1")
    ap.add_argument("--inventory", action="store_true", help="list residual sites")
    args = ap.parse_args(argv)

    allowlist = _load_allowlist(ALLOWLIST_PATH)
    violations, warnings, sites = check(allowlist)

    if args.inventory:
        _print_inventory(sites, allowlist)
        if not sites:
            print("(no residual positional PipelineRunStore.append_run_event sites)")
        return 0

    for w in warnings:
        print(f"WARNING: {w}")
    for v in violations:
        print(f"ERROR: {v}")

    if not violations and not warnings:
        print("✅ session progress bypass: clean (facade-only positional writes)")
    elif not violations:
        print(f"✅ session progress bypass: 0 errors, {len(warnings)} warning(s)")
    else:
        print(
            f"❌ session progress bypass: {len(violations)} error(s), "
            f"{len(warnings)} warning(s)"
        )

    if args.ci and violations:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
