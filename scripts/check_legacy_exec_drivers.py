#!/usr/bin/env python3
"""Q6-legacy-exec-forbid ratchet：生产路径 ``get_exec_driver`` 调用者不得新增。

非目标：不删除 ``apps/exec_drivers`` 树；security_evidence / healthcheck 可保留。
退出码：调用者集合超出 baseline → 1；否则 0。
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASELINE = ROOT / "scripts" / "baselines" / "legacy_exec_driver_callers.txt"
SCAN_ROOTS = [
    ROOT / "aiPlat-core" / "core",
]
_PATTERN = re.compile(r"\bget_exec_driver\s*\(")
_SKIP = {".venv", "node_modules", "__pycache__", "/tests/", "/scripts/"}


def _skip(path: Path) -> bool:
    s = str(path).replace("\\", "/")
    if any(p in s for p in _SKIP):
        return True
    if path.name.startswith("test_") or path.name.endswith("_test.py"):
        return True
    return False


def _hits() -> list[str]:
    out: list[str] = []
    for root in SCAN_ROOTS:
        if not root.is_dir():
            continue
        for p in root.rglob("*.py"):
            if _skip(p):
                continue
            try:
                text = p.read_text(encoding="utf-8")
            except OSError:
                continue
            for i, line in enumerate(text.splitlines(), 1):
                if _PATTERN.search(line) and "def get_exec_driver" not in line:
                    rel = p.relative_to(ROOT).as_posix()
                    out.append(f"{rel}:{i}")
    return sorted(set(out))


def _load_baseline() -> set[str]:
    if not BASELINE.is_file():
        return set()
    rows: set[str] = set()
    for line in BASELINE.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        rows.add(s.split("#", 1)[0].strip())
    return rows


def main() -> int:
    """跑 ratchet。

    Returns:
        0 若无新增调用者；1 若有。
    """
    hits = _hits()
    base = _load_baseline()
    # baseline stores file paths only
    hit_files = sorted({h.split(":", 1)[0] for h in hits})
    new = [f for f in hit_files if f not in base]
    print(f"legacy get_exec_driver callers: total_files={len(hit_files)} baseline={len(base)} new={len(new)}")
    for f in hit_files:
        mark = "NEW" if f not in base else "ok"
        print(f"  [{mark}] {f}")
    if new:
        print("FAIL: new production callers of get_exec_driver (update baseline only with review)")
        return 1
    print("PASS: no new get_exec_driver callers")
    return 0


if __name__ == "__main__":
    sys.exit(main())
