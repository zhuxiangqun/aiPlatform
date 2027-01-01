"""统一资产准入（admit）：薄封装 ``asset_compat``，不另起 tier 真源。

职责：产出 Receipt / BatchReceipt；deploy 两档硬门；一键晋升工作区（P4）；
边界规则读侧；P1b：BOM 驱动 Tool/MCP draft；P3：Team（AssetKind=team /
产品名 Workflow）落 ``apps/{app}/teams``，绑本 app Agent，禁
``~/.aiplat/workflows`` 新根。
非目标：不替换 COMPAT tier 计算；sanitize 合同模板启发式由 factory_artifact_sanitize 保留（存在性已 P1-retire）。
"""
from __future__ import annotations

import json
import logging
import re
import uuid
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

logger = logging.getLogger(__name__)

FAIL_BATCH_RECEIPT_MISSING = "batch_receipt_missing"
FAIL_AGENT_BLOCKED = "agent_blocked"
FAIL_AGENT_NOT_FULL_OK = "agent_not_full_ok"
FAIL_PLATFORM_CLAIM_UNRESOLVED = "platform_claim_unresolved"
FAIL_SCHEMA = "schema_fail"
FAIL_BOM_MISMATCH = "bom_product_mismatch"
FAIL_BOUNDARY = "boundary_kind_mismatch"
FAIL_BOM_MULTI_AGENT = "bom_multi_agent_without_contract"
FAIL_TEAM_AGENT = "team_agent_unbound"
FAIL_TEAM_AGENT_UNBOUND = FAIL_TEAM_AGENT  # 兼容别名

GATE_CHAT_PREVIEW = "chat_preview"
GATE_FULL = "full"

# 与 UI AssetKind / AssetBoundaryHint 对齐（验收 #6）
ASSET_KINDS = frozenset({"agent", "skill", "tool", "mcp", "team"})
# 工厂 Team 落点：apps/{app}/teams/*.yaml —— 禁止写 ~/.aiplat/workflows
TEAM_APP_RELPATH = "teams"
TEAM_APP_REL_PREFIX = "teams/"
_KIND_ALIASES = {
    "workflow": "team",
    "workflows": "team",
    "pipeline_team": "team",
}

_AGENT_RESOLVED = frozenset(
    {"persona_ready", "bound_ready", "needs_binding"}
)


def normalize_asset_kind(kind: str) -> str:
    """将 BOM/产物 kind 归一到 AssetKind（``workflow`` → ``team``）。

    Args:
        kind: 原始 kind。
    """
    k = str(kind or "").strip().lower()
    return _KIND_ALIASES.get(k, k)


def _new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


def _compat_resolved(kind: str, tier: str) -> bool:
    """派生 compat_resolved（Agent 含 needs_binding）。

    Args:
        kind: 资产 kind。
        tier: COMPAT tier。
    """
    t = str(tier or "").strip()
    if not t or t == "blocked":
        return False
    if kind == "agent":
        return t in _AGENT_RESOLVED
    return True


def _receipt_from_compat(
    *,
    kind: str,
    name: str,
    scope: str,
    compat: Mapping[str, Any],
    lifecycle: str = "draft",
    resolved_as: Optional[str] = None,
    binding: str = "none",
    fail_code: Optional[str] = None,
) -> Dict[str, Any]:
    tier = str(compat.get("tier") or "")
    schedulable = bool(compat.get("schedulable"))
    chat_ok = compat.get("chat_ok")
    full_ok = compat.get("full_ok")
    if kind == "agent":
        if chat_ok is None:
            chat_ok = schedulable
        if full_ok is None:
            full_ok = bool(compat.get("full_ok", False))
    issues = compat.get("issues") if isinstance(compat.get("issues"), list) else []
    out: Dict[str, Any] = {
        "receipt_id": _new_id("rcpt"),
        "kind": kind,
        "name": name,
        "scope": scope,
        "lifecycle": lifecycle,
        "mapped_tier": tier,
        "schedulable": schedulable,
        "compat_resolved": _compat_resolved(kind, tier),
        "resolved_as": resolved_as,
        "binding": binding,
        "issues": list(issues),
        "fail_code": fail_code,
    }
    if kind == "agent":
        out["chat_ok"] = bool(chat_ok)
        out["full_ok"] = bool(full_ok)
        if tier == "blocked":
            out["fail_code"] = out["fail_code"] or FAIL_AGENT_BLOCKED
    return out


def admit_capability_asset(
    kind: str,
    name: str,
    *,
    path: Optional[str | Path] = None,
    files: Optional[Mapping[str, Any]] = None,
    scope: str = "workspace",
    app_name: Optional[str] = None,
    lifecycle: str = "draft",
) -> Dict[str, Any]:
    """对单资产跑 compat 并产出 admit Receipt。

    Args:
        kind: agent|skill|tool|mcp|team。
        name: 资产名。
        path: 资产目录或 tool ``.py`` 路径；缺省时按 name+scope 解析。
        files: 预留（P0 未用）。
        scope: app|workspace。
        app_name: scope=app 时的 app 名。
        lifecycle: 薄审批标签，默认 draft。

    Returns:
        Receipt 字典。
    """
    del files  # P0 unused
    k = normalize_asset_kind(kind)
    n = str(name or "").strip()
    sc = str(scope or "workspace").strip().lower()
    if sc not in {"app", "workspace"}:
        sc = "workspace"
    app = str(app_name or "").strip() or None
    if sc == "app" and not app:
        return {
            "receipt_id": _new_id("rcpt"),
            "kind": k,
            "name": n,
            "scope": sc,
            "lifecycle": lifecycle,
            "mapped_tier": "blocked",
            "schedulable": False,
            "compat_resolved": False,
            "resolved_as": None,
            "binding": "none",
            "issues": [{"code": "app_name_required", "severity": "error", "message": "scope=app requires app_name"}],
            "fail_code": FAIL_SCHEMA,
        }

    from core.harness.maintenance import asset_compat as ac

    root: Optional[Path] = Path(path) if path else None
    resolved_as: Optional[str] = None
    binding = "none"

    try:
        if k == "skill":
            if root is None:
                root = ac.resolve_skill_dir(n, app_name=app if sc == "app" else None)
            if root is None:
                return _missing_path_receipt(k, n, sc, lifecycle)
            # Path0 probe
            if getattr(ac, "_skill_in_path0_handlers", lambda _x: False)(n):
                resolved_as = n
                binding = "path0"
            compat = ac.compute_skill_compat(root)
            rcpt = _receipt_from_compat(
                kind=k, name=n, scope=sc, compat=compat,
                lifecycle=lifecycle, resolved_as=resolved_as, binding=binding,
            )
            return _attach_schema_ok(rcpt, "skill", root)
        if k == "agent":
            if root is None:
                root = _resolve_agent_dir(n, app if sc == "app" else None)
            if root is None:
                return _missing_path_receipt(k, n, sc, lifecycle)
            compat = ac.compute_agent_compat(root)
            rcpt = _receipt_from_compat(
                kind=k, name=n, scope=sc, compat=compat, lifecycle=lifecycle,
            )
            return _attach_schema_ok(rcpt, "agent", root)
        if k == "tool":
            if root is None:
                root = ac.resolve_tool_py_path(n, app_name=app if sc == "app" else None)
            if root is None:
                # draft-only under app
                return _missing_path_receipt(k, n, sc, lifecycle)
            compat = ac.compute_tool_compat(root)
            return _receipt_from_compat(
                kind=k, name=n, scope=sc, compat=compat, lifecycle=lifecycle,
            )
        if k == "mcp":
            if root is None:
                root = ac.resolve_mcp_dir(n) if hasattr(ac, "resolve_mcp_dir") else None
                if root is None and app and sc == "app":
                    from core.utils.paths import get_aiplat_data_dir

                    for base in (
                        Path(get_aiplat_data_dir("apps")) / app / "mcps" / n,
                        Path(get_aiplat_data_dir("apps")) / app / "current" / "mcps" / n,
                    ):
                        if base.is_dir():
                            root = base
                            break
            if root is None:
                return _missing_path_receipt(k, n, sc, lifecycle)
            compat = ac.compute_mcp_compat(root)
            return _receipt_from_compat(
                kind=k, name=n, scope=sc, compat=compat, lifecycle=lifecycle,
            )
        if k == "team":
            return admit_team_asset(
                n, path=root, scope=sc, app_name=app, lifecycle=lifecycle,
            )
    except Exception as exc:
        logger.warning("admit_capability_asset failed kind=%s name=%s: %s", k, n, exc, exc_info=True)
        return {
            "receipt_id": _new_id("rcpt"),
            "kind": k,
            "name": n,
            "scope": sc,
            "lifecycle": lifecycle,
            "mapped_tier": "blocked",
            "schedulable": False,
            "compat_resolved": False,
            "resolved_as": None,
            "binding": "none",
            "issues": [{"code": "admit_exception", "severity": "error", "message": str(exc)}],
            "fail_code": FAIL_SCHEMA,
        }

    return {
        "receipt_id": _new_id("rcpt"),
        "kind": k,
        "name": n,
        "scope": sc,
        "lifecycle": lifecycle,
        "mapped_tier": "blocked",
        "schedulable": False,
        "compat_resolved": False,
        "resolved_as": None,
        "binding": "none",
        "issues": [{"code": "unknown_kind", "severity": "error", "message": f"unknown kind {k}"}],
        "fail_code": FAIL_SCHEMA,
    }


def _missing_path_receipt(kind: str, name: str, scope: str, lifecycle: str) -> Dict[str, Any]:
    return {
        "receipt_id": _new_id("rcpt"),
        "kind": kind,
        "name": name,
        "scope": scope,
        "lifecycle": lifecycle,
        "mapped_tier": "blocked",
        "schedulable": False,
        "compat_resolved": False,
        "resolved_as": None,
        "binding": "none",
        "issues": [{"code": "path_missing", "severity": "error", "message": f"{kind} path not found: {name}"}],
        "fail_code": FAIL_SCHEMA,
    }


def _attach_schema_ok(receipt: Dict[str, Any], kind: str, root: Path) -> Dict[str, Any]:
    """P2：admit 接入与 create/conformance 同一 schema_ok。

    Args:
        receipt: 已有 compat 回执。
        kind: skill|agent。
        root: 资产目录。
    """
    try:
        from core.harness.maintenance.asset_schema import schema_ok

        report = schema_ok(kind, path=root)
        receipt["schema_ok"] = bool(report.get("schema_ok"))
        if not report.get("ok"):
            receipt["fail_code"] = receipt.get("fail_code") or FAIL_SCHEMA
            issues = list(receipt.get("issues") or [])
            for v in (report.get("violations") or [])[:8]:
                issues.append({
                    "code": FAIL_SCHEMA,
                    "severity": "error",
                    "message": str(v),
                })
            receipt["issues"] = issues
            receipt["schema_violations"] = list(report.get("violations") or [])[:20]
    except Exception:
        logger.debug("schema_ok attach skipped kind=%s", kind, exc_info=True)
        receipt.setdefault("schema_ok", None)
    return receipt


def _resolve_agent_dir(agent_id: str, app_name: Optional[str]) -> Optional[Path]:
    aid = str(agent_id or "").strip()
    if not aid:
        return None
    from core.utils.paths import get_aiplat_data_dir, get_aiplat_home

    candidates: List[Path] = []
    if app_name:
        base = Path(get_aiplat_data_dir("apps")) / app_name
        candidates.extend([
            base / "agents" / aid,
            base / "current" / "agents" / aid,
        ])
    candidates.append(Path(get_aiplat_home()) / "agents" / aid)
    try:
        candidates.append(Path(get_aiplat_data_dir("agents")) / aid)
    except Exception:
        logger.debug("agents data_dir resolve skipped", exc_info=True)
    for c in candidates:
        if (c / "AGENT.md").is_file():
            return c
    return None


