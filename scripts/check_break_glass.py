#!/usr/bin/env python3
"""Break-glass 豁免文件校验（质量保证修正 #5）。

扫描 ``.aiplat/break_glass/*.yaml``：
- schema / reason / owner / expires_on / gates 必填
- ``expires_on`` 已过且无 ``follow_up_pr`` → ERROR（默认；``--warn-only`` 降级）
- 禁止空 gates

非目标：不自动放行 arch_guard；仅校验豁免记录本身可审计。
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import yaml

ROOT = Path(__file__).resolve().parent.parent
BG_DIR = ROOT / ".aiplat" / "break_glass"
SCHEMA = "aiplat.break_glass.v1"


def _parse_expires(raw: str) -> Optional[datetime]:
    """解析 ISO8601 expires_on。

    Args:
        raw: 时间字符串。
    """
    s = (raw or "").strip()
    if not s:
        return None
    try:
        if s.endswith("Z"):
            s = s[:-1] + "+00:00"
        return datetime.fromisoformat(s)
    except ValueError:
        return None


def load_entries() -> List[Tuple[Path, Dict[str, Any]]]:
    """加载全部 break_glass YAML。"""
    out: List[Tuple[Path, Dict[str, Any]]] = []
    if not BG_DIR.is_dir():
        return out
    seen = set()
    for p in sorted(BG_DIR.glob("*.yaml")) + sorted(BG_DIR.glob("*.yml")):
        if p in seen:
            continue
        seen.add(p)
        try:
            data = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
        except (yaml.YAMLError, OSError, TypeError):
            data = {"_load_error": True}
        if isinstance(data, dict):
            out.append((p, data))
    return out


def validate_entry(path: Path, data: Dict[str, Any], *, now: datetime) -> List[str]:
    """单条豁免校验错误列表。

    Args:
        path: 文件。
        data: YAML 根。
        now: 当前 UTC-aware 时间。
    """
    errs: List[str] = []
    rel = str(path.relative_to(ROOT)) if path.is_relative_to(ROOT) else str(path)
    if data.get("_load_error"):
        return [f"{rel}: YAML load failed"]
    if data.get("schema") != SCHEMA:
        errs.append(f"{rel}: schema must be {SCHEMA!r}")
    reason = str(data.get("reason") or "").strip()
    if len(reason) < 15:
        errs.append(f"{rel}: reason must be ≥15 chars")
    if not str(data.get("owner") or "").strip():
        errs.append(f"{rel}: owner missing")
    gates = data.get("gates")
    if not isinstance(gates, list) or not gates:
        errs.append(f"{rel}: gates must be a non-empty list")
    exp = _parse_expires(str(data.get("expires_on") or ""))
    if exp is None:
        errs.append(f"{rel}: expires_on missing or invalid ISO8601")
    else:
        if exp.tzinfo is None:
            exp = exp.replace(tzinfo=timezone.utc)
        follow = data.get("follow_up_pr")
        if exp < now and not follow:
            errs.append(
                f"{rel}: expired {exp.isoformat()} without follow_up_pr "
                "(close or open follow-up within 24h window)"
            )
    return errs


def active_entries(*, now: Optional[datetime] = None) -> List[Dict[str, Any]]:
    """未过期或有 follow_up 的豁免摘要（供 posture）。

    Args:
        now: 可选当前时间。
    """
    now = now or datetime.now(timezone.utc)
    out: List[Dict[str, Any]] = []
    for path, data in load_entries():
        if data.get("_load_error"):
            continue
        exp = _parse_expires(str(data.get("expires_on") or ""))
        expired = False
        if exp is not None:
            if exp.tzinfo is None:
                exp = exp.replace(tzinfo=timezone.utc)
            expired = exp < now and not data.get("follow_up_pr")
        if expired:
            continue
        out.append(
            {
                "path": str(path.relative_to(ROOT)) if path.is_relative_to(ROOT) else str(path),
                "owner": data.get("owner"),
                "expires_on": data.get("expires_on"),
                "gates": data.get("gates"),
                "follow_up_pr": data.get("follow_up_pr"),
            }
        )
    return out


def check(*, warn_only: bool = False, strict: bool = False) -> int:
    """校验全部豁免。

    Args:
        warn_only: 永不 exit 1。
        strict: 保留兼容；过期默认硬拦（除非 warn_only）。
    """
    del strict  # 过期默认 ERROR；warn_only 才降级
    now = datetime.now(timezone.utc)
    entries = load_entries()
    if not entries:
        print("OK break_glass (files=0)")
        return 0
    all_errs: List[str] = []
    for path, data in entries:
        errs = validate_entry(path, data, now=now)
        tag = "ERR" if errs else "OK"
        print(f"{tag} {path.name}")
        all_errs.extend(errs)
    if not all_errs:
        print(f"OK break_glass (files={len(entries)} errors=0)")
        return 0
    prefix = "WARNING" if warn_only else "ERROR"
    for e in all_errs:
        print(f"{prefix}: {e}")
    if warn_only:
        return 0
    print(
        f"ERROR: break_glass validation failed ({len(all_errs)}); "
        "see scripts/baselines/break_glass.schema.md"
    )
    return 1


def main(argv: Optional[List[str]] = None) -> int:
    """CLI。

    Args:
        argv: 可选参数。
    """
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--warn-only", action="store_true")
    ap.add_argument("--strict", action="store_true", help="同默认硬拦；保留兼容")
    ap.add_argument("--list-active", action="store_true", help="打印未过期摘要 JSON")
    args = ap.parse_args(argv)
    if args.list_active:
        import json

        print(json.dumps(active_entries(), ensure_ascii=False, indent=2))
        return 0
    return check(warn_only=bool(args.warn_only), strict=bool(args.strict))


if __name__ == "__main__":
    sys.exit(main())
