#!/usr/bin/env python3
"""NORM-POLICY-001：权限判定位点 allowlist（PolicyGate 单次检查投影）。

扫描生产 .py 中的权限*判定*调用（非 ``def`` 定义）：
- ``rbac_check_permission(`` / ``.check_permission(`` / ``check_permission(``
- ``PolicyGate()`` 直构

定义文件（rbac/permission/policy_gate 本体）与已登记调用方可存在；
未登记文件 → 默认 WARNING（``--strict`` 升 ERROR）。

非目标：不证明「同一请求只判一次」的运行时语义；那仍靠 checklist + 评审。
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Set, Tuple

import yaml

ROOT = Path(__file__).resolve().parent.parent
ALLOWLIST = ROOT / "scripts" / "baselines" / "policy_single_check_allowlist.yaml"
SCAN_ROOTS = [
    ROOT / "aiPlat-core" / "core",
    ROOT / "aiPlat-platform",
]
_SKIP_PARTS = ("/tests/", "/__pycache__/", "/.venv/")

_CALL_PATTERNS: List[Tuple[str, re.Pattern[str]]] = [
    ("rbac_check_permission", re.compile(r"\brbac_check_permission\s*\(")),
    ("check_permission", re.compile(r"(?<!\.)\bcheck_permission\s*\(")),
    ("perm_mgr.check_permission", re.compile(r"\.check_permission\s*\(")),
    ("PolicyGate()", re.compile(r"\bPolicyGate\s*\(\s*\)")),
]
_DEF_LINE = re.compile(r"^\s*(?:async\s+)?def\s+check_permission\b")


def _rel(p: Path) -> str:
    try:
        return str(p.resolve().relative_to(ROOT))
    except ValueError:
        return str(p)


def scan_file(path: Path) -> List[Tuple[int, str]]:
    """返回 (lineno, kind) 判定调用。

    Args:
        path: 文件路径。
    """
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return []
    hits: List[Tuple[int, str]] = []
    for i, line in enumerate(text.splitlines(), 1):
        stripped = line.strip()
        if stripped.startswith("#"):
            continue
        if _DEF_LINE.search(line):
            continue
        for kind, pat in _CALL_PATTERNS:
            if pat.search(line):
                hits.append((i, kind))
                break
    return hits


def collect_sites() -> Dict[str, List[Tuple[int, str]]]:
    """path → [(line, kind), ...]。"""
    sites: Dict[str, List[Tuple[int, str]]] = {}
    for root in SCAN_ROOTS:
        if not root.is_dir():
            continue
        for p in root.rglob("*.py"):
            rel = _rel(p)
            if any(s in f"/{rel}" or s in rel for s in _SKIP_PARTS):
                continue
            if "/tests/" in rel:
                continue
            hits = scan_file(p)
            if hits:
                sites[rel] = hits
    return sites


def load_allowlist() -> Dict[str, Any]:
    """加载 allowlist。"""
    if not ALLOWLIST.is_file():
        return {"version": 1, "files": []}
    data = yaml.safe_load(ALLOWLIST.read_text(encoding="utf-8")) or {}
    return data if isinstance(data, dict) else {"version": 1, "files": []}


def allowed_paths(data: Dict[str, Any]) -> Set[str]:
    """允许路径集合。

    Args:
        data: allowlist 根。
    """
    out: Set[str] = set()
    for item in data.get("files") or []:
        if isinstance(item, str):
            out.add(item)
        elif isinstance(item, dict) and item.get("path"):
            out.add(str(item["path"]))
    return out


def rebuild_allowlist(
    sites: Dict[str, List[Tuple[int, str]]], prev: Dict[str, Any]
) -> str:
    """重建 YAML。

    Args:
        sites: 当前命中。
        prev: 旧 allowlist。
    """
    old_reason: Dict[str, str] = {}
    for item in prev.get("files") or []:
        if isinstance(item, dict) and item.get("path"):
            old_reason[str(item["path"])] = str(item.get("reason") or "")
    lines = [
        "# NORM-POLICY-001：允许的权限判定 / PolicyGate() 生产文件",
        "# reason: definition | policy_gate | syscall | facade | grandfather | other",
        "# 新增 HTTP/router 权限判定应收敛到 PolicyGate；禁止叠床架屋。",
        "version: 1",
        "updated: '2026-12-30'",
        "files:",
    ]
    for path in sorted(sites.keys()):
        reason = old_reason.get(path) or "other"
        if reason == "other":
            low = path.lower()
            if low.endswith("rbac.py") or low.endswith("permission.py"):
                reason = "definition"
            elif "policy_gate.py" in path:
                reason = "policy_gate"
            elif "/syscalls/" in path:
                reason = "syscall"
            elif path.endswith("core_facade.py"):
                reason = "facade"
            elif "/routers/" in path or "/api/deps/" in path or "/apps/" in path:
                reason = "grandfather"
        kinds = sorted({k for _, k in sites[path]})
        line_nos = [ln for ln, _ in sites[path]]
        lines.append(f"  - path: {path}")
        lines.append(f"    reason: {reason}")
        lines.append(f"    kinds: {kinds}")
        lines.append(f"    lines: {line_nos}")
    return "\n".join(lines) + "\n"


def check(*, strict: bool = False, warn_only: bool = False) -> int:
    """对照 allowlist。

    Args:
        strict: 未登记 → ERROR。
        warn_only: 永不 exit 1。
    """
    sites = collect_sites()
    allow = allowed_paths(load_allowlist())
    extras: List[str] = []
    for path, hits in sorted(sites.items()):
        tag = "OK" if path in allow else "EXTRA"
        summary = ",".join(f"{ln}:{k}" for ln, k in hits[:8])
        print(f"{tag} {path} [{summary}]")
        if path not in allow:
            extras.append(path)

    if not extras:
        print(f"OK policy single-check allowlist (files={len(sites)} extras=0)")
        return 0

    msg = f"permission-check sites outside allowlist: {len(extras)} {extras}"
    if warn_only:
        print(f"WARNING: {msg}")
        return 0
    if strict:
        print(f"ERROR: {msg}")
        print(
            "ERROR: route authz through PolicyGate; or register in "
            "scripts/baselines/policy_single_check_allowlist.yaml"
        )
        return 1
    print(f"WARNING: {msg} (set --strict / AIPLAT_POLICY_SINGLE_STRICT=1 to hard-fail)")
    return 0


def main(argv: List[str] | None = None) -> int:
    """CLI。

    Args:
        argv: 可选参数。
    """
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("--warn-only", action="store_true")
    ap.add_argument("--rebuild", action="store_true")
    args = ap.parse_args(argv)
    if args.rebuild:
        sites = collect_sites()
        ALLOWLIST.parent.mkdir(parents=True, exist_ok=True)
        ALLOWLIST.write_text(
            rebuild_allowlist(sites, load_allowlist()), encoding="utf-8"
        )
        print(f"rebuilt {ALLOWLIST} files={len(sites)}")
        return 0
    return check(strict=bool(args.strict), warn_only=bool(args.warn_only))


if __name__ == "__main__":
    sys.exit(main())