def scan_app_assets(app_root: Path | str) -> List[Dict[str, str]]:
    """扫描 app 目录下的 agent/skill/tool/mcp/team 条目。

    Args:
        app_root: ``apps/{app}`` 或 ``apps/{app}/current``。
    """
    root = Path(app_root)
    items: List[Dict[str, str]] = []
    if not root.is_dir():
        return items
    for agents in (root / "agents", root):
        if not agents.is_dir():
            continue
        for p in agents.rglob("AGENT.md"):
            items.append({"kind": "agent", "name": p.parent.name, "path": str(p.parent)})
    for skills in (root / "skills",):
        if not skills.is_dir():
            continue
        for p in skills.rglob("SKILL.md"):
            items.append({"kind": "skill", "name": p.parent.name, "path": str(p.parent)})
    for tools in (root / "tools",):
        if not tools.is_dir():
            continue
        for p in tools.glob("*.py"):
            items.append({"kind": "tool", "name": p.stem, "path": str(p)})
        for p in tools.glob("*.py.draft"):
            stem = p.name[: -len(".py.draft")]
            items.append({"kind": "tool", "name": stem, "path": str(p.parent / f"{stem}.py")})
    for mcps in (root / "mcps",):
        if not mcps.is_dir():
            continue
        for d in mcps.iterdir():
            if d.is_dir():
                items.append({"kind": "mcp", "name": d.name, "path": str(d)})
    for teams in (root / TEAM_APP_RELPATH,):
        if not teams.is_dir():
            continue
        for p in teams.glob("*.yaml"):
            items.append({"kind": "team", "name": p.stem, "path": str(p)})
        for p in teams.glob("*.yml"):
            items.append({"kind": "team", "name": p.stem, "path": str(p)})
    # dedup by kind+name
    seen: set[str] = set()
    out: List[Dict[str, str]] = []
    for it in items:
        key = f"{it['kind']}:{it['name']}"
        if key in seen:
            continue
        seen.add(key)
        out.append(it)
    return out


def admit_team_asset(
    name: str,
    *,
    path: Optional[str | Path] = None,
    scope: str = "app",
    app_name: Optional[str] = None,
    lifecycle: str = "draft",
    known_agent_ids: Optional[Sequence[str]] = None,
    body: Optional[str] = None,
) -> Dict[str, Any]:
    """Team 薄回执：校验 stages 绑本 app Agent；不写 workflows 根。

    Args:
        name: team id。
        path: ``teams/{name}.yaml`` 路径。
        scope: app|workspace。
        app_name: 工厂 app。
        lifecycle: 薄审批标签。
        known_agent_ids: 本轮/本 app 已知 Agent id；缺省则从 path 旁 agents 扫。
        body: 可选 YAML 正文（FILE 块尚未落盘时）。
    """
    n = str(name or "").strip()
    sc = str(scope or "app").strip().lower()
    app = str(app_name or "").strip() or None
    issues: List[Dict[str, Any]] = []
    agent_ids: List[str] = []
    root = Path(path) if path else None
    team_body = str(body or "")
    if root is not None and str(root).replace("\\", "/") and "/workflows/" in str(root).replace("\\", "/"):
        return {
            "receipt_id": _new_id("rcpt"),
            "kind": "team",
            "name": n,
            "scope": sc,
            "lifecycle": lifecycle,
            "mapped_tier": "blocked",
            "schedulable": False,
            "compat_resolved": False,
            "resolved_as": None,
            "binding": "none",
            "issues": [{
                "code": FAIL_SCHEMA,
                "severity": "error",
                "message": "team must not use ~/.aiplat/workflows; use apps/{app}/teams",
            }],
            "fail_code": FAIL_SCHEMA,
            "schema_ok": False,
        }
    if not team_body and root is not None and root.is_file():
        try:
            team_body = root.read_text(encoding="utf-8")
        except OSError as e:
            issues.append({"code": "team_unreadable", "severity": "error", "message": str(e)})
    if not team_body and root is None and app:
        try:
            from core.utils.paths import get_aiplat_data_dir

            for base in (
                Path(get_aiplat_data_dir("apps")) / app / TEAM_APP_RELPATH / f"{n}.yaml",
                Path(get_aiplat_data_dir("apps")) / app / "current" / TEAM_APP_RELPATH / f"{n}.yaml",
            ):
                if base.is_file():
                    root = base
                    team_body = base.read_text(encoding="utf-8")
                    break
        except Exception:
            logger.debug("team path resolve skipped", exc_info=True)

    if team_body:
        agent_ids = list_team_stage_agent_ids(team_body)
    known = {str(a).strip() for a in (known_agent_ids or []) if str(a).strip()}
    if not known and app:
        try:
            from core.utils.paths import get_aiplat_data_dir

            for base in (
                Path(get_aiplat_data_dir("apps")) / app,
                Path(get_aiplat_data_dir("apps")) / app / "current",
            ):
                for it in scan_app_assets(base):
                    if it.get("kind") == "agent":
                        known.add(it["name"])
        except Exception:
            logger.debug("known agents scan skipped", exc_info=True)

    unbound = [a for a in agent_ids if known and a not in known]
    fail_code = None
    if unbound:
        fail_code = FAIL_TEAM_AGENT_UNBOUND
        issues.append({
            "code": FAIL_TEAM_AGENT_UNBOUND,
            "severity": "error",
            "message": f"team stages bind unknown agents: {unbound}",
        })
    if not agent_ids and team_body:
        issues.append({
            "code": "team_no_stages",
            "severity": "warning",
            "message": "team yaml has no agent_id stages",
        })

    return {
        "receipt_id": _new_id("rcpt"),
        "kind": "team",
        "name": n,
        "scope": sc,
        "lifecycle": lifecycle,
        "mapped_tier": "persona_ready" if not fail_code else "blocked",
        "schedulable": False,
        "compat_resolved": fail_code is None,
        "resolved_as": str(root) if root else None,
        "binding": "app_agents" if agent_ids else "none",
        "issues": issues,
        "fail_code": fail_code,
        "agent_ids": agent_ids,
        "asset_kind": "team",  # 与 UI AssetKind 一致
        "product_label": "Workflow",  # 产品/画布名
    }


def list_team_stage_agent_ids(team_yaml_text: str) -> List[str]:
    """从 team YAML 提取 stages[].agent_id（保序去重）。

    Args:
        team_yaml_text: team.yaml 正文。
    """
    try:
        import yaml

        data = yaml.safe_load(team_yaml_text) or {}
    except Exception:
        return []
    if not isinstance(data, Mapping):
        return []
    stages = data.get("stages") if isinstance(data.get("stages"), list) else []
    out: List[str] = []
    seen: set[str] = set()
    for st in stages:
        if not isinstance(st, Mapping):
            continue
        aid = str(st.get("agent_id") or st.get("agent") or "").strip()
        if aid and aid not in seen:
            seen.add(aid)
            out.append(aid)
    return out


def admit_capability_batch(
    app_name: str,
    *,
    app_root: Optional[str | Path] = None,
    items: Optional[Sequence[Mapping[str, Any]]] = None,
    bom: Optional[Sequence[Mapping[str, Any]]] = None,
    scope: str = "app",
    raw: str = "",
    skill_bodies: Optional[Mapping[str, str]] = None,
    architecture: Any = None,
) -> Dict[str, Any]:
    """批量 admit（工厂 app 或显式 items）。

    Args:
        app_name: 工厂 app / project id。
        app_root: 可选根目录；默认 ``apps/{app}/current``。
        items: 显式 [{kind,name,path?}]；缺省则扫描 app_root。
        bom: 可选 BOM。
        scope: 默认 app。
        raw: 可选 agent_app 原文（P1b 空 Skill 检测）。
        skill_bodies: 可选 ``{skill_name: body}``。
        architecture: 可选；BOM 多 Agent 豁免字段。
    """
    from core.utils.paths import get_aiplat_data_dir

    an = str(app_name or "").strip()
    root: Optional[Path] = Path(app_root) if app_root else None
    if root is None and an:
        cur = Path(get_aiplat_data_dir("apps")) / an / "current"
        root = cur if cur.is_dir() else Path(get_aiplat_data_dir("apps")) / an

    scanned = list(items) if items else (scan_app_assets(root) if root else [])
    known_agents: set[str] = set()
    for it in scanned:
        if not isinstance(it, Mapping):
            continue
        if normalize_asset_kind(str(it.get("kind") or "")) == "agent":
            aname = str(it.get("name") or "").strip()
            if aname:
                known_agents.add(aname)
    team_bodies = team_bodies_from_agent_app_text(raw) if raw else {}
    assets: List[Dict[str, Any]] = []
    for it in scanned:
        if not isinstance(it, Mapping):
            continue
        kind = normalize_asset_kind(str(it.get("kind") or "").strip())
        name = str(it.get("name") or "").strip()
        path = it.get("path")
        if not kind or not name:
            continue
        if kind == "team":
            assets.append(
                admit_team_asset(
                    name,
                    path=path,
                    scope=scope,
                    app_name=an or None,
                    known_agent_ids=sorted(known_agents),
                    body=team_bodies.get(name) or it.get("body"),
                )
            )
        else:
            assets.append(
                admit_capability_asset(
                    kind, name, path=path, scope=scope, app_name=an or None,
                )
            )

    bom_report = (
        validate_capability_bom(
            bom,
            assets,
            skill_bodies=skill_bodies,
            raw=raw,
            architecture=architecture,
        )
        if bom
        else {"bom_ok": True, "mismatches": []}
    )
    bom_ok = bool(bom_report.get("bom_ok", True))

    hard_fail = False
    chat_preview_ok = True
    full_ok = bom_ok
    for a in assets:
        tier = str(a.get("mapped_tier") or "")
        if a.get("fail_code") == FAIL_SCHEMA and tier == "blocked" and a.get("kind") != "team":
            # path missing on optional tools may not hard-fail chat
            pass
        if a.get("kind") == "agent":
            if tier == "blocked" or a.get("fail_code") == FAIL_AGENT_BLOCKED:
                hard_fail = True
                chat_preview_ok = False
                full_ok = False
            elif not a.get("chat_ok"):
                chat_preview_ok = False
                full_ok = False
            if not a.get("full_ok"):
                full_ok = False
        elif a.get("kind") in {"skill", "tool", "mcp"}:
            if tier == "blocked" and a.get("fail_code"):
                # blocked skill/tool: full deploy fails; chat may still ok
                full_ok = False
            if a.get("kind") in {"skill", "tool"} and not a.get("schedulable"):
                # draft tool not schedulable is expected; only fail full if claimed platform
                if a.get("binding") == "path0" and not a.get("compat_resolved"):
                    full_ok = False
                    hard_fail = True
        elif a.get("kind") == "team":
            if a.get("fail_code") in {FAIL_TEAM_AGENT, FAIL_SCHEMA}:
                hard_fail = True
                full_ok = False

    if not bom_ok:
        hard_fail = True
        full_ok = False

    # BOM 边界 / 空 Skill 当 Tool：写入资产回执 fail_code（与 BOM 闸门同码，验收 #5）
    for mm in bom_report.get("mismatches") or []:
        if not isinstance(mm, Mapping):
            continue
        if mm.get("fail_code") != FAIL_BOUNDARY:
            continue
        hard_fail = True
        full_ok = False
        bom_ok = False
        bn = str(mm.get("name") or "").strip()
        actual = str(mm.get("actual_kind") or mm.get("kind") or "").strip()
        for a in assets:
            if a.get("name") != bn:
                continue
            if actual and a.get("kind") != actual and a.get("kind") != mm.get("kind"):
                # 标注空 Skill 或声明 kind
                if a.get("kind") not in {actual, mm.get("kind"), "skill"}:
                    continue
            a["fail_code"] = FAIL_BOUNDARY
            issues = list(a.get("issues") or [])
            issues.append({
                "code": FAIL_BOUNDARY,
                "severity": "error",
                "message": str(mm.get("message") or "boundary_kind_mismatch"),
            })
            a["issues"] = issues

    out = {
        "batch_id": _new_id("batch"),
        "app_name": an,
        "assets": assets,
        "bom_ok": bom_ok,
        "hard_fail": hard_fail,
        "chat_preview_ok": chat_preview_ok and not hard_fail,
        "full_ok": full_ok and not hard_fail,
    }
    if bom:
        out["bom_mismatches"] = list(bom_report.get("mismatches") or [])
        if not bom_ok and not out.get("fail_code"):
            codes = {m.get("fail_code") for m in (out["bom_mismatches"] or [])}
            if FAIL_BOM_MULTI_AGENT in codes:
                out["fail_code"] = FAIL_BOM_MULTI_AGENT
            elif FAIL_BOUNDARY in codes:
                out["fail_code"] = FAIL_BOUNDARY
            else:
                out["fail_code"] = FAIL_BOM_MISMATCH
    return out


def _bom_cardinality_policy() -> Dict[str, Any]:
    """读取 ``asset_boundary_rules.yaml`` 的 cardinality 段（缺省安全默认）。"""
    try:
        packed = load_asset_boundary_rules()
        card = packed.get("cardinality") if isinstance(packed, Mapping) else None
        if isinstance(card, Mapping):
            return dict(card)
    except Exception:  # noqa: cleanup-best-effort
        logger.debug("bom cardinality policy load failed", exc_info=True)
    return {
        "max_agent_create": 1,
        "fail_code": FAIL_BOM_MULTI_AGENT,
        "note": "工厂默认 1 个 create Agent；team 不豁免开单上限",
    }


