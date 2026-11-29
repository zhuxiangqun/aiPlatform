"""生成 Agent 档案基因座 factory.agent_profile.v1（D.factory）。

非目标：不热改生成物运行时；不改全局选模；不宣称 E5。
批准后仅写 agent 回执 JSON，供 skill_assembly 引用对照。
"""
from __future__ import annotations

import json
import logging
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

from core.utils.paths import get_aiplat_home

logger = logging.getLogger("aiplat.digital_human.factory_genome")

FACTORY_AGENT_PROFILE_GENOME_ID = "factory.agent_profile.v1"

TOOL_POLICIES = ("platform_default", "whitelist_strict", "readonly")
ASSEMBLY_MODES = ("declared_only", "declared_plus_required")
HITL_DEFAULTS = ("require_human_gate", "receipt_ok")


def factory_agent_profile_genome_spec() -> Dict[str, Any]:
    """返回生成 Agent 档案 Genome 契约。

    Returns:
        可 register_genome 的字典。
    """
    return {
        "genome_id": FACTORY_AGENT_PROFILE_GENOME_ID,
        "domain_id": "D.factory",
        "target": "factory.generated_agent_profile",
        "representation": "discrete",
        "fields": [
            {"name": "tool_policy", "type": "enum", "values": list(TOOL_POLICIES)},
            {
                "name": "skill_assembly_mode",
                "type": "enum",
                "values": list(ASSEMBLY_MODES),
            },
            {"name": "hitl_default", "type": "enum", "values": list(HITL_DEFAULTS)},
        ],
        "constraints": [
            "must_not_change_best_model_for_purpose",
            "receipt_only_on_apply",
            "no_hot_reload_runtime",
        ],
        "owner": "platform-oncall",
        "evaluation_profile": "generated_artifact_wiring_v1",
        "rollback": "versioned_config",
        "risk_class": "low",
        "mutable": True,
        "pilot": False,
        "factory_genome": True,
    }


def register_factory_agent_profile_genome(*, persist: bool = True) -> Dict[str, Any]:
    """登记 factory.agent_profile.v1。

    Args:
        persist: 是否落盘。
    """
    from core.harness.evo_compute.genome_registry import register_genome

    return register_genome(factory_agent_profile_genome_spec(), persist=persist)


def default_factory_genes() -> Dict[str, str]:
    """生成物默认保守档。"""
    return {
        "tool_policy": "platform_default",
        "skill_assembly_mode": "declared_only",
        "hitl_default": "require_human_gate",
    }


def _receipt_path(agent_id: str) -> Path:
    aid = "".join(
        c if c.isalnum() or c in "._-" else "_" for c in (agent_id or "unknown")
    )[:64]
    return (
        Path(get_aiplat_home())
        / "digital_human"
        / "factory_agent_profiles"
        / f"{aid}.json"
    )


def write_factory_profile_receipt(
    *,
    agent_id: str,
    genes: Dict[str, Any],
    skill_ids: Optional[Sequence[str]] = None,
    proposal_id: str = "",
) -> Dict[str, Any]:
    """写入生成 Agent 档案回执。

    Args:
        agent_id: 生成物 agent id。
        genes: 等位基因。
        skill_ids: 声明技能。
        proposal_id: 提案 id。
    """
    aid = (agent_id or "").strip() or "unknown"
    clean = default_factory_genes()
    if str(genes.get("tool_policy") or "") in TOOL_POLICIES:
        clean["tool_policy"] = str(genes["tool_policy"])
    if str(genes.get("skill_assembly_mode") or "") in ASSEMBLY_MODES:
        clean["skill_assembly_mode"] = str(genes["skill_assembly_mode"])
    if str(genes.get("hitl_default") or "") in HITL_DEFAULTS:
        clean["hitl_default"] = str(genes["hitl_default"])
    skills = [str(s).strip() for s in (skill_ids or []) if str(s).strip()][:40]
    row = {
        "schema": "aiplat.dh_factory_agent_profile.v1",
        "genome_id": FACTORY_AGENT_PROFILE_GENOME_ID,
        "domain_id": "D.factory",
        "agent_id": aid,
        "genes": clean,
        "skill_ids": skills,
        "proposal_id": (proposal_id or "").strip(),
        "ts": int(time.time()),
        "production_model_changed": False,
        "production_write": False,
        "e5_claimed": False,
        "note": "receipt only; no runtime hot-reload; no best_model_for_purpose change",
    }
    path = _receipt_path(aid)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(row, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"ok": True, "path": str(path), "receipt": row, "production_model_changed": False}


def load_factory_profile_receipt(*, agent_id: str) -> Optional[Dict[str, Any]]:
    """读取生成 Agent 档案回执。

    Args:
        agent_id: agent id。
    """
    path = _receipt_path(agent_id)
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        logger.debug("factory profile unreadable %s", path, exc_info=True)
        return None
    return data if isinstance(data, dict) else None


