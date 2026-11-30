#!/usr/bin/env python3
"""check_doc_claimed_paths.py — block known-false As-Is path claims in docs + CLAUDE.

L6 (2026-11-30): narrative fidelity hard gate for a curated denylist.
Does not attempt full backtick-path existence scanning (too noisy).

Two tiers:
  * AS_IS — false current-tree claims; soft negation (禁止/不得/❌) exempts.
  * NO_CANONICAL — deleted/wrong paths that must not be taught as the live
    entry even inside「禁止 import X」examples; only hard historical markers
    (已删除 / 勿再 / …) exempt. This closes the CLAUDE §5.7 fossil gap.

Also scans all six workspace CLAUDE.md files (not only docs/**).

Usage:
  python3 scripts/check_doc_claimed_paths.py
  python3 scripts/check_doc_claimed_paths.py --ci
  python3 scripts/check_doc_claimed_paths.py --self-test
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

WORKSPACE = Path(__file__).resolve().parents[1]

# False As-Is trees / per-provider adapters (禁止/❌ lines OK).
DENYLIST_AS_IS: list[re.Pattern[str]] = [
    re.compile(r"(?<![\w./-])infrastructure/langchain/"),
    re.compile(r"harness/infrastructure/langchain/"),
    re.compile(r"(?<![\w./-])openai_adapter\.py"),
    re.compile(r"(?<![\w./-])anthropic_adapter\.py"),
    re.compile(r"(?<![\w./-])local_adapter\.py"),
]

# Must not be cited as the live module/path without hard historical wording.
# 「禁止 import execution/engine.py」 alone is a violation — agents treat X as entry.
DENYLIST_NO_CANONICAL: list[re.Pattern[str]] = [
    re.compile(r"(?<![\w./-])(?:core/)?harness/execution/engine\.py"),
    re.compile(r"(?<![\w./-])execution/engine\.py"),
    # Docs live at aiPlat-core/docs/, not under the Python package core/
    re.compile(r"(?<![\w./-])core/docs/"),
]

# 「待删除」after physical delete — must say 已删除/已物理删除 on same line.
PENDING_DEAD = re.compile(
    r"(?:model_registry|model_router)\.py.{0,80}待删除|待删除.{0,80}(?:model_registry|model_router)\.py"
)

# Soft: intentional anti-pattern wording (AS_IS tier only).
SOFT_NEGATION = re.compile(
    r"(禁止|不得|❌|非\s*per-provider|非\s+|/非|而非|不是)"
)

# Hard: line acknowledges the path is gone / must not be re-taught.
HARD_HISTORICAL = re.compile(
    r"(不存在|已删除|已物理删除|勿再|已改为|已去掉|已迁|historical|假路径|取代旧|"
    r"不要再写|勿写|勿再写|错误前缀)"
)

SCAN_ROOTS = [
    WORKSPACE / "docs",
    WORKSPACE / "aiPlat-core" / "docs",
    WORKSPACE / "aiPlat-infra" / "docs",
    WORKSPACE / "aiPlat-platform" / "docs",
    WORKSPACE / "aiPlat-management" / "docs",
    WORKSPACE / "aiPlat-app" / "docs",
]

CLAUDE_FILES = [
    WORKSPACE / "CLAUDE.md",
    WORKSPACE / "aiPlat-core" / "CLAUDE.md",
    WORKSPACE / "aiPlat-infra" / "CLAUDE.md",
    WORKSPACE / "aiPlat-platform" / "CLAUDE.md",
    WORKSPACE / "aiPlat-management" / "CLAUDE.md",
    WORKSPACE / "aiPlat-app" / "CLAUDE.md",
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


def _hit_reason(line: str) -> str | None:
    """Return violation reason if line fails denylist policy, else None.

    Args:
        line: One markdown/CLAUDE line (stripped or raw).
    """
    hard = bool(HARD_HISTORICAL.search(line))
    soft = bool(SOFT_NEGATION.search(line))

    for pat in DENYLIST_NO_CANONICAL:
        if pat.search(line) and not hard:
            return "no_canonical"
    for pat in DENYLIST_AS_IS:
        if pat.search(line) and not (hard or soft):
            return "as_is"
    if PENDING_DEAD.search(line) and not hard:
        return "pending_dead"
    return None


def _iter_scan_paths() -> list[Path]:
    """Collect markdown paths under docs roots plus six CLAUDE.md files."""
    out: list[Path] = []
    seen: set[Path] = set()
    for root in SCAN_ROOTS:
        if not root.is_dir():
            continue
        for path in root.rglob("*.md"):
            if _should_skip(path):
                continue
            if path not in seen:
                seen.add(path)
                out.append(path)
    for path in CLAUDE_FILES:
        if path.is_file() and path not in seen:
            seen.add(path)
            out.append(path)
    return out


def scan() -> list[tuple[str, int, str, str]]:
    """Scan docs + CLAUDE for denylist / pending-dead violations.

    Returns:
        List of ``(relpath, line_no, reason, line_preview)``.
    """
    hits: list[tuple[str, int, str, str]] = []
    for path in _iter_scan_paths():
        try:
            lines = path.read_text(encoding="utf-8", errors="ignore").splitlines()
        except OSError:
            continue
        rel = str(path.relative_to(WORKSPACE))
        for i, line in enumerate(lines, 1):
            reason = _hit_reason(line)
            if reason:
                hits.append((rel, i, reason, line.strip()[:160]))
    return hits


def _self_test() -> int:
    """Assert tier / exemption rules without touching the filesystem.

    Returns:
        0 on pass, 1 on failure.
    """
    cases: list[tuple[str, bool, str]] = [
        # NO_CANONICAL: forbid-only must fail
        ("`api/routers/` **禁止**直接 import `core/harness/execution/engine.py`", True, "forbid-engine"),
        ("旧路径 `execution/engine.py` **已删除**，勿再写", False, "engine-historical"),
        ("- `core/docs/harness/index.md` §Harness", True, "core-docs-wrong"),
        ("文档在 `aiPlat-core/docs/`；禁止 `core/docs/` 这类错误前缀", False, "core-docs-rule"),
        # AS_IS: 禁止 exempts
        ("禁止 `openai_adapter.py` per-provider 类", False, "adapter-forbid"),
        ("使用 `openai_adapter.py` 调用远端", True, "adapter-as-is"),
        # pending dead
        ("`model_registry.py` 标注为 deprecated，待删除。", True, "registry-pending"),
        ("`model_registry.py` **已物理删除**；禁止再写「待删除」", False, "registry-gone"),
    ]
    failed = 0
    for line, want_hit, name in cases:
        got = _hit_reason(line) is not None
        if got != want_hit:
            print(f"  ❌ self-test {name}: want_hit={want_hit} got={got} line={line[:80]}")
            failed += 1
        else:
            print(f"  ✅ self-test {name}")
    return 1 if failed else 0


def main() -> int:
    """CLI entry for claimed-path denylist gate."""
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--ci", action="store_true", help="CI mode (same hard fail)")
    ap.add_argument("--self-test", action="store_true", help="Run embedded policy unit checks")
    args = ap.parse_args()
    _ = args.ci

    if args.self_test:
        rc = _self_test()
        print("✅ claimed-path self-test OK" if rc == 0 else "❌ claimed-path self-test FAILED")
        return rc

    # Policy unit checks always run first so CI cannot ship a broken denylist.
    st = _self_test()
    if st != 0:
        print("❌ claimed-path self-test FAILED (refusing scan)")
        return st

    hits = scan()
    print(f"claimed_path_deny hits={len(hits)}")
    for rel, ln, reason, preview in hits[:40]:
        print(f"  ❌ [{reason}] {rel}:{ln}: {preview}")
    if len(hits) > 40:
        print(f"  ... +{len(hits) - 40} more")
    if hits:
        print(
            "Fix CLAUDE/docs fossils: do not teach deleted/wrong paths as live entries. "
            "Mark historical with 已删除/勿再/错误前缀 (NO_CANONICAL), or 禁止/❌ (AS_IS only). "
            "L6 denylist gate."
        )
        return 1
    print("✅ claimed-path denylist OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