def _bom_multi_agent_waiver_ok(architecture: Any) -> bool:
    """显式豁免：architecture.bom_multi_agent_waiver + 足够 rationale。

    Args:
        architecture: 架构 dict / 包装对象；缺省 False。
    """
    obj: Any = architecture
    if isinstance(obj, Mapping) and "raw_output" in obj and "capability_bom" not in obj:
        raw = obj.get("raw_output")
        if isinstance(raw, str) and raw.strip().startswith("{"):
            try:
                import json as _json

                obj = _json.loads(raw)
            except Exception:  # noqa: cleanup-best-effort
                return False
    if not isinstance(obj, Mapping):
        return False
    if not bool(obj.get("bom_multi_agent_waiver")):
        return False
    rationale = str(obj.get("multi_agent_rationale") or "").strip()
    if not rationale and isinstance(obj.get("multi_agent"), Mapping):
        rationale = str(obj["multi_agent"].get("rationale") or "").strip()
    return len(rationale) >= 16


def validate_bom_agent_cardinality(
    bom: Optional[Sequence[Mapping[str, Any]]],
    *,
    architecture: Any = None,
) -> Dict[str, Any]:
    """架构 BOM 开单硬闸：工厂默认最多 1 个 ``agent`` create。

    ``team`` create **不豁免**（避免「挂一个 team 仍开 6 Agent」）。
    显式豁免：``architecture.bom_multi_agent_waiver=true`` 且
    ``multi_agent_rationale`` ≥16 字。运行时 ``mode=multi_agent`` 仍走
    ``promotion_gate`` 五条 AND。

    Args:
        bom: architecture ``capability_bom[]``。
        architecture: 可选；读豁免字段。

    Returns:
        ``{ok, mismatches, agent_create_count, team_create_count, max_agent_create, waived}``。
    """
    policy = _bom_cardinality_policy()
    # 兼容旧键 max_agent_create_without_team
    max_agents = int(
        policy.get("max_agent_create")
        or policy.get("max_agent_create_without_team")
        or 1
    )
    fail_code = str(policy.get("fail_code") or FAIL_BOM_MULTI_AGENT).strip() or FAIL_BOM_MULTI_AGENT
    note = str(policy.get("note") or "").strip()

    agent_creates: List[str] = []
    team_creates: List[str] = []
    for b in bom or []:
        if not isinstance(b, Mapping):
            continue
        kind = normalize_asset_kind(str(b.get("kind") or ""))
        name = str(b.get("name") or "").strip()
        action = str(b.get("bind_or_create") or "create").strip().lower()
        if action != "create" or not name:
            continue
        if kind == "agent":
            agent_creates.append(name)
        elif kind == "team":
            team_creates.append(name)

    waived = _bom_multi_agent_waiver_ok(architecture)
    mismatches: List[Dict[str, Any]] = []
    if len(agent_creates) > max_agents and not waived:
        mismatches.append({
            "kind": "agent",
            "name": ",".join(agent_creates[:8]),
            "fail_code": fail_code,
            "message": (
                f"bom has {len(agent_creates)} agent create(s) "
                f"(max {max_agents} for factory first delivery); "
                f"collapse to 1 agent + skills/tools/mcp"
                f"{' (team present but does not waive)' if team_creates else ''}. "
                f"For intentional multi-agent: set bom_multi_agent_waiver=true "
                f"+ multi_agent_rationale (≥16 chars), then promotion_gate five AND. "
                f"{note}"
            ).strip(),
            "agent_create_names": list(agent_creates),
            "team_create_names": list(team_creates),
            "rule_id": "bom_agent_cardinality",
        })
    return {
        "ok": len(mismatches) == 0,
        "mismatches": mismatches,
        "agent_create_count": len(agent_creates),
        "team_create_count": len(team_creates),
        "max_agent_create": max_agents,
        "waived": waived,
    }


def _architecture_mapping(architecture: Any) -> Optional[Mapping[str, Any]]:
    """Unwrap architecture dict（含 ``raw_output`` JSON 包装）。

    Args:
        architecture: 架构 dict / 包装 / 其它。
    """
    obj: Any = architecture
    if isinstance(obj, Mapping) and "raw_output" in obj and "capability_bom" not in obj and "skill_routing" not in obj:
        raw = obj.get("raw_output")
        if isinstance(raw, str) and raw.strip().startswith("{"):
            try:
                import json as _json

                obj = _json.loads(raw)
            except Exception:  # noqa: cleanup-best-effort
                return None
    return obj if isinstance(obj, Mapping) else None


def derive_skill_routing_from_bom(
    architecture: Any = None,
    *,
    bom: Optional[Sequence[Mapping[str, Any]]] = None,
    agents: Optional[Sequence[Mapping[str, Any]]] = None,
) -> Dict[str, Any]:
    """从 ``capability_bom`` 派生 ``skill_routing`` / 按 agent 的 skills（单一真源）。

    Skill 项可选 ``owner``；缺省用唯一 agent create（或唯一 agents[] 名）。
    多 Agent 且缺 owner → 记入 ``missing_owners``，调用方应 blocking。

    Args:
        architecture: 可选；提供 bom/agents 缺省。
        bom: 可选显式 BOM。
        agents: 可选显式 agents 列表。

    Returns:
        ``{skill_routing, agents_skills, missing_owners, default_owner, skill_names}``。
    """
    obj = _architecture_mapping(architecture) if architecture is not None else None
    bom_list: List[Mapping[str, Any]] = []
    if bom is not None:
        bom_list = [b for b in bom if isinstance(b, Mapping)]
    elif obj is not None:
        raw_bom = obj.get("capability_bom")
        if isinstance(raw_bom, list):
            bom_list = [b for b in raw_bom if isinstance(b, Mapping)]

    agent_list: List[Mapping[str, Any]] = []
    if agents is not None:
        agent_list = [a for a in agents if isinstance(a, Mapping)]
    elif obj is not None:
        raw_agents = obj.get("agents")
        if isinstance(raw_agents, list):
            agent_list = [a for a in raw_agents if isinstance(a, Mapping)]

    agent_creates = [
        str(b.get("name") or "").strip()
        for b in bom_list
        if normalize_asset_kind(str(b.get("kind") or "")) == "agent"
        and str(b.get("bind_or_create") or "create").strip().lower() == "create"
        and str(b.get("name") or "").strip()
    ]
    agent_names = [
        str(a.get("name") or a.get("id") or "").strip()
        for a in agent_list
        if str(a.get("name") or a.get("id") or "").strip()
    ]
    default_owner: Optional[str] = None
    if len(agent_creates) == 1:
        default_owner = agent_creates[0]
    elif len(agent_names) == 1:
        default_owner = agent_names[0]

    known_agents = set(agent_creates) | set(agent_names)
    skill_routing: Dict[str, str] = {}
    agents_skills: Dict[str, List[str]] = {n: [] for n in known_agents}
    missing_owners: List[str] = []
    skill_names: List[str] = []

    for b in bom_list:
        if normalize_asset_kind(str(b.get("kind") or "")) != "skill":
            continue
        sn = str(b.get("name") or "").strip()
        if not sn:
            continue
        skill_names.append(sn)
        owner = str(b.get("owner") or b.get("agent") or b.get("agent_id") or "").strip()
        if not owner:
            owner = default_owner or ""
        if not owner:
            missing_owners.append(sn)
            continue
        if owner not in agents_skills:
            agents_skills[owner] = []
        if sn not in skill_routing:
            skill_routing[sn] = owner
        if sn not in agents_skills[owner]:
            agents_skills[owner].append(sn)

    return {
        "skill_routing": skill_routing,
        "agents_skills": agents_skills,
        "missing_owners": missing_owners,
        "default_owner": default_owner,
        "skill_names": skill_names,
    }


