#!/usr/bin/env python3
"""P0 只读报表：规范↔守卫映射覆盖、缺口、孤儿、断证据。

非目标：不删守卫、不阻塞 CI、不新增业务 grep。
用法：python3 scripts/report_norm_guard_p0.py [--write-map]

Args:
    --write-map: 根据 norm_index 与 arch_guard_rules 生成/覆盖
        scripts/arch_guard_norm_map.yaml 与 legacy baseline（全覆盖）。
"""

from __future__ import annotations

import argparse
import re
import sys
from collections import defaultdict
from pathlib import Path

try:
    import yaml
except ImportError:  # pragma: no cover
    print("ERROR: PyYAML required", file=sys.stderr)
    sys.exit(2)

ROOT = Path(__file__).resolve().parents[1]
RULES_PATH = ROOT / "aiPlat-core/core/management/arch_guard_rules.yaml"
INDEX_PATH = ROOT / "scripts/norm_index.yaml"
MAP_PATH = ROOT / "scripts/arch_guard_norm_map.yaml"
BASELINE_PATH = ROOT / "scripts/baselines/arch_guard_legacy_unmapped.txt"
RULE_IDS_PATH = ROOT / "scripts/baselines/arch_guard_rule_ids.txt"
REPORT_DIR = ROOT / "scripts/baselines/norm_guard_p0"


