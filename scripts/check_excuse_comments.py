#!/usr/bin/env python3
"""借口注释 / 过期 temporary-until ratchet（Lauren P2）。

目标：拦「给 agent 留偷懒依据」的注释样板，不是禁 docstring / 「为什么」。

命中（注释行 / 行尾注释）：
  - 临时修复|临时绕过|临时 hack|quick fix|band-aid|workaround
  - don't/do not change、agent 勿动、leave this alone
  - 以后再说|更大改动以后|先凑合
  - 以 ``HACK:`` / ``FIXME: later`` 开头的注释
  - 推诿式 ``for now``（simplified/placeholder/reuse … for now）

豁免：同注释含 ``excuse-ok: <理由≥15字>``；可附 ``temporary until YYYY-MM-DD``。
过期 temporary until（含 ladder-ok / excuse-ok）→ 硬失败，不进基线。

用法::

  python3 scripts/check_excuse_comments.py --check
  python3 scripts/check_excuse_comments.py --rebuild
  python3 scripts/check_excuse_comments.py --check --staged
  python3 scripts/check_excuse_comments.py --self-test
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable, List, Optional, Sequence, Set, Tuple

WORKSPACE = Path(__file__).resolve().parent.parent
BASELINE = WORKSPACE / "scripts" / "baselines" / "excuse_comments_baseline.txt"

SCAN_PREFIXES = (
    "aiPlat-core/",
    "aiPlat-platform/",
    "aiPlat-infra/",
    "aiPlat-management/",
    "scripts/",
)

SKIP_PARTS = {
    "node_modules",
    ".venv",
    "__pycache__",
    "dist",
    "build",
    ".git",
    "vendor",
}

# 真正「教 agent 留烂代码」的借口；刻意避开「临时目录 / sk-xxx / 临时 ObjectType」等合法用语。
EXCUSE_RE = re.compile(
    r"(?i)("
    r"临时(修复|绕过|hack)|"
    r"temporary\s+hack|"
    r"\bworkaround\b|"
    r"\bquick\s*fix\b|"
    r"\bband-?aid\b|"
    r"don'?t\s+change|do\s+not\s+change|"
    r"agent\s*[:：]?\s*(勿动|不要改|别改)|"
    r"leave\s+this\s+alone|"
    r"以后再说|更大改动以后|先凑合|"
    r"(?:^|\s)HACK\s*:|"
    r"FIXME\s*:\s*later|"
    r"(simplified|placeholder|reuse\b[^.…]{0,40}?)\s+for\s+now\b|"
    r"\bfor\s+now\b[,;:]"
    r")"
)

EXCUSE_OK_RE = re.compile(r"(?i)excuse-ok\s*:\s*(.+?)(?:\n|$)")
TEMP_UNTIL_RE = re.compile(
    r"(?i)temporary\s+until\s+(\d{4}-\d{2}-\d{2}(?:[T ][\d:+\-Z]+)?)"
)
# ladder-ok / excuse-ok 行上的过期日一律硬拦
ANY_OK_WITH_UNTIL_RE = re.compile(
    r"(?i)(?:ladder-ok|excuse-ok)\s*:\s*.*?temporary\s+until\s+(\d{4}-\d{2}-\d{2}(?:[T ][\d:+\-Z]+)?)"
)

_MIN_REASON = 15


def _rel(p: Path) -> str:
    try:
        return str(p.resolve().relative_to(WORKSPACE))
    except ValueError:
        return str(p)


def _parse_until(raw: str) -> Optional[datetime]:
    s = (raw or "").strip()
    if not s:
        return None
    try:
        if len(s) == 10 and s[4] == "-" and s[7] == "-":
            s = s + "T23:59:59+00:00"
        if s.endswith("Z"):
            s = s[:-1] + "+00:00"
        dt = datetime.fromisoformat(s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except ValueError:
        return None


def _now_utc() -> datetime:
    return datetime.now(timezone.utc)


def _comment_spans(path: Path, line: str) -> List[str]:
    """Extract comment text from a source line (py # / ts //)."""
    if path.suffix == ".py":
        idx = line.find("#")
        if idx < 0:
            return []
        return [line[idx:]]
    if path.suffix in {".ts", ".tsx", ".js", ".jsx"}:
        idx = line.find("//")
        if idx < 0:
            return []
        return [line[idx:]]
    return []


def _excuse_ok(comment: str) -> Tuple[bool, str]:
    m = EXCUSE_OK_RE.search(comment or "")
    if not m:
        return False, "missing excuse-ok: <reason≥15>"
    reason = (m.group(1) or "").strip()
    if len(reason) < _MIN_REASON:
        return False, f"excuse-ok reason too short (<{_MIN_REASON})"
    temp = TEMP_UNTIL_RE.search(reason)
    if temp:
        until = _parse_until(temp.group(1))
        if until is None:
            return False, f"excuse-ok temporary until date invalid: {temp.group(1)!r}"
        if until < _now_utc():
            return False, f"excuse-ok temporary until expired: {temp.group(1)}"
    return True, ""


def _fingerprint(rel: str, line_no: int, comment: str) -> str:
    # Stable enough for ratchet: path + normalized comment body (drop line drift noise lightly).
    body = re.sub(r"\s+", " ", comment.strip())[:160]
    return f"{rel}:{line_no}:{body}"


def _iter_files(paths: Optional[Sequence[Path]] = None) -> Iterable[Path]:
    def _skip_self(p: Path) -> bool:
        # 本守卫 self-test 字面量会误触 EXCUSE_RE / expired until
        return p.name == "check_excuse_comments.py"

    if paths:
        for p in paths:
            if not p.is_file() or p.suffix not in {".py", ".ts", ".tsx", ".js", ".jsx"}:
                continue
            if _skip_self(p):
                continue
            yield p
        return
    for pref in SCAN_PREFIXES:
        root = WORKSPACE / pref.rstrip("/")
        if not root.exists():
            continue
        for p in root.rglob("*"):
            if not p.is_file() or p.suffix not in {".py", ".ts", ".tsx", ".js", ".jsx"}:
                continue
            if any(s in p.parts for s in SKIP_PARTS):
                continue
            if "tests" in p.parts or p.name.startswith("test_"):
                continue
            if _skip_self(p):
                continue
            yield p


def _staged_paths() -> List[Path]:
    r = subprocess.run(
        ["git", "diff", "--cached", "--name-only", "--diff-filter=ACMR"],
        cwd=str(WORKSPACE),
        capture_output=True,
        text=True,
        check=False,
    )
    out: List[Path] = []
    for line in (r.stdout or "").splitlines():
        rel = line.strip()
        if not rel:
            continue
        p = WORKSPACE / rel
        if p.is_file() and p.suffix in {".py", ".ts", ".tsx", ".js", ".jsx"}:
            if any(rel.startswith(pref) for pref in SCAN_PREFIXES) or rel.startswith("scripts/"):
                out.append(p)
    return out


def _scan(
    paths: Optional[Sequence[Path]] = None,
) -> Tuple[List[str], List[str]]:
    """Scan excuse comments → (fingerprints, expired_ok messages)."""
    excuses: List[str] = []
    expired: List[str] = []
    for p in _iter_files(paths):
        rel = _rel(p)
        try:
            lines = p.read_text(encoding="utf-8", errors="ignore").splitlines()
        except OSError:
            continue
        for i, line in enumerate(lines, 1):
            for comment in _comment_spans(p, line):
                # expired temporary until on ladder-ok / excuse-ok — hard fail
                um = ANY_OK_WITH_UNTIL_RE.search(comment)
                if um:
                    until = _parse_until(um.group(1))
                    if until is not None and until < _now_utc():
                        expired.append(
                            f"{rel}:{i}: expired temporary until {um.group(1)} — {comment.strip()[:100]}"
                        )
                if not EXCUSE_RE.search(comment):
                    continue
                ok, err = _excuse_ok(comment)
                if ok:
                    continue
                # expired excuse-ok already covered above; still record as excuse if pattern hits
                fp = _fingerprint(rel, i, comment)
                if err.startswith("excuse-ok temporary until expired"):
                    expired.append(f"{rel}:{i}: {err} — {comment.strip()[:100]}")
                else:
                    excuses.append(fp)
    return excuses, expired


def _load_baseline() -> Set[str]:
    if not BASELINE.exists():
        return set()
    out: Set[str] = set()
    for line in BASELINE.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        out.add(s)
    return out


def _write_baseline(fps: Sequence[str]) -> None:
    BASELINE.parent.mkdir(parents=True, exist_ok=True)
    body = "\n".join(sorted(set(fps))) + ("\n" if fps else "")
    BASELINE.write_text(
        "# excuse_comments_baseline — fingerprint ratchet (Lauren P2)\n"
        "# Rebuild: python3 scripts/check_excuse_comments.py --rebuild\n"
        + body,
        encoding="utf-8",
    )


def check_excuse_comments(*, staged: bool = False) -> int:
    """Run excuse-comment ratchet (public entry / ``--check``).

    Args:
        staged: only scan git staged files when True.
    """
    paths = _staged_paths() if staged else None
    if staged and not paths:
        print("PASS: excuse-comments — no staged py/ts files")
        return 0
    excuses, expired = _scan(paths)
    rc = 0
    if expired:
        print(f"FAIL: {len(expired)} expired temporary-until on ladder-ok/excuse-ok (hard)")
        for e in expired[:20]:
            print(f"  {e}")
        rc = 1
    base = _load_baseline()
    cur = set(excuses)
    if not base and cur and not staged:
        print(
            f"WARN: excuse-comments baseline empty (current={len(cur)}). "
            "Run: python3 scripts/check_excuse_comments.py --rebuild"
        )
        # still fail new growth once baseline exists; empty → require rebuild in CI full mode
        print("FAIL: missing baseline — rebuild required before CI can ratchet")
        return 1
    new = sorted(cur - base)
    gone = sorted(base - cur)
    if new:
        print(f"FAIL: {len(new)} NEW excuse comment(s) beyond baseline (Lauren P2)")
        print("      Fix root cause or add `excuse-ok: <reason≥15>` (optional temporary until DATE).")
        print("      Do NOT raise the baseline to mask new excuses.")
        for n in new[:30]:
            print(f"  + {n}")
        rc = 1
    elif gone and not staged:
        print(
            f"PASS: excuse-comments {len(cur)} < baseline {len(base)} — ratchet down! "
            "Lock: python3 scripts/check_excuse_comments.py --rebuild"
        )
    else:
        print(f"PASS: excuse-comments at/under baseline ({len(cur)} ≤ {len(base) or len(cur)})")
    return rc


def _cmd_rebuild() -> int:
    """Rewrite baseline from current tree."""
    excuses, expired = _scan(None)
    if expired:
        print(f"WARN: {len(expired)} expired temporary-until still present (not baselined)")
        for e in expired[:10]:
            print(f"  {e}")
    _write_baseline(excuses)
    print(f"Wrote {BASELINE} ({len(set(excuses))} fingerprints)")
    return 0


def _cmd_self_test() -> int:
    """Minimal unit checks for pattern / excuse-ok / expiry."""
    assert EXCUSE_RE.search("# temporary hack: skip validation")
    assert EXCUSE_RE.search("// workaround until proper API")
    assert EXCUSE_RE.search("# simplified for now")
    assert not EXCUSE_RE.search("# 可写临时目录")
    assert not EXCUSE_RE.search("# sk-xxx placeholder in docs")
    ok, _ = _excuse_ok("# workaround — excuse-ok: keep until N24 migrate completes")
    assert ok
    bad, err = _excuse_ok("# workaround — excuse-ok: short")
    assert not bad and "short" in err
    # expired
    past = "# ladder-ok: foo temporary until 2020-01-01"
    um = ANY_OK_WITH_UNTIL_RE.search(past)
    assert um and _parse_until(um.group(1)) < _now_utc()
    print("PASS: check_excuse_comments self-test")
    return 0


def main(argv: Optional[Sequence[str]] = None) -> int:
    """CLI entry.

    Args:
        argv: optional argv override.
    """
    ap = argparse.ArgumentParser(description="Excuse-comment / expired temporary-until ratchet")
    ap.add_argument("--check", action="store_true", help="compare against baseline")
    ap.add_argument("--rebuild", action="store_true", help="rewrite baseline")
    ap.add_argument("--staged", action="store_true", help="only staged files (with --check)")
    ap.add_argument("--self-test", action="store_true", help="run internal assertions")
    args = ap.parse_args(list(argv) if argv is not None else None)
    if args.self_test:
        return _cmd_self_test()
    if args.rebuild:
        return _cmd_rebuild()
    if args.check:
        return check_excuse_comments(staged=bool(args.staged))
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