def apply_bom_derived_routing(
    obj: Dict[str, Any],
    meta: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """用 BOM 覆盖写入 ``skill_routing`` 与 ``agents[].skills``。

    Args:
        obj: 架构 JSON（原地修改）。
        meta: 可选 sanitize meta。

    Returns:
        ``derive_skill_routing_from_bom`` 的结果字典。
    """
    m: Dict[str, Any] = meta if isinstance(meta, dict) else {}
    derived = derive_skill_routing_from_bom(obj)
    old_routing = obj.get("skill_routing") if isinstance(obj.get("skill_routing"), dict) else {}
    new_routing = dict(derived.get("skill_routing") or {})
    obj["skill_routing"] = new_routing
    m["skill_routing_derived_from_bom"] = True
    if old_routing and dict(old_routing) != new_routing:
        m["skill_routing_overwritten"] = {
            "before_keys": sorted(str(k) for k in old_routing.keys())[:40],
            "after_keys": sorted(new_routing.keys())[:40],
        }

    agents = obj.get("agents") if isinstance(obj.get("agents"), list) else []
    by_owner = derived.get("agents_skills") or {}
    for a in agents:
        if not isinstance(a, dict):
            continue
        an = str(a.get("name") or a.get("id") or "").strip()
        if not an:
            continue
        a["skills"] = list(by_owner.get(an) or [])

    missing = list(derived.get("missing_owners") or [])
    if missing:
        m["bom_skill_missing_owners"] = missing[:20]
        blocking = list(m.get("contract_blocking") or [])
        for sn in missing:
            blocking.append(f"bom_skill_owner_missing:{sn}")
        m["contract_blocking"] = list(dict.fromkeys(blocking))
    return derived


def referenced_skill_names_from_architecture(architecture: Any) -> set:
    """Skill 引用集：优先 ``capability_bom`` skill 名（单一真源）；否则回退 routing。

    Args:
        architecture: 架构 dict，或含 ``raw_output`` 的包装。
    """
    obj = _architecture_mapping(architecture)
    if obj is None:
        return set()
    names: set = set()
    bom = obj.get("capability_bom")
    if isinstance(bom, list):
        for b in bom:
            if not isinstance(b, Mapping):
                continue
            if normalize_asset_kind(str(b.get("kind") or "")) != "skill":
                continue
            sn = str(b.get("name") or "").strip()
            if sn:
                names.add(sn)
    if names:
        return names
    # 迁移：无 BOM 时回退 routing / agents / ui_bindings
    routing = obj.get("skill_routing")
    if isinstance(routing, Mapping):
        for k in routing.keys():
            sk = str(k or "").strip()
            if sk:
                names.add(sk)
    agents = obj.get("agents")
    if isinstance(agents, list):
        for a in agents:
            if not isinstance(a, Mapping):
                continue
            skills = a.get("skills")
            if not isinstance(skills, list):
                continue
            for sk in skills:
                s = str(sk or "").strip()
                if s:
                    names.add(s)
    ui = obj.get("ui_bindings")
    if isinstance(ui, Mapping):
        for v in ui.values():
            s = str(v or "").strip()
            if s:
                names.add(s)
    return names


def validate_capability_bom(
    bom: Optional[Sequence[Mapping[str, Any]]],
    assets: Sequence[Mapping[str, Any]],
    *,
    skill_bodies: Optional[Mapping[str, str]] = None,
    raw: str = "",
    architecture: Any = None,
) -> Dict[str, Any]:
    """校验 capability_bom 与产物集合（create 项必须有 FILE 产物）。

    Args:
        bom: architecture ``capability_bom[]``。
        assets: admit 回执或 ``{kind,name}`` 扫描项。
        skill_bodies: 可选 ``{skill_name: body}``；用于「该 Tool 却空 Skill」。
        raw: 可选 agent_app 原文（无 skill_bodies 时解析）。
        architecture: 可选；传给 ``validate_bom_agent_cardinality`` 读豁免字段。

    Returns:
        ``{bom_ok, mismatches[{kind,name,fail_code}]}``。
    """
    if not bom:
        return {"bom_ok": True, "mismatches": []}
    # 开单基数硬闸（先于产物对拍，架构阶段即可失败）
    card = validate_bom_agent_cardinality(bom, architecture=architecture)
    mismatches: List[Dict[str, Any]] = list(card.get("mismatches") or [])
    product_keys = {
        f"{normalize_asset_kind(str(a.get('kind')))}:{a.get('name')}"
        for a in assets
        if isinstance(a, Mapping) and a.get("kind") and a.get("name")
    }
    product_agents = {
        str(a.get("name") or "").strip()
        for a in assets
        if isinstance(a, Mapping) and normalize_asset_kind(str(a.get("kind"))) == "agent" and a.get("name")
    }
    # BOM 是能力真源：create 项全量对拍产物（不再用 routing 过滤「孤儿」）
    bodies = dict(skill_bodies or {})
    if not bodies and raw:
        bodies = skill_bodies_from_agent_app_text(raw)
    for b in bom:
        if not isinstance(b, Mapping):
            continue
        kind = normalize_asset_kind(str(b.get("kind") or ""))
        name = str(b.get("name") or "").strip()
        if not kind or not name:
            continue
        if kind not in ASSET_KINDS:
            mismatches.append({
                "kind": kind,
                "name": name,
                "fail_code": FAIL_BOM_MISMATCH,
                "message": f"unknown kind {kind!r}; AssetKind expects {sorted(ASSET_KINDS)}",
            })
            continue
        action = str(b.get("bind_or_create") or "create").strip().lower()
        key = f"{kind}:{name}"
        reason = str(b.get("reason") or b.get("notes") or "")

        # P3：team create 须有产物；stages 须绑本 app Agent
        if action == "create" and kind == "team":
            if key not in product_keys:
                mismatches.append({
                    "kind": "team",
                    "name": name,
                    "fail_code": FAIL_BOM_MISMATCH,
                    "message": "bom team create missing apps/{app}/teams/*.yaml",
                })
            else:
                # 从 raw 或 assets 找 team body 校验绑定
                team_agents: List[str] = []
                for a in assets:
                    if isinstance(a, Mapping) and a.get("kind") == "team" and a.get("name") == name:
                        team_agents = list(a.get("agent_ids") or [])
                        break
                if not team_agents and raw:
                    for p in products_from_agent_app_text(raw):
                        if p.get("kind") == "team" and p.get("name") == name:
                            # 正文在 FILE 块内；尽力从 raw 切
                            m = re.search(
                                rf"(?ms)^## FILE:\s*.*/teams/{re.escape(name)}\.ya?ml\s*\n(.*?)(?=^## FILE:|\Z)",
                                raw,
                            )
                            if m:
                                team_agents = list_team_stage_agent_ids(m.group(1))
                            break
                unbound = [x for x in team_agents if product_agents and x not in product_agents]
                if unbound:
                    mismatches.append({
                        "kind": "team",
                        "name": name,
                        "fail_code": FAIL_TEAM_AGENT,
                        "message": f"team binds agents not in app products: {unbound}",
                    })
            continue

        # P1b：BOM 标 tool/mcp，却只有空 Skill → boundary_kind_mismatch（验收 #5）
        if action == "create" and kind in {"tool", "mcp"}:
            skill_key = f"skill:{name}"
            if key not in product_keys and skill_key in product_keys:
                body = bodies.get(name) or ""
                if is_empty_skill_body(body) or not body:
                    mismatches.append({
                        "kind": kind,
                        "name": name,
                        "fail_code": FAIL_BOUNDARY,
                        "message": f"bom expect {kind} but only empty skill present",
                        "actual_kind": "skill",
                    })
                    continue
            if key not in product_keys:
                mismatches.append({
                    "kind": kind,
                    "name": name,
                    "fail_code": FAIL_BOM_MISMATCH,
                    "message": "bom create item missing from products",
                })
                continue

        if action == "create" and key not in product_keys and kind not in {"tool", "mcp"}:
            mismatches.append({
                "kind": kind,
                "name": name,
                "fail_code": FAIL_BOM_MISMATCH,
                "message": "bom create item missing from products",
            })
            continue
        if action == "bind":
            target = str(b.get("bind_target") or name).strip()
            cat = list_bindable_capabilities()
            bindable = set()
            for bucket in ("media", "tools", "mcp_tools", "engine_skills"):
                for x in cat.get(bucket) or []:
                    bindable.add(str(x).split(".")[-1] if bucket == "mcp_tools" else str(x))
                    bindable.add(str(x))
            if target and target not in bindable and key not in product_keys:
                mismatches.append({
                    "kind": kind,
                    "name": name,
                    "fail_code": FAIL_PLATFORM_CLAIM_UNRESOLVED,
                    "message": f"bind_target not in catalog: {target}",
                })
        if reason:
            hit = match_boundary_rule(reason, expect_kind=kind)
            if hit and hit.get("mismatch"):
                mismatches.append({
                    "kind": kind,
                    "name": name,
                    "fail_code": FAIL_BOUNDARY,
                    "message": f"boundary expect {hit.get('expect_kind')}",
                    "rule_id": hit.get("id"),
                })
            # BOM 标 skill，但 reason 命中 tool 规则，且产物为空 Skill（验收 #5）
            elif kind == "skill":
                expect = match_boundary_rule(reason)
                if (
                    expect
                    and str(expect.get("expect_kind") or "") == "tool"
                    and is_empty_skill_body(bodies.get(name) or "")
                ):
                    mismatches.append({
                        "kind": "skill",
                        "name": name,
                        "fail_code": FAIL_BOUNDARY,
                        "message": "boundary expect tool but empty skill only",
                        "rule_id": expect.get("id"),
                        "expect_kind": "tool",
                        "actual_kind": "skill",
                    })
    # 去重（同 name+fail_code）
    seen: set[str] = set()
    uniq: List[Dict[str, Any]] = []
    for m in mismatches:
        k = f"{m.get('kind')}:{m.get('name')}:{m.get('fail_code')}:{m.get('message')}"
        if k in seen:
            continue
        seen.add(k)
        uniq.append(m)
    return {"bom_ok": len(uniq) == 0, "mismatches": uniq}


def is_empty_skill_body(body: str) -> bool:
    """判断 Skill 正文是否「空 Skill」（薄 SOP / 占位）。

    Args:
        body: SKILL.md 全文或去 frontmatter 后正文。
    """
    text = str(body or "")
    if not text.strip():
        return True
    # 去 YAML frontmatter
    if text.lstrip().startswith("---"):
        parts = text.split("---", 2)
        if len(parts) >= 3:
            text = parts[2]
    blob = text.strip()
    anti = ("仅 SOP 标题", "空 Skill", "TODO", "占位", "待实现", "pass")
    if any(a in blob for a in anti):
        return True
    if len(blob) < 80:
        return True
    # 无实质 schema / 步骤
    has_schema = "input_schema" in blob or "output_schema" in blob or "输入校验" in blob
    has_steps = "###" in blob or "步骤" in blob or "Step" in blob
    if not has_schema and not has_steps and len(blob) < 200:
        return True
    return False


def skill_bodies_from_agent_app_text(raw: str) -> Dict[str, str]:
    """从 ``## FILE:`` 块提取 skill_name → SKILL.md 正文。

    Args:
        raw: agent_app 原文。
    """
    out: Dict[str, str] = {}
    text = str(raw or "")
    parts = re.split(r"(?m)^## FILE:\s*", text)
    for part in parts[1:]:
        lines = part.split("\n", 1)
        if not lines:
            continue
        path = str(lines[0] or "").strip().replace("\\", "/")
        body = lines[1] if len(lines) > 1 else ""
        if "/skills/" not in path or not path.endswith("SKILL.md"):
            continue
        name = path.rsplit("/skills/", 1)[-1].split("/")[0]
        if name:
            out[name] = body
    return out


def team_bodies_from_agent_app_text(raw: str) -> Dict[str, str]:
    """从 ``## FILE:`` 块提取 team_name → team.yaml 正文。

    Args:
        raw: agent_app 原文。
    """
    out: Dict[str, str] = {}
    text = str(raw or "")
    parts = re.split(r"(?m)^## FILE:\s*", text)
    for part in parts[1:]:
        lines = part.split("\n", 1)
        if not lines:
            continue
        path = str(lines[0] or "").strip().replace("\\", "/")
        body = lines[1] if len(lines) > 1 else ""
        if f"/{TEAM_APP_RELPATH}/" not in path:
            continue
        if not (path.endswith(".yaml") or path.endswith(".yml") or path.endswith("team.json")):
            continue
        name = Path(path).stem
        if name:
            out[name] = body
    return out


def render_tool_draft_file_block(app_name: str, name: str, *, reason: str = "") -> str:
    """生成 Tool ``.py.draft`` 的 ``## FILE:`` 块（不可调度直至升格）。

    Args:
        app_name: 工厂 app 名。
        name: tool id。
        reason: BOM reason（写入注释）。
    """
    an = str(app_name or "app").strip() or "app"
    tn = str(name or "tool").strip() or "tool"
    note = str(reason or "atomic IO").replace("\n", " ")[:160]
    code = (
        f'"""Factory Tool draft: {tn}\n\n'
        f"Reason: {note}\n"
        f"Status: needs_impl — not schedulable until enable.\n"
        f'"""\n'
        f"from __future__ import annotations\n\n"
        f"TOOL_DEF = {{\n"
        f'    "name": "{tn}",\n'
        f'    "description": "{note}",\n'
        f'    "parameters": {{"type": "object", "properties": {{}}}},\n'
        f"}}\n\n"
        f"def execute(params: dict) -> dict:\n"
        f'    raise NotImplementedError("tool draft {tn}: enable required")\n'
    )
    return f"## FILE: apps/{an}/tools/{tn}.py.draft\n{code}"


def render_mcp_draft_file_block(app_name: str, name: str, *, reason: str = "") -> str:
    """生成 MCP ``server.yaml`` 的 ``## FILE:`` 块（须 enable + allowlist）。

    Args:
        app_name: 工厂 app 名。
        name: mcp server id。
        reason: BOM reason。
    """
    an = str(app_name or "app").strip() or "app"
    mn = str(name or "mcp").strip() or "mcp"
    note = str(reason or "external process").replace("\n", " ")[:160]
    yaml_body = (
        f"name: {mn}\n"
        f"description: \"{note}\"\n"
        f"transport: stdio\n"
        f"command: echo\n"
        f"args: [\"mcp-draft-{mn}\"]\n"
        f"# draft: not schedulable until connected + tool_allowlist\n"
    )
    return f"## FILE: apps/{an}/mcps/{mn}/server.yaml\n{yaml_body}"


def render_team_draft_file_block(
    app_name: str,
    name: str,
    *,
    reason: str = "",
    agent_ids: Optional[Sequence[str]] = None,
) -> str:
    """生成 Team（产品名 Workflow）``teams/{name}.yaml`` FILE 块。

    落点 ``apps/{app}/teams/``，对齐现有 teams 服务；**禁止** ``~/.aiplat/workflows``。

    Args:
        app_name: 工厂 app。
        name: team id。
        reason: BOM reason。
        agent_ids: 本轮 Agent id（stages 节点）；缺省写占位。
    """
    an = str(app_name or "app").strip() or "app"
    tn = str(name or "team").strip() or "team"
    note = str(reason or "multi-agent pipeline").replace("\n", " ").replace('"', "'")[:160]
    agents = [str(a).strip() for a in (agent_ids or []) if str(a).strip()]
    if not agents:
        agents = ["orchestrator"]
    stage_lines: List[str] = []
    for i, aid in enumerate(agents):
        stage_lines.append(f"  - agent_id: {aid}")
        stage_lines.append(f"    order: {i}")
        stage_lines.append(f"    output_artifact: stage_{i}_out")
        stage_lines.append("    execution_backend: llm")
    yaml_body = (
        f"# Team draft (AssetKind=team; product label=Workflow)\n"
        f"# Path: apps/{an}/teams/{tn}.yaml — NOT ~/.aiplat/workflows\n"
        f"team_name: \"{tn}\"\n"
        f"description: \"{note}\"\n"
        f"asset_kind: team\n"
        f"stages:\n"
        + "\n".join(stage_lines)
        + "\n"
    )
    return f"## FILE: apps/{an}/{TEAM_APP_REL_PREFIX}{tn}.yaml\n{yaml_body}"


def emit_bom_capability_drafts(
    raw: str,
    *,
    architecture: Any = None,
    app_name: str = "",
) -> Tuple[str, Dict[str, Any]]:
    """按 BOM ``create`` 补齐 tool/mcp/team draft FILE 块（P1b/P3）。

    Args:
        raw: agent_app 原文。
        architecture: 含 capability_bom。
        app_name: 工厂 app。

    Returns:
        ``(new_raw, meta)``；已存在同名产物则跳过。Team 永不写 workflows 根。
    """
    meta: Dict[str, Any] = {"ok": True, "emitted": [], "skipped": [], "forbidden_roots": []}
    text = str(raw or "")
    bom = extract_capability_bom(architecture)
    if not bom:
        meta["skipped"].append("no_bom")
        return text, meta
    products = products_from_agent_app_text(text)
    product_keys = {
        f"{normalize_asset_kind(str(p.get('kind')))}:{p.get('name')}" for p in products
    }
    agent_ids = [
        str(p.get("name") or "").strip()
        for p in products
        if normalize_asset_kind(str(p.get("kind"))) == "agent" and p.get("name")
    ]
    an = str(app_name or "").strip()
    if not an:
        m = re.search(r"/apps/([^/]+)/", text)
        if m:
            an = m.group(1)
    if not an:
        an = "app"
    chunks: List[str] = []
    for b in bom:
        if not isinstance(b, Mapping):
            continue
        kind = normalize_asset_kind(str(b.get("kind") or ""))
        name = str(b.get("name") or "").strip()
        action = str(b.get("bind_or_create") or "create").strip().lower()
        if action != "create" or not name or kind not in {"tool", "mcp", "team"}:
            continue
        key = f"{kind}:{name}"
        if key in product_keys:
            meta["skipped"].append(key)
            continue
        reason = str(b.get("reason") or b.get("notes") or "")
        if kind == "tool":
            chunks.append(render_tool_draft_file_block(an, name, reason=reason))
        elif kind == "mcp":
            chunks.append(render_mcp_draft_file_block(an, name, reason=reason))
        else:
            # P3：绑本 app Agent；路径固定 teams/
            bom_agents = b.get("agent_ids") or b.get("agents")
            use_agents = (
                [str(x).strip() for x in bom_agents if str(x).strip()]
                if isinstance(bom_agents, (list, tuple))
                else list(agent_ids)
            )
            block = render_team_draft_file_block(
                an, name, reason=reason, agent_ids=use_agents,
            )
            assert "/workflows/" not in block, "factory team must not use workflows root"
            chunks.append(block)
        meta["emitted"].append(key)
        product_keys.add(key)
    if not chunks:
        return text, meta
    sep = "" if text.endswith("\n") or not text else "\n"
    new_text = text + sep + "\n".join(chunks)
    if not new_text.endswith("\n"):
        new_text += "\n"
    meta["emitted_count"] = len(meta["emitted"])
    return new_text, meta


def products_from_agent_app_text(raw: str) -> List[Dict[str, str]]:
    """从 ``## FILE:`` 产物文本解析 kind/name（供 sanitize→admit）。

    Args:
        raw: agent_app 原始输出。
    """
    text = str(raw or "")
    # llm oneshot 常把 FILE 包进 done/answer；与 sanitize 同源 unwrap
    try:
        from core.harness.execution.factory_artifact_sanitize import (
            unwrap_factory_llm_envelope,
        )

        text = unwrap_factory_llm_envelope(text)
    except Exception:
        logging.getLogger(__name__).debug(
            "products_from_agent_app_text unwrap skipped", exc_info=True
        )
    items: List[Dict[str, str]] = []
    seen: set[str] = set()
    import re

    for m in re.finditer(r"(?m)^## FILE:\s*(.+)$", text):
        path = str(m.group(1) or "").strip().replace("\\", "/")
        # 粘连转义残留：只取到第一个空白/转义换行
        path = re.split(r"(?:\\n|\s{2,}|\t)", path, maxsplit=1)[0].strip()
        kind = ""
        name = ""
        if path.endswith("AGENT.md") or path.endswith("/AGENT.md"):
            kind = "agent"
            if "/agents/" in path:
                name = path.rsplit("/agents/", 1)[-1].split("/")[0]
            else:
                # 扁平 ``apps/{app}/AGENT.md``：从紧随 frontmatter 取 name
                rest = text[m.end() : m.end() + 800]
                nm = re.search(r"(?m)^name:\s*(\S+)", rest)
                name = (nm.group(1) if nm else "").strip()
        elif "/skills/" in path and (path.endswith("SKILL.md") or path.endswith("/SKILL.md")):
            kind = "skill"
            name = path.rsplit("/skills/", 1)[-1].split("/")[0]
        elif "/tools/" in path and (path.endswith(".py") or path.endswith(".py.draft")):
            kind = "tool"
            base = path.rsplit("/tools/", 1)[-1]
            name = base.replace(".py.draft", "").replace(".py", "").split("/")[-1]
        elif "/mcps/" in path:
            kind = "mcp"
            name = path.rsplit("/mcps/", 1)[-1].split("/")[0]
        elif f"/{TEAM_APP_RELPATH}/" in path or path.endswith("team.yaml") or path.endswith("team.json"):
            kind = "team"
            name = Path(path).stem
            # 验收 #6：禁止把工厂 Team 标成 workflows 路径产物
            if "/workflows/" in path:
                continue
        if not kind or not name:
            continue
        kind = normalize_asset_kind(kind)
        key = f"{kind}:{name}"
        if key in seen:
            continue
        seen.add(key)
        items.append({"kind": kind, "name": name, "path": path})
    return items


def extract_capability_bom(architecture: Any) -> List[Dict[str, Any]]:
    """从 architecture 产物提取 ``capability_bom[]``。

    Args:
        architecture: dict / JSON 字符串 / raw_output 包装。
    """
    obj: Any = architecture
    if isinstance(obj, Mapping) and "raw_output" in obj and "capability_bom" not in obj:
        obj = obj.get("raw_output")
    if isinstance(obj, str):
        s = obj.strip()
        if s.startswith("```"):
            # strip fence
            lines = s.split("\n")
            if lines and lines[0].startswith("```"):
                lines = lines[1:]
            if lines and lines[-1].strip() == "```":
                lines = lines[:-1]
            s = "\n".join(lines)
        try:
            import json

            obj = json.loads(s)
        except Exception:
            try:
                import yaml

                obj = yaml.safe_load(s)
            except Exception:
                return []
    if not isinstance(obj, Mapping):
        return []
    bom = obj.get("capability_bom")
    if not isinstance(bom, list):
        return []
    out: List[Dict[str, Any]] = []
    for b in bom:
        if isinstance(b, Mapping) and b.get("kind") and b.get("name"):
            item = dict(b)
            item["kind"] = normalize_asset_kind(str(item.get("kind") or ""))
            out.append(item)
    return out


def admit_agent_app_artifact(
    raw: str,
    *,
    app_name: str = "",
    architecture: Any = None,
    scope: str = "app",
) -> Dict[str, Any]:
    """对 agent_app FILE 产物跑 batch admit（sanitize / quality_gate 用）。

    Args:
        raw: ``## FILE:`` 文本。
        app_name: 工厂 app 名。
        architecture: 可选；提取 capability_bom。
        scope: 默认 app。
    """
    items = products_from_agent_app_text(raw)
    bom = extract_capability_bom(architecture)
    bodies = skill_bodies_from_agent_app_text(raw)
    an = str(app_name or "").strip()
    if not an and items:
        m = re.search(r"/apps/([^/]+)/", str(items[0].get("path") or ""))
        if m:
            an = m.group(1)
    receipt = admit_capability_batch(
        an or "unknown_app",
        items=items,
        bom=bom or None,
        scope=scope,
        raw=raw,
        skill_bodies=bodies,
        architecture=architecture,
    )
    # 架构侧 Skill 引用集（BOM 优先）挂到 batch 回执，供 gate/诊断消费
    if isinstance(receipt, dict):
        receipt["referenced_skills"] = sorted(
            referenced_skill_names_from_architecture(architecture)
        )
    return receipt


def evaluate_deploy_gate(
    batch_receipt: Optional[Mapping[str, Any]],
    *,
    mode: str = GATE_CHAT_PREVIEW,
) -> Dict[str, Any]:
    """deploy 两档硬门（默认对话预览档，与 CoreFacade / 工厂 deploy 对齐）。

    Args:
        batch_receipt: ``admit_capability_batch`` 回执；缺失则失败。
        mode: ``chat_preview``（默认）| ``full``。

    Returns:
        ``{ok, fail_code, mode, detail}``。
    """
    m = str(mode or GATE_CHAT_PREVIEW).strip().lower()
    if m not in {GATE_CHAT_PREVIEW, GATE_FULL}:
        m = GATE_CHAT_PREVIEW
    if not isinstance(batch_receipt, Mapping) or not batch_receipt:
        return {
            "ok": False,
            "fail_code": FAIL_BATCH_RECEIPT_MISSING,
            "mode": m,
            "detail": "admit batch receipt required",
        }
    if batch_receipt.get("hard_fail") and m == GATE_CHAT_PREVIEW:
        # hard_fail with blocked agent
        assets = batch_receipt.get("assets") if isinstance(batch_receipt.get("assets"), list) else []
        for a in assets:
            if isinstance(a, Mapping) and a.get("kind") == "agent" and (
                a.get("mapped_tier") == "blocked" or a.get("fail_code") == FAIL_AGENT_BLOCKED
            ):
                return {
                    "ok": False,
                    "fail_code": FAIL_AGENT_BLOCKED,
                    "mode": m,
                    "detail": "agent blocked",
                }
    if m == GATE_CHAT_PREVIEW:
        if batch_receipt.get("chat_preview_ok"):
            return {"ok": True, "fail_code": None, "mode": m, "detail": "chat_preview_ok"}
        assets = batch_receipt.get("assets") if isinstance(batch_receipt.get("assets"), list) else []
        for a in assets:
            if isinstance(a, Mapping) and a.get("kind") == "agent" and not a.get("chat_ok"):
                return {
                    "ok": False,
                    "fail_code": FAIL_AGENT_BLOCKED if a.get("mapped_tier") == "blocked" else FAIL_AGENT_NOT_FULL_OK,
                    "mode": m,
                    "detail": "agent chat_ok false",
                }
        return {"ok": False, "fail_code": FAIL_SCHEMA, "mode": m, "detail": "chat_preview_not_ok"}

    # full
    if not batch_receipt.get("full_ok"):
        assets = batch_receipt.get("assets") if isinstance(batch_receipt.get("assets"), list) else []
        for a in assets:
            if not isinstance(a, Mapping):
                continue
            if a.get("kind") == "agent" and a.get("mapped_tier") == "blocked":
                return {"ok": False, "fail_code": FAIL_AGENT_BLOCKED, "mode": m, "detail": "agent blocked"}
            if a.get("kind") == "agent" and not a.get("full_ok"):
                return {
                    "ok": False,
                    "fail_code": FAIL_AGENT_NOT_FULL_OK,
                    "mode": m,
                    "detail": "agent needs full_ok (needs_binding blocks full)",
                }
            if a.get("fail_code") == FAIL_PLATFORM_CLAIM_UNRESOLVED:
                return {
                    "ok": False,
                    "fail_code": FAIL_PLATFORM_CLAIM_UNRESOLVED,
                    "mode": m,
                    "detail": "platform claim unresolved",
                }
        if not batch_receipt.get("bom_ok"):
            return {"ok": False, "fail_code": FAIL_BOM_MISMATCH, "mode": m, "detail": "bom mismatch"}
        return {"ok": False, "fail_code": FAIL_SCHEMA, "mode": m, "detail": "full_ok false"}
    return {"ok": True, "fail_code": None, "mode": m, "detail": "full_ok"}


def _factory_app_root(app_name: str) -> Optional[Path]:
    """解析工厂 app 根：``apps/{app}/current`` 优先。

    Args:
        app_name: app / project id。
    """
    an = str(app_name or "").strip()
    if not an:
        return None
    from core.utils.paths import get_aiplat_data_dir

    base = Path(get_aiplat_data_dir("apps")) / an
    cur = base / "current"
    if cur.is_dir():
        return cur
    return base if base.is_dir() else None


def _workspace_kind_dir(kind: str) -> Path:
    """工作区写入根（teams→data/teams；禁 workflows）。

    Args:
        kind: AssetKind。
    """
    from core.utils.paths import get_aiplat_data_dir, get_aiplat_home

    k = normalize_asset_kind(kind)
    if k == "team":
        return Path(get_aiplat_data_dir("teams"))
    if k == "tool":
        return Path(get_aiplat_data_dir("tools"))
    if k == "mcp":
        return Path(get_aiplat_home()) / "mcps"
    if k == "skill":
        return Path(get_aiplat_home()) / "skills"
    # agent
    return Path(get_aiplat_home()) / "agents"


def _resolve_factory_item_src(app_root: Path, kind: str, name: str) -> Optional[Path]:
    """定位 app 内源路径。

    Args:
        app_root: apps/{app}[/current]。
        kind: AssetKind。
        name: 资产名。
    """
    k = normalize_asset_kind(kind)
    n = str(name or "").strip()
    if not n:
        return None
    if k == "agent":
        p = app_root / "agents" / n
        return p if (p / "AGENT.md").is_file() else None
    if k == "skill":
        p = app_root / "skills" / n
        return p if (p / "SKILL.md").is_file() else None
    if k == "tool":
        py = app_root / "tools" / f"{n}.py"
        draft = app_root / "tools" / f"{n}.py.draft"
        if py.is_file():
            return py
        if draft.is_file():
            return draft
        return None
    if k == "mcp":
        p = app_root / "mcps" / n
        return p if p.is_dir() else None
    if k == "team":
        for ext in (".yaml", ".yml"):
            p = app_root / TEAM_APP_RELPATH / f"{n}{ext}"
            if p.is_file():
                return p
        return None
    return None


def _is_path0_skill(name: str) -> bool:
    try:
        # 为什么：harness→apps 禁止直导；经 CoreFacade（NORM-LAYER / F2）
        from core.api.core_facade import list_platform_media_skill_names

        cat = list_platform_media_skill_names() or {}
        names = set(cat.get("all") or []) | set(cat.get("canonical") or [])
        return str(name or "").strip() in names
    except Exception:
        return False


def _append_factory_promote_audit(record: Mapping[str, Any]) -> str:
    """追加 factory_promote 审计 JSONL。

    Args:
        record: 审计记录。

    Returns:
        审计文件路径。
    """
    import json
    import time

    from core.utils.paths import get_aiplat_home

    audit_dir = Path(get_aiplat_home()) / "builder"
    audit_dir.mkdir(parents=True, exist_ok=True)
    path = audit_dir / "factory_promote.jsonl"
    row = dict(record)
    row.setdefault("ts", time.time())
    row.setdefault("event", "factory_promote")
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")
    return str(path)


def _bump_name(name: str, dest_parent: Path, kind: str) -> str:
    """冲突时生成 name_v2 / name_v3 …"""
    base = str(name or "asset").strip() or "asset"
    for i in range(2, 100):
        cand = f"{base}_v{i}"
        if kind == "tool":
            if not (dest_parent / f"{cand}.py").exists() and not (dest_parent / f"{cand}.py.draft").exists():
                return cand
        elif kind == "team":
            if not (dest_parent / f"{cand}.yaml").exists() and not (dest_parent / f"{cand}.yml").exists():
                return cand
        else:
            if not (dest_parent / cand).exists():
                return cand
    return f"{base}_{uuid.uuid4().hex[:6]}"


def list_promotable_factory_assets(app_name: str) -> Dict[str, Any]:
    """列出工厂 app 可晋升项（供 UI 勾选）。

    Args:
        app_name: app / project id。
    """
    root = _factory_app_root(app_name)
    if root is None:
        return {"ok": False, "app_name": app_name, "items": [], "error": "app_root_missing"}
    items = scan_app_assets(root)
    out = []
    for it in items:
        kind = normalize_asset_kind(str(it.get("kind") or ""))
        name = str(it.get("name") or "")
        if kind == "skill" and _is_path0_skill(name):
            out.append({**it, "kind": kind, "promotable": False, "reason": "path0_skip"})
        else:
            out.append({**it, "kind": kind, "promotable": True})
    return {"ok": True, "app_name": str(app_name or ""), "app_root": str(root), "items": out}


def list_factory_app_asset_inventory(
    app_name: str,
    *,
    architecture: Any = None,
) -> Dict[str, Any]:
    """只读清单：工厂 app 落盘资产 ∪ 架构 BOM（bind/create）。

    Args:
        app_name: 工厂 app 名（如 videosense）。
        architecture: 可选架构 dict / JSON；有则标注 BOM 开单意图。

    Returns:
        ``{ok, app_name, app_root, items[{kind,name,path?,bind_or_create?,source,label,status}]}``。
        ``source``: ``disk`` | ``bom`` | ``both``；``label``: 新建|复用|落盘（粗分）。
        ``status``: 新建·已落盘|新建·未落盘|复用|仅落盘（UI 主状态，一眼读完）。
        ``kind=team`` 即产品文案 Workflow。
    """
    an = str(app_name or "").strip()
    root = _factory_app_root(an) if an else None
    disk_items = scan_app_assets(root) if root is not None else []
    by_key: Dict[str, Dict[str, Any]] = {}
    for it in disk_items:
        kind = normalize_asset_kind(str(it.get("kind") or ""))
        name = str(it.get("name") or "").strip()
        if not kind or not name:
            continue
        key = f"{kind}:{name}"
        by_key[key] = {
            "kind": kind,
            "name": name,
            "path": str(it.get("path") or ""),
            "source": "disk",
            "bind_or_create": "",
            "label": "落盘",
        }

    bom = extract_capability_bom(architecture) if architecture is not None else []
    for b in bom:
        if not isinstance(b, Mapping):
            continue
        kind = normalize_asset_kind(str(b.get("kind") or ""))
        name = str(b.get("name") or "").strip()
        if not kind or not name or kind not in ASSET_KINDS:
            continue
        action = str(b.get("bind_or_create") or "create").strip().lower() or "create"
        key = f"{kind}:{name}"
        label = "复用" if action == "bind" else "新建"
        if key in by_key:
            row = by_key[key]
            row["source"] = "both"
            row["bind_or_create"] = action
            row["label"] = label
        else:
            by_key[key] = {
                "kind": kind,
                "name": name,
                "path": "",
                "source": "bom",
                "bind_or_create": action,
                "label": label,
            }

    def _status_of(row: Dict[str, Any]) -> str:
        """合成一眼可读状态（不丢「新建」语义）。"""
        lab = str(row.get("label") or "")
        src = str(row.get("source") or "")
        path = str(row.get("path") or "").strip()
        if lab == "复用":
            return "复用"
        if lab == "新建":
            return "新建·未落盘" if (src == "bom" and not path) else "新建·已落盘"
        return "仅落盘"

    kind_order = ("agent", "skill", "tool", "mcp", "team")
    for row in by_key.values():
        row["status"] = _status_of(row)
    items = sorted(
        by_key.values(),
        key=lambda r: (
            kind_order.index(r["kind"]) if r["kind"] in kind_order else 99,
            str(r.get("name") or ""),
        ),
    )
    counts = {k: 0 for k in kind_order}
    for r in items:
        k = str(r.get("kind") or "")
        if k in counts:
            counts[k] += 1
    disk_only = [
        {"kind": r["kind"], "name": r["name"], "path": r.get("path") or ""}
        for r in items
        if str(r.get("status") or "") == "仅落盘"
    ]
    ssot = factory_asset_ssot_mode()
    # §10：仅落盘默认 hard 阻断交付；soft 仅告警。一键补开始终可用。
    # 为什么：无 BOM 时整盘都会被标「仅落盘」——勿在架构未产出时误拦部署。
    deploy_blocked = bool(disk_only) and ssot == "hard" and bool(bom)
    return {
        "ok": True,
        "app_name": an,
        "app_root": str(root) if root else "",
        "counts": counts,
        "items": items,
        "disk_only": disk_only,
        "disk_only_count": len(disk_only),
        "asset_ssot_mode": ssot,
        "deploy_blocked": deploy_blocked,
        "actions": (
            [{"id": "backfill_bom", "label": "一键补开 BOM", "items": disk_only}]
            if disk_only
            else []
        ),
        "error": "" if (root or bom) else "app_root_missing",
    }


def factory_asset_ssot_mode() -> str:
    """工厂资产 SSOT 模式：``hard``（仅落盘阻断）| ``soft``（告警可过）。

    环境变量 ``AIPLAT_FACTORY_ASSET_SSOT``；未设或非法值默认 ``hard``（§10）。

    Returns:
        ``hard`` 或 ``soft``。
    """
    import os

    raw = str(os.environ.get("AIPLAT_FACTORY_ASSET_SSOT") or "hard").strip().lower()
    if raw in ("0", "off", "soft", "warn"):
        return "soft"
    return "hard"


def backfill_capability_bom(
    architecture: Any,
    items: Optional[Sequence[Mapping[str, Any]]] = None,
    *,
    reason: str = "disk_backfill",
) -> Dict[str, Any]:
    """把「仅落盘」资产补进 architecture.capability_bom（create）。

    Args:
        architecture: 架构 dict；可含 ``raw_output`` 文本 JSON。
        items: ``[{kind,name}]``；缺省时调用方应传入 disk_only 列表。
        reason: BOM 条目 reason 字段。

    Returns:
        ``{ok, architecture, added[{kind,name}], skipped, error}``。
    """
    arch = _coerce_architecture_dict(architecture)
    if not isinstance(arch, dict):
        return {
            "ok": False,
            "architecture": architecture,
            "added": [],
            "skipped": [],
            "error": "architecture_not_dict",
        }
    bom = arch.get("capability_bom")
    if not isinstance(bom, list):
        bom = []
        arch["capability_bom"] = bom
    existing = {
        f"{normalize_asset_kind(str(b.get('kind') or ''))}:{str(b.get('name') or '').strip()}"
        for b in bom
        if isinstance(b, Mapping)
    }
    added: List[Dict[str, str]] = []
    skipped: List[Dict[str, str]] = []
    for it in items or []:
        if not isinstance(it, Mapping):
            continue
        kind = normalize_asset_kind(str(it.get("kind") or ""))
        name = str(it.get("name") or "").strip()
        if not kind or not name or kind not in ASSET_KINDS:
            skipped.append({"kind": kind or "", "name": name, "reason": "invalid"})
            continue
        key = f"{kind}:{name}"
        if key in existing:
            skipped.append({"kind": kind, "name": name, "reason": "already_in_bom"})
            continue
        bom.append(
            {
                "kind": kind,
                "name": name,
                "bind_or_create": "create",
                "reason": str(reason or "disk_backfill")[:80],
            }
        )
        existing.add(key)
        added.append({"kind": kind, "name": name})
    arch["capability_bom"] = bom
    return {
        "ok": True,
        "architecture": arch,
        "added": added,
        "skipped": skipped,
        "error": "",
    }


def _coerce_architecture_dict(architecture: Any) -> Optional[Dict[str, Any]]:
    """把 architecture 产物（dict / raw_output JSON 文本）收成 dict。

    Args:
        architecture: 架构对象或包装。

    Returns:
        dict 或 None。
    """
    if isinstance(architecture, dict):
        raw = architecture.get("raw_output")
        if isinstance(raw, str) and raw.lstrip().startswith("{"):
            try:
                import json as _json

                parsed = _json.loads(raw)
                if isinstance(parsed, dict):
                    return parsed
            except Exception:
                logger.debug(
                    "architecture raw_output JSON parse skipped", exc_info=True
                )
        if "capability_bom" in architecture or "agents" in architecture:
            return dict(architecture)
        if isinstance(raw, str) and not raw.strip():
            return dict(architecture)
        return dict(architecture)
    if isinstance(architecture, str) and architecture.lstrip().startswith("{"):
        try:
            import json as _json

            parsed = _json.loads(architecture)
            return parsed if isinstance(parsed, dict) else None
        except Exception:
            return None
    return None


def promote_factory_assets_to_workspace(
    project_id: str,
    app_name: str,
    items: Optional[Sequence[Mapping[str, Any]]] = None,
    *,
    submit_for_review: bool = False,
    on_conflict: str = "skip",
) -> Dict[str, Any]:
    """工厂一键晋升到工作区（P4）。

    写入 ``~/.aiplat/{agents,skills,tools,mcps}`` 与 ``data/teams``；
    每项 ``admit(scope=workspace)``，默认 lifecycle=draft；
    ``submit_for_review=True`` → ready。审计 ``factory_promote``。
    **不**写 ``~/.aiplat/workflows``；Path0 媒体 Skill 默认 skip。

    Args:
        project_id: 工厂项目 id。
        app_name: app 名（常与 project_id 相同）。
        items: ``[{kind,name}]``；缺省扫描 app 全部可晋升项。
        submit_for_review: True 则 lifecycle=ready。
        on_conflict: ``skip`` | ``bump`` | ``overwrite_draft``。
    """
    import shutil

    pid = str(project_id or "").strip()
    an = str(app_name or pid).strip()
    conflict = str(on_conflict or "skip").strip().lower()
    if conflict not in {"skip", "bump", "overwrite_draft"}:
        conflict = "skip"
    lifecycle = "ready" if submit_for_review else "draft"

    root = _factory_app_root(an)
    if root is None:
        return {
            "ok": False,
            "stub": False,
            "error": "app_root_missing",
            "message": f"factory app not found: {an}",
            "project_id": pid,
            "app_name": an,
            "written": [],
            "skipped": [],
        }

    wanted: List[Dict[str, str]] = []
    if items:
        for it in items:
            if not isinstance(it, Mapping):
                continue
            kind = normalize_asset_kind(str(it.get("kind") or ""))
            name = str(it.get("name") or "").strip()
            if kind in ASSET_KINDS and name:
                wanted.append({"kind": kind, "name": name})
    else:
        for it in scan_app_assets(root):
            kind = normalize_asset_kind(str(it.get("kind") or ""))
            name = str(it.get("name") or "").strip()
            if kind in ASSET_KINDS and name:
                wanted.append({"kind": kind, "name": name})

    written: List[Dict[str, Any]] = []
    skipped: List[Dict[str, Any]] = []
    receipts: List[Dict[str, Any]] = []

    for it in wanted:
        kind, name = it["kind"], it["name"]
        if kind == "skill" and _is_path0_skill(name):
            skipped.append({"kind": kind, "name": name, "reason": "path0_skip"})
            continue
        src = _resolve_factory_item_src(root, kind, name)
        if src is None:
            skipped.append({"kind": kind, "name": name, "reason": "src_missing"})
            continue
        # 禁止 workflows 根
        if "/workflows/" in str(src).replace("\\", "/"):
            skipped.append({"kind": kind, "name": name, "reason": "workflows_forbidden"})
            continue

        dest_root = _workspace_kind_dir(kind)
        dest_root.mkdir(parents=True, exist_ok=True)
        dest_name = name

        if kind in {"agent", "skill", "mcp"}:
            dest = dest_root / dest_name
            exists = dest.exists()
        elif kind == "tool":
            dest = dest_root / (src.name if src.name.endswith(".draft") else f"{dest_name}.py")
            # 若源是 draft，目标保持 .py.draft
            if src.name.endswith(".py.draft"):
                dest = dest_root / f"{dest_name}.py.draft"
            else:
                dest = dest_root / f"{dest_name}.py"
            exists = dest.exists() or (dest_root / f"{dest_name}.py").exists() or (
                dest_root / f"{dest_name}.py.draft"
            ).exists()
        else:  # team
            dest = dest_root / f"{dest_name}.yaml"
            exists = dest.exists() or (dest_root / f"{dest_name}.yml").exists()

        if exists:
            if conflict == "skip":
                skipped.append({"kind": kind, "name": name, "reason": "conflict_skip"})
                continue
            if conflict == "bump":
                dest_name = _bump_name(name, dest_root, kind)
                if kind in {"agent", "skill", "mcp"}:
                    dest = dest_root / dest_name
                elif kind == "tool":
                    dest = dest_root / (
                        f"{dest_name}.py.draft" if src.name.endswith(".draft") else f"{dest_name}.py"
                    )
                else:
                    dest = dest_root / f"{dest_name}.yaml"
            elif conflict == "overwrite_draft":
                if kind == "tool" and (dest_root / f"{name}.py").is_file() and not str(src).endswith(".py.draft"):
                    # 工作区已有启用 .py：不覆盖
                    skipped.append({"kind": kind, "name": name, "reason": "enabled_tool_no_overwrite"})
                    continue
                # agent/skill/mcp/team：允许覆盖 draft 目录/文件

        try:
            if kind in {"agent", "skill", "mcp"}:
                if dest.exists():
                    shutil.rmtree(dest)
                shutil.copytree(src, dest)
            else:
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dest)
        except Exception as exc:
            skipped.append({"kind": kind, "name": name, "reason": f"copy_failed:{exc}"})
            continue

        # admit workspace
        admit_path = dest if kind in {"tool", "team"} else dest
        try:
            if kind == "team":
                rcpt = admit_team_asset(
                    dest_name, path=admit_path, scope="workspace", lifecycle=lifecycle,
                )
            else:
                rcpt = admit_capability_asset(
                    kind, dest_name, path=admit_path, scope="workspace", lifecycle=lifecycle,
                )
            receipts.append(rcpt)
        except Exception as exc:
            logger.warning("promote admit failed %s:%s: %s", kind, dest_name, exc, exc_info=True)
            rcpt = {"fail_code": FAIL_SCHEMA, "error": str(exc)}
            receipts.append(rcpt)

        written.append({
            "kind": kind,
            "name": dest_name,
            "src": str(src),
            "dest": str(dest),
            "lifecycle": lifecycle,
            "receipt_id": (rcpt or {}).get("receipt_id"),
            "mapped_tier": (rcpt or {}).get("mapped_tier"),
        })

    audit_path = _append_factory_promote_audit({
        "project_id": pid,
        "app_name": an,
        "submit_for_review": bool(submit_for_review),
        "on_conflict": conflict,
        "written": [{"kind": w["kind"], "name": w["name"], "dest": w["dest"]} for w in written],
        "skipped": list(skipped),
        "lifecycle": lifecycle,
    })

    return {
        "ok": True,
        "stub": False,
        "project_id": pid,
        "app_name": an,
        "lifecycle": lifecycle,
        "on_conflict": conflict,
        "written": written,
        "skipped": skipped,
        "receipts": receipts,
        "audit_path": audit_path,
        "workspace_visible": bool(written),  # 验收 8b：晋升后 draft 可见于工作区路径
    }


