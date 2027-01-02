#!/usr/bin/env python3
"""A2 D4：离线 deploy-unit 契约快照（docker-compose 服务面；不进图谱）。

从仓库根 ``docker-compose.yml`` 抽取 services，并附带稳定 path_prefix→service
规则，供 join_map v3 回填 ``deploy_unit``。

用法::

  python3 scripts/deploy_units_snapshot.py --write
  python3 scripts/deploy_units_snapshot.py --check
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

WORKSPACE_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_SNAPSHOT = (
    WORKSPACE_ROOT / "docs" / "contracts" / "snapshots" / "deploy-units.snapshot.json"
)
COMPOSE_FILE = WORKSPACE_ROOT / "docker-compose.yml"
SCHEMA_VERSION = 1

# 为什么：compose 只有服务名；能力 location 靠仓库路径前缀映射到部署单元。
# 顺序：更长前缀优先（frontend 先于 management）。
_PATH_RULES: List[Tuple[str, str]] = [
    ("aiPlat-management/frontend/", "frontend"),
    ("aiPlat-management/", "management"),
    ("aiPlat-infra/", "infra"),
    ("aiPlat-platform/", "platform"),
    ("aiPlat-app/", "app"),
    ("aiPlat-core/deploy/prometheus/", "prometheus"),
    ("aiPlat-core/deploy/grafana/", "grafana"),
    ("aiPlat-core/", "core"),
]


def _snapshot_path(path: Path | None = None) -> Path:
    """解析快照路径。

    Args:
        path: 显式路径；默认仓库 snapshots 路径。
    """
    return Path(path) if path is not None else DEFAULT_SNAPSHOT


def _parse_compose_services(text: str) -> List[Dict[str, Any]]:
    """解析 compose services（优先 PyYAML；否则顶层 key 回退）。

    Args:
        text: docker-compose.yml 正文。

    Returns:
        ``{name,dockerfile,image,ports}`` 列表（稳定排序）。
    """
    services_raw: Dict[str, Any] = {}
    try:
        import yaml  # type: ignore

        data = yaml.safe_load(text) or {}
        if isinstance(data, dict) and isinstance(data.get("services"), dict):
            services_raw = data["services"]
    except Exception:
        services_raw = {}

    if not services_raw:
        # 回退：抓 services: 下一级缩进 2 空格的 key（跳过 volumes 块）
        in_services = False
        for line in text.splitlines():
            if re.match(r"^services:\s*$", line):
                in_services = True
                continue
            if in_services and re.match(r"^[A-Za-z]", line):
                break
            if in_services:
                m = re.match(r"^  ([A-Za-z0-9_-]+):\s*$", line)
                if m:
                    services_raw[m.group(1)] = {}

    out: List[Dict[str, Any]] = []
    for name in sorted(services_raw.keys()):
        body = services_raw.get(name) or {}
        if not isinstance(body, dict):
            body = {}
        build = body.get("build") if isinstance(body.get("build"), dict) else {}
        dockerfile = ""
        if isinstance(build, dict):
            dockerfile = str(build.get("dockerfile") or "")
            ctx = str(build.get("context") or "")
            if dockerfile and not dockerfile.startswith((".", "/")) and ctx:
                # keep as recorded in compose
                pass
        ports = body.get("ports") if isinstance(body.get("ports"), list) else []
        out.append(
            {
                "name": name,
                "dockerfile": dockerfile,
                "image": str(body.get("image") or ""),
                "ports": [str(p) for p in ports],
            }
        )
    return out


def build_deploy_units_snapshot() -> Dict[str, Any]:
    """构建 deploy-unit 离线快照。

    Returns:
        含 services + path_rules 的字典；**不**写入图谱节点。
    """
    if not COMPOSE_FILE.is_file():
        raise FileNotFoundError(f"missing compose file: {COMPOSE_FILE}")
    text = COMPOSE_FILE.read_text(encoding="utf-8")
    services = _parse_compose_services(text)
    path_rules = [{"prefix": p, "service": s} for p, s in _PATH_RULES]
    return {
        "schema_version": SCHEMA_VERSION,
        "generated_from": "docker-compose.yml services + stable path_prefix rules",
        "note": (
            "A2 D4 offline deploy-units contract from compose; "
            "NOT embedded in graph nodes"
        ),
        "compose_file": "docker-compose.yml",
        "service_count": len(services),
        "services": services,
        "path_rules": path_rules,
        "path_rule_count": len(path_rules),
    }


def write_deploy_units_snapshot(path: Path | None = None) -> Path:
    """写入 deploy-units 快照。

    Args:
        path: 目标路径。

    Returns:
        写入后的 Path。
    """
    dest = _snapshot_path(path)
    dest.parent.mkdir(parents=True, exist_ok=True)
    snap = build_deploy_units_snapshot()
    dest.write_text(
        json.dumps(snap, ensure_ascii=False, indent=2, sort_keys=False) + "\n",
        encoding="utf-8",
    )
    return dest


def load_deploy_units_snapshot(path: Path | None = None) -> Dict[str, Any]:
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
        raise FileNotFoundError(f"missing deploy-units snapshot: {dest}")
    data = json.loads(dest.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or "services" not in data:
        raise ValueError("snapshot missing services")
    return data


def _service_names(doc: Dict[str, Any]) -> List[str]:
    services = doc.get("services") or []
    if not isinstance(services, list):
        return []
    names = []
    for s in services:
        if isinstance(s, dict) and s.get("name"):
            names.append(str(s["name"]))
    return sorted(names)


def _path_rule_pairs(doc: Dict[str, Any]) -> List[Tuple[str, str]]:
    rules = doc.get("path_rules") or []
    out: List[Tuple[str, str]] = []
    if not isinstance(rules, list):
        return out
    for r in rules:
        if not isinstance(r, dict):
            continue
        pref = str(r.get("prefix") or "")
        svc = str(r.get("service") or "")
        if pref and svc:
            out.append((pref, svc))
    return out


def match_deploy_unit_for_path(
    rel_path: str,
    path_rules: Optional[List[Tuple[str, str]]] = None,
) -> Optional[str]:
    """按路径前缀匹配 deploy_unit 服务名。

    Args:
        rel_path: 仓库相对路径。
        path_rules: ``(prefix, service)``；默认内置 ``_PATH_RULES``。

    Returns:
        服务名或 None。
    """
    p = (rel_path or "").replace("\\", "/").lstrip("./")
    if not p:
        return None
    rules = path_rules if path_rules is not None else list(_PATH_RULES)
    for prefix, service in rules:
        if p == prefix.rstrip("/") or p.startswith(prefix):
            return service
    return None


def check_deploy_units_snapshot(path: Path | None = None) -> Dict[str, Any]:
    """比对活快照与已提交快照。

    Args:
        path: 快照路径。

    Returns:
        ``{ok, expected, actual, added, removed, detail}``。
    """
    expected = load_deploy_units_snapshot(path)
    actual = build_deploy_units_snapshot()
    exp_names = set(_service_names(expected))
    act_names = set(_service_names(actual))
    added = sorted(act_names - exp_names)
    removed = sorted(exp_names - act_names)
    exp_rules = _path_rule_pairs(expected)
    act_rules = _path_rule_pairs(actual)
    ok = (
        len(added) == 0
        and len(removed) == 0
        and int(expected.get("schema_version") or 0) == SCHEMA_VERSION
        and int(expected.get("service_count") or -1) == len(exp_names)
        and int(actual.get("service_count") or -1) == len(act_names)
        and exp_rules == act_rules
        and len(act_names) > 0
    )
    detail = "match" if ok else f"drift added={added[:5]} removed={removed[:5]}"
    if exp_rules != act_rules and ok is False and not added and not removed:
        detail = "path_rules drift"
    return {
        "ok": ok,
        "expected": len(exp_names),
        "actual": len(act_names),
        "added": added[:20],
        "removed": removed[:20],
        "detail": detail,
        "service_count": actual.get("service_count"),
        "path_rule_count": actual.get("path_rule_count"),
    }


def main(argv: List[str] | None = None) -> int:
    """CLI 入口。

    Args:
        argv: 参数列表。

    Returns:
        进程退出码。
    """
    p = argparse.ArgumentParser(description="A2 D4 offline deploy-units snapshot")
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--write", action="store_true", help="regenerate snapshot file")
    g.add_argument("--check", action="store_true", help="fail on drift vs committed snapshot")
    g.add_argument("--print-stats", action="store_true", help="print live service counts")
    p.add_argument("--path", type=Path, default=None, help="override snapshot path")
    args = p.parse_args(argv)

    if args.write:
        dest = write_deploy_units_snapshot(args.path)
        snap = load_deploy_units_snapshot(dest)
        print(
            f"wrote {dest} service_count={snap.get('service_count')} "
            f"path_rules={snap.get('path_rule_count')}"
        )
        return 0
    if args.print_stats:
        snap = build_deploy_units_snapshot()
        print(
            json.dumps(
                {
                    "service_count": snap.get("service_count"),
                    "services": [s["name"] for s in snap.get("services") or []],
                    "path_rule_count": snap.get("path_rule_count"),
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0

    result = check_deploy_units_snapshot(args.path)
    if result["ok"]:
        print(
            f"PASS: deploy-units snapshot match services={result['actual']} "
            f"path_rules={result.get('path_rule_count')}"
        )
        return 0
    print(
        f"FAIL: deploy-units snapshot drift expected={result['expected']} "
        f"actual={result['actual']} ({result['detail']})",
        file=sys.stderr,
    )
    for label, rows in (("added", result["added"]), ("removed", result["removed"])):
        for name in rows:
            print(f"  {label}: {name}", file=sys.stderr)
    print("Fix: python3 scripts/deploy_units_snapshot.py --write", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
