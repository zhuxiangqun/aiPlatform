#!/usr/bin/env python3
"""按改动面 touch_globs 加载 norm_index 的 agent_checks（P2 提示清单）。

默认只打印提示，不阻塞。输出可用于 defect-gate 回执字段：
``norm_checklist_pass`` / ``arch_guard_pass`` / ``norm_ids_checked``。

用法::

    python3 scripts/norm_checklist_for_diff.py
    python3 scripts/norm_checklist_for_diff.py --staged
    python3 scripts/norm_checklist_for_diff.py --json
    python3 scripts/norm_checklist_for_diff.py --paths aiPlat-infra/config/infra/llm_profile.yaml
"""

from __future__ import annotations

import argparse
import fnmatch
import json
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Set

ROOT = Path(__file__).resolve().parents[1]
INDEX_PATH = ROOT / "scripts/norm_index.yaml"


def _yaml():
    """延迟加载 PyYAML（避免 import 副作用拖垮 defect_gate --print-template）。"""
    try:
        import yaml  # noqa: WPS433
    except ImportError as e:  # pragma: no cover
        raise ImportError("PyYAML required for norm_checklist_for_diff") from e
    return yaml


def _repo_root() -> Path:
    try:
        out = subprocess.check_output(
            ["git", "rev-parse", "--show-toplevel"],
            stderr=subprocess.DEVNULL,
            text=True,
        ).strip()
        return Path(out)
    except (subprocess.CalledProcessError, FileNotFoundError):
        return ROOT


def path_matches(path: str, pattern: str) -> bool:
    """匹配 touch_globs（支持 ``**/`` 前缀）。

    Args:
        path: 相对仓库根的 POSIX 路径。
        pattern: glob 模式。
    """
    path = path.replace("\\", "/").lstrip("./")
    pattern = pattern.replace("\\", "/")
    if pattern == "**/*" or pattern == "**":
        return True
    if fnmatch.fnmatch(path, pattern):
        return True
    name = path.rsplit("/", 1)[-1]
    if fnmatch.fnmatch(name, pattern):
        return True
    if pattern.startswith("**/"):
        rest = pattern[3:]
        if fnmatch.fnmatch(path, rest) or fnmatch.fnmatch(name, rest):
            return True
        parts = path.split("/")
        for i in range(len(parts)):
            sub = "/".join(parts[i:])
            if fnmatch.fnmatch(sub, rest) or fnmatch.fnmatch(sub, pattern):
                return True
    return False


def load_norms(index_path: Path = INDEX_PATH) -> List[Dict[str, Any]]:
    """加载 norm_index 条款列表。

    Args:
        index_path: norm_index.yaml 路径。
    """
    with index_path.open(encoding="utf-8") as f:
        data = _yaml().safe_load(f) or {}
    return list(data.get("norms") or [])


def changed_paths(
    *,
    base: str = "origin/main",
    staged: bool = False,
    paths: Optional[Sequence[str]] = None,
) -> List[str]:
    """收集待匹配的改动路径。

    Args:
        base: merge-base 对照 ref。
        staged: 仅看暂存区。
        paths: 显式路径列表（优先）。
    """
    if paths:
        return [p.replace("\\", "/").lstrip("./") for p in paths if p.strip()]
    root = _repo_root()
    try:
        if staged:
            out = subprocess.check_output(
                ["git", "diff", "--cached", "--name-only", "-z"],
                cwd=root,
                stderr=subprocess.DEVNULL,
            )
            raw = out.decode("utf-8", errors="replace").split("\0")
            return [p for p in raw if p]
        mb = subprocess.check_output(
            ["git", "merge-base", "HEAD", base],
            cwd=root,
            stderr=subprocess.DEVNULL,
            text=True,
        ).strip()
        out = subprocess.check_output(
            ["git", "diff", "--name-only", "-z", mb, "HEAD"],
            cwd=root,
            stderr=subprocess.DEVNULL,
        )
        raw = out.decode("utf-8", errors="replace").split("\0")
        # 也并入 worktree 脏文件，便于宣称完成前对照
        dirty = subprocess.check_output(
            ["git", "status", "--porcelain", "-uall", "-z"],
            cwd=root,
            stderr=subprocess.DEVNULL,
        )
        for chunk in dirty.decode("utf-8", errors="replace").split("\0"):
            if len(chunk) < 4:
                continue
            # porcelain -z: XY PATH or rename forms
            p = chunk[3:].strip()
            if " -> " in p:
                p = p.split(" -> ", 1)[1].strip()
            if p:
                raw.append(p)
        seen: Set[str] = set()
        ordered: List[str] = []
        for p in raw:
            p = p.replace("\\", "/").lstrip("./")
            if p and p not in seen:
                seen.add(p)
                ordered.append(p)
        return ordered
    except (subprocess.CalledProcessError, FileNotFoundError):
        return []