# Engine Skill 窄可引用子集（工厂可绑；排除生成管线元技能）
_ENGINE_BINDABLE_ALLOW = frozenset({
    "autoreview",
    "file_operations",
    "summarization",
    "translation",
    "text_generation",
    "information_search",
    "knowledge_query",
    "doc_query",
    "wiki_query",
    "code_review",
    "code-hygiene",
    "data_analysis",
    "browser_automation",
    "log_analyzer",
    "root_cause_analysis",
    "multi_doc_query",
    "knowledge_retrieval",
    "knowledge_ingest",
})


def _list_bindable_tools() -> List[str]:
    """ToolRegistry 为主；冷启动空时回退 ToolDiscovery 扫描（仍非 capability_registry）。"""
    names: List[str] = []
    try:
        # 为什么：harness→apps 禁止直导；经 CoreFacade（NORM-LAYER / F2）
        from core.api.core_facade import get_tool_registry

        names = list(get_tool_registry().list_tools() or [])
    except Exception:
        logger.debug("list_bindable tools registry failed", exc_info=True)
    if not names:
        try:
            # 为什么：harness→apps 禁止直导；经 CoreFacade（NORM-LAYER / F2）
            from core.api.core_facade import ToolDiscovery

            for d in ToolDiscovery().scan() or []:
                if isinstance(d, Mapping):
                    tid = str(d.get("id") or d.get("name") or "").strip()
                    if tid:
                        names.append(tid)
        except Exception:
            logger.debug("list_bindable tools discovery failed", exc_info=True)
    return sorted({str(n).strip() for n in names if str(n).strip()})


