#!/usr/bin/env python3
"""Q4/default-path：生产路径禁止旁路 ``resume_from_checkpoint``。

唯一允许调用方：``session_events.resume_session``（内部委托）。
``def resume_from_checkpoint`` 定义本身不计。

退出码：出现未允许文件中的调用 → 1；否则 0。
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCAN_ROOTS = [
    ROOT / "aiPlat-core" / "core",
    ROOT / "aiPlat-platform",
]
_PATTERN = re.compile(r"\.resume_from_checkpoint\s*\(")
_ALLOWED = {
    "aiPlat-core/core/harness/execution/session_events.py",
}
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
                if "def resume_from_checkpoint" in line:
                    continue
                if _PATTERN.search(line):
                    rel = p.relative_to(ROOT).as_posix()
                    out.append(f"{rel}:{i}")
    return sorted(set(out))


def main() -> int:
    """跑旁路检查。

    Returns:
        0 若仅 session_events 调用；1 若有旁路。
    """
    hits = _hits()
    bad = [h for h in hits if h.split(":", 1)[0] not in _ALLOWED]
    print(
        f"resume_from_checkpoint callers: total={len(hits)} "
        f"allowed={len(hits) - len(bad)} bypass={len(bad)}"
    )
    for h in hits:
        rel = h.split(":", 1)[0]
        mark = "ok" if rel in _ALLOWED else "BYPASS"
        print(f"  [{mark}] {h}")
    if bad:
        print(
            "FAIL: production resume_from_checkpoint bypass — "
            "route via resume_session / session_events"
        )
        return 1
    print("PASS: resume_from_checkpoint only via session_events")
    return 0


if __name__ == "__main__":
    sys.exit(main())
