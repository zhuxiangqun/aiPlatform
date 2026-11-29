"""顾问人格基因座 consultant.persona.v1（D.interaction）。

非目标：不改 best_model_for_purpose；不自动切流；不宣称 E5。
批准后仅写租户回执 JSON，供装配/对照；热路径默认仍读笔记与 AGENT 规矩。
"""
from __future__ import annotations

import json
import logging
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from core.utils.paths import get_aiplat_home

logger = logging.getLogger("aiplat.digital_human.persona_genome")

CONSULTANT_PERSONA_GENOME_ID = "consultant.persona.v1"

# 离散等位基因（白名单）
ANSWER_STYLES = ("concise", "balanced", "detailed")
NAME_PREFS = ("menu_first", "path_ok")
SPEECH_REGS = ("plain_speech", "technical_ok")
# 工具策略档：对照 ControlProfile.tool_whitelist；批准仅回执，不热改 preset
TOOL_POLICIES = ("none", "status_readonly", "evolution_ops")

# L3 对照白名单：符号能力桶（≠ 真实 ControlProfile.tool_whitelist 写入）
PERSONA_TOOL_POLICY_COMPARE: Dict[str, List[str]] = {
    "none": [],
    "status_readonly": [
        "dh.status_brief",
        "dh.platform_status",
        "dh.list_personal_notes",
    ],
    "evolution_ops": [
        "dh.status_brief",
        "dh.platform_status",
        "dh.list_personal_notes",
        "evo.list_proposals",
        "evo.approve_proposal",
        "evo.reject_proposal",
        "evo.scan_domains",
    ],
}


def consultant_persona_genome_spec() -> Dict[str, Any]:
    """返回顾问人格 Genome 契约（只读规格）。

    Returns:
        可交给 register_genome 的字典。
    """
    return {
        "genome_id": CONSULTANT_PERSONA_GENOME_ID,
        "domain_id": "D.interaction",
        "target": "interaction.consultant_persona",
        "representation": "discrete",
        "fields": [
            {
                "name": "answer_style",
                "type": "enum",
                "values": list(ANSWER_STYLES),
            },
            {
                "name": "name_preference",
                "type": "enum",
                "values": list(NAME_PREFS),
            },
            {
                "name": "speech_register",
                "type": "enum",
                "values": list(SPEECH_REGS),
            },
            {
                "name": "tool_policy",
                "type": "enum",
                "values": list(TOOL_POLICIES),
            },
        ],
        "constraints": [
            "must_not_change_best_model_for_purpose",
            "receipt_only_on_apply",
            "must_not_rewrite_control_profile",
        ],
        "owner": "platform-oncall",
        "evaluation_profile": "consultant_habit_replay_v1",
        "rollback": "versioned_config",
        "risk_class": "low",
        "mutable": True,
        "pilot": False,
        "interaction_genome": True,
    }


def register_consultant_persona_genome(*, persist: bool = True) -> Dict[str, Any]:
    """登记 consultant.persona.v1 到 Genome Registry。

    Args:
        persist: 是否落盘 AIPLAT_HOME。
    """
    from core.harness.evo_compute.genome_registry import register_genome

    return register_genome(consultant_persona_genome_spec(), persist=persist)


def _persona_receipt_path(tenant_id: str) -> Path:
    tid = (tenant_id or "default").strip() or "default"
    safe = "".join(c if c.isalnum() or c in "._-" else "_" for c in tid)[:64]
    return Path(get_aiplat_home()) / "digital_human" / "persona_genes" / f"{safe}.json"


