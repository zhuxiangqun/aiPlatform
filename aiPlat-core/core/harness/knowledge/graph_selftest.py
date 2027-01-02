"""A1 GOV：三图谱同步自检雏形。

只做可机读的机制探针（kill switch / EventBus 边界 / clear 不删库 /
status 四态 / workflow 定义态 / code_graph 扩根 / TTL）。结论须回代码与实测，
**不**宣称实现全景或业务可用。
"""

from __future__ import annotations

import logging
import os
from typing import Any, Dict, List

_log = logging.getLogger(__name__)

_STATUS_OK = frozenset({"enabled", "disabled", "deprecated", "unknown"})


def run_graph_selftest(*, deep: bool = False) -> Dict[str, Any]:
    """运行图谱同步 GOV 自检。

    Args:
        deep: True 时构建 capability_graph 并检查 workflow/status（较慢）。

    Returns:
        ``{ok, checks:[{id,status,detail}], summary}``；``status`` ∈ pass|fail|warn。
    """
    checks: List[Dict[str, str]] = []

    def _add(cid: str, status: str, detail: str) -> None:
        checks.append({"id": cid, "status": status, "detail": detail})

    # 1) kill switch
    try:
        from core.harness.knowledge.graph_sync import graph_sync_enabled

        enabled = graph_sync_enabled()
        raw = (os.getenv("AIPLAT_GRAPH_SYNC") or "1").strip()
        _add(
            "graph_sync_kill_switch",
            "pass",
            f"AIPLAT_GRAPH_SYNC={raw!r} → enabled={enabled}",
        )
    except Exception as e:
        _add("graph_sync_kill_switch", "fail", f"{type(e).__name__}: {e}")

    # 2) Resource EventBus ≠ observation EventBus（同名不同物）
    try:
        from core.harness.observability import events as res_mod
        from core.harness.observation import event_bus as obs_mod

        same_mod = res_mod.__name__ == obs_mod.__name__
        has_rm = hasattr(res_mod.EventType, "RESOURCE_MUTATED")
        if same_mod:
            _add("eventbus_boundary", "fail", "observability.events is observation.event_bus")
        elif not has_rm:
            _add("eventbus_boundary", "fail", "RESOURCE_MUTATED missing")
        else:
            _add(
                "eventbus_boundary",
                "pass",
                f"{res_mod.__name__} ≠ {obs_mod.__name__}; RESOURCE_MUTATED ok",
            )
    except Exception as e:
        _add("eventbus_boundary", "fail", f"{type(e).__name__}: {e}")

    # 3) clear_capability_cache 不删 SQLite
    try:
        from core.harness.knowledge import cap_graph_persist as persist
        from core.harness.knowledge.capability_graph import clear_capability_cache

        db = persist._db_path()
        existed = os.path.isfile(db)
        before = os.path.getsize(db) if existed else None
        clear_capability_cache()
        after_exists = os.path.isfile(db) if existed else True
        if existed and not after_exists:
            _add("clear_memory_only", "fail", f"deleted {db}")
        else:
            after = os.path.getsize(db) if os.path.isfile(db) else before
            _add(
                "clear_memory_only",
                "pass",
                f"db kept exists={after_exists} size_before={before} size_after={after}",
            )
    except Exception as e:
        _add("clear_memory_only", "fail", f"{type(e).__name__}: {e}")

    # 4) status 四态
    try:
        from core.harness.knowledge.capability_graph import normalize_capability_status

        samples = {
            "ready": "enabled",
            "unreachable": "disabled",
            "deprecated": "deprecated",
            "": "unknown",
        }
        bad = [
            f"{k}→{normalize_capability_status(k)}≠{v}"
            for k, v in samples.items()
            if normalize_capability_status(k) != v
        ]
        if bad:
            _add("status_taxonomy", "fail", "; ".join(bad))
        else:
            _add("status_taxonomy", "pass", "aliases collapse to four-state")
    except Exception as e:
        _add("status_taxonomy", "fail", f"{type(e).__name__}: {e}")

    # 5) code_graph default_roots 含 packages（CG-7）
    try:
        from core.harness.knowledge.code_graph import default_roots

        roots = default_roots()
        joined = " ".join(str(r) for r in roots)
        if "packages" in joined:
            _add("code_default_roots", "pass", f"n={len(roots)} includes packages")
        else:
            _add("code_default_roots", "fail", f"packages missing in {roots!r}")
    except Exception as e:
        _add("code_default_roots", "fail", f"{type(e).__name__}: {e}")

    # 5b) CG-8：离线路由快照可索引（enrich FE→BE api 边；不进图节点正文）
    try:
        from pathlib import Path

        from core.harness.knowledge.code_graph import (
            code_graph_route_snapshot_enabled,
            load_api_route_index_from_snapshot,
        )

        root = Path(__file__).resolve().parents[4]
        enabled = code_graph_route_snapshot_enabled()
        idx = load_api_route_index_from_snapshot(root)
        if not enabled:
            _add(
                "code_route_snapshot",
                "pass",
                "disabled via AIPLAT_CODE_GRAPH_ROUTE_SNAPSHOT=0",
            )
        elif len(idx) <= 0:
            _add("code_route_snapshot", "fail", "enabled but snapshot index empty")
        else:
            _add(
                "code_route_snapshot",
                "pass",
                f"enabled index_keys={len(idx)} (CG-8 offline enrich)",
            )
    except Exception as e:
        _add("code_route_snapshot", "fail", f"{type(e).__name__}: {e}")

    # 6) TTL 解析
    try:
        from core.harness.knowledge.graph_sync import graph_memory_ttl_seconds

        ttl = graph_memory_ttl_seconds()
        _add("graph_memory_ttl", "pass", f"ttl={ttl}")
    except Exception as e:
        _add("graph_memory_ttl", "fail", f"{type(e).__name__}: {e}")

    # 6b) A2 D4：API 路由契约快照存在（外挂；不进图节点；漂移由 scripts/api_routes_snapshot --check）
    try:
        from pathlib import Path

        snap = (
            Path(__file__).resolve().parents[4]
            / "docs"
            / "contracts"
            / "snapshots"
            / "api-routes.snapshot.json"
        )
        if not snap.is_file():
            _add("api_routes_snapshot", "fail", f"missing {snap}")
        else:
            import json

            meta = json.loads(snap.read_text(encoding="utf-8"))
            n = int(meta.get("route_count") or 0)
            if n <= 0:
                _add("api_routes_snapshot", "fail", "route_count<=0")
            else:
                _add(
                    "api_routes_snapshot",
                    "pass",
                    f"present route_count={n} (offline; not in graph)",
                )
    except Exception as e:
        _add("api_routes_snapshot", "fail", f"{type(e).__name__}: {e}")

    # 6b2) A2 D4：OpenAPI 路由骨架快照存在（外挂；不 app.openapi；漂移由 openapi_routes_snapshot --check）
    try:
        from pathlib import Path

        snap = (
            Path(__file__).resolve().parents[4]
            / "docs"
            / "contracts"
            / "snapshots"
            / "openapi-routes.snapshot.json"
        )
        if not snap.is_file():
            _add("openapi_routes_snapshot", "fail", f"missing {snap}")
        else:
            import json

            meta = json.loads(snap.read_text(encoding="utf-8"))
            n = int(meta.get("operation_count") or 0)
            paths = meta.get("paths") if isinstance(meta, dict) else None
            if n <= 0 or not isinstance(paths, dict) or not paths:
                _add("openapi_routes_snapshot", "fail", "operation_count<=0 or empty paths")
            else:
                _add(
                    "openapi_routes_snapshot",
                    "pass",
                    f"present operations={n} paths={len(paths)} (offline skeleton; not in graph)",
                )
    except Exception as e:
        _add("openapi_routes_snapshot", "fail", f"{type(e).__name__}: {e}")

    # 6b3) A2 D4：deploy-units 快照存在（外挂；漂移由 deploy_units_snapshot --check）
    try:
        from pathlib import Path

        snap = (
            Path(__file__).resolve().parents[4]
            / "docs"
            / "contracts"
            / "snapshots"
            / "deploy-units.snapshot.json"
        )
        if not snap.is_file():
            _add("deploy_units_snapshot", "fail", f"missing {snap}")
        else:
            import json

            meta = json.loads(snap.read_text(encoding="utf-8"))
            n = int(meta.get("service_count") or 0)
            rules = meta.get("path_rules") if isinstance(meta, dict) else None
            if n <= 0 or not isinstance(rules, list) or not rules:
                _add("deploy_units_snapshot", "fail", "service_count<=0 or empty path_rules")
            else:
                _add(
                    "deploy_units_snapshot",
                    "pass",
                    f"present services={n} path_rules={len(rules)} "
                    f"(offline compose; not in graph)",
                )
    except Exception as e:
        _add("deploy_units_snapshot", "fail", f"{type(e).__name__}: {e}")

    # 6b4) A2 D4：eval-cases 快照存在（外挂；漂移由 eval_cases_snapshot --check）
    try:
        from pathlib import Path

        snap = (
            Path(__file__).resolve().parents[4]
            / "docs"
            / "contracts"
            / "snapshots"
            / "eval-cases.snapshot.json"
        )
        if not snap.is_file():
            _add("eval_cases_snapshot", "fail", f"missing {snap}")
        else:
            import json

            meta = json.loads(snap.read_text(encoding="utf-8"))
            n = int(meta.get("pack_count") or 0)
            rules = meta.get("path_rules") if isinstance(meta, dict) else None
            if n <= 0 or not isinstance(rules, list) or not rules:
                _add("eval_cases_snapshot", "fail", "pack_count<=0 or empty path_rules")
            else:
                _add(
                    "eval_cases_snapshot",
                    "pass",
                    f"present packs={n} path_rules={len(rules)} "
                    f"(offline seeds; not in graph)",
                )
    except Exception as e:
        _add("eval_cases_snapshot", "fail", f"{type(e).__name__}: {e}")

    # 6b5) A2 D4：span-surfaces 快照存在（外挂；漂移由 span_surfaces_snapshot --check）
    try:
        from pathlib import Path

        snap = (
            Path(__file__).resolve().parents[4]
            / "docs"
            / "contracts"
            / "snapshots"
            / "span-surfaces.snapshot.json"
        )
        if not snap.is_file():
            _add("span_surfaces_snapshot", "fail", f"missing {snap}")
        else:
            import json

            meta = json.loads(snap.read_text(encoding="utf-8"))
            n = int(meta.get("surface_count") or 0)
            rules = meta.get("path_rules") if isinstance(meta, dict) else None
            if n <= 0 or not isinstance(rules, list) or not rules:
                _add(
                    "span_surfaces_snapshot",
                    "fail",
                    "surface_count<=0 or empty path_rules",
                )
            else:
                _add(
                    "span_surfaces_snapshot",
                    "pass",
                    f"present surfaces={n} path_rules={len(rules)} "
                    f"(offline TraceGate/OTEL; not in graph)",
                )
    except Exception as e:
        _add("span_surfaces_snapshot", "fail", f"{type(e).__name__}: {e}")

    # 6c) A2 D3/CAP-5：能力主数据 YAML 存在（外挂；不进图；漂移由 capabilities_master --check）
    try:
        from pathlib import Path

        root = Path(__file__).resolve().parents[4]
        master = root / "docs" / "capabilities" / "capabilities.yaml"
        join = root / "docs" / "capabilities" / "join_map.coverage.json"
        if not master.is_file():
            _add("capabilities_master", "fail", f"missing {master}")
        elif not join.is_file():
            _add("capabilities_master", "fail", f"missing {join}")
        else:
            import json

            try:
                import yaml as _yaml  # type: ignore

                meta = _yaml.safe_load(master.read_text(encoding="utf-8"))
            except Exception:
                meta = json.loads(master.read_text(encoding="utf-8"))
            n = int((meta or {}).get("capability_count") or 0)
            join_meta = json.loads(join.read_text(encoding="utf-8"))
            jver = int((join_meta or {}).get("join_map_version") or 0)
            route_hits = int((join_meta or {}).get("with_route_line_match") or 0)
            cap_hits = int((join_meta or {}).get("with_cap_graph_node_match") or 0)
            deploy_hits = int((join_meta or {}).get("with_deploy_unit_match") or 0)
            eval_hits = int((join_meta or {}).get("with_eval_case_match") or 0)
            span_hits = int((join_meta or {}).get("with_span_match") or 0)
            if n <= 0:
                _add("capabilities_master", "fail", "capability_count<=0")
            elif jver < 5:
                _add("capabilities_master", "fail", f"join_map_version={jver} (<5)")
            elif route_hits <= 0:
                _add(
                    "capabilities_master",
                    "fail",
                    "with_route_line_match<=0 (join_map v5 expected)",
                )
            elif cap_hits <= 0:
                _add(
                    "capabilities_master",
                    "fail",
                    "with_cap_graph_node_match<=0 (join_map v5 expected)",
                )
            elif deploy_hits <= 0:
                _add(
                    "capabilities_master",
                    "fail",
                    "with_deploy_unit_match<=0 (join_map v5 expected)",
                )
            elif eval_hits <= 0:
                _add(
                    "capabilities_master",
                    "fail",
                    "with_eval_case_match<=0 (join_map v5 expected)",
                )
            elif span_hits <= 0:
                _add(
                    "capabilities_master",
                    "fail",
                    "with_span_match<=0 (join_map v5 expected)",
                )
            else:
                _add(
                    "capabilities_master",
                    "pass",
                    f"present capability_count={n} join_v{jver} "
                    f"route_line={route_hits} cap_graph={cap_hits} "
                    f"deploy={deploy_hits} eval={eval_hits} span={span_hits} "
                    f"(offline; not in graph)",
                )
    except Exception as e:
        _add("capabilities_master", "fail", f"{type(e).__name__}: {e}")

    # 7) deep：workflow 定义态 + status 收敛抽样
    if deep:
        try:
            from core.harness.knowledge.capability_graph import (
                _expected_workflow_def_ids,
                build_capability_graph,
                normalize_capability_status,
            )

            expected = _expected_workflow_def_ids()
            if expected is None:
                _add("workflow_defs", "warn", "expected workflow enum failed (None)")
            else:
                result = build_capability_graph()
                wf_ids = {
                    nid
                    for nid in result.nodes
                    if str(nid).startswith("workflow:team:") or str(nid).startswith("workflow:tpl:")
                }
                missing = set(expected) - set(result.nodes.keys())
                if expected and missing:
                    _add(
                        "workflow_defs",
                        "fail",
                        f"missing {len(missing)}/{len(expected)} def nodes",
                    )
                elif expected:
                    _add(
                        "workflow_defs",
                        "pass",
                        f"def_nodes={len(wf_ids)} expected={len(expected)}",
                    )
                else:
                    _add("workflow_defs", "warn", "no team/template defs on disk")

                bad_status = []
                for nid, n in result.nodes.items():
                    if "status" not in n:
                        continue
                    s = normalize_capability_status(n.get("status"))
                    if s not in _STATUS_OK:
                        bad_status.append(f"{nid}:{n.get('status')!r}")
                    if len(bad_status) >= 5:
                        break
                if bad_status:
                    _add("status_on_graph", "fail", "; ".join(bad_status))
                else:
                    _add("status_on_graph", "pass", "sampled statuses canonical")
        except Exception as e:
            _log.debug("graph_selftest deep failed", exc_info=True)
            _add("workflow_defs", "fail", f"{type(e).__name__}: {e}")

    fails = sum(1 for c in checks if c["status"] == "fail")
    warns = sum(1 for c in checks if c["status"] == "warn")
    ok = fails == 0
    return {
        "ok": ok,
        "checks": checks,
        "summary": f"ok={ok} fail={fails} warn={warns} n={len(checks)} deep={deep}",
    }
