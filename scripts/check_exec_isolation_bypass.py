#!/usr/bin/env python3
"""check_exec_isolation_bypass.py — C5 执行隔离旁路守卫（ratchet）。

检测生产 .py 中：
  1. ``from ...os_sandbox import`` / ``import ...os_sandbox``
  2. subprocess 风格调用以 docker / bwrap / sandbox-exec 为可执行名

允许：
  - tests/
  - allowlist 文件 + ``# exec-bypass-ok: <id>``（≤5 行上方）
  - os_sandbox.py 自身定义文件（仍须在 allowlist）

用法：
  python3 scripts/check_exec_isolation_bypass.py
  python3 scripts/check_exec_isolation_bypass.py --ci
  python3 scripts/check_exec_isolation_bypass.py --inventory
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
ALLOWLIST_PATH = WORKSPACE / "scripts/baselines/exec_isolation_bypass_allowlist.yaml"
SCAN_ROOT = WORKSPACE / "aiPlat-core"
BYPASS_RE = re.compile(r"#\s*exec-bypass-ok:\s*([A-Za-z0-9_.-]+)")
IMPORT_OS_SANDBOX = re.compile(
    r"(?:from\s+[\w.]*\bos_sandbox\b[\w.]*\s+import)|(?:import\s+[\w.]*\bos_sandbox\b)"
)
BINARIES = frozenset({"docker", "bwrap", "sandbox-exec"})


@dataclass
class Hit:
    """违规或旁路命中。"""

    path: Path
    lineno: int
    kind: str
    bypass_id: Optional[str]
    detail: str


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


def _load_allowlist(path: Path) -> Dict[str, AllowEntry]:
    if yaml is None:
        raise SystemExit("PyYAML required")
    if not path.is_file():
        return {}
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    out: Dict[str, AllowEntry] = {}
    for raw in data.get("entries") or []:
        eid = str(raw["id"]).strip()
        out[eid] = AllowEntry(
            id=eid,
            file=str(raw.get("file") or ""),
            disposition=str(raw.get("disposition") or "migrate"),
            reason=str(raw.get("reason") or ""),
        )
    return out


def _find_bypass(lines: List[str], lineno: int, lookback: int = 5) -> Optional[str]:
    start = max(0, lineno - 1 - lookback)
    for i in range(lineno - 1, start - 1, -1):
        m = BYPASS_RE.search(lines[i])
        if m:
            return m.group(1)
    return None


def _string_const(node: ast.AST) -> Optional[str]:
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    return None


def _collect_file(path: Path) -> List[Hit]:
    try:
        src = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return []
    lines = src.splitlines()
    hits: List[Hit] = []

    for i, line in enumerate(lines, start=1):
        if IMPORT_OS_SANDBOX.search(line):
            hits.append(
                Hit(
                    path=path,
                    lineno=i,
                    kind="os_sandbox_import",
                    bypass_id=_find_bypass(lines, i),
                    detail=line.strip()[:120],
                )
            )

    try:
        tree = ast.parse(src, filename=str(path))
    except SyntaxError:
        return hits

    class V(ast.NodeVisitor):
        def visit_Call(self, node: ast.Call) -> None:  # type: ignore[override]
            # subprocess.run([...]) / Popen / call / asyncio.create_subprocess_exec("docker", ...)
            fn = node.func
            name = ""
            if isinstance(fn, ast.Attribute):
                name = fn.attr
            elif isinstance(fn, ast.Name):
                name = fn.id
            bin_name = None
            detail = ""
            if name in {"run", "Popen", "call", "check_call", "check_output"}:
                argv = None
                if node.args:
                    argv = node.args[0]
                for kw in node.keywords:
                    if kw.arg == "args":
                        argv = kw.value
                if isinstance(argv, (ast.List, ast.Tuple)) and argv.elts:
                    bin_name = _string_const(argv.elts[0])
                    detail = f"{name}([{bin_name}, ...])"
            elif name == "create_subprocess_exec" and node.args:
                bin_name = _string_const(node.args[0])
                detail = f"create_subprocess_exec({bin_name!r}, ...)"
            if bin_name in BINARIES:
                hits.append(
                    Hit(
                        path=path,
                        lineno=node.lineno,
                        kind=f"subprocess_{bin_name}",
                        bypass_id=_find_bypass(lines, node.lineno),
                        detail=detail or bin_name,
                    )
                )
            self.generic_visit(node)

    V().visit(tree)
    return hits


def _iter_py() -> List[Path]:
    out: List[Path] = []
    if not SCAN_ROOT.is_dir():
        return out
    for p in SCAN_ROOT.rglob("*.py"):
        if any(x in p.parts for x in (".venv", "node_modules", "__pycache__", "tests")):
            continue
        if p.name.startswith("test_"):
            continue
        out.append(p)
    return out


def check(allowlist: Dict[str, AllowEntry]) -> Tuple[List[str], List[str], List[Hit]]:
    """扫描生产代码并对照 allowlist。

    Args:
        allowlist: id → AllowEntry。

    Returns:
        (violations, warnings, residual hits)。
    """
    violations: List[str] = []
    warnings: List[str] = []
    residual: List[Hit] = []
    used: set = set()

    for path in _iter_py():
        for hit in _collect_file(path):
            residual.append(hit)
            rel = _rel(hit.path)
            if not hit.bypass_id:
                # allow if file path matches an allowlist entry file (legacy debt)
                matched = [
                    e
                    for e in allowlist.values()
                    if e.file and (rel == e.file or rel.endswith(e.file))
                ]
                if matched:
                    used.add(matched[0].id)
                    if matched[0].disposition == "migrate":
                        warnings.append(
                            f"{rel}:{hit.lineno}: allowlisted {matched[0].id} "
                            f"(migrate) — {matched[0].reason}"
                        )
                    continue
                violations.append(
                    f"{rel}:{hit.lineno} {hit.kind}: {hit.detail} — "
                    f"add # exec-bypass-ok: <id> + allowlist or route via infra.exec"
                )
                continue
            used.add(hit.bypass_id)
            entry = allowlist.get(hit.bypass_id)
            if entry is None:
                violations.append(
                    f"{rel}:{hit.lineno}: exec-bypass-ok id {hit.bypass_id!r} "
                    f"not in allowlist"
                )
            elif entry.disposition == "migrate":
                warnings.append(
                    f"{rel}:{hit.lineno}: id={hit.bypass_id} migrate — {entry.reason}"
                )

    for eid, entry in allowlist.items():
        if eid not in used:
            warnings.append(f"allowlist stale?: id={eid!r} unused — {entry.reason}")

    return violations, warnings, residual


def main(argv: Optional[List[str]] = None) -> int:
    """CLI。

    Args:
        argv: args.
    """
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--ci", action="store_true")
    ap.add_argument("--inventory", action="store_true")
    args = ap.parse_args(argv)
    allowlist = _load_allowlist(ALLOWLIST_PATH)
    violations, warnings, residual = check(allowlist)

    if args.inventory:
        for h in residual:
            print(f"{_rel(h.path)}:{h.lineno}\t{h.kind}\t{h.bypass_id or '-'}\t{h.detail}")
        print(f"total_hits={len(residual)}")
        return 0

    for w in warnings:
        print(f"WARNING: {w}")
    for v in violations:
        print(f"ERROR: {v}")

    if not violations:
        print(
            f"✅ exec isolation bypass: 0 errors, {len(warnings)} warning(s), "
            f"hits={len(residual)}"
        )
    else:
        print(f"❌ exec isolation: {len(violations)} error(s)")

    if args.ci and violations:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
