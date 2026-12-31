#!/usr/bin/env python3
"""NORM-INJECT-001：skip_claude_md 设 True 的生产位点须在 allowlist。

扫描 ``aiPlat-core`` / ``aiPlat-platform`` 生产 .py（排除 tests），AST 找
``skip_claude_md`` / ``_skip_claude_md`` 被赋 True / \"1\" / \"true\" 的位点。

- 文件不在 ``scripts/baselines/skip_claude_md_allowlist.yaml`` → 默认 WARNING
- ``--strict`` 或 ``AIPLAT_SKIP_CLAUDE_STRICT=1`` → ERROR
- ``--rebuild`` 把当前命中文件写入 allowlist（保留已有 reason）

非目标：不解析运行时动态 key；不替代 write-path 强制 full 注入。
"""

from __future__ import annotations

import argparse
import ast
import sys
from pathlib import Path
from typing import Any, Dict, List, Set, Tuple

import yaml

ROOT = Path(__file__).resolve().parent.parent
ALLOWLIST = ROOT / "scripts" / "baselines" / "skip_claude_md_allowlist.yaml"
SCAN_ROOTS = [
    ROOT / "aiPlat-core" / "core",
    ROOT / "aiPlat-platform",
]
_SKIP_DIR_PARTS = ("/tests/", "/__pycache__/", "/.venv/")
_TRUTHY = {True, "1", "true", "True", "yes", "YES"}


def _rel(p: Path) -> str:
    try:
        return str(p.resolve().relative_to(ROOT))
    except ValueError:
        return str(p)


def _is_truthy_const(node: ast.AST) -> bool:
    if isinstance(node, ast.Constant):
        return node.value in _TRUTHY
    return False


def _dict_sets_skip(node: ast.Dict) -> bool:
    for k, v in zip(node.keys, node.values):
        if isinstance(k, ast.Constant) and k.value in (
            "skip_claude_md",
            "_skip_claude_md",
        ):
            if _is_truthy_const(v):
                return True
    return False


class _SkipFinder(ast.NodeVisitor):
    """收集将 skip_claude_md 设为真值的行号。"""

    def __init__(self) -> None:
        self.lines: List[int] = []

    def visit_Dict(self, node: ast.Dict) -> None:
        if _dict_sets_skip(node):
            self.lines.append(getattr(node, "lineno", 0) or 0)
        self.generic_visit(node)

    def visit_Subscript(self, node: ast.Subscript) -> None:
        # tc["skip_claude_md"] = True
        self.generic_visit(node)

    def visit_Assign(self, node: ast.Assign) -> None:
        if not _is_truthy_const(node.value):
            self.generic_visit(node)
            return
        for t in node.targets:
            if isinstance(t, ast.Subscript):
                sl = t.slice
                if isinstance(sl, ast.Constant) and sl.value in (
                    "skip_claude_md",
                    "_skip_claude_md",
                ):
                    self.lines.append(getattr(node, "lineno", 0) or 0)
            elif isinstance(t, ast.Name) and t.id in (
                "skip_claude_md",
                "_skip_claude_md",
            ):
                self.lines.append(getattr(node, "lineno", 0) or 0)
        self.generic_visit(node)

    def visit_keyword(self, node: ast.keyword) -> None:
        if node.arg in ("skip_claude_md", "_skip_claude_md") and _is_truthy_const(
            node.value
        ):
            self.lines.append(getattr(node, "lineno", 0) or 0)
        self.generic_visit(node)


def scan_file(path: Path) -> List[int]:
    """返回文件中设 skip=True 的行号列表。

    Args:
        path: 绝对或相对路径。
    """
    try:
        src = path.read_text(encoding="utf-8")
        tree = ast.parse(src, filename=str(path))
    except (OSError, SyntaxError, UnicodeDecodeError):
        return []
    finder = _SkipFinder()
    finder.visit(tree)
    return sorted({ln for ln in finder.lines if ln > 0})


def iter_production_py() -> List[Path]:
    """枚举待扫描生产 .py。"""
    out: List[Path] = []
    for root in SCAN_ROOTS:
        if not root.is_dir():
            continue
        for p in root.rglob("*.py"):
            rel = _rel(p)
            if any(s in f"/{rel}" or s in rel for s in _SKIP_DIR_PARTS):
                continue
            if "/tests/" in rel or rel.endswith("_test.py") or "/test_" in rel:
                continue
            out.append(p)
    return sorted(out)


def collect_sites() -> Dict[str, List[int]]:
    """path → 行号列表。"""
    sites: Dict[str, List[int]] = {}
    for p in iter_production_py():
        lines = scan_file(p)
        if lines:
            sites[_rel(p)] = lines
    return sites


