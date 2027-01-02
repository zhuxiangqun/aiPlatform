#!/usr/bin/env python3
"""A2 D4：离线 eval-case 契约快照（workspace_seeds/eval + gold 模块；不进图谱）。

索引仓库内 case pack / gold 目录与实现文件，供 join_map v4 回填 ``eval_case``。
**故意不**读 ``~/.aiplat/eval_packs``，避免本机漂移进 CI。

用法::

  python3 scripts/eval_cases_snapshot.py --write
  python3 scripts/eval_cases_snapshot.py --check
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

WORKSPACE_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_SNAPSHOT = (
    WORKSPACE_ROOT / "docs" / "contracts" / "snapshots" / "eval-cases.snapshot.json"
)
SEED_EVAL = WORKSPACE_ROOT / "aiPlat-core" / "workspace_seeds" / "eval"
EVALUATION_APPS = WORKSPACE_ROOT / "aiPlat-core" / "core" / "apps" / "evaluation"
PLATFORM_EVAL_API = WORKSPACE_ROOT / "aiPlat-platform" / "apps" / "eval" / "api"
SCHEMA_VERSION = 1

# 额外稳定前缀：实现文件 → pack_id（长前缀优先由排序保证）
_EXTRA_PATH_RULES: List[Tuple[str, str]] = [
    ("aiPlat-core/core/apps/evaluation/code_review_gold.py", "code_review_gold"),
    ("aiPlat-core/core/apps/evaluation/xiaozhu_answer_gold.py", "xiaozhu_answer_gold"),
    ("aiPlat-core/core/apps/evaluation/knowledge_gold_eval.py", "knowledge_gold_eval"),
    ("aiPlat-core/core/apps/evaluation/gold_profile_gate.py", "gold_profile_gate"),
    ("aiPlat-platform/apps/eval/api/code_review_gold.py", "code_review_gold"),
    ("aiPlat-platform/apps/eval/api/xiaozhu_answer_gold.py", "xiaozhu_answer_gold"),
    ("aiPlat-platform/apps/fde/api/knowledge_gold_eval_routes.py", "knowledge_gold_eval"),
    ("packages/aiplat-evaluation/app/worker/runners/code_review_gold.py", "code_review_gold"),
    (
        "packages/aiplat-evaluation/app/worker/runners/xiaozhu_answer_gold.py",
        "xiaozhu_answer_gold",
    ),
]


def _snapshot_path(path: Path | None = None) -> Path:
    """解析快照路径。

    Args:
        path: 显式路径；默认仓库 snapshots 路径。
    """
    return Path(path) if path is not None else DEFAULT_SNAPSHOT


def _rel(path: Path) -> str:
    """仓库相对 POSIX 路径。

    Args:
        path: 绝对或相对路径。
    """
    try:
        return path.resolve().relative_to(WORKSPACE_ROOT.resolve()).as_posix()
    except ValueError:
        try:
            return path.relative_to(WORKSPACE_ROOT).as_posix()
        except ValueError:
            return path.as_posix()


def _discover_seed_packs() -> List[Dict[str, Any]]:
    """扫描 ``workspace_seeds/eval`` 下的 pack/gold 目录。

    Returns:
        pack 字典列表。
    """
    out: List[Dict[str, Any]] = []
    if not SEED_EVAL.is_dir():
        return out
    for sub in sorted(SEED_EVAL.iterdir()):
        if not sub.is_dir():
            continue
        name = sub.name
        has_meta = (sub / "pack.meta.json").is_file()
        has_cases = (sub / "cases").is_dir()
        kind = "case_pack" if has_meta or has_cases else "gold"
        if name.endswith("_gold"):
            kind = "gold"
        out.append(
            {
                "id": name,
                "kind": kind,
                "path": _rel(sub),
                "has_pack_meta": has_meta,
                "has_cases_dir": has_cases,
            }
        )
    return out


def _discover_impl_packs() -> List[Dict[str, Any]]:
    """扫描 evaluation / platform gold 实现文件为附加 pack 节点。

    Returns:
        仅当 seed 未覆盖时补充的 pack 列表。
    """
    out: List[Dict[str, Any]] = []
    seen = {p["id"] for p in _discover_seed_packs()}
    for pref, pack_id in _EXTRA_PATH_RULES:
        p = WORKSPACE_ROOT / pref
        if not p.is_file():
            continue
        if pack_id in seen:
            continue
        seen.add(pack_id)
        out.append(
            {
                "id": pack_id,
                "kind": "gold_impl",
                "path": pref,
                "has_pack_meta": False,
                "has_cases_dir": False,
            }
        )
    return out


def build_path_rules(packs: List[Dict[str, Any]]) -> List[Tuple[str, str]]:
    """构建 path_prefix→pack_id 规则（更长前缀优先）。

    Args:
        packs: pack 列表。

    Returns:
        ``(prefix, pack_id)`` 列表。
    """
    rules: List[Tuple[str, str]] = []
    for pack in packs:
        path = str(pack.get("path") or "").rstrip("/")
        pid = str(pack.get("id") or "")
        if not path or not pid:
            continue
        # 目录前缀带 /
        if (WORKSPACE_ROOT / path).is_dir():
            rules.append((path + "/", pid))
        else:
            rules.append((path, pid))
    for pref, pid in _EXTRA_PATH_RULES:
        if (WORKSPACE_ROOT / pref).exists():
            rules.append((pref, pid))
    # 去重保序，再按前缀长度降序
    seen: set[Tuple[str, str]] = set()
    uniq: List[Tuple[str, str]] = []
    for item in rules:
        if item in seen:
            continue
        seen.add(item)
        uniq.append(item)
    uniq.sort(key=lambda x: len(x[0]), reverse=True)
    return uniq


def build_eval_cases_snapshot() -> Dict[str, Any]:
    """构建 eval-case 离线快照。

    Returns:
        含 packs + path_rules 的字典；**不**写入图谱节点。
    """
    packs = _discover_seed_packs() + _discover_impl_packs()
    path_rules = build_path_rules(packs)
    return {
        "schema_version": SCHEMA_VERSION,
        "generated_from": (
            "aiPlat-core/workspace_seeds/eval + evaluation/platform gold impl paths"
        ),
        "note": (
            "A2 D4 offline eval-cases contract; NOT ~/.aiplat/eval_packs; "
            "NOT embedded in graph nodes"
        ),
        "pack_count": len(packs),
        "packs": packs,
        "path_rules": [{"prefix": p, "pack_id": i} for p, i in path_rules],
        "path_rule_count": len(path_rules),
    }


def write_eval_cases_snapshot(path: Path | None = None) -> Path:
    """写入 eval-cases 快照。

    Args:
        path: 目标路径。

    Returns:
        写入后的 Path。
    """
    dest = _snapshot_path(path)
    dest.parent.mkdir(parents=True, exist_ok=True)
    snap = build_eval_cases_snapshot()
    dest.write_text(
        json.dumps(snap, ensure_ascii=False, indent=2, sort_keys=False) + "\n",
        encoding="utf-8",
    )
    return dest


def load_eval_cases_snapshot(path: Path | None = None) -> Dict[str, Any]:
    """读取已提交快照。

    Args:
        path: 快照路径。

    Returns:
        解析后的对象。

    Raises:
        FileNotFoundError: 文件不存在。
        ValueError: 结构不完整。
    """
    dest = _snapshot_path(path)
    if not dest.is_file():
        raise FileNotFoundError(f"missing eval-cases snapshot: {dest}")
    data = json.loads(dest.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or "packs" not in data:
        raise ValueError("snapshot missing packs")
    return data


def _pack_ids(doc: Dict[str, Any]) -> List[str]:
    packs = doc.get("packs") or []
    if not isinstance(packs, list):
        return []
    ids = []
    for p in packs:
        if isinstance(p, dict) and p.get("id"):
            ids.append(str(p["id"]))
    return sorted(ids)


def _path_rule_pairs(doc: Dict[str, Any]) -> List[Tuple[str, str]]:
    rules = doc.get("path_rules") or []
    out: List[Tuple[str, str]] = []
    if not isinstance(rules, list):
        return out
    for r in rules:
        if not isinstance(r, dict):
            continue
        pref = str(r.get("prefix") or "")
        pid = str(r.get("pack_id") or "")
        if pref and pid:
            out.append((pref, pid))
    return out


def match_eval_case_for_path(
    rel_path: str,
    path_rules: Optional[List[Tuple[str, str]]] = None,
) -> Optional[str]:
    """按路径前缀匹配 eval_case pack_id。

    Args:
        rel_path: 仓库相对路径。
        path_rules: ``(prefix, pack_id)``；默认活构建。

    Returns:
        pack_id 或 None。
    """
    p = (rel_path or "").replace("\\", "/").lstrip("./")
    if not p:
        return None
    if path_rules is None:
        path_rules = build_path_rules(
            _discover_seed_packs() + _discover_impl_packs()
        )
    for prefix, pack_id in path_rules:
        if p == prefix.rstrip("/") or p.startswith(prefix):
            return pack_id
    return None


def check_eval_cases_snapshot(path: Path | None = None) -> Dict[str, Any]:
    """比对活快照与已提交快照。

    Args:
        path: 快照路径。

    Returns:
        ``{ok, expected, actual, added, removed, detail}``。
    """
    expected = load_eval_cases_snapshot(path)
    actual = build_eval_cases_snapshot()
    exp_ids = set(_pack_ids(expected))
    act_ids = set(_pack_ids(actual))
    added = sorted(act_ids - exp_ids)
    removed = sorted(exp_ids - act_ids)
    exp_rules = _path_rule_pairs(expected)
    act_rules = _path_rule_pairs(actual)
    ok = (
        len(added) == 0
        and len(removed) == 0
        and int(expected.get("schema_version") or 0) == SCHEMA_VERSION
        and int(expected.get("pack_count") or -1) == len(exp_ids)
        and int(actual.get("pack_count") or -1) == len(act_ids)
        and exp_rules == act_rules
        and len(act_ids) > 0
    )
    detail = "match" if ok else f"drift added={added[:5]} removed={removed[:5]}"
    if exp_rules != act_rules and not added and not removed:
        detail = "path_rules drift"
    return {
        "ok": ok,
        "expected": len(exp_ids),
        "actual": len(act_ids),
        "added": added[:20],
        "removed": removed[:20],
        "detail": detail,
        "pack_count": actual.get("pack_count"),
        "path_rule_count": actual.get("path_rule_count"),
    }


def main(argv: List[str] | None = None) -> int:
    """CLI 入口。

    Args:
        argv: 参数列表。

    Returns:
        进程退出码。
    """
    p = argparse.ArgumentParser(description="A2 D4 offline eval-cases snapshot")
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--write", action="store_true", help="regenerate snapshot file")
    g.add_argument("--check", action="store_true", help="fail on drift vs committed snapshot")
    g.add_argument("--print-stats", action="store_true", help="print live pack counts")
    p.add_argument("--path", type=Path, default=None, help="override snapshot path")
    args = p.parse_args(argv)

    if args.write:
        dest = write_eval_cases_snapshot(args.path)
        snap = load_eval_cases_snapshot(dest)
        print(
            f"wrote {dest} pack_count={snap.get('pack_count')} "
            f"path_rules={snap.get('path_rule_count')}"
        )
        return 0
    if args.print_stats:
        snap = build_eval_cases_snapshot()
        print(
            json.dumps(
                {
                    "pack_count": snap.get("pack_count"),
                    "packs": [x["id"] for x in snap.get("packs") or []],
                    "path_rule_count": snap.get("path_rule_count"),
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0

    result = check_eval_cases_snapshot(args.path)
    if result["ok"]:
        print(
            f"PASS: eval-cases snapshot match packs={result['actual']} "
            f"path_rules={result.get('path_rule_count')}"
        )
        return 0
    print(
        f"FAIL: eval-cases snapshot drift expected={result['expected']} "
        f"actual={result['actual']} ({result['detail']})",
        file=sys.stderr,
    )
    for label, rows in (("added", result["added"]), ("removed", result["removed"])):
        for name in rows:
            print(f"  {label}: {name}", file=sys.stderr)
    print("Fix: python3 scripts/eval_cases_snapshot.py --write", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
