#!/usr/bin/env python3
"""A2 D4：离线 OpenAPI 路由骨架快照（不调用 app.openapi()）。

从与 ``api_routes_snapshot`` 相同的 AST 路由库存生成 OpenAPI 3 paths 骨架
（仅 method/path + 溯源扩展；无 schema 正文），落盘
``docs/contracts/snapshots/openapi-routes.snapshot.json``。

**故意不** ``app.openapi()``：避免启动副作用；声明面后续可再对真 OpenAPI 做差异清单。

用法::

  python3 scripts/openapi_routes_snapshot.py --write
  python3 scripts/openapi_routes_snapshot.py --check
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Set, Tuple

WORKSPACE_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_SNAPSHOT = (
    WORKSPACE_ROOT / "docs" / "contracts" / "snapshots" / "openapi-routes.snapshot.json"
)
SCHEMA_VERSION = 1
OPENAPI_VERSION = "3.0.3"

_HTTP_METHODS = {"get", "post", "put", "delete", "patch", "head", "options", "trace"}


def _scripts_on_path() -> None:
    scripts = str(WORKSPACE_ROOT / "scripts")
    if scripts not in sys.path:
        sys.path.insert(0, scripts)


def _load_route_rows() -> List[Dict[str, Any]]:
    """加载活路由库存（复用 api_routes_snapshot 抽取）。

    Returns:
        ``{method,path,raw,file,line}`` 列表。
    """
    _scripts_on_path()
    from api_routes_snapshot import build_api_routes_snapshot  # noqa: WPS433

    snap = build_api_routes_snapshot()
    routes = snap.get("routes") or []
    return [r for r in routes if isinstance(r, dict)]


def _stub_operation(method: str, row: Dict[str, Any]) -> Dict[str, Any]:
    """构造最小 operation 对象。

    Args:
        method: OpenAPI 方法名（小写）或 ``x-all``。
        row: 路由行。

    Returns:
        含 summary / responses / x-aiplat-* 溯源的字典。
    """
    path = str(row.get("path") or "")
    return {
        "summary": f"{method.upper()} {path}",
        "operationId": None,
        "responses": {
            "200": {
                "description": "stub — schema intentionally omitted in offline skeleton",
            }
        },
        "x-aiplat-source": {
            "file": str(row.get("file") or ""),
            "line": int(row.get("line") or 0),
            "raw": str(row.get("raw") or ""),
            "ast_method": str(row.get("method") or ""),
        },
    }


def build_openapi_routes_snapshot() -> Dict[str, Any]:
    """构建 OpenAPI 路由骨架快照。

    Returns:
        OpenAPI 3 文档字典（paths 仅骨架）；**不**写入图谱节点。
    """
    rows = _load_route_rows()
    paths: Dict[str, Dict[str, Any]] = {}
    unmapped: List[Dict[str, Any]] = []
    for row in rows:
        path = str(row.get("path") or "").strip()
        method = str(row.get("method") or "").strip().upper()
        if not path:
            continue
        item = paths.setdefault(path, {})
        if method == "ALL":
            # OpenAPI Path Item 无 ALL；挂扩展保留库存完整性（同 path 仅保留首次）
            if "x-aiplat-all" not in item:
                item["x-aiplat-all"] = _stub_operation("ALL", row)
            continue
        key = method.lower()
        if key not in _HTTP_METHODS:
            unmapped.append(
                {
                    "method": method,
                    "path": path,
                    "file": row.get("file"),
                    "line": row.get("line"),
                }
            )
            continue
        # 同 path+method 多文件时保留首次（骨架声明面按 method×path 去重）
        if key not in item:
            item[key] = _stub_operation(key, row)

    # 稳定 paths 顺序
    ordered_paths = {p: paths[p] for p in sorted(paths.keys())}
    draft = {
        "openapi": OPENAPI_VERSION,
        "info": {
            "title": "aiPlat offline API routes skeleton",
            "version": "0.0.0-offline",
            "description": (
                "A2 D4 offline OpenAPI paths skeleton from AST routes; "
                "NOT app.openapi(); NOT embedded in graph nodes; schemas omitted"
            ),
        },
        "schema_version": SCHEMA_VERSION,
        "generated_from": "scripts.api_routes_snapshot:build_api_routes_snapshot",
        "note": "A2 D4 offline OpenAPI routes contract; NOT embedded in graph nodes",
        "path_count": len(ordered_paths),
        "operation_count": 0,
        "unmapped_methods": unmapped,
        "paths": ordered_paths,
    }
    # 为什么：operation_count 必须以去重后的 (method,path) 为准，与 --check 一致
    draft["operation_count"] = len(_op_keys(draft))
    return draft


def _snapshot_path(path: Path | None = None) -> Path:
    """解析快照路径。

    Args:
        path: 显式路径；默认仓库 snapshots 路径。
    """
    return Path(path) if path is not None else DEFAULT_SNAPSHOT


def write_openapi_routes_snapshot(path: Path | None = None) -> Path:
    """写入 OpenAPI 路由骨架快照。

    Args:
        path: 目标路径。

    Returns:
        写入后的 Path。
    """
    dest = _snapshot_path(path)
    dest.parent.mkdir(parents=True, exist_ok=True)
    snap = build_openapi_routes_snapshot()
    dest.write_text(
        json.dumps(snap, ensure_ascii=False, indent=2, sort_keys=False) + "\n",
        encoding="utf-8",
    )
    return dest


def load_openapi_routes_snapshot(path: Path | None = None) -> Dict[str, Any]:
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
        raise FileNotFoundError(f"missing openapi routes snapshot: {dest}")
    data = json.loads(dest.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or "paths" not in data:
        raise ValueError("snapshot missing paths")
    return data


def _op_keys(doc: Dict[str, Any]) -> Set[Tuple[str, str]]:
    """提取 (method, path) 集合（含 x-aiplat-all）。"""
    out: Set[Tuple[str, str]] = set()
    paths = doc.get("paths") or {}
    if not isinstance(paths, dict):
        return out
    for path, item in paths.items():
        if not isinstance(item, dict):
            continue
        for method, op in item.items():
            if method == "x-aiplat-all" and isinstance(op, dict):
                out.add(("ALL", str(path)))
            elif method in _HTTP_METHODS and isinstance(op, dict):
                out.add((method.upper(), str(path)))
    return out


def check_openapi_routes_snapshot(path: Path | None = None) -> Dict[str, Any]:
    """比对活骨架与已提交快照。

    Args:
        path: 快照路径。

    Returns:
        ``{ok, expected, actual, added, removed, detail}``。
    """
    expected = load_openapi_routes_snapshot(path)
    actual = build_openapi_routes_snapshot()
    exp = _op_keys(expected)
    act = _op_keys(actual)
    added = sorted(act - exp)
    removed = sorted(exp - act)
    ok = (
        len(added) == 0
        and len(removed) == 0
        and int(expected.get("schema_version") or 0) == SCHEMA_VERSION
        and str(expected.get("openapi") or "") == OPENAPI_VERSION
        and int(expected.get("operation_count") or -1) == len(exp)
        and int(actual.get("operation_count") or -1) == len(act)
    )
    detail = "match" if ok else f"drift added={len(added)} removed={len(removed)}"
    return {
        "ok": ok,
        "expected": len(exp),
        "actual": len(act),
        "added": [{"method": a[0], "path": a[1]} for a in added[:20]],
        "removed": [{"method": a[0], "path": a[1]} for a in removed[:20]],
        "detail": detail,
        "path_count": actual.get("path_count"),
    }


def main(argv: List[str] | None = None) -> int:
    """CLI 入口。

    Args:
        argv: 参数列表。

    Returns:
        进程退出码。
    """
    p = argparse.ArgumentParser(description="A2 D4 offline OpenAPI routes skeleton snapshot")
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--write", action="store_true", help="regenerate snapshot file")
    g.add_argument("--check", action="store_true", help="fail on drift vs committed snapshot")
    g.add_argument("--print-stats", action="store_true", help="print live path/operation counts")
    p.add_argument("--path", type=Path, default=None, help="override snapshot path")
    args = p.parse_args(argv)

    if args.write:
        dest = write_openapi_routes_snapshot(args.path)
        snap = load_openapi_routes_snapshot(dest)
        print(
            f"wrote {dest} path_count={snap.get('path_count')} "
            f"operation_count={snap.get('operation_count')}"
        )
        return 0
    if args.print_stats:
        snap = build_openapi_routes_snapshot()
        print(
            json.dumps(
                {
                    "path_count": snap.get("path_count"),
                    "operation_count": snap.get("operation_count"),
                    "unmapped": len(snap.get("unmapped_methods") or []),
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0

    result = check_openapi_routes_snapshot(args.path)
    if result["ok"]:
        print(
            f"PASS: openapi routes snapshot match operations={result['actual']} "
            f"paths={result.get('path_count')}"
        )
        return 0
    print(
        f"FAIL: openapi routes snapshot drift expected={result['expected']} "
        f"actual={result['actual']} ({result['detail']})",
        file=sys.stderr,
    )
    for label, rows in (("added", result["added"]), ("removed", result["removed"])):
        for row in rows:
            print(f"  {label}: {row['method']} {row['path']}", file=sys.stderr)
    print("Fix: python3 scripts/openapi_routes_snapshot.py --write", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
