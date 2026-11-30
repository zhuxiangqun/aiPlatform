#!/usr/bin/env python3
"""check_code_doc_map.py — hard-fail if code_doc_map.yaml points at missing files.

L6 (2026-11-30): map integrity is a CI / pre-commit hard gate. Reminder hits from
``check_doc_sync.sh`` stay advisory; broken map entries must not.

Usage:
  python3 scripts/check_code_doc_map.py
  python3 scripts/check_code_doc_map.py --ci
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

WORKSPACE = Path(__file__).resolve().parents[1]
MAP_FILE = WORKSPACE / "scripts" / "code_doc_map.yaml"


def _load_yaml(path: Path) -> dict:
    """Load YAML map; return empty dict if missing.

    Args:
        path: Absolute path to ``code_doc_map.yaml``.
    """
    try:
        import yaml
    except ImportError:
        print("❌ PyYAML required for check_code_doc_map.py")
        sys.exit(2)
    if not path.is_file():
        print(f"❌ missing map: {path}")
        sys.exit(2)
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def collect_targets(cfg: dict) -> list[tuple[str, str]]:
    """Collect (kind, relpath) targets that must exist on disk.

    Args:
        cfg: Parsed ``code_doc_map.yaml``.
    """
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


def main() -> int:
    """CLI: validate every mapped path exists under workspace root."""
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--ci", action="store_true", help="CI mode (same hard fail)")
    args = ap.parse_args()
    _ = args.ci  # flag reserved for callers; behavior is always hard-fail

    cfg = _load_yaml(MAP_FILE)
    missing: list[tuple[str, str]] = []
    seen: set[str] = set()
    for kind, rel in collect_targets(cfg):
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
    print("✅ code_doc_map integrity OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
