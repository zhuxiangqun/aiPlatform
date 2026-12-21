#!/usr/bin/env python3
"""Suggest promote/orphan/internal for CAPABILITIES ⚠️ auto-pending rows.

非目标：不自动改 ✅（真认证需人工读 caller）。扫描非测试引用后打印建议。

Usage:
  python3 scripts/suggest_capability_confirm.py
  python3 scripts/suggest_capability_confirm.py --chapter '一、Harness'
  python3 scripts/suggest_capability_confirm.py --json
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

ROOT = Path(__file__).resolve().parent.parent
CAP_FILE = ROOT / "AIPLAT_CAPABILITIES.md"
PENDING_NOTE = "自动登记·待确认章节与接线（非已认证）"
SEARCH_ROOTS = (
    "aiPlat-core",
    "aiPlat-platform",
    "aiPlat-management",
    "aiPlat-app",
    "aiPlat-infra",
    "scripts",
    "packages",
)
CODE_GLOBS = (
    "--glob",
    "*.py",
    "--glob",
    "*.ts",
    "--glob",
    "*.tsx",
    "--glob",
    "!**/tests/**",
    "--glob",
    "!**/test_*.py",
    "--glob",
    "!**/*_test.py",
    "--glob",
    "!**/*.test.ts",
    "--glob",
    "!**/*.test.tsx",
    "--glob",
    "!**/node_modules/**",
    "--glob",
    "!**/.venv/**",
)


def _norm_module_path(loc: str) -> List[str]:
    """Normalize CAPABILITIES location cell to candidate repo-relative paths.

    Args:
        loc: 表中位置列（可含反引号已剥离）。
    """
    p = loc.strip().strip("`").split()[0].strip()
    cands = {p}
    if p.startswith("harness/"):
        cands.add(f"aiPlat-core/core/{p}")
        cands.add(f"core/{p}")
    if p.startswith("core/"):
        cands.add(f"aiPlat-core/{p}")
    if not p.startswith("aiPlat-") and "/" in p:
        cands.add(f"aiPlat-core/{p}")
        cands.add(f"aiPlat-core/core/{p}")
    return sorted(cands)


def _is_defining_file(hit: str, loc: str) -> bool:
    """Whether hit path is the declaring module for loc.

    Args:
        hit: rg 命中的相对路径。
        loc: 能力位置列。
    """
    hit_n = hit.replace("\\", "/")
    for cand in _norm_module_path(loc):
        cand_n = cand.replace("\\", "/")
        if hit_n == cand_n or hit_n.endswith("/" + cand_n) or hit_n.endswith(cand_n):
            return True
        # basename+parent match (path prefixes vary)
        parts = Path(cand_n).parts
        if len(parts) >= 2 and hit_n.endswith("/".join(parts[-2:])):
            return True
    return False


def _rg_files(symbol: str) -> List[str]:
    """List non-test files referencing symbol (word-ish match).

    Args:
        symbol: 能力名 / 符号名。
    """
    # 过短或纯下划线名易误伤；仍扫，但建议层会标 noisy
    roots = [str(ROOT / r) for r in SEARCH_ROOTS if (ROOT / r).exists()]
    if not roots:
        return []
    # Use fixed-string + word-ish: (?<![A-Za-z0-9_])sym(?![A-Za-z0-9_])
    pattern = rf"(?<![A-Za-z0-9_]){re.escape(symbol)}(?![A-Za-z0-9_])"
    # 为什么：默认 RE2 不支持 look-around；须 --pcre2，否则全量误报 orphan。
    cmd = ["rg", "-l", "--pcre2", *CODE_GLOBS, pattern, *roots]
    try:
        out = subprocess.check_output(cmd, cwd=ROOT, text=True, stderr=subprocess.DEVNULL)
    except (subprocess.CalledProcessError, FileNotFoundError):
        return []
    return [ln.strip().replace("\\", "/") for ln in out.splitlines() if ln.strip()]


def _iter_pending_rows(
    text: str,
    chapter: Optional[str] = None,
) -> List[Tuple[str, str, str, str]]:
    """Yield (chapter, name, loc, line) for ⚠️ auto-pending rows.

    Args:
        text: CAPABILITIES 全文。
        chapter: 可选章节标题子串（如 ``一、Harness``）。
    """
    rows: List[Tuple[str, str, str, str]] = []
    current = ""
    for line in text.splitlines():
        if line.startswith("## "):
            current = line[3:].strip()
            continue
        if chapter and chapter not in current:
            continue
        if PENDING_NOTE not in line or "| ⚠️ |" not in line and "| ⚠ |" not in line:
            # also accept fullwidth variants
            if PENDING_NOTE not in line:
                continue
            if "⚠️" not in line and "⚠" not in line:
                continue
        parts = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(parts) < 4:
            continue
        name, loc, status = parts[0], parts[1].strip("`"), parts[2]
        if status not in {"⚠️", "⚠"}:
            continue
        if PENDING_NOTE not in parts[3]:
            continue
        rows.append((current, name, loc, line))
    return rows


def classify_row(name: str, loc: str) -> Dict[str, Any]:
    """Classify one pending capability by non-test callers.

    Args:
        name: 能力名。
        loc: 位置路径。

    Returns:
        suggestion dict with kind/external_count/samples/noisy.
    """
    noisy = name in {"_facade", "simulation"} or len(name) <= 2
    files = _rg_files(name)
    external = [f for f in files if not _is_defining_file(f, loc)]
    if external:
        kind = "promote"
    elif files:
        kind = "internal"
    else:
        kind = "orphan"
    return {
        "name": name,
        "loc": loc,
        "kind": kind,
        "external_count": len(external),
        "defining_hits": len(files) - len(external),
        "samples": external[:5],
        "noisy": noisy,
        "note": (
            "符号名易误匹配，请人工复核"
            if noisy
            else {
                "promote": "有非定义文件引用 → 可人工升 ✅",
                "internal": "仅定义文件内自用 → 标 helper 或并入已认证模块说明",
                "orphan": "无非测试引用 → 考虑 deprecated / 删登记 / 待接线",
            }[kind]
        ),
    }


def main(argv: Optional[Sequence[str]] = None) -> int:
    """CLI 入口。

    Args:
        argv: 参数列表；默认 sys.argv[1:]。
    """
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--file", type=Path, default=CAP_FILE, help="CAPABILITIES.md path")
    ap.add_argument("--chapter", default="", help="Filter by chapter title substring")
    ap.add_argument("--json", action="store_true", help="JSON output")
    args = ap.parse_args(list(argv) if argv is not None else None)

    text = args.file.read_text(encoding="utf-8")
    rows = _iter_pending_rows(text, chapter=args.chapter or None)
    results = []
    for chapter, name, loc, _line in rows:
        item = classify_row(name, loc)
        item["chapter"] = chapter
        results.append(item)

    if args.json:
        print(json.dumps(results, ensure_ascii=False, indent=2))
        return 0

    from collections import Counter

    counts = Counter(r["kind"] for r in results)
    print(
        f"pending={len(results)} promote={counts.get('promote', 0)} "
        f"internal={counts.get('internal', 0)} orphan={counts.get('orphan', 0)}"
    )
    for r in results:
        flag = " NOISY" if r["noisy"] else ""
        print(
            f"{r['kind']:8} ext={r['external_count']:<3}{flag}\t"
            f"{r['name']}\t{r['loc']}\t{r['note']}"
        )
        for s in r["samples"]:
            print(f"         · {s}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