def match_norms(
    paths: Iterable[str],
    norms: Optional[List[Dict[str, Any]]] = None,
) -> List[Dict[str, Any]]:
    """返回与改动面命中的条款（含 agent_checks）。

    Args:
        paths: 改动相对路径。
        norms: 可选预加载条款。
    """
    norms = norms if norms is not None else load_norms()
    path_list = list(paths)
    hit: List[Dict[str, Any]] = []
    for n in norms:
        globs = n.get("touch_globs") or []
        if not globs:
            continue
        matched_paths = [
            p for p in path_list if any(path_matches(p, g) for g in globs)
        ]
        if not matched_paths:
            continue
        checks = n.get("agent_checks") or []
        # process/intent 无 checklist 时仍提示 title，避免 silent miss
        hit.append(
            {
                "id": n.get("id"),
                "title": n.get("title"),
                "enforce": n.get("enforce"),
                "agent_checks": list(checks),
                "matched_paths": matched_paths[:12],
            }
        )
    return hit


def receipt_fields(
    hits: Sequence[Dict[str, Any]],
    *,
    checklist_pass: str = "not_applicable",
    arch_guard_pass: Optional[bool] = None,
) -> Dict[str, Any]:
    """构造回执三字段。

    Args:
        hits: match_norms 结果。
        checklist_pass: true/false/not_applicable（P2 默认由人工填写；
            无命中时建议 not_applicable）。
        arch_guard_pass: 是否已跑过架构守卫；None 表示未填。
    """
    ids = [str(h["id"]) for h in hits if h.get("id")]
    if not ids and checklist_pass == "not_applicable":
        pass
    elif ids and checklist_pass == "not_applicable":
        # 有命中但未声明对照 → 模板里仍给 not_applicable，由 agent 改 true/false
        pass
    out: Dict[str, Any] = {
        "norm_checklist_pass": checklist_pass,
        "norm_ids_checked": ids,
    }
    if arch_guard_pass is None:
        out["arch_guard_pass"] = False
        out["arch_guard_pass_note"] = "set true after architecture_guard.sh green"
    else:
        out["arch_guard_pass"] = bool(arch_guard_pass)
    return out


def format_human(hits: Sequence[Dict[str, Any]], paths: Sequence[str]) -> str:
    """人类可读提示清单。

    Args:
        hits: match_norms 命中条款。
        paths: 本次改动路径（仅用于摘要计数）。
    """
    lines = [
        "=== norm agent checklist (P2 tip; non-blocking) ===",
        f"changed_paths: {len(paths)}  matched_norms: {len(hits)}",
    ]
    if not hits:
        lines.append("no touch_globs hit — norm_checklist_pass may be not_applicable")
        return "\n".join(lines)
    for h in hits:
        lines.append(f"\n[{h.get('id')}] {h.get('title')} (enforce={h.get('enforce')})")
        mp = h.get("matched_paths") or []
        if mp:
            lines.append("  matched: " + ", ".join(mp[:5]))
        checks = h.get("agent_checks") or []
        if checks:
            for c in checks:
                lines.append(f"  - [ ] {c}")
        else:
            lines.append("  - (no agent_checks; review source CLAUDE / guards)")
    lines.append(
        "\nReceipt fields: norm_checklist_pass / arch_guard_pass / norm_ids_checked"
    )
    lines.append("架构守卫绿 ≠ 规范门通过。")
    return "\n".join(lines)


def main(argv: Optional[List[str]] = None) -> int:
    """CLI 入口。

    Args:
        argv: 参数列表。
    """
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--base", default="origin/main", help="merge-base 对照 ref")
    ap.add_argument("--staged", action="store_true", help="仅暂存区")
    ap.add_argument("--paths", nargs="*", help="显式路径")
    ap.add_argument("--json", action="store_true", help="机器可读 JSON")
    ap.add_argument(
        "--checklist-pass",
        default="not_applicable",
        choices=("true", "false", "not_applicable"),
        help="写入回执字段的 checklist 状态（默认 not_applicable）",
    )
    ap.add_argument(
        "--arch-guard-pass",
        choices=("true", "false"),
        default=None,
        help="写入 arch_guard_pass；省略则 false + note",
    )
    args = ap.parse_args(argv)

    paths = changed_paths(base=args.base, staged=args.staged, paths=args.paths)
    hits = match_norms(paths)
    fields = receipt_fields(
        hits,
        checklist_pass=args.checklist_pass,
        arch_guard_pass=(
            None
            if args.arch_guard_pass is None
            else args.arch_guard_pass == "true"
        ),
    )
    if args.json:
        print(
            json.dumps(
                {
                    "changed_paths": paths,
                    "matched": hits,
                    "receipt_fields": fields,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
    else:
        print(format_human(hits, paths))
        print("\n--- receipt_fields ---")
        print(json.dumps(fields, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