def _load_yaml(path: Path) -> dict:
    with path.open(encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def load_rule_ids() -> list[str]:
    """从 arch_guard_rules.yaml 提取全部稳定 rule_id。"""
    data = _load_yaml(RULES_PATH)
    rules = data.get("rules") or data.get("arch_guard_rules") or []
    if not rules and isinstance(data, dict):
        # 顶层即为列表容器
        for v in data.values():
            if isinstance(v, list) and v and isinstance(v[0], dict) and "id" in v[0]:
                rules = v
                break
    ids = [str(r["id"]).strip() for r in rules if isinstance(r, dict) and r.get("id")]
    # 去重保序
    seen: set[str] = set()
    out: list[str] = []
    for i in ids:
        if i not in seen:
            seen.add(i)
            out.append(i)
    return sorted(out)


def load_index_mappings() -> tuple[dict[str, str], list[dict], list[dict]]:
    """从 norm_index 提取 rule_id→norm_id、条款列表、broken 候选。

    Returns:
        rule_to_norm, norms, broken_evidence_rows
    """
    data = _load_yaml(INDEX_PATH)
    norms = data.get("norms") or []
    rule_to_norm: dict[str, str] = {}
    broken: list[dict] = []
    for n in norms:
        nid = n.get("id")
        enforce = n.get("enforce")
        if enforce == "guard":
            for g in n.get("guards") or []:
                g = str(g)
                if g.startswith("arch_guard:"):
                    rid = g.split(":", 1)[1]
                    rule_to_norm[rid] = nid
                elif g.startswith("script:"):
                    rel = g.split(":", 1)[1]
                    if not (ROOT / rel).exists():
                        broken.append(
                            {
                                "kind": "broken_evidence",
                                "norm_id": nid,
                                "ref": g,
                                "detail": "script path missing",
                            }
                        )
                else:
                    broken.append(
                        {
                            "kind": "broken_evidence",
                            "norm_id": nid,
                            "ref": g,
                            "detail": "unknown guard ref scheme",
                        }
                    )
        elif enforce == "evidence":
            ev = n.get("evidence")
            if not ev:
                broken.append(
                    {
                        "kind": "broken_evidence",
                        "norm_id": nid,
                        "ref": "",
                        "detail": "missing evidence field",
                    }
                )
            else:
                ev_s = str(ev)
                if ev_s.startswith("script:"):
                    rel = ev_s.split(":", 1)[1]
                    if not (ROOT / rel).exists():
                        broken.append(
                            {
                                "kind": "broken_evidence",
                                "norm_id": nid,
                                "ref": ev_s,
                                "detail": "evidence script missing",
                            }
                        )
                elif not ev_s.startswith("cmd:"):
                    broken.append(
                        {
                            "kind": "broken_evidence",
                            "norm_id": nid,
                            "ref": ev_s,
                            "detail": "evidence must be script: or cmd:",
                        }
                    )
        elif enforce == "none":
            if not n.get("owner") or not (n.get("review_cycle") or n.get("review_by")):
                broken.append(
                    {
                        "kind": "broken_evidence",
                        "norm_id": nid,
                        "ref": "enforce=none",
                        "detail": "missing owner or review_cycle/review_by",
                    }
                )
        elif enforce == "agent_checklist":
            if not n.get("agent_checks"):
                broken.append(
                    {
                        "kind": "broken_evidence",
                        "norm_id": nid,
                        "ref": "enforce=agent_checklist",
                        "detail": "missing agent_checks",
                    }
                )
        # gap: enforce=guard but empty guards
        if enforce == "guard" and not (n.get("guards") or []):
            broken.append(
                {
                    "kind": "gap",
                    "norm_id": nid,
                    "ref": "",
                    "detail": "enforce=guard but guards empty",
                }
            )
    return rule_to_norm, norms, broken


def write_map_and_baseline(rule_ids: list[str], rule_to_norm: dict[str, str]) -> dict[str, str]:
    """写全覆盖 map：已映射 norm_id，其余 legacy_unmapped。

    Args:
        rule_ids: arch_guard 全部稳定 rule_id。
        rule_to_norm: 从 norm_index 抽出的 rule→norm 映射。
    """
    mapping: dict[str, str] = {}
    legacy: list[str] = []
    for rid in rule_ids:
        if rid in rule_to_norm:
            mapping[rid] = rule_to_norm[rid]
        else:
            mapping[rid] = "legacy_unmapped"
            legacy.append(rid)

    MAP_PATH.parent.mkdir(parents=True, exist_ok=True)
    BASELINE_PATH.parent.mkdir(parents=True, exist_ok=True)
    RULE_IDS_PATH.parent.mkdir(parents=True, exist_ok=True)

    doc = {
        "version": 1,
        "updated": "2026-12-29",
        "notes": (
            "全覆盖旁路 map：每个 arch_guard rule_id → norm_id | legacy_unmapped。"
            "主键为 rule_id，禁止用 §NN 作主键。P0 不删孤儿。"
        ),
        "map": mapping,
    }
    with MAP_PATH.open("w", encoding="utf-8") as f:
        yaml.safe_dump(doc, f, allow_unicode=True, sort_keys=False, default_flow_style=False)

    BASELINE_PATH.write_text("\n".join(legacy) + ("\n" if legacy else ""), encoding="utf-8")
    RULE_IDS_PATH.write_text("\n".join(rule_ids) + ("\n" if rule_ids else ""), encoding="utf-8")
    return mapping


def load_map() -> dict[str, str]:
    """读取 arch_guard_norm_map.yaml 的 map 段。"""
    data = _load_yaml(MAP_PATH)
    m = data.get("map") or {}
    return {str(k): str(v) for k, v in m.items()}


def load_baseline() -> set[str]:
    """读取 legacy_unmapped baseline 集合。"""
    if not BASELINE_PATH.exists():
        return set()
    return {ln.strip() for ln in BASELINE_PATH.read_text(encoding="utf-8").splitlines() if ln.strip()}


def classify(
    rule_ids: list[str],
    mapping: dict[str, str],
    rule_to_norm: dict[str, str],
    norms: list[dict],
    broken: list[dict],
) -> dict[str, list[dict]]:
    """产出四类+覆盖报表行。

    Args:
        rule_ids: 全部 arch_guard rule_id。
        mapping: rule_id → norm_id|legacy_unmapped。
        rule_to_norm: index 声明的 rule→norm。
        norms: norm_index 条款列表。
        broken: load_index_mappings 的 broken 行。
    """
    baseline = load_baseline()
    rows: dict[str, list[dict]] = defaultdict(list)

    # unmapped_guard: rules not in map keys
    map_keys = set(mapping)
    for rid in rule_ids:
        if rid not in map_keys:
            rows["unmapped_guard"].append(
                {"rule_id": rid, "detail": "in arch_guard_rules but missing from map"}
            )

    # orphan_guard: legacy_unmapped (in map)
    for rid, val in mapping.items():
        if val == "legacy_unmapped":
            in_bl = rid in baseline
            rows["orphan_guard"].append(
                {
                    "rule_id": rid,
                    "detail": "legacy_unmapped" + ("" if in_bl else " NOT_IN_BASELINE"),
                    "in_baseline": in_bl,
                }
            )
        elif val.startswith("NORM-"):
            # mapped but rule vanished?
            if rid not in rule_ids:
                rows["broken_evidence"].append(
                    {
                        "rule_id": rid,
                        "norm_id": val,
                        "detail": "map points to missing rule_id",
                    }
                )
        else:
            rows["broken_evidence"].append(
                {
                    "rule_id": rid,
                    "norm_id": val,
                    "detail": "map value must be NORM-* or legacy_unmapped",
                }
            )

    # gap: norm claims arch_guard that doesn't exist
    for rid, nid in rule_to_norm.items():
        if rid not in rule_ids:
            rows["gap"].append(
                {
                    "norm_id": nid,
                    "rule_id": rid,
                    "detail": "norm guards arch_guard id not in rules yaml",
                }
            )
        # also: enforce=guard norms that only have checklist elsewhere — already handled

    # norms with enforce=guard whose every arch_guard is ok but process norms wanting guard — skip

    # agent_checklist-only MODEL gap is intentional — surface as note not gap
    for n in norms:
        if n.get("enforce") == "guard" and not n.get("guards"):
            rows["gap"].append(
                {"norm_id": n.get("id"), "detail": "enforce=guard empty guards"}
            )

    for b in broken:
        rows[b.get("kind", "broken_evidence")].append(b)

    # P3 inject_only：委托 drift 逻辑（含 pending）
    try:
        from check_norm_guard_drift import collect_inject_rows  # noqa: WPS433

        index_ids = {str(n.get("id")) for n in norms if n.get("id")}
        inject_items, _ = collect_inject_rows(index_ids)
        rows["inject_only"] = list(inject_items)
    except Exception:  # noqa: BLE001
        rows.setdefault("inject_only", [])

    # 保证四类报表键存在（空亦落盘）
    for k in ("gap", "orphan_guard", "unmapped_guard", "broken_evidence", "inject_only"):
        rows.setdefault(k, [])

    # coverage summary row
    mapped_n = sum(1 for v in mapping.values() if v != "legacy_unmapped")
    rows["coverage"] = [
        {
            "rule_count": len(rule_ids),
            "map_keys": len(mapping),
            "unmapped_count": len(rows["unmapped_guard"]),
            "mapped_to_norm": mapped_n,
            "legacy_unmapped": sum(1 for v in mapping.values() if v == "legacy_unmapped"),
            "set_diff_rules_minus_map": len(set(rule_ids) - set(mapping)),
        }
    ]
    return rows


def write_reports(rows: dict[str, list[dict]]) -> None:
    """落盘报表。

    Args:
        rows: classify 产出的 kind→items。
    """
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    for kind, items in rows.items():
        path = REPORT_DIR / f"{kind}.yaml"
        payload: dict = {"kind": kind, "count": len(items), "items": items}
        if kind == "inject_only":
            payload["notes"] = (
                "P3：缺 norm_id / 坏 id / pending（含过期）；"
                "pending 须 owner+expires_on；注入≠CI"
            )
        with path.open("w", encoding="utf-8") as f:
            yaml.safe_dump(
                payload,
                f,
                allow_unicode=True,
                sort_keys=False,
            )


def print_summary(rows: dict[str, list[dict]], norms: list[dict]) -> int:
    """打印 P0 报表摘要与 MODEL 抽样验收；返回非 0 表示覆盖失败。

    Args:
        rows: classify 产出。
        norms: norm_index 条款。
    """
    cov = (rows.get("coverage") or [{}])[0]
    print("=== norm_guard P0 report ===")
    print(f"norms: {len(norms)}")
    print(
        f"rules: {cov.get('rule_count')}  map_keys: {cov.get('map_keys')}  "
        f"mapped: {cov.get('mapped_to_norm')}  legacy: {cov.get('legacy_unmapped')}  "
        f"unmapped: {cov.get('unmapped_count')}  "
        f"diff(rules-map): {cov.get('set_diff_rules_minus_map')}"
    )
    for k in ("gap", "orphan_guard", "unmapped_guard", "broken_evidence", "inject_only"):
        print(f"  {k}: {len(rows.get(k) or [])}")
    # MODEL sample
    model = [n for n in norms if str(n.get("id", "")).startswith("NORM-MODEL-")]
    print("--- MODEL sample ---")
    for n in model:
        print(
            f"  {n['id']}: enforce={n.get('enforce')} "
            f"guards={n.get('guards') or '-'} "
            f"checks={len(n.get('agent_checks') or [])}"
        )
    # fail if coverage diff non-zero or broken schema bits
    rc = 0
    if cov.get("set_diff_rules_minus_map"):
        print("FAIL: map not full-cover (rules - map != ∅)")
        rc = 1
    if any(
        b.get("detail", "").startswith("missing")
        for b in (rows.get("broken_evidence") or [])
    ):
        print("FAIL: schema broken_evidence present")
        rc = 1
    # purpose fork grep must not appear as new guard in index
    blob = INDEX_PATH.read_text(encoding="utf-8")
    if re.search(r"purpose_profiles|factory_codegen", blob) and "arch_guard:" in blob:
        # only fail if we added a dedicated purpose-fork arch_guard rule id
        if re.search(r"arch_guard:.*purpose", blob, re.I):
            print("FAIL: MODEL sample introduced purpose-fork arch_guard")
            rc = 1
    if rc == 0:
        print("OK: P0 coverage + MODEL sample checks passed")
    print(f"reports → {REPORT_DIR}")
    return rc


def main() -> int:
    """CLI：可选写 map/baseline，再落盘报表并打印摘要。"""
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--write-map",
        action="store_true",
        help="Generate arch_guard_norm_map.yaml + legacy baseline (full cover)",
    )
    args = ap.parse_args()

    if not RULES_PATH.exists():
        print(f"ERROR: missing {RULES_PATH}", file=sys.stderr)
        return 2
    if not INDEX_PATH.exists():
        print(f"ERROR: missing {INDEX_PATH}", file=sys.stderr)
        return 2

    rule_ids = load_rule_ids()
    rule_to_norm, norms, broken = load_index_mappings()

    if args.write_map or not MAP_PATH.exists():
        mapping = write_map_and_baseline(rule_ids, rule_to_norm)
        print(f"wrote {MAP_PATH} ({len(mapping)} keys)")
        print(f"wrote {BASELINE_PATH}")
        print(f"wrote {RULE_IDS_PATH}")
    else:
        mapping = load_map()

    rows = classify(rule_ids, mapping, rule_to_norm, norms, broken)
    write_reports(rows)
    return print_summary(rows, norms)


if __name__ == "__main__":
    sys.exit(main())
