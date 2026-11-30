#!/usr/bin/env python3
"""check_code_doc_map.py — hard-fail if code_doc_map.yaml points at missing files.

L6 (2026-11-30): map integrity is a CI / pre-commit hard gate. Reminder hits from
``check_doc_sync.sh`` stay advisory; broken map entries must not.

Why stdlib fallback: Docs Verify CI has no PyYAML by default; existence checks
must not soft-skip just because the parser is missing.

Usage:
  python3 scripts/check_code_doc_map.py
  python3 scripts/check_code_doc_map.py --ci
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

WORKSPACE = Path(__file__).resolve().parents[1]
MAP_FILE = WORKSPACE / "scripts" / "code_doc_map.yaml"

# Paths we care about look like repo-relative files ending in common doc suffixes.
_PATH_ITEM = re.compile(
    r"^\s+-\s+([A-Za-z0-9_./\-]+\.(?:md|ya?ml|json|csv|txt))\s*(?:#.*)?$"
)
_KEY_DOCS = re.compile(r"^\s*(docs|downstream)\s*:\s*$")
_KEY_DESIGN = re.compile(r"^design_targets\s*:\s*$")
_TOP_KEY = re.compile(r"^[A-Za-z0-9_]+\s*:\s*$")


def _load_with_yaml(path: Path) -> list[tuple[str, str]]:
    """Load targets via PyYAML when available.

    Args:
        path: Absolute path to ``code_doc_map.yaml``.
    """
    import yaml  # type: ignore

    cfg = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    out: list[tuple[str, str]] = []
    for section in ("code_to_docs", "routes_to_docs"):
        for _key, entry in (cfg.get(section) or {}).items():
            for doc in entry.get("docs") or []:
                out.append((section, str(doc)))
    for _sot, entry in (cfg.get("source_of_truth") or {}).items():
        for doc in entry.get("downstream") or []:
            out.append(("source_of_truth", str(doc)))
    for doc in cfg.get("design_targets") or []:
        out.append(("design_targets", str(doc)))
    return out


def _load_stdlib(path: Path) -> list[tuple[str, str]]:
    """Minimal line parser for docs/downstream/design_targets list items.

    Args:
        path: Absolute path to ``code_doc_map.yaml``.
    """
    out: list[tuple[str, str]] = []
    mode: str | None = None
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if _KEY_DESIGN.match(line):
            mode = "design_targets"
            continue
        if _KEY_DOCS.match(line):
            key = line.strip().rstrip(":").strip()
            mode = "docs" if key == "docs" else "source_of_truth"
            continue
        # Leaving a list block when a new top-level or sibling mapping starts
        # without being a path item (e.g. ``hint:``).
        if mode and re.match(r"^\s{0,2}\w[\w]*\s*:", line) and not line.lstrip().startswith("-"):
            # nested keys like hint:/description: end the docs list
            if re.match(r"^\s+(hint|description|sync_script|note|regenerate|source|file)\s*:", line):
                if mode in {"docs", "source_of_truth"}:
                    mode = None
                continue
            if _TOP_KEY.match(line) and not line.startswith(" "):
                mode = None
                continue
        if mode is None:
            continue
        m = _PATH_ITEM.match(line)
        if m:
            out.append((mode, m.group(1)))
    return out


def collect_targets(path: Path) -> list[tuple[str, str]]:
    """Collect (kind, relpath) targets that must exist on disk.

    Args:
        path: Absolute path to ``code_doc_map.yaml``.
    """
    try:
        import yaml  # noqa: F401

        return _load_with_yaml(path)
    except ImportError:
        return _load_stdlib(path)


def main() -> int:
    """CLI: validate every mapped path exists under workspace root."""
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--ci", action="store_true", help="CI mode (same hard fail)")
    args = ap.parse_args()
    _ = args.ci

    if not MAP_FILE.is_file():
        print(f"❌ missing map: {MAP_FILE}")
        return 2

    targets = collect_targets(MAP_FILE)
    missing: list[tuple[str, str]] = []
    seen: set[str] = set()
    for kind, rel in targets:
        if rel in seen:
            continue
        seen.add(rel)
        if not (WORKSPACE / rel).exists():
            missing.append((kind, rel))

    print(f"code_doc_map targets={len(seen)} missing={len(missing)}")
    for kind, rel in missing:
        print(f"  ❌ [{kind}] {rel}")
    if missing:
        print("Fix scripts/code_doc_map.yaml paths (L6 map integrity hard gate).")
        return 1
    if len(seen) == 0:
        print("❌ parsed 0 targets — map parser failed")
        return 2
    print("✅ code_doc_map integrity OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