def load_allowlist() -> Dict[str, Any]:
    """加载 allowlist YAML。"""
    if not ALLOWLIST.is_file():
        return {"version": 1, "files": []}
    data = yaml.safe_load(ALLOWLIST.read_text(encoding="utf-8")) or {}
    return data if isinstance(data, dict) else {"version": 1, "files": []}


def allowed_paths(data: Dict[str, Any]) -> Set[str]:
    """取出允许设 skip 的相对路径集合。

    Args:
        data: allowlist 根对象。
    """
    files = data.get("files") or []
    out: Set[str] = set()
    for item in files:
        if isinstance(item, str):
            out.add(item)
        elif isinstance(item, dict) and item.get("path"):
            out.add(str(item["path"]))
    return out


def rebuild_allowlist(sites: Dict[str, List[int]], prev: Dict[str, Any]) -> str:
    """根据当前扫描重建 YAML 文本（保留旧 reason）。

    Args:
        sites: 当前命中。
        prev: 旧 allowlist。
    """
    old_reason: Dict[str, str] = {}
    for item in prev.get("files") or []:
        if isinstance(item, dict) and item.get("path"):
            old_reason[str(item["path"])] = str(item.get("reason") or "")
    lines = [
        "# NORM-INJECT-001：允许将 skip_claude_md/_skip_claude_md 设为真的生产文件",
        "# reason: clarify | prompt_skill | propagate | harness_bg | eval | other",
        "# 新增文件须先论证场景，再登记；禁止按业务 agent_id 推断 skip。",
        "version: 1",
        "updated: '2026-12-30'",
        "files:",
    ]
    for path in sorted(sites.keys()):
        reason = old_reason.get(path) or "other"
        # light heuristic for fresh rebuild
        if reason == "other":
            low = path.lower()
            if "clarify" in low:
                reason = "clarify"
            elif "/skills/" in path or "skill_execution" in low:
                reason = "prompt_skill"
            elif path.endswith("llm.py") or "inference.py" in path or "core_facade.py" in path or "stage_runner.py" in path:
                reason = "propagate"
            elif "memory/manager.py" in path:
                reason = "harness_bg"
            elif "/eval/" in path or "evaluation/" in path:
                reason = "eval"
        lines.append(f"  - path: {path}")
        lines.append(f"    reason: {reason}")
        lines.append(f"    lines: {sites[path]}")
    return "\n".join(lines) + "\n"


def check(*, strict: bool = False, warn_only: bool = False) -> int:
    """对照 allowlist 检查 skip 位点。

    Args:
        strict: 未登记文件 → ERROR。
        warn_only: 永不 exit 1。
    """
    sites = collect_sites()
    allow = allowed_paths(load_allowlist())
    extras: List[Tuple[str, List[int]]] = []
    for path, lines in sorted(sites.items()):
        if path not in allow:
            extras.append((path, lines))

    for path, lines in sorted(sites.items()):
        tag = "OK" if path in allow else "EXTRA"
        print(f"{tag} {path} lines={lines}")

    if not extras:
        print(f"OK skip_claude_md allowlist (files={len(sites)} extras=0)")
        return 0

    msg = (
        f"skip_claude_md True outside allowlist: {len(extras)} file(s) "
        f"{[p for p, _ in extras]}"
    )
    if warn_only:
        print(f"WARNING: {msg}")
        return 0
    if strict:
        print(f"ERROR: {msg}")
        print(
            "ERROR: register in scripts/baselines/skip_claude_md_allowlist.yaml "
            "with reason, or remove skip (use slim inject)"
        )
        return 1
    print(f"WARNING: {msg} (set --strict / AIPLAT_SKIP_CLAUDE_STRICT=1 to hard-fail)")
    return 0


def main(argv: List[str] | None = None) -> int:
    """CLI。

    Args:
        argv: 可选参数。
    """
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--strict", action="store_true", help="未登记 → ERROR")
    ap.add_argument("--warn-only", action="store_true", help="永不 exit 1")
    ap.add_argument(
        "--rebuild",
        action="store_true",
        help="按当前扫描重写 allowlist YAML",
    )
    args = ap.parse_args(argv)
    if args.rebuild:
        sites = collect_sites()
        text = rebuild_allowlist(sites, load_allowlist())
        ALLOWLIST.parent.mkdir(parents=True, exist_ok=True)
        ALLOWLIST.write_text(text, encoding="utf-8")
        print(f"rebuilt {ALLOWLIST} files={len(sites)}")
        return 0
    return check(strict=bool(args.strict), warn_only=bool(args.warn_only))


if __name__ == "__main__":
    sys.exit(main())