def draft_persona_genes_from_notes(*, tenant_id: str = "") -> Dict[str, Any]:
    """从个人笔记启发式起草 genes（不落盘、不改选模）。

    Args:
        tenant_id: 租户。

    Returns:
        genes + 来源说明；诚实锁字段。
    """
    tid = (tenant_id or "default").strip() or "default"
    notes = ""
    try:
        from core.apps.digital_human.service.consultant_personal import load_personal_notes

        notes = str(load_personal_notes(tenant_id=tid) or "")
    except Exception:
        logger.debug("load_personal_notes failed tenant=%s", tid, exc_info=True)
    blob = notes.lower()
    style = "balanced"
    if any(k in notes for k in ("精简", "太长", "太啰嗦", "简单点", "短一点", "少说两句")):
        style = "concise"
    elif any(k in notes for k in ("详细", "展开讲", "多说一点")):
        style = "detailed"
    tool_policy = "none"
    if any(k in notes for k in ("进化提案", "批准进化", "扫描领域", "工具调用", "用工具")):
        tool_policy = "evolution_ops"
    elif any(k in notes for k in ("查状态", "只读", "看一眼状态", "别改配置")):
        tool_policy = "status_readonly"
    # 产品硬要求：默认菜单名优先 + 白话；工具默认 none（空白名单档）
    genes = {
        "answer_style": style if style in ANSWER_STYLES else "balanced",
        "name_preference": "menu_first",
        "speech_register": "plain_speech",
        "tool_policy": tool_policy if tool_policy in TOOL_POLICIES else "none",
    }
    return {
        "ok": True,
        "genome_id": CONSULTANT_PERSONA_GENOME_ID,
        "domain_id": "D.interaction",
        "tenant_id": tid,
        "genes": genes,
        "source": "habit_notes_heuristic",
        "notes_chars": len(notes),
        "notes_signal": bool(blob.strip()),
        "production_model_changed": False,
        "production_write": False,
        "e5_claimed": False,
        "certified": False,
    }


def load_persona_gene_receipt(*, tenant_id: str = "") -> Optional[Dict[str, Any]]:
    """读取已批准的人格基因回执。

    Args:
        tenant_id: 租户。
    """
    path = _persona_receipt_path(tenant_id)
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        logger.debug("persona receipt unreadable %s", path, exc_info=True)
        return None
    return data if isinstance(data, dict) else None


def compare_persona_tool_whitelist(tool_policy: str) -> List[str]:
    """将 tool_policy 档映射为对照白名单（只读；不写 ControlProfile）。

    Args:
        tool_policy: none / status_readonly / evolution_ops。

    Returns:
        符号能力桶列表；未知档回落为 none（空列表）。
    """
    key = str(tool_policy or "").strip()
    if key not in PERSONA_TOOL_POLICY_COMPARE:
        return list(PERSONA_TOOL_POLICY_COMPARE["none"])
    return list(PERSONA_TOOL_POLICY_COMPARE[key])


def _active_control_profile_whitelist_snapshot() -> Optional[List[str]]:
    """只读快照当前 ControlProfile.tool_whitelist（不改写）。"""
    try:
        from core.harness.meta.profile_registry import get_active_profile

        profile = get_active_profile()
        wl = getattr(profile, "tool_whitelist", None)
        if wl is None:
            return None
        return [str(x) for x in list(wl)[:80]]
    except Exception:
        logger.debug("active ControlProfile whitelist snapshot failed", exc_info=True)
        return None


def probe_persona_receipt_whitelist(*, tenant_id: str = "") -> Dict[str, Any]:
    """L3：读人格回执 → tool_policy 对照白名单（只读；禁改选模 / ControlProfile）。

    Args:
        tenant_id: 租户。

    Returns:
        compare 草稿 + 诚实锁；applied / control_profile_touched 恒 false。
    """
    from core.harness.evo_compute.genome_registry import get_genome
    from core.harness.knowledge.domain_router import DomainRouter

    tid = (tenant_id or "").strip() or DomainRouter.default_tenant()
    registered = bool(get_genome(CONSULTANT_PERSONA_GENOME_ID).get("ok"))
    receipt = load_persona_gene_receipt(tenant_id=tid)
    genes: Dict[str, Any] = {}
    if isinstance(receipt, dict) and isinstance(receipt.get("genes"), dict):
        genes = dict(receipt.get("genes") or {})
    policy = str(genes.get("tool_policy") or "none")
    if policy not in TOOL_POLICIES:
        policy = "none"
    compare_wl = compare_persona_tool_whitelist(policy)
    active_wl = _active_control_profile_whitelist_snapshot()
    eligible = bool(genes) or registered
    compare = {
        "schema": "aiplat.persona_receipt_whitelist.v1",
        "status": "draft" if eligible else "unavailable",
        "genome_id": CONSULTANT_PERSONA_GENOME_ID,
        "tool_policy": policy,
        "compare_whitelist": compare_wl,
        "active_control_profile_whitelist": active_wl,
        "genes_snapshot": genes,
        "applied": False,
        "hot_path_changed": False,
        "control_profile_touched": False,
        "best_model_touched": False,
        "note": (
            "L3 只读对照：回执 tool_policy→符号白名单；"
            "不写 ControlProfile.tool_whitelist；不改全局选模"
        ),
    }
    return {
        "ok": True,
        "tenant_id": tid,
        "registered": registered,
        "has_receipt": bool(isinstance(receipt, dict)),
        "eligible": eligible,
        "compare": compare,
        "production_write": False,
        "production_model_changed": False,
        "e5_claimed": False,
        "sandbox_only": True,
        "note": "L3 persona receipt whitelist probe; read-only",
    }