def _list_bindable_mcp_tools() -> List[str]:
    """MCP 已连接/gated 面 ∩ allowlist → ``mcp.{server}.{tool}``。"""
    out: List[str] = []
    seen: set[str] = set()
    try:
        from core.harness.maintenance import asset_compat as ac
        from core.management.mcp_manager import MCPManager
    except Exception:
        logger.debug("list_bindable mcp import failed", exc_info=True)
        return []

    servers: List[Any] = []
    for scope in (None, "workspace"):
        try:
            mgr = MCPManager() if scope is None else MCPManager(scope="workspace")
            servers.extend(list(mgr.list_servers() or []))
        except Exception:
            logger.debug("mcp list_servers skipped scope=%s", scope, exc_info=True)

    for srv in servers:
        name = str(getattr(srv, "name", "") or "").strip()
        if not name:
            continue
        try:
            mdir = ac.resolve_mcp_dir_from_info(srv) or ac.resolve_mcp_dir(name)
            if mdir is None:
                continue
            compat = ac.read_mcp_compat(mdir) or ac.compute_mcp_compat(mdir)
            tier = str((compat or {}).get("tier") or (compat or {}).get("connection_status") or "")
            if tier not in {getattr(ac, "TIER_CONNECTED", "connected"), getattr(ac, "TIER_GATED", "gated")}:
                # 也接受 connection_status 字段
                st = str((compat or {}).get("connection_status") or "")
                if st not in {"connected", "gated"}:
                    continue
            allow, _pol = ac.resolve_mcp_policy_allowlist(mdir)
            for tool in allow or []:
                t = str(tool).strip()
                if not t:
                    continue
                key = f"mcp.{name}.{t}"
                if key not in seen:
                    seen.add(key)
                    out.append(key)
        except Exception:
            logger.debug("list_bindable mcp server=%s failed", name, exc_info=True)
    return sorted(out)


