#!/usr/bin/env python3
"""D2：SYS_ARCH changelog 敏感声明须带 ``probes:``；超长迁 archive。

规则：
1. 主文件头部保留至多 ``keep_head`` 条 ``> YYYY-MM-DD：`` changelog；
   超出 → WARNING（``--apply-archive`` 迁到 archive）。
2. 头部条目若声明不改变 ``run_id``/``trace_id``/``request_id``/鉴权透传/
   session≠run，必须含 ``probes:``（``all`` / ``n/a`` / 探针 id 列表）。
3. 默认 WARNING；``--strict`` / ``AIPLAT_SYS_ARCH_PROBES_STRICT=1`` 硬拦。

Args（CLI）见 ``main``。
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path
from typing import List, Optional, Sequence, Tuple

ROOT = Path(__file__).resolve().parent.parent
SYS_ARCH = ROOT / "docs" / "architecture" / "system-architecture-contract.md"
ARCHIVE = ROOT / "docs" / "architecture" / "archive" / "sys-arch-changelog.md"
DEFAULT_KEEP = 40

_ENTRY = re.compile(r"^> (20\d{2}-\d{2}-\d{2})：")
_SENSITIVE = re.compile(
    r"run_id|trace_id|request_id|鉴权透传|session\s*[≠!=]+\s*run|"
    r"session_id.*run_id|run_id.*session",
    re.I,
)
_PROBES = re.compile(
    r"probes:\s*((?:all|n/a)|(?:[a-z][a-z0-9_]*(?:\s*,\s*[a-z][a-z0-9_]*)*))",
    re.I,
)
_ALLOWED = {
    "all",
    "n/a",
    "run_id_semantics",
    "auth_passthrough",
    "core_facade_only",
    "session_vs_run",
}
_POINTER = (
    "> 更早 changelog 见 "
    "[`archive/sys-arch-changelog.md`](./archive/sys-arch-changelog.md)"
    "（D2 归档）。\n"
)


def _iter_entries(lines: Sequence[str]) -> List[Tuple[int, str]]:
    """返回 (0-based index, line) 的 dated changelog 条目。

    Args:
        lines: 文件行。
    """
    out: List[Tuple[int, str]] = []
    for i, line in enumerate(lines):
        if _ENTRY.match(line):
            out.append((i, line.rstrip("\n")))
    return out


def _probes_ok(line: str) -> bool:
    """敏感声明是否已挂合法 probes 字段。

    Args:
        line: changelog 行。
    """
    if not _SENSITIVE.search(line):
        return True
    m = _PROBES.search(line)
    if not m:
        return False
    raw = m.group(1).strip().lower()
    if raw in ("all", "n/a"):
        return True
    parts = [p.strip() for p in raw.split(",") if p.strip()]
    return bool(parts) and all(p in _ALLOWED for p in parts)


def check(*, strict: bool = False, keep_head: int = DEFAULT_KEEP) -> int:
    """检查 SYS_ARCH changelog 长度与 probes 字段。

    Args:
        strict: True 时失败 exit 1。
        keep_head: 主文件最多保留条数。
    """
    errors: List[str] = []
    if not SYS_ARCH.is_file():
        errors.append(f"missing {SYS_ARCH.relative_to(ROOT)}")
        return _emit(errors, strict=strict)

    lines = SYS_ARCH.read_text(encoding="utf-8").splitlines()
    entries = _iter_entries(lines)
    if len(entries) > keep_head:
        errors.append(
            f"changelog head={len(entries)} > keep_head={keep_head}; "
            f"run: python3 scripts/check_sys_arch_changelog_probes.py --apply-archive"
        )
    for _i, line in entries[:keep_head]:
        if not _probes_ok(line):
            date = _ENTRY.match(line)
            tag = date.group(1) if date else "?"
            errors.append(
                f"{tag}: sensitive claim needs probes: "
                f"all|n/a|run_id_semantics,auth_passthrough,..."
            )
    return _emit(errors, strict=strict)


def _emit(errors: List[str], *, strict: bool) -> int:
    """打印结果。

    Args:
        errors: 问题列表。
        strict: 硬拦。
    """
    if not errors:
        print("OK sys_arch_changelog_probes")
        return 0
    prefix = "ERROR" if strict else "WARNING"
    for e in errors:
        print(f"{prefix}: {e}")
    print(
        f"{prefix}: sys_arch_changelog_probes failed ({len(errors)}); "
        "see Phase D+ in quality-guarantee-closed-loop.md"
    )
    return 1 if strict else 0


def apply_archive(*, keep_head: int = DEFAULT_KEEP) -> int:
    """将超长 changelog 迁 archive，并为敏感头条目补 ``probes: n/a``。

    Args:
        keep_head: 主文件保留条数。
    """
    text = SYS_ARCH.read_text(encoding="utf-8")
    lines = text.splitlines(keepends=True)
    # drop accidental non-changelog noise between entries
    cleaned: List[str] = []
    for line in lines:
        if line.startswith("origin/") and not line.startswith("> "):
            continue
        cleaned.append(line)
    lines = cleaned
    entries = _iter_entries([ln.rstrip("\n") for ln in lines])
    if len(entries) <= keep_head:
        print(f"OK archive skip (head={len(entries)} <= {keep_head})")
        # still patch missing probes on head
        return _patch_probes_and_write(lines, entries, keep_head=keep_head, archived=[])

    keep_idxs = {idx for idx, _ in entries[:keep_head]}
    archive_idxs = {idx for idx, _ in entries[keep_head:]}
    archived_lines = [lines[i] for i in sorted(archive_idxs)]
    new_lines: List[str] = []
    inserted_pointer = False
    last_keep = max(keep_idxs) if keep_idxs else -1
    for i, line in enumerate(lines):
        if i in archive_idxs:
            continue
        new_lines.append(line)
        if i == last_keep and not inserted_pointer:
            if not any("archive/sys-arch-changelog.md" in ln for ln in new_lines[-3:]):
                new_lines.append(_POINTER)
            inserted_pointer = True

    ARCHIVE.parent.mkdir(parents=True, exist_ok=True)
    prior = ""
    if ARCHIVE.is_file():
        prior = ARCHIVE.read_text(encoding="utf-8")
    header = (
        "---\n"
        "doc_type: Archive\n"
        "doc_id: SYS_ARCH_CHANGELOG_ARCHIVE\n"
        "status: archived\n"
        "authority: supporting\n"
        "purpose: SYS_ARCH changelog 超长条目归档（D2；主文件 keep_head=40）\n"
        "---\n\n"
        "# SYS_ARCH changelog archive\n\n"
        "> 由 `scripts/check_sys_arch_changelog_probes.py --apply-archive` 生成；"
        "主文件仅保留最近条目。\n\n"
    )
    body = "".join(archived_lines)
    if prior.strip():
        # 为什么：禁止 str.lstrip(header)——lstrip 按字符集剥离，会把
        # "> 2026-…" 剥成 "6-…"；只去掉精确 header 前缀。
        rest = prior[len(header) :] if prior.startswith(header) else prior
        ARCHIVE.write_text(
            header + body + "\n---\n\n" + rest.lstrip("\n"),
            encoding="utf-8",
        )
    else:
        ARCHIVE.write_text(header + body, encoding="utf-8")

    entries2 = _iter_entries([ln.rstrip("\n") for ln in new_lines])
    return _patch_probes_and_write(
        new_lines, entries2, keep_head=keep_head, archived=archived_lines
    )


def _patch_probes_and_write(
    lines: List[str],
    entries: List[Tuple[int, str]],
    *,
    keep_head: int,
    archived: List[str],
) -> int:
    """为缺失 probes 的敏感头条目追加 ``probes: n/a`` 并写回。

    Args:
        lines: 文件行（含换行）。
        entries: dated 条目索引。
        keep_head: 保留上限。
        archived: 本轮迁出的行（仅日志）。
    """
    changed = 0
    for i, raw in entries[:keep_head]:
        line = lines[i].rstrip("\n")
        if _probes_ok(line):
            continue
        if not _SENSITIVE.search(line):
            continue
        # insert before trailing clause-sync marker if present
        if "`clause-sync`" in line:
            line = line.replace("`clause-sync`", "probes: n/a。`clause-sync`")
        else:
            line = line.rstrip() + " probes: n/a。"
        nl = "\n" if lines[i].endswith("\n") else ""
        lines[i] = line + nl
        changed += 1
    SYS_ARCH.write_text("".join(lines), encoding="utf-8")
    print(
        f"OK apply-archive archived={len(archived)} "
        f"probes_patched={changed} keep_head={keep_head}"
    )
    return 0


def main(argv: Optional[List[str]] = None) -> int:
    """CLI。

    Args:
        argv: 可选参数。
    """
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("--keep-head", type=int, default=DEFAULT_KEEP)
    ap.add_argument(
        "--apply-archive",
        action="store_true",
        help="迁超长条目到 archive 并为头条目补 probes: n/a",
    )
    args = ap.parse_args(argv)
    strict = bool(args.strict) or os.environ.get(
        "AIPLAT_SYS_ARCH_PROBES_STRICT", "0"
    ) == "1"
    if args.apply_archive:
        apply_archive(keep_head=int(args.keep_head))
        return check(strict=strict, keep_head=int(args.keep_head))
    return check(strict=strict, keep_head=int(args.keep_head))


if __name__ == "__main__":
    sys.exit(main())
