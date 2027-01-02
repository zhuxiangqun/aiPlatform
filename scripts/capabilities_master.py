#!/usr/bin/env python3
"""A2 D3 / CAP-5：能力清单机器可读主数据（外挂；不进图谱节点）。

从 ``AIPLAT_CAPABILITIES.md``（+ 回执外置）解析能力表，规范化位置列为
``file::line`` / ``symbol://…``（能解析则带行号），落盘
``docs/capabilities/capabilities.yaml``，并输出 ``join_map`` 覆盖率初版。

本切片**不**翻转 md 为 YAML 生成物（auto_sync 仍以 md 为作者面）；YAML 为机读
主数据与 ID 轴初版。后续可再做 md←yaml。

用法::

  python3 scripts/capabilities_master.py --write
  python3 scripts/capabilities_master.py --check
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

WORKSPACE_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_YAML = WORKSPACE_ROOT / "docs" / "capabilities" / "capabilities.yaml"
DEFAULT_JOIN = WORKSPACE_ROOT / "docs" / "capabilities" / "join_map.coverage.json"
CAPS_MD = WORKSPACE_ROOT / "AIPLAT_CAPABILITIES.md"
SCHEMA_VERSION = 1

_DEF_RE_CACHE: Dict[str, re.Pattern[str]] = {}
_FILE_TEXT_CACHE: Dict[str, Optional[str]] = {}


def _scripts_on_path() -> None:
    scripts = str(WORKSPACE_ROOT / "scripts")
    if scripts not in sys.path:
        sys.path.insert(0, scripts)


def _candidate_paths(loc: str) -> List[Path]:
    """位置列 → 仓库内候选文件路径。

    Args:
        loc: 已去反引号的位置列（可含 ``::line``）。
    """
    raw = (loc or "").strip().split("::", 1)[0].strip()
    if raw.startswith("symbol://"):
        return []
    p = raw.split()[0].strip().lstrip("/")
    cands: List[str] = [p]
    if p.startswith("harness/"):
        cands.extend([f"aiPlat-core/core/{p}", f"core/{p}"])
    if p.startswith("core/"):
        cands.append(f"aiPlat-core/{p}")
    if not p.startswith(("aiPlat-", "packages/", "scripts/", "docs/")) and "/" in p:
        cands.extend([f"aiPlat-core/{p}", f"aiPlat-core/core/{p}"])
    out: List[Path] = []
    seen = set()
    for c in cands:
        key = c.replace("\\", "/")
        if key in seen:
            continue
        seen.add(key)
        path = WORKSPACE_ROOT / key
        if path.is_file():
            out.append(path)
    return out


def _read_file(path: Path) -> Optional[str]:
    key = str(path)
    if key in _FILE_TEXT_CACHE:
        return _FILE_TEXT_CACHE[key]
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        text = None
    _FILE_TEXT_CACHE[key] = text
    return text


def _def_pattern(symbol: str) -> re.Pattern[str]:
    if symbol not in _DEF_RE_CACHE:
        # 为什么：只锚定义行，避免注释/字符串误伤；不要求全词前后 lookaround（性能）
        _DEF_RE_CACHE[symbol] = re.compile(
            rf"^(?:async\s+)?(?:def|class)\s+{re.escape(symbol)}\b"
            rf"|^{re.escape(symbol)}\s*=",
            re.M,
        )
    return _DEF_RE_CACHE[symbol]


def resolve_location(name: str, loc: str) -> Tuple[str, str]:
    """规范化位置列。

    Args:
        name: 能力名（用于符号行号解析）。
        loc: 原始位置列。

    Returns:
        ``(normalized_location, kind)``；kind ∈ file_line|symbol|path_only|missing|other。
    """
    raw = (loc or "").strip().strip("`").strip()
    if not raw:
        return "", "missing"
    if raw.startswith("symbol://"):
        return raw, "symbol"
    if "::" in raw and not raw.startswith("http"):
        # 已是 file::line / file::symbol 形态
        left, right = raw.split("::", 1)
        if left and right:
            return f"{left}::{right}", "file_line"

    paths = _candidate_paths(raw)
    if not paths:
        return raw, "path_only"

    # 优先能命中符号定义的文件
    sym = (name or "").strip()
    if sym and re.match(r"^[A-Za-z_][A-Za-z0-9_]*$", sym):
        pat = _def_pattern(sym)
        for path in paths:
            text = _read_file(path)
            if not text:
                continue
            m = pat.search(text)
            if m:
                line_no = text.count("\n", 0, m.start()) + 1
                rel = path.relative_to(WORKSPACE_ROOT).as_posix()
                return f"{rel}::{line_no}", "file_line"

    rel = paths[0].relative_to(WORKSPACE_ROOT).as_posix()
    return rel, "path_only"


def _is_stats_chapter(chapter: str) -> bool:
    """是否为 AUTO-STATS / 统计汇总章（非能力正文）。

    Args:
        chapter: ``## `` 标题去前缀后的文本。
    """
    c = (chapter or "").strip()
    if not c:
        return False
    # 为什么：## 统计 下的三档计数表也会被 parse_cap_cells 命中，不能进主数据 ID 轴
    if c == "统计" or c.startswith("统计"):
        return True
    if "AUTO-STATS" in c.upper():
        return True
    return False


def iter_capability_rows(text: str) -> List[Dict[str, str]]:
    """解析 CAPABILITIES 能力表行。

    Args:
        text: ``load_capabilities_text`` 合并后的全文。

    Returns:
        含 chapter/name/location/status/note/impl 的字典列表（跳过统计章）。
    """
    _scripts_on_path()
    from capabilities_ledger import parse_cap_cells  # noqa: WPS433

    rows: List[Dict[str, str]] = []
    chapter = ""
    in_auto_stats = False
    for line in text.splitlines():
        if "<!-- AUTO-STATS:BEGIN -->" in line:
            in_auto_stats = True
            continue
        if "<!-- AUTO-STATS:END -->" in line:
            in_auto_stats = False
            continue
        if in_auto_stats:
            continue
        if line.startswith("## "):
            chapter = line[3:].strip()
            continue
        if _is_stats_chapter(chapter):
            continue
        cells = parse_cap_cells(line)
        if not cells:
            continue
        rows.append(
            {
                "chapter": chapter,
                "name": cells[0].strip(),
                "location": cells[1].strip().strip("`"),
                "status": cells[2].strip(),
                "note": cells[3].strip(),
                "impl": cells[4].strip() if len(cells) > 4 else "",
            }
        )
    return rows


def _stable_id(name: str, location: str, used: Dict[str, int]) -> str:
    """生成稳定 capability_id（重名时挂路径短哈希）。

    Args:
        name: 能力名。
        location: 原始位置。
        used: 已占用 id → 计数。
    """
    base = name.strip() or "unnamed"
    if base not in used:
        used[base] = 1
        return base
    digest = hashlib.sha1(f"{name}|{location}".encode("utf-8")).hexdigest()[:8]
    cid = f"{base}__{digest}"
    used[cid] = 1
    used[base] = used.get(base, 0) + 1
    return cid


def build_capabilities_master() -> Dict[str, Any]:
    """构建能力主数据对象。

    Returns:
        含 ``capabilities`` / ``stats`` 的字典；**不**写入图谱。
    """
    _scripts_on_path()
    from capabilities_ledger import load_capabilities_text  # noqa: WPS433

    text = load_capabilities_text(CAPS_MD)
    raw_rows = iter_capability_rows(text)
    used: Dict[str, int] = {}
    caps: List[Dict[str, Any]] = []
    kind_counts: Dict[str, int] = {
        "file_line": 0,
        "symbol": 0,
        "path_only": 0,
        "missing": 0,
        "other": 0,
    }
    for row in raw_rows:
        loc_norm, kind = resolve_location(row["name"], row["location"])
        kind_counts[kind] = kind_counts.get(kind, 0) + 1
        cid = _stable_id(row["name"], row["location"], used)
        caps.append(
            {
                "id": cid,
                "name": row["name"],
                "chapter": row["chapter"],
                "location": loc_norm,
                "location_raw": row["location"],
                "location_kind": kind,
                "status": row["status"],
                "note": row["note"],
                "impl": row["impl"],
            }
        )
    caps.sort(key=lambda c: (c["chapter"], c["name"], c["id"]))
    return {
        "schema_version": SCHEMA_VERSION,
        "generated_from": "AIPLAT_CAPABILITIES.md(+receipts via capabilities_ledger.load_capabilities_text)",
        "note": "A2 D3/CAP-5 capability master data; NOT embedded in graph nodes; md still authoring SSOT this slice",
        "capability_count": len(caps),
        "location_kind_counts": kind_counts,
        "capabilities": caps,
    }


def build_join_map_coverage(master: Dict[str, Any]) -> Dict[str, Any]:
    """构建 join_map 覆盖率初版（route/span/eval 列预留空）。

    Args:
        master: ``build_capabilities_master`` 结果。

    Returns:
        覆盖率报表字典。
    """
    caps = master.get("capabilities") or []
    file_line = sum(1 for c in caps if c.get("location_kind") == "file_line")
    path_only = sum(1 for c in caps if c.get("location_kind") == "path_only")
    symbol = sum(1 for c in caps if c.get("location_kind") == "symbol")
    missing = sum(1 for c in caps if c.get("location_kind") == "missing")
    n = len(caps)
    entries = [
        {
            "capability_id": c["id"],
            "file_line": c["location"] if c.get("location_kind") == "file_line" else None,
            "location": c.get("location") or None,
            "cap_graph_node": None,
            "route": None,
            "deploy_unit": None,
            "span": None,
            "eval_case": None,
        }
        for c in caps
    ]
    return {
        "schema_version": SCHEMA_VERSION,
        "note": "A2 D3 join_map coverage v0; cap_graph_node/route/deploy_unit filled in later slices",
        "capability_count": n,
        "with_file_line": file_line,
        "with_path_only": path_only,
        "with_symbol": symbol,
        "missing_location": missing,
        "file_line_ratio": round(file_line / n, 4) if n else 0.0,
        "entries_sample": entries[:20],
        "entries_count": len(entries),
    }


def yaml_path(path: Path | None = None) -> Path:
    """解析主数据 YAML 路径。

    Args:
        path: 显式路径；默认 ``docs/capabilities/capabilities.yaml``。
    """
    return Path(path) if path is not None else DEFAULT_YAML


def join_path(path: Path | None = None) -> Path:
    """解析 join_map 覆盖率路径。

    Args:
        path: 显式路径；默认 ``docs/capabilities/join_map.coverage.json``。
    """
    return Path(path) if path is not None else DEFAULT_JOIN


def _dump_yaml(data: Dict[str, Any]) -> str:
    """序列化主数据（优先 PyYAML；否则最小 JSON-compatible fallback）。

    Args:
        data: 主数据对象。
    """
    try:
        import yaml  # type: ignore
    except ImportError:
        return json.dumps(data, ensure_ascii=False, indent=2) + "\n"

    class _Dumper(yaml.SafeDumper):
        pass

    def _str_representer(dumper: Any, value: str) -> Any:
        if "\n" in value:
            return dumper.represent_scalar("tag:yaml.org,2002:str", value, style="|")
        return dumper.represent_scalar("tag:yaml.org,2002:str", value)

    _Dumper.add_representer(str, _str_representer)
    return yaml.dump(
        data,
        Dumper=_Dumper,
        allow_unicode=True,
        sort_keys=False,
        default_flow_style=False,
        width=120,
    )


def write_capabilities_master(
    path: Path | None = None,
    join: Path | None = None,
) -> Tuple[Path, Path]:
    """写入主数据 YAML + join_map 覆盖率。

    Args:
        path: YAML 目标。
        join: join_map 覆盖率目标。

    Returns:
        ``(yaml_path, join_path)``。
    """
    master = build_capabilities_master()
    coverage = build_join_map_coverage(master)
    dest = yaml_path(path)
    jdest = join_path(join)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(_dump_yaml(master), encoding="utf-8")
    jdest.write_text(
        json.dumps(coverage, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return dest, jdest


def load_capabilities_master(path: Path | None = None) -> Dict[str, Any]:
    """读取已提交主数据。

    Args:
        path: YAML 路径。

    Returns:
        解析后的对象。

    Raises:
        FileNotFoundError: 文件不存在。
        ValueError: 结构不完整。
    """
    dest = yaml_path(path)
    if not dest.is_file():
        raise FileNotFoundError(f"missing capabilities master: {dest}")
    text = dest.read_text(encoding="utf-8")
    try:
        import yaml  # type: ignore

        data = yaml.safe_load(text)
    except Exception:
        data = json.loads(text)
    if not isinstance(data, dict):
        raise ValueError("master root must be object")
    if "capabilities" not in data or "capability_count" not in data:
        raise ValueError("master missing capabilities/capability_count")
    return data


def _cap_key(c: Dict[str, Any]) -> Tuple[str, str, str, str, str]:
    return (
        str(c.get("id") or ""),
        str(c.get("name") or ""),
        str(c.get("location") or ""),
        str(c.get("status") or ""),
        str(c.get("chapter") or ""),
    )


def check_capabilities_master(path: Path | None = None) -> Dict[str, Any]:
    """比对活抽取与已提交主数据。

    Args:
        path: YAML 路径。

    Returns:
        ``{ok, expected, actual, added, removed, detail, location_kind_counts}``。
    """
    expected = load_capabilities_master(path)
    actual = build_capabilities_master()
    exp = expected.get("capabilities") or []
    act = actual.get("capabilities") or []
    if not isinstance(exp, list) or not isinstance(act, list):
        return {
            "ok": False,
            "expected": 0,
            "actual": 0,
            "added": [],
            "removed": [],
            "detail": "capabilities must be lists",
            "location_kind_counts": {},
        }
    exp_set = {_cap_key(c) for c in exp if isinstance(c, dict)}
    act_set = {_cap_key(c) for c in act if isinstance(c, dict)}
    added = sorted(act_set - exp_set)
    removed = sorted(exp_set - act_set)
    ok = (
        int(expected.get("capability_count") or -1) == len(exp)
        and len(added) == 0
        and len(removed) == 0
        and int(actual["capability_count"]) == len(act)
        and int(expected.get("schema_version") or 0) == SCHEMA_VERSION
        and join_path().is_file()
    )
    detail = "match" if ok else f"drift added={len(added)} removed={len(removed)}"
    if not join_path().is_file():
        detail = "missing join_map.coverage.json"
        ok = False
    return {
        "ok": ok,
        "expected": len(exp),
        "actual": len(act),
        "added": [
            {"id": a[0], "name": a[1], "location": a[2], "status": a[3]} for a in added[:20]
        ],
        "removed": [
            {"id": a[0], "name": a[1], "location": a[2], "status": a[3]} for a in removed[:20]
        ],
        "detail": detail,
        "location_kind_counts": actual.get("location_kind_counts") or {},
    }


def main(argv: List[str] | None = None) -> int:
    """CLI 入口。

    Args:
        argv: 参数列表；默认 ``sys.argv[1:]``。

    Returns:
        进程退出码。
    """
    p = argparse.ArgumentParser(description="A2 D3/CAP-5 capabilities master data")
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--write", action="store_true", help="regenerate YAML + join_map coverage")
    g.add_argument("--check", action="store_true", help="fail on drift vs committed YAML")
    g.add_argument("--print-stats", action="store_true", help="print live location_kind stats")
    p.add_argument("--path", type=Path, default=None, help="override YAML path")
    p.add_argument("--join-path", type=Path, default=None, help="override join_map path")
    args = p.parse_args(argv)

    if args.write:
        dest, jdest = write_capabilities_master(args.path, args.join_path)
        snap = load_capabilities_master(dest)
        kinds = snap.get("location_kind_counts") or {}
        print(
            f"wrote {dest} capability_count={snap.get('capability_count')} "
            f"file_line={kinds.get('file_line')} path_only={kinds.get('path_only')} "
            f"join={jdest}"
        )
        return 0
    if args.print_stats:
        master = build_capabilities_master()
        print(json.dumps({
            "capability_count": master["capability_count"],
            "location_kind_counts": master["location_kind_counts"],
        }, ensure_ascii=False, indent=2))
        return 0

    result = check_capabilities_master(args.path)
    if result["ok"]:
        print(
            f"PASS: capabilities master match count={result['actual']} "
            f"kinds={result.get('location_kind_counts')}"
        )
        return 0
    print(
        f"FAIL: capabilities master drift expected={result['expected']} "
        f"actual={result['actual']} ({result['detail']})",
        file=sys.stderr,
    )
    for label, rows in (("added", result["added"]), ("removed", result["removed"])):
        for row in rows:
            print(
                f"  {label}: {row['id']} {row['name']} @ {row['location']} ({row['status']})",
                file=sys.stderr,
            )
    print("Fix: python3 scripts/capabilities_master.py --write", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