def _list_bindable_engine_skills() -> List[str]:
    """Engine Skill 窄可引用子集（allowlist ∩ 磁盘存在）。"""
    found: List[str] = []
    try:
        engine = Path(__file__).resolve().parents[2] / "engine" / "skills"
        if not engine.is_dir():
            return []
        for name in sorted(_ENGINE_BINDABLE_ALLOW):
            if (engine / name / "SKILL.md").is_file():
                found.append(name)
    except Exception:
        logger.debug("list_bindable engine_skills failed", exc_info=True)
    return found


def list_bindable_capabilities(kinds: Optional[Sequence[str]] = None) -> Dict[str, Any]:
    """运行时注册表投影：HANDLERS + ToolRegistry + MCP∩allowlist + 窄 Engine Skill。

    Args:
        kinds: 可选过滤 media|tools|mcp_tools|engine_skills。

    Notes:
        禁止把 ``capability_registry.yaml`` 当可绑真源。
    """
    want = {str(k).strip() for k in (kinds or []) if str(k).strip()} or None
    out: Dict[str, Any] = {
        "media": [],
        "tools": [],
        "mcp_tools": [],
        "engine_skills": [],
    }
    try:
        # 为什么：harness→apps 禁止直导；经 CoreFacade（NORM-LAYER / F2）
        from core.api.core_facade import list_platform_media_skill_names

        catalog = list_platform_media_skill_names()
        out["media"] = list(catalog.get("all") or catalog.get("canonical") or [])
    except Exception:
        logger.debug("list_bindable media failed", exc_info=True)
    out["tools"] = _list_bindable_tools()
    out["mcp_tools"] = _list_bindable_mcp_tools()
    out["engine_skills"] = _list_bindable_engine_skills()
    if want:
        return {k: v for k, v in out.items() if k in want}
    return out


def list_factory_bindable_assets(
    kinds: Optional[Sequence[str]] = None,
) -> Dict[str, Any]:
    """工厂核 API：可 bind 资产扁平列表（平台 Skill/Tool/MCP）。

    叙事上不再称「Path0 特权」；媒体包 Skill 记为 ``kind=skill``（若启用）。

    Args:
        kinds: 可选 ``skill|tool|mcp``；缺省全开。

    Returns:
        ``{ok, items[{kind,name,source}], counts, by_kind}``。
    """
    raw = list_bindable_capabilities()
    want = {str(k).strip().lower() for k in (kinds or []) if str(k).strip()} or {
        "skill",
        "tool",
        "mcp",
    }
    # 兼容旧 kinds 过滤器名
    if "media" in want:
        want.add("skill")
    if "tools" in want:
        want.add("tool")
    if "mcp_tools" in want:
        want.add("mcp")
    if "engine_skills" in want:
        want.add("skill")

    items: List[Dict[str, str]] = []
    seen: set = set()
    by_kind: Dict[str, List[str]] = {"skill": [], "tool": [], "mcp": []}

    def _add(kind: str, name: str, source: str) -> None:
        n = str(name or "").strip()
        if not n or kind not in want:
            return
        key = f"{kind}:{n}"
        if key in seen:
            return
        seen.add(key)
        items.append({"kind": kind, "name": n, "source": source})
        by_kind.setdefault(kind, []).append(n)

    for n in raw.get("media") or []:
        _add("skill", n, "media")
    for n in raw.get("engine_skills") or []:
        _add("skill", n, "engine_skills")
    for n in raw.get("tools") or []:
        _add("tool", n, "tools")
    for n in raw.get("mcp_tools") or []:
        _add("mcp", n, "mcp_tools")

    counts = {k: len(v) for k, v in by_kind.items() if v}
    return {
        "ok": True,
        "items": items,
        "counts": counts,
        "by_kind": by_kind,
        "bindable": raw,
    }


