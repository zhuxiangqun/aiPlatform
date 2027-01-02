#!/usr/bin/env python3
"""A2 D4：离线 span-surface 契约快照（可观测 span 生产面；不进图谱）。

索引仓库内 TraceGate / OTEL / trace_service 等 span 生产面，并附带稳定
path_prefix→surface 规则，供 join_map v5 回填 ``span``。

用法::

  python3 scripts/span_surfaces_snapshot.py --write
  python3 scripts/span_surfaces_snapshot.py --check
"""

from __future__ import annotations

import argparse
import ast
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

WORKSPACE_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_SNAPSHOT = (
    WORKSPACE_ROOT / "docs" / "contracts" / "snapshots" / "span-surfaces.snapshot.json"
)
SCHEMA_VERSION = 1

# 为什么：能力 location 靠路径前缀映射到可观测 span 面；更长前缀优先。
_PATH_RULES: List[Tuple[str, str]] = [
    ("aiPlat-core/core/harness/observation/otel_bridge.py", "otel_bridge"),
    ("aiPlat-core/core/harness/infrastructure/gates/trace_gate.py", "trace_gate"),
    ("aiPlat-core/core/services/trace_service.py", "trace_service"),
    ("aiPlat-core/core/api/routers/traces_graphs.py", "traces_api"),
    ("aiPlat-core/core/harness/execution/trace_visualizer.py", "trace_visualizer"),
    ("aiPlat-core/core/harness/execution/traceable_compact.py", "traceable_compact"),
    ("aiPlat-core/core/services/execution_store/trace_mixin.py", "trace_mixin"),
    ("aiPlat-core/core/harness/syscalls/", "syscall"),
    ("aiPlat-core/core/harness/observation/", "observation"),
    ("aiPlat-core/core/harness/integration/", "integration"),
    ("aiPlat-core/core/harness/execution/", "execution"),
    ("aiPlat-core/core/engine/skills/", "skill"),
    ("aiPlat-core/core/engine/agents/", "agent"),
    ("aiPlat-core/core/harness/", "harness"),
]

_SCAN_ROOTS = [
    WORKSPACE_ROOT / "aiPlat-core" / "core" / "harness",
    WORKSPACE_ROOT / "aiPlat-core" / "core" / "services",
    WORKSPACE_ROOT / "aiPlat-core" / "core" / "api",
]

_PRODUCER_HINTS = (
    "TraceGate",
    "export_syscall_as_span",
    "start_as_current_span",
    "start_span",
    "end_span",
    "start_trace",
    "end_trace",
)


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


def _file_looks_like_span_producer(path: Path) -> bool:
    """启发式：源文件是否含 span 生产调用。

    Args:
        path: ``.py`` 文件。
    """
    try:
        text = path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return False
    if not any(h in text for h in _PRODUCER_HINTS):
        return False
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return True
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            func = node.func
            name = ""
            if isinstance(func, ast.Name):
                name = func.id
            elif isinstance(func, ast.Attribute):
                name = func.attr
            if name in {
                "start",
                "end",
                "start_span",
                "end_span",
                "start_trace",
                "end_trace",
                "export_syscall_as_span",
                "start_as_current_span",
            }:
                return True
            # TraceGate().start(...)
            if isinstance(func, ast.Attribute) and isinstance(func.value, ast.Call):
                cal = func.value.func
                if isinstance(cal, ast.Name) and cal.id == "TraceGate":
                    return True
    return any(h in text for h in ("TraceGate", "export_syscall_as_span", "otel_bridge"))


def _discover_surfaces() -> List[Dict[str, Any]]:
    """扫描 span 生产面文件。

    Returns:
        ``{id,path,kind}`` 列表。
    """
    out: List[Dict[str, Any]] = []
    seen: set[str] = set()
    # 规则锚点先登记
    for pref, sid in _PATH_RULES:
        p = WORKSPACE_ROOT / pref.rstrip("/")
        if not p.exists():
            continue
        if sid in seen:
            continue
        seen.add(sid)
        out.append(
            {
                "id": sid,
                "path": pref.rstrip("/"),
                "kind": "path_rule",
            }
        )
    for root in _SCAN_ROOTS:
        if not root.is_dir():
            continue
        for py in sorted(root.rglob("*.py")):
            if "__pycache__" in py.parts or py.name.startswith("test_"):
                continue
            if not _file_looks_like_span_producer(py):
                continue
            rel = _rel(py)
            sid = f"file:{Path(rel).stem}"
            if sid in seen:
                # 同名 stem 用相对路径稳定化
                sid = f"file:{rel.replace('/', '.').removesuffix('.py')}"
            if sid in seen:
                continue
            seen.add(sid)
            out.append({"id": sid, "path": rel, "kind": "producer_file"})
    out.sort(key=lambda x: (x.get("kind") or "", x.get("id") or ""))
    return out


def build_span_surfaces_snapshot() -> Dict[str, Any]:
    """构建 span-surface 离线快照。

    Returns:
        含 surfaces + path_rules 的字典；**不**写入图谱节点。
    """
    surfaces = _discover_surfaces()
    path_rules = [{"prefix": p, "surface": s} for p, s in _PATH_RULES]
    return {
        "schema_version": SCHEMA_VERSION,
        "generated_from": (
            "TraceGate/OTEL/trace_service producer scan + stable path_prefix rules"
        ),
        "note": (
            "A2 D4 offline span-surfaces contract; NOT embedded in graph nodes"
        ),
        "surface_count": len(surfaces),
        "surfaces": surfaces,
        "path_rules": path_rules,
        "path_rule_count": len(path_rules),
    }


