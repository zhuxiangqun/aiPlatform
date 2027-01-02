#!/usr/bin/env python3
"""A2 D4：离线 API 路由契约快照（不进图谱节点）。

以 ``guard_frontend._extract_backend_routes`` 为唯一抽取口径，生成/校验
``docs/contracts/snapshots/api-routes.snapshot.json``。

用法::

  python3 scripts/api_routes_snapshot.py --write
  python3 scripts/api_routes_snapshot.py --check
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

WORKSPACE_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_SNAPSHOT = WORKSPACE_ROOT / "docs" / "contracts" / "snapshots" / "api-routes.snapshot.json"
SCHEMA_VERSION = 1


def _scripts_on_path() -> None:
    scripts = str(WORKSPACE_ROOT / "scripts")
    if scripts not in sys.path:
        sys.path.insert(0, scripts)


def _collect_routes() -> List[Dict[str, Any]]:
    """收集后端路由条目（与前端 path-mismatch 同一抽取器）。

    Returns:
        稳定排序后的 ``{method,path,raw,file,line}`` 列表。
    """
    _scripts_on_path()
    from guard_frontend import _extract_backend_routes  # noqa: WPS433

    raw = _extract_backend_routes()
    out: List[Dict[str, Any]] = []
    for r in raw:
        out.append(
            {
                "method": str(r.get("method") or ""),
                "path": str(r.get("path") or ""),
                "raw": str(r.get("raw") or ""),
                "file": str(r.get("file") or ""),
                "line": int(r.get("line") or 0),
            }
        )
    out.sort(key=lambda x: (x["method"], x["path"], x["file"], x["line"], x["raw"]))
    return out


def build_api_routes_snapshot() -> Dict[str, Any]:
    """构建可落盘的路由契约快照。

    Returns:
        含 ``schema_version`` / ``route_count`` / ``routes`` 的字典；**不**写入图谱。
    """
    routes = _collect_routes()
    return {
        "schema_version": SCHEMA_VERSION,
        "generated_from": "scripts.guard_frontend:_extract_backend_routes",
        "note": "A2 D4 offline API route contract; NOT embedded in graph nodes",
        "route_count": len(routes),
        "routes": routes,
    }


def _snapshot_path(path: Path | None = None) -> Path:
    """解析快照文件路径。

    Args:
        path: 显式路径；默认 ``docs/contracts/snapshots/api-routes.snapshot.json``。

    Returns:
        绝对 Path。
    """
    return Path(path) if path is not None else DEFAULT_SNAPSHOT


def write_api_routes_snapshot(path: Path | None = None) -> Path:
    """写入路由契约快照。

    Args:
        path: 目标路径；默认仓库内 snapshots 路径。

    Returns:
        写入后的 Path。
    """
    dest = _snapshot_path(path)
    dest.parent.mkdir(parents=True, exist_ok=True)
    snap = build_api_routes_snapshot()
    dest.write_text(
        json.dumps(snap, ensure_ascii=False, indent=2, sort_keys=False) + "\n",
        encoding="utf-8",
    )
    return dest


def load_api_routes_snapshot(path: Path | None = None) -> Dict[str, Any]:
    """读取已提交的路由契约快照。

    Args:
        path: 快照路径。

    Returns:
        解析后的 JSON 对象。

    Raises:
        FileNotFoundError: 快照不存在。
        ValueError: JSON 非法或结构不完整。
    """
    dest = _snapshot_path(path)
    if not dest.is_file():
        raise FileNotFoundError(f"missing api routes snapshot: {dest}")
    data = json.loads(dest.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("snapshot root must be object")
    if "routes" not in data or "route_count" not in data:
        raise ValueError("snapshot missing routes/route_count")
    return data


def _route_key(r: Dict[str, Any]) -> Tuple[str, str, str, int, str]:
    return (
        str(r.get("method") or ""),
        str(r.get("path") or ""),
        str(r.get("file") or ""),
        int(r.get("line") or 0),
        str(r.get("raw") or ""),
    )


def check_api_routes_snapshot(path: Path | None = None) -> Dict[str, Any]:
    """比对活抽取与已提交快照。

    Args:
        path: 快照路径。

    Returns:
        ``{ok, expected, actual, added, removed, detail}``。
    """
    expected = load_api_routes_snapshot(path)
    actual = build_api_routes_snapshot()
    exp_routes = expected.get("routes") or []
    act_routes = actual.get("routes") or []
    if not isinstance(exp_routes, list) or not isinstance(act_routes, list):
        return {
            "ok": False,
            "expected": 0,
            "actual": 0,
            "added": [],
            "removed": [],
            "detail": "routes must be lists",
        }

    exp_set = {_route_key(r) for r in exp_routes if isinstance(r, dict)}
    act_set = {_route_key(r) for r in act_routes if isinstance(r, dict)}
    added = sorted(act_set - exp_set)
    removed = sorted(exp_set - act_set)
    ok = (
        int(expected.get("route_count") or -1) == len(exp_routes)
        and len(added) == 0
        and len(removed) == 0
        and int(actual["route_count"]) == len(act_routes)
        and int(expected.get("schema_version") or 0) == SCHEMA_VERSION
    )
    detail = "match" if ok else f"drift added={len(added)} removed={len(removed)}"
    return {
        "ok": ok,
        "expected": len(exp_routes),
        "actual": len(act_routes),
        "added": [{"method": a[0], "path": a[1], "file": a[2], "line": a[3]} for a in added[:20]],
        "removed": [
            {"method": a[0], "path": a[1], "file": a[2], "line": a[3]} for a in removed[:20]
        ],
        "detail": detail,
    }


def main(argv: List[str] | None = None) -> int:
    """CLI 入口。

    Args:
        argv: 参数列表；默认 ``sys.argv[1:]``。

    Returns:
        进程退出码（0 成功）。
    """
    p = argparse.ArgumentParser(description="A2 D4 API routes offline contract snapshot")
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--write", action="store_true", help="regenerate snapshot file")
    g.add_argument("--check", action="store_true", help="fail on drift vs committed snapshot")
    g.add_argument("--print", action="store_true", help="print live snapshot JSON to stdout")
    p.add_argument("--path", type=Path, default=None, help="override snapshot path")
    args = p.parse_args(argv)

    if args.write:
        dest = write_api_routes_snapshot(args.path)
        snap = load_api_routes_snapshot(dest)
        print(f"wrote {dest} route_count={snap.get('route_count')}")
        return 0
    if args.print:
        print(json.dumps(build_api_routes_snapshot(), ensure_ascii=False, indent=2))
        return 0

    result = check_api_routes_snapshot(args.path)
    if result["ok"]:
        print(f"PASS: api routes snapshot match count={result['actual']}")
        return 0
    print(
        f"FAIL: api routes snapshot drift expected={result['expected']} "
        f"actual={result['actual']} ({result['detail']})",
        file=sys.stderr,
    )
    for label, rows in (("added", result["added"]), ("removed", result["removed"])):
        for row in rows:
            print(
                f"  {label}: {row['method']} {row['path']} @ {row['file']}:{row['line']}",
                file=sys.stderr,
            )
    print(
        "Fix: python3 scripts/api_routes_snapshot.py --write",
        file=sys.stderr,
    )
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
