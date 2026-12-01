#!/usr/bin/env python3
"""Q6-legacy-exec-forbid ratchet：生产路径不得新增 legacy exec_drivers 调用。

覆盖：
  1. ``get_exec_driver(`` 调用者（文件路径 baseline）
  2. 直 import ``LocalExecDriver`` / ``DockerExecDriver`` / ``SSHExecDriver``
     （文件路径 baseline；``apps/exec_drivers`` 包内自引用豁免）

非目标：不删除 ``apps/exec_drivers`` 树；security_evidence / healthcheck / ALLOW 路径可保留。
退出码：调用者集合超出 baseline → 1；否则 0。
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASELINE = ROOT / "scripts" / "baselines" / "legacy_exec_driver_callers.txt"
DIRECT_BASELINE = ROOT / "scripts" / "baselines" / "legacy_exec_driver_direct_imports.txt"
REGISTRY_BASELINE = ROOT / "scripts" / "baselines" / "legacy_exec_registry_imports.txt"
SCAN_ROOTS = [
    ROOT / "aiPlat-core" / "core",
]
_PATTERN = re.compile(r"\bget_exec_driver\s*\(")
_DIRECT = re.compile(
    r"\b(?:from\s+core\.apps\.exec_drivers\.(?:local|docker|ssh)\s+import\s+"
    r"|import\s+core\.apps\.exec_drivers\.(?:local|docker|ssh)\b)"
    r"|(?:\b(?:Local|Docker|SSH)ExecDriver\b)"
)
_REGISTRY = re.compile(
    r"from\s+core\.apps\.exec_drivers\.registry\s+import\s+|"
    r"import\s+core\.apps\.exec_drivers\.registry\b|"
    r"from\s+\.\.exec_drivers\.registry\s+import\s+"
)
_SKIP = {".venv", "node_modules", "__pycache__", "/tests/", "/scripts/"}


def _skip(path: Path) -> bool:
    s = str(path).replace("\\", "/")
    if any(p in s for p in _SKIP):
        return True
    if "/apps/exec_drivers/" in s:
        return True
    if path.name.startswith("test_") or path.name.endswith("_test.py"):
        return True
    return False


def _get_exec_driver_hits() -> list[str]:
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


def _direct_import_hits() -> list[str]:
    """直 import / 类名引用 legacy driver（非 registry.get_exec_driver）。"""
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
                stripped = line.strip()
                if stripped.startswith("#"):
                    continue
                # 为什么：仅登记 import / 类实例化面；docstring 中的类名不算旁路
                if "import" not in line and "ExecDriver(" not in line:
                    continue
                if _DIRECT.search(line):
                    rel = p.relative_to(ROOT).as_posix()
                    out.append(f"{rel}:{i}")
    return sorted(set(out))


def _registry_import_hits() -> list[str]:
    """``core.apps.exec_drivers.registry`` 生产 import 点。"""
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
                stripped = line.strip()
                if stripped.startswith("#"):
                    continue
                if _REGISTRY.search(line):
                    rel = p.relative_to(ROOT).as_posix()
                    out.append(f"{rel}:{i}")
    return sorted(set(out))


def _load_baseline(path: Path) -> set[str]:
    if not path.is_file():
        return set()
    rows: set[str] = set()
    for line in path.read_text(encoding="utf-8").splitlines():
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
    hits = _get_exec_driver_hits()
    base = _load_baseline(BASELINE)
    hit_files = sorted({h.split(":", 1)[0] for h in hits})
    new = [f for f in hit_files if f not in base]
    print(
        f"legacy get_exec_driver callers: "
        f"total_files={len(hit_files)} baseline={len(base)} new={len(new)}"
    )
    for f in hit_files:
        mark = "NEW" if f not in base else "ok"
        print(f"  [{mark}] {f}")

    d_hits = _direct_import_hits()
    d_base = _load_baseline(DIRECT_BASELINE)
    d_files = sorted({h.split(":", 1)[0] for h in d_hits})
    d_new = [f for f in d_files if f not in d_base]
    print(
        f"legacy direct driver imports: "
        f"total_files={len(d_files)} baseline={len(d_base)} new={len(d_new)}"
    )
    for f in d_files:
        mark = "NEW" if f not in d_base else "ok"
        print(f"  [{mark}] {f}")
    for h in d_hits:
        print(f"    site {h}")

    r_hits = _registry_import_hits()
    r_base = _load_baseline(REGISTRY_BASELINE)
    r_files = sorted({h.split(":", 1)[0] for h in r_hits})
    r_new = [f for f in r_files if f not in r_base]
    print(
        f"legacy exec_drivers.registry imports: "
        f"total_files={len(r_files)} baseline={len(r_base)} new={len(r_new)}"
    )
    for f in r_files:
        mark = "NEW" if f not in r_base else "ok"
        print(f"  [{mark}] {f}")

    failed = False
    if new:
        print("FAIL: new production callers of get_exec_driver (update baseline only with review)")
        failed = True
    if d_new:
        print(
            "FAIL: new direct Local/Docker/SSH ExecDriver imports "
            "(prefer infra.exec; update direct baseline only with review)"
        )
        failed = True
    if r_new:
        print(
            "FAIL: new exec_drivers.registry imports "
            "(prefer CoreFacade/infra; update registry baseline only with review)"
        )
        failed = True
    if failed:
        return 1
    print("PASS: no new legacy exec_driver callers / direct / registry imports")
    return 0


if __name__ == "__main__":
    sys.exit(main())
