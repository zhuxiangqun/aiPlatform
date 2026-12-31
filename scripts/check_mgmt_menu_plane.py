#!/usr/bin/env python3
"""NORM-MGMT-001：菜单/角色可见性归属管理平面。

扫描 ``aiPlat-core`` / ``aiPlat-infra`` 生产代码中的菜单可见性权威定义：
- ``ROLE_MENUS`` / ``_ROLE_MENU_GROUPS`` 等标识符
- 禁止把管理端侧边栏分组权威沉到 core/infra（应在 management ``roleMenuAccess``）

默认 WARNING；``--strict`` / ``AIPLAT_MGMT_MENU_STRICT=1`` 硬拦。
存量可登记 ``mgmt_menu_plane_allowlist.yaml``。
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Set, Tuple

import yaml

ROOT = Path(__file__).resolve().parent.parent
ALLOWLIST = ROOT / "scripts" / "baselines" / "mgmt_menu_plane_allowlist.yaml"
SCAN_ROOTS = [
    ROOT / "aiPlat-core",
    ROOT / "aiPlat-infra",
]
_SKIP_PARTS = ("/tests/", "/__pycache__/", "/.venv/", "/node_modules/")

_CALL_PATTERNS: List[Tuple[str, re.Pattern[str]]] = [
    ("ROLE_MENUS", re.compile(r"\bROLE_MENUS\b")),
    ("_ROLE_MENU_GROUPS", re.compile(r"\b_ROLE_MENU_GROUPS\b")),
    ("ROLE_MENU_GROUPS", re.compile(r"\bROLE_MENU_GROUPS\b")),
]


def _rel(p: Path) -> str:
    try:
        return str(p.resolve().relative_to(ROOT))
    except ValueError:
        return str(p)


def scan_file(path: Path) -> List[Tuple[int, str]]:
    """返回 (lineno, kind) 菜单平面标识符命中。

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
        if stripped.startswith("#") or stripped.startswith("//"):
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
        for p in root.rglob("*"):
            if not p.is_file() or p.suffix.lower() not in {".py", ".ts", ".tsx", ".js"}:
                continue
            rel = _rel(p)
            if any(s in f"/{rel}" or s in rel for s in _SKIP_PARTS):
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
        "# NORM-MGMT-001：core/infra 菜单可见性标识 grandfather",
        "# reason: mirror_brief | grandfather | other",
        "# 权威定义应在 aiPlat-management/.../roleMenuAccess.ts；core 勿再扩副本。",
        "version: 1",
        "updated: '2026-12-30'",
        "files:",
    ]
    if not sites:
        lines[-1] = "files: []"
        return "\n".join(lines) + "\n"
    for path in sorted(sites.keys()):
        reason = old_reason.get(path) or "grandfather"
        if reason == "grandfather" and "digital_human" in path and "platform_status_brief" in path:
            reason = "mirror_brief"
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
        print(f"OK mgmt menu plane allowlist (files={len(sites)} extras=0)")
        return 0

    msg = f"menu visibility symbols in core/infra outside allowlist: {len(extras)} {extras}"
    if warn_only:
        print(f"WARNING: {msg}")
        return 0
    if strict:
        print(f"ERROR: {msg}")
        print(
            "ERROR: keep ROLE_MENUS in aiPlat-management; or register "
            "scripts/baselines/mgmt_menu_plane_allowlist.yaml"
        )
        return 1
    print(f"WARNING: {msg} (set --strict / AIPLAT_MGMT_MENU_STRICT=1 to hard-fail)")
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