def write_span_surfaces_snapshot(path: Path | None = None) -> Path:
    """写入 span-surfaces 快照。

    Args:
        path: 目标路径。

    Returns:
        写入后的 Path。
    """
    dest = _snapshot_path(path)
    dest.parent.mkdir(parents=True, exist_ok=True)
    snap = build_span_surfaces_snapshot()
    dest.write_text(
        json.dumps(snap, ensure_ascii=False, indent=2, sort_keys=False) + "\n",
        encoding="utf-8",
    )
    return dest


def load_span_surfaces_snapshot(path: Path | None = None) -> Dict[str, Any]:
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
        raise FileNotFoundError(f"missing span-surfaces snapshot: {dest}")
    data = json.loads(dest.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or "path_rules" not in data:
        raise ValueError("snapshot missing path_rules")
    return data


def _path_rule_pairs(doc: Dict[str, Any]) -> List[Tuple[str, str]]:
    rules = doc.get("path_rules") or []
    out: List[Tuple[str, str]] = []
    if not isinstance(rules, list):
        return out
    for r in rules:
        if not isinstance(r, dict):
            continue
        pref = str(r.get("prefix") or "")
        surface = str(r.get("surface") or "")
        if pref and surface:
            out.append((pref, surface))
    return out


def match_span_surface_for_path(
    rel_path: str,
    path_rules: Optional[List[Tuple[str, str]]] = None,
) -> Optional[str]:
    """按路径前缀匹配 span surface id。

    Args:
        rel_path: 仓库相对路径。
        path_rules: ``(prefix, surface)``；默认内置 ``_PATH_RULES``。

    Returns:
        surface id 或 None。
    """
    p = (rel_path or "").replace("\\", "/").lstrip("./")
    if not p:
        return None
    rules = path_rules if path_rules is not None else list(_PATH_RULES)
    # 更长前缀优先
    ordered = sorted(rules, key=lambda x: len(x[0]), reverse=True)
    for prefix, surface in ordered:
        if p == prefix.rstrip("/") or p.startswith(prefix):
            return surface
    return None


def check_span_surfaces_snapshot(path: Path | None = None) -> Dict[str, Any]:
    """比对活快照与已提交快照。

    Args:
        path: 快照路径。

    Returns:
        ``{ok, expected, actual, added, removed, detail}``。
    """
    expected = load_span_surfaces_snapshot(path)
    actual = build_span_surfaces_snapshot()
    exp_rules = _path_rule_pairs(expected)
    act_rules = _path_rule_pairs(actual)
    exp_ids = {
        str(s.get("id"))
        for s in (expected.get("surfaces") or [])
        if isinstance(s, dict) and s.get("id")
    }
    act_ids = {
        str(s.get("id"))
        for s in (actual.get("surfaces") or [])
        if isinstance(s, dict) and s.get("id")
    }
    added = sorted(act_ids - exp_ids)
    removed = sorted(exp_ids - act_ids)
    ok = (
        len(added) == 0
        and len(removed) == 0
        and int(expected.get("schema_version") or 0) == SCHEMA_VERSION
        and exp_rules == act_rules
        and int(expected.get("path_rule_count") or -1) == len(exp_rules)
        and int(actual.get("path_rule_count") or -1) == len(act_rules)
        and len(act_rules) > 0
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
        "surface_count": actual.get("surface_count"),
        "path_rule_count": actual.get("path_rule_count"),
    }


def main(argv: List[str] | None = None) -> int:
    """CLI 入口。

    Args:
        argv: 参数列表。

    Returns:
        进程退出码。
    """
    p = argparse.ArgumentParser(description="A2 D4 offline span-surfaces snapshot")
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--write", action="store_true", help="regenerate snapshot file")
    g.add_argument("--check", action="store_true", help="fail on drift vs committed snapshot")
    g.add_argument("--print-stats", action="store_true", help="print live surface counts")
    p.add_argument("--path", type=Path, default=None, help="override snapshot path")
    args = p.parse_args(argv)

    if args.write:
        dest = write_span_surfaces_snapshot(args.path)
        snap = load_span_surfaces_snapshot(dest)
        print(
            f"wrote {dest} surface_count={snap.get('surface_count')} "
            f"path_rules={snap.get('path_rule_count')}"
        )
        return 0
    if args.print_stats:
        snap = build_span_surfaces_snapshot()
        print(
            json.dumps(
                {
                    "surface_count": snap.get("surface_count"),
                    "path_rule_count": snap.get("path_rule_count"),
                    "surfaces": [s["id"] for s in snap.get("surfaces") or []],
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0

    result = check_span_surfaces_snapshot(args.path)
    if result["ok"]:
        print(
            f"PASS: span-surfaces snapshot match surfaces={result['actual']} "
            f"path_rules={result.get('path_rule_count')}"
        )
        return 0
    print(
        f"FAIL: span-surfaces snapshot drift expected={result['expected']} "
        f"actual={result['actual']} ({result['detail']})",
        file=sys.stderr,
    )
    for label, rows in (("added", result["added"]), ("removed", result["removed"])):
        for name in rows:
            print(f"  {label}: {name}", file=sys.stderr)
    print("Fix: python3 scripts/span_surfaces_snapshot.py --write", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
