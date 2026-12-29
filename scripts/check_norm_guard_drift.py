#!/usr/bin/env python3
"""规范↔守卫漂移检查（P1 + P3 注入）。

校验：
1. norm_index schema（enforce 条件字段）
2. map 全覆盖：set(arch_guard rule_id) - set(map keys) == ∅
3. map 值仅为有效 NORM-* 或 legacy_unmapped
4. legacy_unmapped 必须在 baseline；baseline ratchet 只减不增
5. enforce=guard / evidence 引用可解析
6. boundary_rules 注入节点挂 norm_id；pending 须 owner+expires_on；过期 WARNING

有发现则打印 WARNING 并以 exit 1 供调用方感知。
architecture_guard §99d / pre-commit Step 5.57 **默认 STRICT 硬拦**；
仅当 ``AIPLAT_NORM_GUARD_DRIFT_STRICT=0`` 时降为告警不失败。

用法::

    python3 scripts/check_norm_guard_drift.py
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

# 复用 P0 报表加载逻辑（同目录脚本，非包）
_SCRIPTS = Path(__file__).resolve().parent
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from datetime import date

from report_norm_guard_p0 import (  # noqa: E402
    BASELINE_PATH,
    INDEX_PATH,
    MAP_PATH,
    REPORT_DIR,
    RULES_PATH,
    load_baseline,
    load_index_mappings,
    load_map,
    load_rule_ids,
    _load_yaml,
)

try:
    import yaml as _yaml_mod
except ImportError:  # pragma: no cover
    _yaml_mod = None  # type: ignore

VALID_CLASS = {"hard_invariant", "process", "intent"}
VALID_ENFORCE = {"guard", "agent_checklist", "evidence", "none"}
BOUNDARY_PATH = Path(__file__).resolve().parents[1] / "architecture/boundary_rules.yaml"


def _schema_issues(norms: list[dict]) -> list[str]:
    """检查 norm_index 字段约束。"""
    issues: list[str] = []
    seen: set[str] = set()
    for n in norms:
        nid = str(n.get("id") or "").strip()
        if not nid:
            issues.append("norm missing id")
            continue
        if nid in seen:
            issues.append(f"{nid}: duplicate id")
        seen.add(nid)
        if not n.get("title"):
            issues.append(f"{nid}: missing title")
        if not n.get("source"):
            issues.append(f"{nid}: missing source")
        cls = n.get("class")
        if cls not in VALID_CLASS:
            issues.append(f"{nid}: invalid class={cls!r}")
        enf = n.get("enforce")
        if enf not in VALID_ENFORCE:
            issues.append(f"{nid}: invalid enforce={enf!r}")
        if enf == "guard" and not (n.get("guards") or []):
            issues.append(f"{nid}: enforce=guard requires guards")
        if enf == "agent_checklist" and not (n.get("agent_checks") or []):
            issues.append(f"{nid}: enforce=agent_checklist requires agent_checks")
        if enf == "evidence" and not n.get("evidence"):
            issues.append(f"{nid}: enforce=evidence requires evidence")
        if enf == "none":
            if not n.get("owner"):
                issues.append(f"{nid}: enforce=none requires owner")
            if not (n.get("review_cycle") or n.get("review_by")):
                issues.append(f"{nid}: enforce=none requires review_cycle or review_by")
    return issues


def iter_boundary_inject_nodes(data: dict | None = None) -> list[dict]:
    """遍历 boundary_rules 中应挂 norm_id 的注入节点。

    Args:
        data: 可选已加载的 boundary_rules；默认读磁盘。

    Returns:
        每项含 loc / node / kind（owns|forbidden_in|global_rule）。
    """
    root = Path(__file__).resolve().parents[1]
    if data is None:
        if not BOUNDARY_PATH.exists():
            return []
        data = _load_yaml(BOUNDARY_PATH)
    out: list[dict] = []
    layers = (data or {}).get("layers") or {}
    for layer_name, layer_cfg in layers.items():
        if not isinstance(layer_cfg, dict):
            continue
        for kind in ("owns", "forbidden_in"):
            for i, node in enumerate(layer_cfg.get(kind) or []):
                if not isinstance(node, dict):
                    continue
                out.append(
                    {
                        "kind": kind,
                        "loc": f"layers.{layer_name}.{kind}[{i}]",
                        "node": node,
                    }
                )
    for i, node in enumerate((data or {}).get("global_rules") or []):
        if isinstance(node, dict):
            out.append({"kind": "global_rule", "loc": f"global_rules[{i}]", "node": node})
    # 相对路径仅用于报表
    _ = root
    return out


def collect_inject_rows(
    index_ids: set[str] | None = None,
    *,
    today: date | None = None,
) -> tuple[list[dict], list[str]]:
    """P3：注入语料 ↔ 规范对齐；产出 inject_only 行与 WARNING。

    Args:
        index_ids: 合法 NORM-* 集合。
        today: 用于 pending 到期判定。

    Returns:
        (inject_only_items, warning_strings)
    """
    warns: list[str] = []
    items: list[dict] = []
    today = today or date.today()
    if index_ids is None:
        _, norms, _ = load_index_mappings()
        index_ids = {str(n.get("id")) for n in norms if n.get("id")}

    if not BOUNDARY_PATH.exists():
        warns.append("inject: missing architecture/boundary_rules.yaml")
        return items, warns

    data = _load_yaml(BOUNDARY_PATH)
    for entry in iter_boundary_inject_nodes(data):
        node = entry["node"]
        loc = entry["loc"]
        nid = node.get("norm_id")
        if nid is None or str(nid).strip() == "":
            items.append(
                {
                    "loc": loc,
                    "kind": entry["kind"],
                    "detail": "missing norm_id",
                    "status": "inject_only",
                }
            )
            warns.append(f"inject_only: {loc} missing norm_id")
            continue
        nid_s = str(nid).strip()
        if nid_s == "pending":
            owner = str(node.get("owner") or "").strip()
            exp = str(node.get("expires_on") or "").strip()
            row = {
                "loc": loc,
                "kind": entry["kind"],
                "norm_id": "pending",
                "owner": owner or None,
                "expires_on": exp or None,
                "status": "pending",
            }
            if not owner:
                row["detail"] = "pending missing owner"
                warns.append(f"inject pending: {loc} missing owner")
            if not exp:
                row["detail"] = (row.get("detail") or "") + " missing expires_on"
                warns.append(f"inject pending: {loc} missing expires_on")
            elif owner and exp:
                try:
                    exp_d = date.fromisoformat(exp)
                except ValueError:
                    warns.append(f"inject pending: {loc} bad expires_on={exp!r}")
                    row["detail"] = "bad expires_on"
                else:
                    if exp_d < today:
                        row["status"] = "pending_expired"
                        row["detail"] = f"expired {exp}"
                        warns.append(
                            f"inject pending expired: {loc} expires_on={exp} "
                            f"(promote to NORM-* or renew)"
                        )
            items.append(row)
            continue
        if not nid_s.startswith("NORM-"):
            items.append(
                {
                    "loc": loc,
                    "kind": entry["kind"],
                    "norm_id": nid_s,
                    "detail": "norm_id must be NORM-* or pending",
                    "status": "inject_only",
                }
            )
            warns.append(f"inject_only: {loc} bad norm_id={nid_s!r}")
            continue
        if nid_s not in index_ids:
            items.append(
                {
                    "loc": loc,
                    "kind": entry["kind"],
                    "norm_id": nid_s,
                    "detail": "norm_id not in norm_index",
                    "status": "inject_only",
                }
            )
            warns.append(f"inject_only: {loc} → {nid_s} not in norm_index")
            continue
        # aligned — not inject_only
    return items, warns


def write_inject_only_report(items: list[dict]) -> None:
    """落盘 inject_only 报表（含 pending 状态行）。

    Args:
        items: collect_inject_rows 产出的行。
    """
    if _yaml_mod is None:
        return
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    path = REPORT_DIR / "inject_only.yaml"
    payload = {
        "kind": "inject_only",
        "count": len(items),
        "items": items,
        "notes": (
            "P3：注入语料须挂 norm_id；pending 必填 owner+expires_on；"
            "禁止注入冒充 CI（SSOT 仍为 arch_guard_rules.yaml）"
        ),
    }
    with path.open("w", encoding="utf-8") as f:
        _yaml_mod.safe_dump(payload, f, allow_unicode=True, sort_keys=False)


def collect_warnings() -> list[str]:
    """收集全部漂移 WARNING 文案。"""
    warns: list[str] = []
    root = Path(__file__).resolve().parents[1]

    for label, path in (
        ("arch_guard_rules", RULES_PATH),
        ("norm_index", INDEX_PATH),
        ("arch_guard_norm_map", MAP_PATH),
        ("legacy baseline", BASELINE_PATH),
    ):
        if not path.exists():
            warns.append(f"missing {label}: {path.relative_to(root)}")

    if warns:
        return warns

    rule_ids = load_rule_ids()
    rule_set = set(rule_ids)
    mapping = load_map()
    baseline = load_baseline()
    rule_to_norm, norms, broken = load_index_mappings()
    index_ids = {str(n.get("id")) for n in norms if n.get("id")}

    for msg in _schema_issues(norms):
        warns.append(f"schema: {msg}")

    for b in broken:
        warns.append(
            f"{b.get('kind', 'broken')}: {b.get('norm_id')} {b.get('ref')} — {b.get('detail')}"
        )

    # map 全覆盖
    missing_in_map = sorted(rule_set - set(mapping))
    if missing_in_map:
        sample = ", ".join(missing_in_map[:8])
        more = f" (+{len(missing_in_map) - 8})" if len(missing_in_map) > 8 else ""
        warns.append(
            f"unmapped_guard: {len(missing_in_map)} rule_id(s) not in map: {sample}{more}"
        )

    extra_in_map = sorted(set(mapping) - rule_set)
    if extra_in_map:
        sample = ", ".join(extra_in_map[:8])
        warns.append(f"map has unknown rule_id(s): {sample}")

    legacy_in_map = {rid for rid, v in mapping.items() if v == "legacy_unmapped"}
    mapped_norms = {rid: v for rid, v in mapping.items() if v != "legacy_unmapped"}

    for rid, nid in mapped_norms.items():
        if not str(nid).startswith("NORM-"):
            warns.append(f"map[{rid}]={nid!r}: must be NORM-* or legacy_unmapped")
        elif nid not in index_ids:
            warns.append(f"map[{rid}]→{nid}: norm_id not in norm_index")

    # legacy 必须在 baseline；ratchet：map 新增 legacy 不得超出 baseline
    new_legacy = sorted(legacy_in_map - baseline)
    if new_legacy:
        sample = ", ".join(new_legacy[:8])
        more = f" (+{len(new_legacy) - 8})" if len(new_legacy) > 8 else ""
        warns.append(
            f"legacy ratchet: {len(new_legacy)} new legacy_unmapped not in baseline: "
            f"{sample}{more}"
        )

    # index 声明的 arch_guard 必须存在
    for rid, nid in rule_to_norm.items():
        if rid not in rule_set:
            warns.append(f"gap: {nid} guards arch_guard:{rid} but rule missing")
        mapped = mapping.get(rid)
        if mapped and mapped not in ("legacy_unmapped", nid):
            warns.append(
                f"map conflict: {rid} index→{nid} but map→{mapped}"
            )
        if mapped == "legacy_unmapped":
            warns.append(
                f"map conflict: {nid} claims arch_guard:{rid} but map is legacy_unmapped"
            )

    # evidence / script 路径（broken 已部分覆盖；补 index 外的 map-only）
    data = _load_yaml(INDEX_PATH)
    for n in data.get("norms") or []:
        for g in n.get("guards") or []:
            g = str(g)
            if g.startswith("script:"):
                rel = g.split(":", 1)[1]
                if not (root / rel).exists():
                    warns.append(f"broken_evidence: {n.get('id')} {g} missing")
        ev = n.get("evidence")
        if ev and str(ev).startswith("script:"):
            rel = str(ev).split(":", 1)[1]
            if not (root / rel).exists():
                warns.append(f"broken_evidence: {n.get('id')} {ev} missing")

    # P3 注入语料
    inject_items, inject_warns = collect_inject_rows(index_ids)
    write_inject_only_report(inject_items)
    warns.extend(inject_warns)

    return warns


def main() -> int:
    """跑漂移检查。

    Returns:
        0 无发现；1 有 WARNING（调用方决定是否升为 FAIL）。
    """
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--quiet",
        action="store_true",
        help="仅在有 WARNING 时打印",
    )
    args = ap.parse_args()

    warns = collect_warnings()
    if not warns:
        if not args.quiet:
            print(
                "norm_guard_drift: OK "
                "(map cover + schema + legacy ratchet + inject alignment)"
            )
        return 0

    print(f"norm_guard_drift: {len(warns)} WARNING(s)")
    for w in warns:
        print(f"  ⚠️  {w}")
    print(
        "  → fix norm_index / arch_guard_norm_map / baseline / boundary_rules; "
        "默认 STRICT（AIPLAT_NORM_GUARD_DRIFT_STRICT=0 降为 warn-only）"
    )
    return 1


if __name__ == "__main__":
    sys.exit(main())