def write_persona_gene_receipt(
    *,
    genes: Dict[str, Any],
    tenant_id: str = "",
    proposal_id: str = "",
) -> Dict[str, Any]:
    """写入人格基因回执（有界；不改全局选模）。

    Args:
        genes: 等位基因取值。
        tenant_id: 租户。
        proposal_id: 来源提案。
    """
    tid = (tenant_id or "default").strip() or "default"
    clean: Dict[str, Any] = {}
    if str(genes.get("answer_style") or "") in ANSWER_STYLES:
        clean["answer_style"] = genes["answer_style"]
    else:
        clean["answer_style"] = "balanced"
    if str(genes.get("name_preference") or "") in NAME_PREFS:
        clean["name_preference"] = genes["name_preference"]
    else:
        clean["name_preference"] = "menu_first"
    if str(genes.get("speech_register") or "") in SPEECH_REGS:
        clean["speech_register"] = genes["speech_register"]
    else:
        clean["speech_register"] = "plain_speech"
    if str(genes.get("tool_policy") or "") in TOOL_POLICIES:
        clean["tool_policy"] = genes["tool_policy"]
    else:
        clean["tool_policy"] = "none"
    row = {
        "schema": "aiplat.dh_persona_genes.v1",
        "genome_id": CONSULTANT_PERSONA_GENOME_ID,
        "domain_id": "D.interaction",
        "tenant_id": tid,
        "genes": clean,
        "proposal_id": (proposal_id or "").strip(),
        "ts": int(time.time()),
        "production_model_changed": False,
        "production_write": False,
        "e5_claimed": False,
        "note": (
            "receipt only; chat still uses notes+AGENT; "
            "tool_policy does not rewrite ControlProfile"
        ),
    }
    path = _persona_receipt_path(tid)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(row, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"ok": True, "path": str(path), "receipt": row, "production_model_changed": False}


def void_persona_gene_receipt(*, tenant_id: str = "", reason: str = "") -> Dict[str, Any]:
    """作废人格基因回执（回滚用）。

    Args:
        tenant_id: 租户。
        reason: 原因。
    """
    path = _persona_receipt_path(tenant_id)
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


def propose_consultant_persona_genes(
    *,
    tenant_id: str = "",
    session_id: str = "",
    genes: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """登记 Genome（若缺）并创建 persona_genome 待批提案。

    Args:
        tenant_id: 租户。
        session_id: 会话。
        genes: 显式 genes；缺省从笔记起草。
    """
    from core.apps.digital_human.service.evolution_proposals import (
        STATUS_HUMAN_GATE,
        create_evolution_proposal,
        list_evolution_proposals,
    )
    from core.harness.evo_compute.genome_registry import get_genome

    reg = get_genome(CONSULTANT_PERSONA_GENOME_ID)
    if not reg.get("ok"):
        register_consultant_persona_genome(persist=True)

    tid = (tenant_id or "default").strip() or "default"
    # 防抖：同租户已有待批则复用
    for row in list_evolution_proposals(kind="persona_genome", limit=50):
        if str(row.get("status") or "") != STATUS_HUMAN_GATE:
            continue
        if str(row.get("tenant_id") or "default") == tid:
            return {
                "ok": True,
                "deduped": True,
                "proposal": row,
                "production_model_changed": False,
                "e5_claimed": False,
            }

    draft = draft_persona_genes_from_notes(tenant_id=tid)
    g = dict(genes or draft.get("genes") or {})
    return create_evolution_proposal(
        kind="persona_genome",
        title="顾问人格基因回执（笔记→离散档）",
        summary=(
            "将口吻/称呼/白话/工具策略档写入 consultant.persona.v1 回执；"
            "批准不改全局选模、不热改 ControlProfile；热路径仍笔记+AGENT。"
        ),
        payload={
            "genome_id": CONSULTANT_PERSONA_GENOME_ID,
            "domain_id": "D.interaction",
            "genes": g,
            "fingerprint": (
                f"persona:{tid}:{g.get('answer_style')}:"
                f"{g.get('speech_register')}:{g.get('tool_policy')}"
            ),
            "guidance": "同意→写 persona_genes 回执；拒绝→丢弃；不改选模/ControlProfile",
        },
        tenant_id=tid,
        session_id=session_id,
        status=STATUS_HUMAN_GATE,
    )