def void_factory_profile_receipt(*, agent_id: str, reason: str = "") -> Dict[str, Any]:
    """作废生成 Agent 档案回执。

    Args:
        agent_id: agent id。
        reason: 原因。
    """
    path = _receipt_path(agent_id)
    if not path.is_file():
        return {"ok": True, "voided": False, "reason": "absent"}
    bak = path.with_suffix(path.suffix + f".bak.{int(time.time())}")
    try:
        path.replace(bak)
    except OSError as e:
        return {"ok": False, "reason": str(e)[:120]}
    return {
        "ok": True,
        "voided": True,
        "backup": str(bak),
        "void_reason": (reason or "")[:200],
        "production_model_changed": False,
    }


def propose_factory_agent_profile(
    *,
    agent_id: str,
    skill_ids: Optional[Sequence[str]] = None,
    genes: Optional[Dict[str, Any]] = None,
    tenant_id: str = "",
    session_id: str = "",
) -> Dict[str, Any]:
    """登记 Genome（若缺）并创建 factory_genome 待批。

    Args:
        agent_id: 生成物 id。
        skill_ids: 声明技能。
        genes: 显式 genes；缺省保守默认。
        tenant_id: 租户。
        session_id: 会话。
    """
    from core.harness.digital_human.evolution_proposals import (
        STATUS_HUMAN_GATE,
        create_evolution_proposal,
        list_evolution_proposals,
    )
    from core.harness.evo_compute.genome_registry import get_genome

    aid = (agent_id or "").strip()
    if not aid:
        return {"ok": False, "reason": "agent_id_required", "e5_claimed": False}

    if not get_genome(FACTORY_AGENT_PROFILE_GENOME_ID).get("ok"):
        register_factory_agent_profile_genome(persist=True)

    for row in list_evolution_proposals(kind="factory_genome", limit=80):
        if str(row.get("status") or "") != STATUS_HUMAN_GATE:
            continue
        pl = row.get("payload") if isinstance(row.get("payload"), dict) else {}
        if str(pl.get("agent_id") or "") == aid:
            return {
                "ok": True,
                "deduped": True,
                "proposal": row,
                "production_model_changed": False,
                "e5_claimed": False,
            }

    g = dict(genes or default_factory_genes())
    skills = [str(s).strip() for s in (skill_ids or []) if str(s).strip()][:40]
    return create_evolution_proposal(
        kind="factory_genome",
        title=f"生成 Agent 档案：{aid[:40]}",
        summary=(
            f"为 {aid} 登记 factory.agent_profile.v1 回执档；"
            "批准不热更新运行时、不改全局选模。"
        ),
        payload={
            "genome_id": FACTORY_AGENT_PROFILE_GENOME_ID,
            "domain_id": "D.factory",
            "agent_id": aid,
            "genes": g,
            "skill_ids": skills,
            "fingerprint": f"factory:{aid}:{g.get('tool_policy')}:{g.get('hitl_default')}",
            "guidance": "同意→写 factory_agent_profiles 回执；拒绝→丢弃",
        },
        tenant_id=(tenant_id or "default").strip() or "default",
        session_id=session_id,
        status=STATUS_HUMAN_GATE,
    )


def list_lifeform_genome_briefs() -> List[Dict[str, Any]]:
    """顾问/工厂/FDE/评测已登记 Genome 简表（仪表用）。

    Returns:
        含 genome_id / domain_id / registered 的短列表。
    """
    from core.harness.digital_human.consultant_persona_genome import (
        CONSULTANT_PERSONA_GENOME_ID,
    )
    from core.harness.digital_human.eval_retest_genome import (
        EVAL_RETEST_POLICY_GENOME_ID,
    )
    from core.harness.digital_human.fde_evidence_genome import (
        FDE_EVIDENCE_ORDER_GENOME_ID,
    )
    from core.harness.evo_compute.genome_registry import get_genome

    rows = []
    for gid, domain in (
        (CONSULTANT_PERSONA_GENOME_ID, "D.interaction"),
        (FACTORY_AGENT_PROFILE_GENOME_ID, "D.factory"),
        (FDE_EVIDENCE_ORDER_GENOME_ID, "D.fde"),
        (EVAL_RETEST_POLICY_GENOME_ID, "D.eval"),
    ):
        g = get_genome(gid)
        rows.append(
            {
                "genome_id": gid,
                "domain_id": domain,
                "registered": bool(g.get("ok")),
                "e5_claimed": False,
            }
        )
    return rows


def lifeform_genome_brief_line() -> str:
    """简报一行：顾问/工厂/FDE/评测基因登记态。"""
    parts = []
    for row in list_lifeform_genome_briefs():
        gid = str(row.get("genome_id") or "")
        short = gid.split(".")[0] if gid else "?"
        mark = "已登记" if row.get("registered") else "未登记"
        parts.append(f"{short}={mark}")
    body = "；".join(parts) if parts else "无"
    return f"生命体基因座: {body}（批准只写回执；不改全局选模）"


def lifeform_genome_brief_line() -> str:
    """简报一行：顾问/工厂基因座是否已登记。"""
    parts = []
    for row in list_lifeform_genome_briefs():
        flag = "已登记" if row.get("registered") else "未登记"
        parts.append(f"{row.get('genome_id')}({flag})")
    body = "；".join(parts) if parts else "无"
    return f"生命体基因座: {body}（批准仅回执；不改全局选模）"