def parse_skill_test_contract(skill_md: str) -> Dict[str, Any]:
    """从 SKILL.md frontmatter 解析最小 ``test_contract``（§B.1）。

    支持字段：
    - ``test_contract.assert_allowlist`` / ``assert_allowlist``
    - ``test_contract.require_fixture_kinds`` / ``require_fixture_kinds``

    Args:
        skill_md: SKILL.md 全文。

    Returns:
        ``{ok, assert_allowlist, require_fixture_kinds, raw}``；无 frontmatter 则空表。
    """
    out: Dict[str, Any] = {
        "ok": True,
        "assert_allowlist": [],
        "require_fixture_kinds": [],
        "raw": {},
    }
    text = str(skill_md or "")
    if not text.lstrip().startswith("---"):
        return out
    try:
        import yaml  # type: ignore
    except Exception:
        return {**out, "ok": False, "reason": "yaml_unavailable"}
    m = re.match(r"^---\s*\n([\s\S]*?)\n---\s*\n?", text)
    if not m:
        return out
    try:
        fm = yaml.safe_load(m.group(1)) or {}
    except Exception:
        return {**out, "ok": False, "reason": "yaml_parse_error"}
    if not isinstance(fm, dict):
        return out
    tc = fm.get("test_contract") if isinstance(fm.get("test_contract"), dict) else {}
    allow = tc.get("assert_allowlist") if tc else fm.get("assert_allowlist")
    fixtures = tc.get("require_fixture_kinds") if tc else fm.get("require_fixture_kinds")
    if isinstance(allow, list):
        out["assert_allowlist"] = [str(x).strip() for x in allow if str(x).strip()]
    if isinstance(fixtures, list):
        out["require_fixture_kinds"] = [
            str(x).strip() for x in fixtures if str(x).strip()
        ]
    out["raw"] = dict(tc) if tc else {}
    return out


def enrich_true_test_asserts_from_skill_contracts(
    questions: Sequence[Mapping[str, Any]],
    *,
    skill_bodies: Optional[Mapping[str, str]] = None,
    agent_app_raw: str = "",
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """按 Skill ``test_contract`` 裁剪/告警断言针（§B.1；默认 warn，不阶段失败）。

    Args:
        questions: test_questions 列表。
        skill_bodies: 可选 ``{skill_name: SKILL.md}``。
        agent_app_raw: 可选 agent_app 原文；无 skill_bodies 时解析。

    Returns:
        ``(新列表, meta{dropped,warnings,checked})``。
    """
    bodies = dict(skill_bodies or {})
    if not bodies and agent_app_raw:
        bodies = skill_bodies_from_agent_app_text(agent_app_raw)
    meta: Dict[str, Any] = {
        "ok": True,
        "checked": 0,
        "dropped": [],
        "warnings": [],
    }
    out: List[Dict[str, Any]] = []
    for q in questions or []:
        if not isinstance(q, Mapping):
            continue
        q2 = dict(q)
        inv = q2.get("invoke") if isinstance(q2.get("invoke"), dict) else {}
        skill = str(
            inv.get("skill") or q2.get("target_skill") or q2.get("skill") or ""
        ).strip()
        body = bodies.get(skill) if skill else None
        if not body:
            out.append(q2)
            continue
        contract = parse_skill_test_contract(body)
        allow = {
            str(x).strip().lower()
            for x in (contract.get("assert_allowlist") or [])
            if str(x).strip()
        }
        fixture_kinds = [
            str(x).strip().lower()
            for x in (contract.get("require_fixture_kinds") or [])
            if str(x).strip()
        ]
        meta["checked"] += 1
        asserts = q2.get("asserts")
        if allow and isinstance(asserts, list):
            kept: List[Any] = []
            qid = str(q2.get("id") or "?")
            for a in asserts:
                if not isinstance(a, dict):
                    kept.append(a)
                    continue
                typ = str(a.get("type") or "").strip().lower()
                # 横切 platform.* 始终放行
                if typ.startswith("platform."):
                    kept.append(a)
                    continue
                needle = str(a.get("text") or a.get("value") or a.get("field") or "").strip()
                needle_l = needle.lower()
                # allowlist 命中 type 或 needle 均可
                if typ in allow or needle_l in allow or any(
                    n in needle_l for n in allow if len(n) >= 3
                ):
                    kept.append(a)
                    continue
                meta["dropped"].append(f"{qid}:{typ}:{needle[:40]}")
                meta["warnings"].append(
                    f"assert_not_in_contract:{qid}:{skill}:{needle[:40] or typ}"
                )
            q2["asserts"] = kept
        if fixture_kinds:
            blob = " ".join(
                [
                    str(q2.get("question") or ""),
                    str(q2.get("fixture") or ""),
                    str(q2.get("fixture_kind") or ""),
                    json.dumps(inv.get("params") or {}, ensure_ascii=False),
                ]
            ).lower()
            missing = [fk for fk in fixture_kinds if fk not in blob]
            if missing:
                meta["warnings"].append(
                    f"fixture_kind_missing:{q2.get('id') or '?'}:{skill}:{','.join(missing)}"
                )
        out.append(q2)
    return out, meta


def enrich_true_test_asserts_from_skill_contracts(
    questions: Sequence[Mapping[str, Any]],
    *,
    skill_bodies: Optional[Mapping[str, str]] = None,
    agent_app_raw: str = "",
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """按 Skill ``test_contract`` 裁剪/告警断言针（§B.1；默认 warn，不阶段失败）。

    Args:
        questions: test_questions 列表。
        skill_bodies: 可选 ``{skill_name: SKILL.md}``。
        agent_app_raw: 可选 agent_app 原文；无 skill_bodies 时解析。

    Returns:
        ``(新列表, meta{dropped,warnings,checked})``。
    """
    bodies = dict(skill_bodies or {})
    if not bodies and agent_app_raw:
        bodies = skill_bodies_from_agent_app_text(agent_app_raw)
    meta: Dict[str, Any] = {
        "ok": True,
        "checked": 0,
        "dropped": [],
        "warnings": [],
    }
    out: List[Dict[str, Any]] = []
    for q in questions or []:
        if not isinstance(q, Mapping):
            continue
        q2 = dict(q)
        inv = q2.get("invoke") if isinstance(q2.get("invoke"), dict) else {}
        skill = str(
            inv.get("skill") or q2.get("target_skill") or q2.get("skill") or ""
        ).strip()
        body = bodies.get(skill) if skill else None
        if not body:
            out.append(q2)
            continue
        contract = parse_skill_test_contract(body)
        allow = {
            str(x).strip().lower()
            for x in (contract.get("assert_allowlist") or [])
            if str(x).strip()
        }
        fixture_kinds = [
            str(x).strip().lower()
            for x in (contract.get("require_fixture_kinds") or [])
            if str(x).strip()
        ]
        meta["checked"] += 1
        asserts = q2.get("asserts")
        if allow and isinstance(asserts, list):
            kept: List[Any] = []
            qid = str(q2.get("id") or "?")
            for a in asserts:
                if not isinstance(a, dict):
                    kept.append(a)
                    continue
                typ = str(a.get("type") or "").strip().lower()
                # 横切 platform.* 始终放行
                if typ.startswith("platform."):
                    kept.append(a)
                    continue
                needle = str(a.get("text") or a.get("value") or a.get("field") or "").strip()
                needle_l = needle.lower()
                # allowlist 命中 type 或 needle 均可
                if typ in allow or needle_l in allow or any(
                    n in needle_l for n in allow if len(n) >= 3
                ):
                    kept.append(a)
                    continue
                meta["dropped"].append(f"{qid}:{typ}:{needle[:40]}")
                meta["warnings"].append(
                    f"assert_not_in_contract:{qid}:{skill}:{needle[:40] or typ}"
                )
            q2["asserts"] = kept
        if fixture_kinds:
            blob = " ".join(
                [
                    str(q2.get("question") or ""),
                    str(q2.get("fixture") or ""),
                    str(q2.get("fixture_kind") or ""),
                    json.dumps(inv.get("params") or {}, ensure_ascii=False),
                ]
            ).lower()
            missing = [fk for fk in fixture_kinds if fk not in blob]
            if missing:
                meta["warnings"].append(
                    f"fixture_kind_missing:{q2.get('id') or '?'}:{skill}:{','.join(missing)}"
                )
        out.append(q2)
    return out, meta


def format_bindable_catalog_prompt(
    kinds: Optional[Sequence[str]] = None,
    *,
    max_per_kind: int = 40,
) -> str:
    """生成注入 agent_engineering 的可绑目录块（默认 media + tools）。

    Args:
        kinds: 默认 ``("media", "tools")``。
        max_per_kind: 每类最多列出条数。
    """
    use = list(kinds) if kinds else ["media", "tools"]
    cat = list_bindable_capabilities(use)
    lines = [
        "## Bindable capability catalog (runtime projection)",
        "Reuse model: Bind (platform assets) → Create (BOM open + land).",
        "Bind/remap only names from this list. Do NOT invent unlisted skill names.",
        "Media skills (if enabled) are normal bindable platform skills — not a Path0 privilege layer.",
        "Do NOT treat capability_registry.yaml as a bind catalog.",
    ]
    for k in use:
        items = list(cat.get(k) or [])[: max(1, int(max_per_kind))]
        lines.append(f"### {k} ({len(cat.get(k) or [])})")
        if items:
            lines.append(", ".join(str(x) for x in items))
        else:
            lines.append("(empty)")
    return "\n".join(lines)


def load_asset_boundary_rules(path: Optional[str] = None) -> Dict[str, Any]:
    """读取 ``asset_boundary_rules.yaml``（委托 ``asset_boundary``；P1 三处消费）。

    Args:
        path: 可选覆盖路径；默认同目录 YAML。
    """
    from core.harness.maintenance.asset_boundary import load_asset_boundary_rules as _load

    return _load(path=path)


def get_factory_skill_policy() -> Dict[str, Any]:
    """工厂 Skill 策略（invent lifecycle / role remap）；见 YAML ``factory_skill_policy``。"""
    from core.harness.maintenance.asset_boundary import get_factory_skill_policy as _get

    return _get()


def get_true_test_role_signals() -> Dict[str, Dict[str, List[str]]]:
    """测真用例 → Path0 role 结构化信号（YAML ``true_test_role_signals``）。

    Returns:
        ``{role: {modalities|assert_needles|…: [...]}}``。
    """
    from core.harness.maintenance.asset_boundary import get_true_test_role_signals as _get

    return _get()


def get_true_test_enrich_gates() -> Dict[str, Any]:
    """测真 enrich 平台门 + 通用 fixture 别名（YAML ``true_test_enrich_gates``）。

    Returns:
        token 列表与 ``fixture_aliases``。
    """
    from core.harness.maintenance.asset_boundary import get_true_test_enrich_gates as _get

    return _get()


def get_media_pack_field_policy() -> Dict[str, Any]:
    """媒体 pack 字段别名 / 归属 role（YAML ``media_pack_field_policy``）。

    Returns:
        ``{agent_field_aliases|sop_input_key_aliases|field_owner_roles}``。
    """
    from core.harness.maintenance.asset_boundary import get_media_pack_field_policy as _get

    return _get()


def default_platform_skill_for_role(role: str) -> Optional[str]:
    """Path0 ``default_by_role[role]``（Harness 勿写死聚合 Skill 实名）。

    Args:
        role: 如 ``aggregator``。
    """
    from core.harness.maintenance.asset_boundary import (
        default_platform_skill_for_role as _def,
    )

    return _def(role)


def platform_media_skills_for_role(role: str) -> set:
    """带指定 Path0 role 的 skill 名集合（canonical + alias）。

    Args:
        role: 角色名。
    """
    from core.harness.maintenance.asset_boundary import (
        platform_media_skills_for_role as _names,
    )

    return _names(role)


def match_boundary_rule(text: str, *, expect_kind: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """按信号匹配一条边界规则（Hint / BOM 闸门 / admit 共用）。

    为什么：Agent reason 常同时含「责任单元/编排」与「多步」；若只取 YAML 第一条
    ``multi_step_sop_is_skill`` 会误报 ``boundary_kind_mismatch``。有
    ``expect_kind`` 时优先返回与声明 kind 一致的规则。

    Args:
        text: BOM reason / 产物描述。
        expect_kind: 可选；若产物 kind 与规则 expect 冲突则返回带 fail_code 的命中。
    """
    blob = str(text or "")
    packed = load_asset_boundary_rules()
    agreeing: Optional[Dict[str, Any]] = None
    conflicting: Optional[Dict[str, Any]] = None
    for rule in packed.get("rules") or []:
        if not isinstance(rule, Mapping):
            continue
        signals = rule.get("signals_any") if isinstance(rule.get("signals_any"), list) else []
        if not any(str(s) in blob for s in signals):
            continue
        hit = dict(rule)
        ek = str(rule.get("expect_kind") or "")
        if expect_kind and ek and str(expect_kind) != ek:
            hit["mismatch"] = True
            hit["actual_kind"] = expect_kind
            hit["fail_code"] = rule.get("fail_code") or FAIL_BOUNDARY
            if conflicting is None:
                conflicting = hit
            continue
        if agreeing is None:
            agreeing = hit
        # 无 expect_kind：保持「首条命中」语义（Hint / 文案）
        if not expect_kind:
            return hit
    if agreeing is not None:
        return agreeing
    return conflicting
