#!/usr/bin/env python3
"""check_doc_claimed_paths.py — block known-false As-Is path claims in docs.

L6 (2026-11-30): narrative fidelity hard gate for a curated denylist.
Does not attempt full backtick-path existence scanning (too noisy).

Exempt lines containing negation / historical markers (已删除 / 不存在 / 勿再 / …).
Skips archive paths and the fidelity audit ledger itself.

Usage:
  python3 scripts/check_doc_claimed_paths.py
  python3 scripts/check_doc_claimed_paths.py --ci
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

WORKSPACE = Path(__file__).resolve().parents[1]

# Why curated denylist: full path-existence scan false-positives on globs,
# relative doc names, and To-Be trees. These strings were real fidelity P0s.
DENYLIST: list[re.Pattern[str]] = [
    re.compile(r"(?<![\w./-])infrastructure/langchain/"),
    re.compile(r"harness/infrastructure/langchain/"),
    re.compile(r"(?<![\w./-])openai_adapter\.py"),
    re.compile(r"(?<![\w./-])anthropic_adapter\.py"),
    re.compile(r"(?<![\w./-])local_adapter\.py"),
]

NEGATION = re.compile(
    r"(不存在|已删除|勿再|已改为|已去掉|已迁|historical|假路径|取代旧|禁止|不得|"
    r"不要再写|勿写|非\s*per-provider|非\s+|/非|而非|不是)"
)

SCAN_ROOTS = [
    WORKSPACE / "docs",
    WORKSPACE / "aiPlat-core" / "docs",
    WORKSPACE / "aiPlat-infra" / "docs",
    WORKSPACE / "aiPlat-platform" / "docs",
    WORKSPACE / "aiPlat-management" / "docs",
    WORKSPACE / "aiPlat-app" / "docs",
]

SKIP_NAME_SUBSTR = (
    "DOC_FIDELITY_AUDIT",
    "/archive/",
    "/_archive/",
)


def _should_skip(path: Path) -> bool:
    """Return True if path is archive or fidelity ledger.

    Args:
        path: Absolute markdown path under a docs root.
    """
    rel = str(path.relative_to(WORKSPACE)).replace("\\", "/")
    if any(s in rel for s in SKIP_NAME_SUBSTR):
        return True
    parts = {p.lower() for p in path.parts}
    return "archive" in parts or "_archive" in parts


def scan() -> list[tuple[str, int, str]]:
    """Scan maintenance docs for denylist hits on non-negated lines.

    Returns:
        List of ``(relpath, line_no, line)`` violations.
    """
    hits: list[tuple[str, int, str]] = []
    for root in SCAN_ROOTS:
        if not root.is_dir():
            continue
        for path in root.rglob("*.md"):
            if _should_skip(path):
                continue
            try:
                lines = path.read_text(encoding="utf-8", errors="ignore").splitlines()
            except OSError:
                continue
            rel = str(path.relative_to(WORKSPACE))
            for i, line in enumerate(lines, 1):
                if NEGATION.search(line):
                    continue
                for pat in DENYLIST:
                    if pat.search(line):
                        hits.append((rel, i, line.strip()[:160]))
                        break
    return hits


def main() -> int:
    """CLI entry for claimed-path denylist gate."""
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--ci", action="store_true", help="CI mode (same hard fail)")
    args = ap.parse_args()
    _ = args.ci

    hits = scan()
    print(f"claimed_path_deny hits={len(hits)}")
    for rel, ln, preview in hits[:40]:
        print(f"  ❌ {rel}:{ln}: {preview}")
    if len(hits) > 40:
        print(f"  ... +{len(hits) - 40} more")
    if hits:
        print(
            "Remove false As-Is path claims, or mark the line as historical "
            "(不存在/已删除/勿再). L6 denylist gate."
        )
        return 1
    print("✅ claimed-path denylist OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
