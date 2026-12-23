"""小朱受控进化提案台账（习性自动；升生产须 HUMAN_GATE）。

非目标：不改 best_model_for_purpose；不自动切流；不宣称 E5。
状态子集对齐 evo_compute Candidate：DRAFT → HUMAN_GATE → APPROVED|HUMAN_REJECTED
→ [EXPIRED|SUPERSEDED] → APPLIED|ROLLED_BACK。
"""
from __future__ import annotations

import json
import logging
import re
import shutil
import time
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

from core.utils.paths import get_aiplat_home

logger = logging.getLogger("aiplat.digital_human.evolution_proposals")

PROPOSAL_KINDS = (
    "habit_promotion",
    "constitution_patch",
    "seed_qa",
    "sft_promote",
    "pilot_config",
    "purpose_bind",
    "persona_genome",
    "factory_genome",
    "fde_genome",
    "eval_genome",
    "context_genome",
    "memory_genome",
    "budget_genome",
    "stage_combo_genome",
    "rrf_fusion_genome",
    "population_genome",
    "knowledge_evolve",
    "eval_coverage",
    "fde_evolve",
    "memory_evolve",
    "context_evolve",
    "behavior_lesson",  # EV20：promote_draft → HUMAN_GATE；不改 SKILL.md
)

# 顾问侧状态子集（与 evo Candidate.status 同词，不全量复制）
STATUS_DRAFT = "DRAFT"
STATUS_HUMAN_GATE = "HUMAN_GATE"
STATUS_APPROVED = "APPROVED"
STATUS_REJECTED = "REJECTED"  # 历史兼容；新写优先 HUMAN_REJECTED
STATUS_HUMAN_REJECTED = "HUMAN_REJECTED"
STATUS_APPLIED = "APPLIED"
STATUS_ROLLED_BACK = "ROLLED_BACK"
STATUS_EXPIRED = "EXPIRED"  # EV02：批准时效过期
STATUS_SUPERSEDED = "SUPERSEDED"  # EV02：被新批准替代

_DECIDE_RE = re.compile(
    r"^(?:批准|同意|通过)\s*(?:第\s*)?(\d+)|"
    r"^(?:拒绝|驳回)\s*(?:第\s*)?(\d+)|"
    r"^批准\s*([a-zA-Z0-9_-]{6,})|"
    r"^拒绝\s*([a-zA-Z0-9_-]{6,})",
    re.I,
)


def _store_path() -> Path:
    return Path(get_aiplat_home()) / "digital_human" / "evolution_proposals.jsonl"


def _approved_seed_path() -> Path:
    return Path(get_aiplat_home()) / "digital_human" / "approved_seed_qa.jsonl"


def _constitution_proposal_dir() -> Path:
    return Path(get_aiplat_home()) / "digital_human" / "constitution_proposals"


def _clear_proposals_for_tests() -> None:
    """单测清理提案文件。"""
    path = _store_path()
    if path.is_file():
        path.unlink()
    seed = _approved_seed_path()
    if seed.is_file():
        seed.unlink()


def _append_row(row: Dict[str, Any]) -> None:
    path = _store_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(row, ensure_ascii=False) + "\n")


def _rewrite_all(rows: List[Dict[str, Any]]) -> None:
    path = _store_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as fh:
        for row in rows:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")


def list_evolution_proposals(
    *,
    status: Optional[str] = None,
    kind: Optional[str] = None,
    limit: int = 50,
) -> List[Dict[str, Any]]:
    """列出进化提案（新→旧）。

    Args:
        status: 按状态过滤。
        kind: 按类型过滤。
        limit: 最多条数。
    """
    path = _store_path()
    if not path.is_file():
        return []
    rows: List[Dict[str, Any]] = []
    try:
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                continue
            if not isinstance(obj, dict):
                continue
            if status and str(obj.get("status") or "") != status:
                continue
            if kind and str(obj.get("kind") or "") != kind:
                continue
            rows.append(obj)
    except OSError:
        return []
    rows.reverse()
    return rows[: max(1, int(limit))]


def get_evolution_proposal(proposal_id: str) -> Optional[Dict[str, Any]]:
    """按 id 取提案。

    Args:
        proposal_id: 提案 id。
    """
    pid = (proposal_id or "").strip()
    if not pid:
        return None
    for row in list_evolution_proposals(limit=500):
        if str(row.get("id") or "") == pid:
            return row
    return None


def create_evolution_proposal(
    *,
    kind: str,
    title: str,
    summary: str = "",
    payload: Optional[Dict[str, Any]] = None,
    tenant_id: str = "",
    session_id: str = "",
    status: str = STATUS_HUMAN_GATE,
) -> Dict[str, Any]:
    """创建进化提案（默认进入 HUMAN_GATE 待批）。

    Args:
        kind: 提案类型（见 PROPOSAL_KINDS）。
        title: 短标题。
        summary: 口述摘要。
        payload: 应用所需结构化字段。
        tenant_id: 租户。
        session_id: 来源会话。
        status: 初始状态。
    """
    k = (kind or "").strip()
    if k not in PROPOSAL_KINDS:
        return {"ok": False, "reason": "invalid_kind", "kind": k}
    st = (status or STATUS_HUMAN_GATE).strip().upper()
    if st not in (
        STATUS_DRAFT,
        STATUS_HUMAN_GATE,
        STATUS_APPROVED,
        STATUS_REJECTED,
        STATUS_HUMAN_REJECTED,
        STATUS_APPLIED,
        STATUS_ROLLED_BACK,
        STATUS_EXPIRED,
        STATUS_SUPERSEDED,
    ):
        st = STATUS_HUMAN_GATE
    now = int(time.time())
    pl = dict(payload or {})
    # harness_change：默认 warn；AIPLAT_HARNESS_CHANGE_HARD=1 时非法/≥3 层拒收
    hc_warns: List[str] = []
    try:
        from core.harness.meta.harness_placement import attach_harness_change

        hc_raw = pl.get("harness_changes", pl.get("harness_change"))
        hc_res = attach_harness_change(pl, hc_raw)
        hc_warns = list(hc_res.get("warnings") or [])
        if hc_res.get("rejected"):
            return {
                "ok": False,
                "reason": "harness_change_rejected",
                "harness_change_warnings": hc_warns,
            }
    except Exception:  # noqa: cleanup-best-effort
        if "harness_change" not in pl and "harness_changes" not in pl:
            hc_warns = ["harness_change_missing"]
            pl["harness_change_warnings"] = hc_warns
    row: Dict[str, Any] = {
        "id": f"dhp_{uuid.uuid4().hex[:12]}",
        "kind": k,
        "title": (title or "").strip()[:120] or k,
        "summary": (summary or "").strip()[:500],
        "payload": pl,
        "tenant_id": (tenant_id or "default").strip() or "default",
        "session_id": (session_id or "").strip()[:64],
        "status": st,
        "created_at": now,
        "updated_at": now,
        "decision": None,
        "apply_result": None,
        # 诚实锁：任何提案默认声明未改生产选模
        "production_model_changed": False,
    }
    if hc_warns:
        row["harness_change_warnings"] = hc_warns
    _append_row(row)
    out: Dict[str, Any] = {"ok": True, "proposal": row}
    if hc_warns:
        out["harness_change_warnings"] = hc_warns
    return out


def maybe_propose_from_feedback(
    *,
    rating: str,
    correction: str = "",
    tenant_id: str = "",
    session_id: str = "",
) -> Dict[str, Any]:
    """反馈后 best-effort 写入提案（纠偏→seed_qa；有用→habit_promotion 可选）。

    Args:
        rating: good|bad。
        correction: 「应该是…」正文。
        tenant_id: 租户。
        session_id: 会话。
    """
    r = (rating or "").strip().lower()
    corr = (correction or "").strip()
    if r == "bad" and corr:
        return create_evolution_proposal(
            kind="seed_qa",
            title="把纠偏收成标准答法草稿",
            summary=f"待你确认：是否把下面这条「应该怎么答」收进标准答法库。摘要：{corr[:80]}",
            payload={"correction": corr[:800], "rating": "bad"},
            tenant_id=tenant_id,
            session_id=session_id,
        )
    if r == "good":
        return create_evolution_proposal(
            kind="habit_promotion",
            title="把「有用」记成下次提醒",
            summary="待你确认：是否把这条「有用」反馈记成顾问习惯提醒（笔记可能已自动记下）。",
            payload={"rating": "good"},
            tenant_id=tenant_id,
            session_id=session_id,
            status=STATUS_HUMAN_GATE,
        )
    return {"ok": False, "reason": "noop"}


def maybe_propose_sft_promote(sft_result: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """SFT 自动提交成功后写入 sft_promote（人批≠换生产路由）。

    Args:
        sft_result: maybe_submit_digital_human_sft 回执。
    """
    if not isinstance(sft_result, dict):
        return {"ok": False, "reason": "no_result"}
    if not sft_result.get("submitted"):
        return {"ok": False, "reason": "not_submitted", "sft_reason": sft_result.get("reason")}
    job_id = str(sft_result.get("job_id") or "").strip()
    if not job_id:
        return {"ok": False, "reason": "no_job_id"}
    # 防抖：同 job 已有待批/已批则跳过
    for row in list_evolution_proposals(kind="sft_promote", limit=100):
        if str((row.get("payload") or {}).get("job_id") or "") == job_id:
            return {"ok": False, "reason": "already_proposed", "proposal_id": row.get("id")}
    sample_count = sft_result.get("converted_count")
    if sample_count is None:
        sample_count = sft_result.get("sample_count")
    from core.apps.digital_human.service.evolution_goals import goal_progress_for_kind

    gp = goal_progress_for_kind("sft_promote")
    return create_evolution_proposal(
        kind="sft_promote",
        title=f"微调任务可审：{job_id[:16]}",
        summary=(
            f"Job {job_id} 已提交。批准前过顾问 holdout+好评率门；通过后仅指引 /infra/finetune，"
            "不会自动改 best_model_for_purpose。"
        ),
        payload={
            "job_id": job_id,
            "dataset_id": sft_result.get("dataset_id"),
            "provider": sft_result.get("provider"),
            "base_model": sft_result.get("base_model"),
            "sample_count": sample_count,
            "guidance": "到 /infra/finetune 审评测后再绑定；顾问 Chat 仍走 best_model_for_purpose。",
            "goal_id": gp.get("goal_id"),
            "goal_progress": gp,
        },
    )


def pending_human_gate_count() -> int:
    """待人工批准的提案数。"""
    return len(list_evolution_proposals(status=STATUS_HUMAN_GATE, limit=200))


def explain_evolution_proposal(proposal: Optional[Dict[str, Any]]) -> Dict[str, str]:
    """把待批提案翻成浮层可读说明（是什么 / 同意会怎样 / 建议）。

    Args:
        proposal: 提案 dict（含 kind/summary/payload）。

    Returns:
        meaning / approve_effect / reject_effect / recommend / detail 短文案。
    """
    p = proposal if isinstance(proposal, dict) else {}
    kind = str(p.get("kind") or "").strip()
    payload = p.get("payload") if isinstance(p.get("payload"), dict) else {}
    summary = str(p.get("summary") or "").strip()
    detail = ""
    if kind == "seed_qa":
        detail = str(payload.get("correction") or "")[:220]
        meaning = (
            "有人点过「不好用」并写了「应该怎么答」。系统只是草拟了一条标准答法草稿，"
            "供以后顾问对照；同意也不会立刻改线上模型。"
        )
        approve_effect = "同意→把草稿收进本机「标准答法库」；不换线上模型、不改全局选模。"
        reject_effect = "拒绝→丢掉本条草稿；当前对话与模型都不变。"
        recommend = "仔细看过下面「内容」且认可再点同意；拿不准就拒绝。"
    elif kind == "behavior_lesson":
        detail = str(payload.get("promote_draft") or payload.get("rule_id") or "")[:220]
        meaning = (
            "系统验证过的行为提醒草稿：仅登记「已确认」，不会自动改技能文件或线上路由。"
        )
        approve_effect = "同意→只在台账标成已确认；不改技能正文、不改线上选模。"
        reject_effect = "拒绝→本条不进表达台账；草稿仍留在反馈区可后查。"
        recommend = "确认草稿说得对再同意；若要改可执行技能，需另开人工修改流程。"
    elif kind == "fde_evolve":
        reason = str(payload.get("reason") or "")[:80]
        cov = payload.get("coverage")
        miss = payload.get("missing_ids") or []
        bits = [reason] if reason else []
        if cov is not None:
            bits.append(f"覆盖={cov}")
        if isinstance(miss, list) and miss:
            bits.append(f"缺证{len(miss)}项")
        detail = "；".join(bits) or summary[:220]
        meaning = "交付工作台缺口提醒：证据还不齐。只是提醒你看一眼，不会自动改交付配置。"
        approve_effect = "同意→记一笔「已阅」回执；不自动改生产配置；补证据仍回 FDE 工作台动手。"
        reject_effect = "拒绝→关掉这条提醒；之后可再说「扫描领域进化」重扫。"
        recommend = "只想确认「知道有缺口」可同意；真要补材料请回工作台，不必纠结本条。"
    elif kind == "purpose_bind":
        detail = summary[:220]
        meaning = "第二道确认：微调通过后，申请给顾问记一笔「已绑定」回执。"
        approve_effect = "同意→写 purpose_bind.json 回执；默认仍不改选模（须 AIPLAT_DH_PURPOSE_BIND=1 才可读）。"
        reject_effect = "拒绝→不写绑定回执。"
        recommend = "未开绑定开关且无意覆盖顾问模型时，拒绝即可。"
    elif kind == "persona_genome":
        pl = payload if isinstance(payload, dict) else {}
        genes = pl.get("genes") if isinstance(pl.get("genes"), dict) else {}
        detail = (
            f"口吻={genes.get('answer_style')}；称呼={genes.get('name_preference')}；"
            f"语域={genes.get('speech_register')}；工具={genes.get('tool_policy')}"
        )[:220] or summary[:220]
        meaning = "顾问人格基因：口吻/白话/工具策略离散档（consultant.persona.v1）。"
        approve_effect = "同意→写租户人格回执；不改全局选模、不热改 ControlProfile。"
        reject_effect = "拒绝→不写回执。"
        recommend = "看过口吻与工具档再同意；拿不准请拒绝。"
    elif kind == "factory_genome":
        pl = payload if isinstance(payload, dict) else {}
        genes = pl.get("genes") if isinstance(pl.get("genes"), dict) else {}
        detail = (
            f"Agent={pl.get('agent_id')}；工具策略={genes.get('tool_policy')}；"
            f"人批默认={genes.get('hitl_default')}"
        )[:220] or summary[:220]
        meaning = "生成 Agent 档案基因：工具策略/技能装配/人批默认（factory.agent_profile.v1）。"
        approve_effect = "同意→写档案回执；不热更新运行时、不改全局选模。"
        reject_effect = "拒绝→不写回执。"
        recommend = "确认 agent_id 与技能清单后再同意。"
    elif kind == "fde_genome":
        pl = payload if isinstance(payload, dict) else {}
        genes = pl.get("genes") if isinstance(pl.get("genes"), dict) else {}
        detail = (
            f"补齐序={genes.get('order_policy')}；清单={genes.get('checklist_strictness')}；"
            f"签收={genes.get('signoff_gate')}"
        )[:220] or summary[:220]
        meaning = "FDE 证据顺序基因：补齐策略离散档（fde.evidence_order.v1）；≠评测准确率。"
        approve_effect = "同意→写回执；不自动推进交付计划、不代点部署。"
        reject_effect = "拒绝→不写回执。"
        recommend = "确认顺序策略后再同意；动手补证据仍去 FDE 工作台。"
    elif kind == "eval_genome":
        pl = payload if isinstance(payload, dict) else {}
        genes = pl.get("genes") if isinstance(pl.get("genes"), dict) else {}
        detail = (
            f"补测优先={genes.get('fill_priority')}；候选={genes.get('candidate_mode')}；"
            f"自动填={genes.get('auto_apply_fill')}"
        )[:220] or summary[:220]
        meaning = "评测补测策略基因：优先级离散档（eval.retest_policy.v1）；不改门禁。"
        approve_effect = "同意→写回执；不改 runs_eval 生产门禁、不宣称 claim。"
        reject_effect = "拒绝→不写回执。"
        recommend = "确认补测优先级后再同意；真补测去评测台。"
    elif kind == "context_genome":
        pl = payload if isinstance(payload, dict) else {}
        genes = pl.get("genes") if isinstance(pl.get("genes"), dict) else {}
        detail = (
            f"层预算={genes.get('layer_budget_tier')}；截断={genes.get('truncate_policy')}；"
            f"范围={genes.get('apply_scope')}"
        )[:220] or summary[:220]
        meaning = "上下文层预算基因（context.layer_budget.v1）；沙箱回执，不改 ControlProfile。"
        approve_effect = "同意→写回执；不改 ContextBus / ControlProfile。"
        reject_effect = "拒绝→不写回执。"
        recommend = "仅确认沙箱档可同意；不要期望热路径立刻变。"
    elif kind == "memory_genome":
        pl = payload if isinstance(payload, dict) else {}
        genes = pl.get("genes") if isinstance(pl.get("genes"), dict) else {}
        detail = (
            f"压缩={genes.get('compression_aggressiveness')}；范围={genes.get('apply_scope')}"
        )[:220] or summary[:220]
        meaning = "记忆压缩策略基因（memory.compression_policy.v1）；沙箱回执，不静默改默认。"
        approve_effect = "同意→写回执；不改 MemoryManager 默认压缩。"
        reject_effect = "拒绝→不写回执。"
        recommend = "仅确认沙箱档可同意。"
    elif kind == "budget_genome":
        pl = payload if isinstance(payload, dict) else {}
        genes = pl.get("genes") if isinstance(pl.get("genes"), dict) else {}
        detail = (
            f"预算档={genes.get('budget_tier')}；范围={genes.get('apply_scope')}"
        )[:220] or summary[:220]
        meaning = "进化预算基因（evo.budget_limits.v1）；草案回执，不改 policy、不关人批。"
        approve_effect = "同意→写回执；不调用 set_budget_policy/approve_budget。"
        reject_effect = "拒绝→不写回执。"
        recommend = "仅确认草案档可同意；真改限额另走预算批准口。"
    elif kind == "stage_combo_genome":
        pl = payload if isinstance(payload, dict) else {}
        genes = pl.get("genes") if isinstance(pl.get("genes"), dict) else {}
        detail = (
            f"组合={genes.get('combo_mode')}；广度={genes.get('search_breadth')}；"
            f"范围={genes.get('apply_scope')}"
        )[:220] or summary[:220]
        meaning = "阶段组合基因（pipeline.stage_combo.v1）；沙箱回执，不改 Pipeline/全局路由。"
        approve_effect = "同意→写回执；不改 PipelineStageConfig、不触全局 SkillRouter。"
        reject_effect = "拒绝→不写回执。"
        recommend = "仅确认沙箱档可同意；GA 搜索仍离线。"
    elif kind == "rrf_fusion_genome":
        pl = payload if isinstance(payload, dict) else {}
        genes = pl.get("genes") if isinstance(pl.get("genes"), dict) else {}
        detail = (
            f"融合={genes.get('fusion_profile')}；k档={genes.get('rrf_k_tier')}；"
            f"范围={genes.get('apply_scope')}"
        )[:220] or summary[:220]
        meaning = "RRF 融合基因（retrieval.rrf_fusion.v1）；沙箱回执，不改检索热路径。"
        approve_effect = "同意→写回执；不改 hybrid_retriever / retrieval.params 热路径。"
        reject_effect = "拒绝→不写回执。"
        recommend = "仅确认沙箱档可同意；真改融合权重须另评测。"
    elif kind == "population_genome":
        pl = payload if isinstance(payload, dict) else {}
        genes = pl.get("genes") if isinstance(pl.get("genes"), dict) else {}
        detail = (
            f"种群档={genes.get('population_tier')}；范围={genes.get('apply_scope')}"
        )[:220] or summary[:220]
        meaning = "进化种群基因（evo.population_size.v1）；草案回执，不改 orchestrator 默认。"
        approve_effect = "同意→写回执；不改 ga/orchestrator/battery 默认 population_size。"
        reject_effect = "拒绝→不写回执。"
        recommend = "仅确认草案档可同意；其它待确认条不受影响。"
    elif kind == "sft_promote":
        detail = summary[:220]
        meaning = "顾问微调晋升候选：还要通过留出集/好评率门槛，才会标成已生效。"
        approve_effect = "同意→跑结构检查；通过才生效，并可能再出一条「顾问绑定」待确认；不自动改线上选模。"
        reject_effect = "拒绝→本条不晋升。"
        recommend = "没看过留出集/样本前建议拒绝。"
    elif kind == "eval_coverage":
        detail = summary[:220]
        meaning = "评测覆盖缺口提醒：有些该测的还没测到。"
        approve_effect = "同意→记一笔已阅回执；不自动改评测门禁。"
        reject_effect = "拒绝→关掉这条提醒。"
        recommend = "只确认缺口可同意；真要补测去评测台。"
    elif kind == "knowledge_evolve":
        detail = summary[:220]
        meaning = "知识域变更草稿（案例/业务知识）。"
        approve_effect = "同意→尽量排进待审队列（仍不会自动改生产知识）；不直接改线上本体。"
        reject_effect = "拒绝→不入队。"
        recommend = "没审过案例内容前建议拒绝。"
    elif kind == "habit_promotion":
        detail = summary[:220]
        meaning = "有人点过「有用」。系统想把这条记成以后的习惯提醒草稿。"
        approve_effect = "同意→写本地提醒/回执；保证不换线上模型。"
        reject_effect = "拒绝→关掉本条；对话不变。"
        recommend = "看不懂下面在说什么就拒绝。"
    elif kind in ("memory_evolve", "context_evolve", "pilot_config", "constitution_patch"):
        detail = summary[:220]
        kind_zh = {
            "memory_evolve": "记忆调整",
            "context_evolve": "上下文调整",
            "pilot_config": "试点配置",
            "constitution_patch": "答法规矩补丁",
        }.get(kind, "系统草稿")
        meaning = f"「{kind_zh}」待确认草稿：只记回执或本地草稿，不会偷偷改线上模型。"
        approve_effect = "同意→写有界回执或本地草稿；保证不换线上模型。"
        reject_effect = "拒绝→关掉本条。"
        recommend = "看不懂说明就拒绝。"
    else:
        detail = summary[:220]
        meaning = "系统待确认建议（类型不常见）。"
        approve_effect = "同意→按类型做有界应用；默认不改线上选模。"
        reject_effect = "拒绝→关掉本条。"
        recommend = "拿不准请拒绝。"
    return {
        "meaning": meaning,
        "approve_effect": approve_effect,
        "reject_effect": reject_effect,
        "recommend": recommend,
        "detail": detail,
    }


def slim_evolution_proposal_for_ui(proposal: Dict[str, Any]) -> Dict[str, Any]:
    """WS/浮层用的提案瘦身字段（含可读说明）。

    Args:
        proposal: 完整提案行。
    """
    exp = explain_evolution_proposal(proposal)
    return {
        "id": proposal.get("id"),
        "kind": proposal.get("kind"),
        "title": proposal.get("title"),
        "summary": proposal.get("summary"),
        "status": proposal.get("status"),
        "meaning": exp["meaning"],
        "approve_effect": exp["approve_effect"],
        "reject_effect": exp["reject_effect"],
        "recommend": exp["recommend"],
        "detail": exp["detail"],
    }


def evolution_proposals_brief_line() -> str:
    """简报一行：待批进化提案。"""
    pending = list_evolution_proposals(status=STATUS_HUMAN_GATE, limit=20)
    n = len(pending)
    if n == 0:
        return "小朱进化提案: 0 条待批（习性笔记可自动；升生产须人批）"
    titles = "、".join(str(p.get("title") or p.get("id"))[:24] for p in pending[:3])
    more = f" 等{n}条" if n > 3 else ""
    return (
        f"小朱进化提案: {n} 条待批（{titles}{more}）。"
        "可说「批准第1条」/「拒绝第1条」，或浮层点同意。"
    )


def parse_evolution_decide_utterance(text: str) -> Optional[Dict[str, str]]:
    """解析「批准第N条 / 拒绝第N条 / 批准 <id>」。

    Args:
        text: 用户原话。
    """
    t = (text or "").strip()
    if not t:
        return None
    m = _DECIDE_RE.match(t)
    if not m:
        return None
    if m.group(1):
        return {"decision": "approve", "index": m.group(1)}
    if m.group(2):
        return {"decision": "reject", "index": m.group(2)}
    if m.group(3):
        return {"decision": "approve", "proposal_id": m.group(3)}
    if m.group(4):
        return {"decision": "reject", "proposal_id": m.group(4)}
    return None


def _update_proposal(proposal_id: str, mutator) -> Dict[str, Any]:
    path = _store_path()
    if not path.is_file():
        return {"ok": False, "reason": "empty_store"}
    rows: List[Dict[str, Any]] = []
    found: Optional[Dict[str, Any]] = None
    try:
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                continue
            if not isinstance(obj, dict):
                continue
            if str(obj.get("id") or "") == proposal_id:
                mutator(obj)
                obj["updated_at"] = int(time.time())
                found = obj
            rows.append(obj)
    except OSError as e:
        return {"ok": False, "reason": f"read_failed:{e}"}
    if not found:
        return {"ok": False, "reason": "not_found"}
    _rewrite_all(rows)
    return {"ok": True, "proposal": found}


def _apply_seed_qa(proposal: Dict[str, Any]) -> Dict[str, Any]:
    payload = proposal.get("payload") or {}
    corr = str(payload.get("correction") or "").strip()
    if not corr:
        return {"applied": False, "reason": "no_correction"}
    path = _approved_seed_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    backup = ""
    if path.is_file():
        backup = str(path) + f".bak.{int(time.time())}"
        shutil.copy2(path, backup)
    row = {
        "q": "（标准答法纠偏）用户指出顾问应如何回答",
        "a": corr[:1200],
        "proposal_id": proposal.get("id"),
        "tenant_id": proposal.get("tenant_id"),
        "ts": int(time.time()),
    }
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    return {
        "applied": True,
        "path": str(path),
        "backup": backup,
        "production_model_changed": False,
    }


def _apply_habit_promotion(proposal: Dict[str, Any]) -> Dict[str, Any]:
    """巩固有用反馈：写入一条确认行到个人笔记（可回滚备份）。"""
    try:
        from core.apps.digital_human.service.consultant_personal import memory_path
    except Exception as e:
        return {"applied": False, "reason": f"import_failed:{e}"}
    tenant = str(proposal.get("tenant_id") or "default")
    path = memory_path(tenant, for_write=True)
    path.parent.mkdir(parents=True, exist_ok=True)
    backup = ""
    if path.is_file():
        backup = str(path) + f".bak.{int(time.time())}"
        shutil.copy2(path, backup)
    stamp = time.strftime("%Y-%m-%d %H:%M")
    line = f"- ({stamp}) [进化批准] 巩固近期「有用」反馈为习惯提示（proposal={proposal.get('id')}）"
    try:
        existing = path.read_text(encoding="utf-8") if path.is_file() else ""
        if line in existing:
            return {
                "applied": True,
                "reason": "already_present",
                "backup": backup,
                "production_model_changed": False,
            }
        with path.open("a", encoding="utf-8") as fh:
            if not existing:
                fh.write("# 小朱个人笔记（主人可直接编辑）\n\n")
            fh.write(line + "\n")
    except OSError as e:
        return {"applied": False, "reason": f"write_failed:{e}"}
    return {
        "applied": True,
        "path": str(path),
        "backup": backup,
        "production_model_changed": False,
    }


def _apply_constitution_patch(proposal: Dict[str, Any]) -> Dict[str, Any]:
    """仅落盘 diff 提案文件，不热改 AGENT.md。"""
    d = _constitution_proposal_dir()
    d.mkdir(parents=True, exist_ok=True)
    out = d / f"{proposal.get('id')}.md"
    payload = proposal.get("payload") or {}
    body = str(payload.get("diff") or payload.get("text") or proposal.get("summary") or "").strip()
    out.write_text(
        f"# constitution proposal {proposal.get('id')}\n\n"
        "人批后仍须人工合并 AGENT.md / consultant_constitution.md。\n\n"
        f"{body}\n",
        encoding="utf-8",
    )
    return {
        "applied": True,
        "path": str(out),
        "note": "diff_only_no_hot_reload",
        "production_model_changed": False,
    }


def _apply_sft_promote(proposal: Dict[str, Any]) -> Dict[str, Any]:
    """批准 sft_promote：先过顾问 holdout 门；通过才 APPLIED；永不改生产选模。"""
    payload = proposal.get("payload") or {}
    try:
        from core.apps.digital_human.service.consultant_sft_gate import (
            evaluate_sft_promote_gate,
        )

        gate = evaluate_sft_promote_gate(proposal=proposal)
    except Exception as e:
        gate = {
            "ok": False,
            "passed": False,
            "reason": f"gate_import_or_run_failed:{e}",
            "production_model_changed": False,
            "feeds_production_routing": False,
        }
    guidance = (
        payload.get("guidance")
        or "到 /infra/finetune 人工审评测并启用；Chat 仍走 best_model_for_purpose。"
    )
    base = {
        "guidance": guidance,
        "job_id": payload.get("job_id"),
        "production_model_changed": False,
        "feeds_production_routing": False,
        "finetune_path": "/infra/finetune",
        "eval_gate": gate,
    }
    if not gate.get("passed"):
        return {
            **base,
            "applied": False,
            "reason": "eval_gate_failed",
            "note": "HUMAN_GATE 已批但 holdout 未过 → 保持 APPROVED，不进 APPLIED",
        }
    # 链式：SFT 通过后自动生成 purpose_bind 待批（仍须第二道人批）
    chained: Dict[str, Any] = {}
    try:
        chained = maybe_propose_purpose_bind(
            job_id=str(payload.get("job_id") or ""),
            model=str(payload.get("base_model") or payload.get("result_model") or ""),
            purpose=str(payload.get("purpose") or "auto"),
            source_proposal_id=str(proposal.get("id") or ""),
            tenant_id=str(proposal.get("tenant_id") or "default"),
        )
    except Exception as e:
        chained = {"ok": False, "reason": f"chain_failed:{e}"}
    return {
        **base,
        "applied": True,
        "note": "eval_gate_passed; guidance_only_no_routing_change",
        "purpose_bind_proposal": chained,
    }


def _pilot_skill_name(genome_id: str) -> str:
    """genome_id → SkillRouter 键（沙箱灰度用）。"""
    gid = (genome_id or "").strip()
    if gid.endswith(".v1"):
        return gid[: -len(".v1")]
    return gid or "evo.pilot"


def _apply_persona_genome(proposal: Dict[str, Any]) -> Dict[str, Any]:
    """批准顾问人格基因：只写租户回执，不改全局选模。"""
    payload = dict(proposal.get("payload") or {})
    genes = payload.get("genes") if isinstance(payload.get("genes"), dict) else {}
    try:
        from core.apps.digital_human.service.consultant_persona_genome import (
            write_persona_gene_receipt,
        )
    except Exception as e:
        return {
            "applied": False,
            "reason": f"import_failed:{e}",
            "production_model_changed": False,
            "production_write": False,
        }
    written = write_persona_gene_receipt(
        genes=genes,
        tenant_id=str(proposal.get("tenant_id") or "default"),
        proposal_id=str(proposal.get("id") or ""),
    )
    return {
        "applied": bool(written.get("ok")),
        "receipt": written.get("receipt"),
        "path": written.get("path"),
        "production_model_changed": False,
        "production_write": False,
        "e5_claimed": False,
        "note": "persona genes receipt only; chat still notes+AGENT",
    }


def _apply_factory_genome(proposal: Dict[str, Any]) -> Dict[str, Any]:
    """批准生成 Agent 档案基因：只写回执，不热更新运行时。"""
    payload = dict(proposal.get("payload") or {})
    genes = payload.get("genes") if isinstance(payload.get("genes"), dict) else {}
    skills = payload.get("skill_ids") if isinstance(payload.get("skill_ids"), list) else []
    try:
        from core.apps.digital_human.service.factory_agent_genome import (
            write_factory_profile_receipt,
        )
    except Exception as e:
        return {
            "applied": False,
            "reason": f"import_failed:{e}",
            "production_model_changed": False,
            "production_write": False,
        }
    written = write_factory_profile_receipt(
        agent_id=str(payload.get("agent_id") or ""),
        genes=genes,
        skill_ids=skills,
        proposal_id=str(proposal.get("id") or ""),
    )
    return {
        "applied": bool(written.get("ok")),
        "receipt": written.get("receipt"),
        "path": written.get("path"),
        "production_model_changed": False,
        "production_write": False,
        "e5_claimed": False,
        "note": "factory profile receipt only; no runtime hot-reload",
    }


def _apply_fde_genome(proposal: Dict[str, Any]) -> Dict[str, Any]:
    """批准 FDE 证据顺序基因：只写回执，不推进交付计划。"""
    payload = dict(proposal.get("payload") or {})
    genes = payload.get("genes") if isinstance(payload.get("genes"), dict) else {}
    try:
        from core.apps.digital_human.service.fde_evidence_genome import (
            write_fde_evidence_gene_receipt,
        )
    except Exception as e:
        return {
            "applied": False,
            "reason": f"import_failed:{e}",
            "production_model_changed": False,
            "production_write": False,
        }
    written = write_fde_evidence_gene_receipt(
        genes=genes,
        tenant_id=str(proposal.get("tenant_id") or "default"),
        proposal_id=str(proposal.get("id") or ""),
    )
    return {
        "applied": bool(written.get("ok")),
        "receipt": written.get("receipt"),
        "path": written.get("path"),
        "production_model_changed": False,
        "production_write": False,
        "e5_claimed": False,
        "note": "fde evidence order receipt only; no plan auto-advance",
    }


def _apply_eval_genome(proposal: Dict[str, Any]) -> Dict[str, Any]:
    """批准评测补测策略基因：只写回执，不改 runs_eval 门禁。"""
    payload = dict(proposal.get("payload") or {})
    genes = payload.get("genes") if isinstance(payload.get("genes"), dict) else {}
    try:
        from core.apps.digital_human.service.eval_retest_genome import (
            write_eval_retest_gene_receipt,
        )
    except Exception as e:
        return {
            "applied": False,
            "reason": f"import_failed:{e}",
            "production_model_changed": False,
            "production_write": False,
        }
    written = write_eval_retest_gene_receipt(
        genes=genes,
        tenant_id=str(proposal.get("tenant_id") or "default"),
        proposal_id=str(proposal.get("id") or ""),
    )
    return {
        "applied": bool(written.get("ok")),
        "receipt": written.get("receipt"),
        "path": written.get("path"),
        "production_model_changed": False,
        "production_write": False,
        "e5_claimed": False,
        "claim_eligible": False,
        "note": "eval retest policy receipt only; no runs_eval gate change",
    }


def _apply_context_genome(proposal: Dict[str, Any]) -> Dict[str, Any]:
    """批准上下文层预算基因：只写沙箱回执。"""
    payload = dict(proposal.get("payload") or {})
    genes = payload.get("genes") if isinstance(payload.get("genes"), dict) else {}
    try:
        from core.apps.digital_human.service.context_memory_genomes import (
            write_context_layer_gene_receipt,
        )
    except Exception as e:
        return {
            "applied": False,
            "reason": f"import_failed:{e}",
            "production_model_changed": False,
            "production_write": False,
        }
    written = write_context_layer_gene_receipt(
        genes=genes,
        tenant_id=str(proposal.get("tenant_id") or "default"),
        proposal_id=str(proposal.get("id") or ""),
    )
    return {
        "applied": bool(written.get("ok")),
        "receipt": written.get("receipt"),
        "path": written.get("path"),
        "production_model_changed": False,
        "production_write": False,
        "e5_claimed": False,
        "sandbox_only": True,
        "note": "context layer receipt only; no ControlProfile rewrite",
    }


def _apply_memory_genome(proposal: Dict[str, Any]) -> Dict[str, Any]:
    """批准记忆压缩策略基因：只写沙箱回执。"""
    payload = dict(proposal.get("payload") or {})
    genes = payload.get("genes") if isinstance(payload.get("genes"), dict) else {}
    try:
        from core.apps.digital_human.service.context_memory_genomes import (
            write_memory_compression_gene_receipt,
        )
    except Exception as e:
        return {
            "applied": False,
            "reason": f"import_failed:{e}",
            "production_model_changed": False,
            "production_write": False,
        }
    written = write_memory_compression_gene_receipt(
        genes=genes,
        tenant_id=str(proposal.get("tenant_id") or "default"),
        proposal_id=str(proposal.get("id") or ""),
    )
    return {
        "applied": bool(written.get("ok")),
        "receipt": written.get("receipt"),
        "path": written.get("path"),
        "production_model_changed": False,
        "production_write": False,
        "e5_claimed": False,
        "sandbox_only": True,
        "note": "memory compression receipt only; no default policy change",
    }


def _apply_budget_genome(proposal: Dict[str, Any]) -> Dict[str, Any]:
    """批准进化预算基因：只写沙箱回执；不触碰 budget 策略。"""
    payload = dict(proposal.get("payload") or {})
    genes = payload.get("genes") if isinstance(payload.get("genes"), dict) else {}
    try:
        from core.apps.digital_human.service.evo_budget_genome import (
            write_evo_budget_gene_receipt,
        )
    except Exception as e:
        return {
            "applied": False,
            "reason": f"import_failed:{e}",
            "production_model_changed": False,
            "production_write": False,
        }
    written = write_evo_budget_gene_receipt(
        genes=genes,
        tenant_id=str(proposal.get("tenant_id") or "default"),
        proposal_id=str(proposal.get("id") or ""),
    )
    return {
        "applied": bool(written.get("ok")),
        "receipt": written.get("receipt"),
        "path": written.get("path"),
        "production_model_changed": False,
        "production_write": False,
        "e5_claimed": False,
        "sandbox_only": True,
        "budget_approved": False,
        "note": "evo budget receipt only; no set_budget_policy/approve_budget",
    }


def _apply_stage_combo_genome(proposal: Dict[str, Any]) -> Dict[str, Any]:
    """批准阶段组合基因：只写沙箱回执；不改 Pipeline / 全局路由。"""
    payload = dict(proposal.get("payload") or {})
    genes = payload.get("genes") if isinstance(payload.get("genes"), dict) else {}
    try:
        from core.apps.digital_human.service.pipeline_stage_combo_genome import (
            write_stage_combo_gene_receipt,
        )
    except Exception as e:
        return {
            "applied": False,
            "reason": f"import_failed:{e}",
            "production_model_changed": False,
            "production_write": False,
        }
    written = write_stage_combo_gene_receipt(
        genes=genes,
        tenant_id=str(proposal.get("tenant_id") or "default"),
        proposal_id=str(proposal.get("id") or ""),
    )
    return {
        "applied": bool(written.get("ok")),
        "receipt": written.get("receipt"),
        "path": written.get("path"),
        "production_model_changed": False,
        "production_write": False,
        "e5_claimed": False,
        "sandbox_only": True,
        "note": "stage combo receipt only; no Pipeline/global router rewrite",
    }


def _apply_rrf_fusion_genome(proposal: Dict[str, Any]) -> Dict[str, Any]:
    """批准 RRF 融合基因：只写沙箱回执；不改检索热路径。"""
    payload = dict(proposal.get("payload") or {})
    genes = payload.get("genes") if isinstance(payload.get("genes"), dict) else {}
    try:
        from core.apps.digital_human.service.retrieval_rrf_fusion_genome import (
            write_rrf_fusion_gene_receipt,
        )
    except Exception as e:
        return {
            "applied": False,
            "reason": f"import_failed:{e}",
            "production_model_changed": False,
            "production_write": False,
        }
    written = write_rrf_fusion_gene_receipt(
        genes=genes,
        tenant_id=str(proposal.get("tenant_id") or "default"),
        proposal_id=str(proposal.get("id") or ""),
    )
    return {
        "applied": bool(written.get("ok")),
        "receipt": written.get("receipt"),
        "path": written.get("path"),
        "production_model_changed": False,
        "production_write": False,
        "e5_claimed": False,
        "sandbox_only": True,
        "note": "rrf fusion receipt only; no hybrid_retriever rewrite",
    }


def _apply_population_genome(proposal: Dict[str, Any]) -> Dict[str, Any]:
    """批准种群规模基因：只写沙箱回执；不改 orchestrator 默认。"""
    payload = dict(proposal.get("payload") or {})
    genes = payload.get("genes") if isinstance(payload.get("genes"), dict) else {}
    try:
        from core.apps.digital_human.service.evo_population_genome import (
            write_evo_population_gene_receipt,
        )
    except Exception as e:
        return {
            "applied": False,
            "reason": f"import_failed:{e}",
            "production_model_changed": False,
            "production_write": False,
        }
    written = write_evo_population_gene_receipt(
        genes=genes,
        tenant_id=str(proposal.get("tenant_id") or "default"),
        proposal_id=str(proposal.get("id") or ""),
    )
    return {
        "applied": bool(written.get("ok")),
        "receipt": written.get("receipt"),
        "path": written.get("path"),
        "production_model_changed": False,
        "production_write": False,
        "e5_claimed": False,
        "sandbox_only": True,
        "note": "population receipt only; no orchestrator default change",
    }


def _apply_purpose_bind(proposal: Dict[str, Any]) -> Dict[str, Any]:
    """第二道人批：写入 purpose 绑定回执；默认不改顾问热路径（需 env）。"""
    payload = dict(proposal.get("payload") or {})
    try:
        from core.apps.digital_human.service.consultant_purpose_bind import (
            purpose_bind_enabled,
            write_purpose_bind,
        )
    except Exception as e:
        return {
            "applied": False,
            "reason": f"import_failed:{e}",
            "production_model_changed": False,
            "feeds_global_routing": False,
        }
    written = write_purpose_bind(
        model=str(payload.get("model") or payload.get("base_model") or ""),
        purpose=str(payload.get("purpose") or "auto"),
        job_id=str(payload.get("job_id") or ""),
        proposal_id=str(proposal.get("id") or ""),
        actor=str(payload.get("actor") or proposal.get("tenant_id") or "user"),
        note=str(payload.get("note") or proposal.get("summary") or ""),
    )
    return {
        "applied": bool(written.get("ok")),
        "bind": written.get("bind"),
        "path": written.get("path"),
        "production_model_changed": False,
        "feeds_global_routing": False,
        "consultant_override_active": purpose_bind_enabled()
        and bool(str(payload.get("model") or payload.get("base_model") or "").strip()),
        "note": (
            "receipt_written; set AIPLAT_DH_PURPOSE_BIND=1 for consultant hot-path read"
            if not purpose_bind_enabled()
            else "receipt_written; consultant may prefer bind model when env on"
        ),
    }


def maybe_propose_purpose_bind(
    *,
    job_id: str,
    model: str = "",
    purpose: str = "auto",
    source_proposal_id: str = "",
    tenant_id: str = "",
    session_id: str = "",
) -> Dict[str, Any]:
    """在 sft_promote 通过后创建 purpose_bind 待批（防抖同 job）。

    Args:
        job_id: 微调任务 id。
        model: 建议模型名（可空）。
        purpose: purpose，默认 auto。
        source_proposal_id: 上游 sft_promote id。
        tenant_id: 租户。
        session_id: 会话。
    """
    jid = (job_id or "").strip()
    if not jid:
        return {"ok": False, "reason": "job_id_required"}
    for row in list_evolution_proposals(kind="purpose_bind", limit=100):
        pl = row.get("payload") or {}
        if str(pl.get("job_id") or "") == jid and str(row.get("status") or "") in (
            STATUS_HUMAN_GATE,
            STATUS_APPROVED,
            STATUS_APPLIED,
        ):
            return {"ok": False, "reason": "already_proposed", "proposal_id": row.get("id")}
    return create_evolution_proposal(
        kind="purpose_bind",
        title=f"绑定顾问模型建议：{jid[:16]}",
        summary=(
            f"第二道人批：确认将 Job {jid} 的建议模型写入绑定回执。"
            "默认不改选模；仅当 AIPLAT_DH_PURPOSE_BIND=1 时顾问热路径可读。"
        ),
        payload={
            "job_id": jid,
            "model": (model or "").strip(),
            "purpose": (purpose or "auto").strip() or "auto",
            "source_proposal_id": (source_proposal_id or "").strip(),
        },
        tenant_id=tenant_id,
        session_id=session_id,
    )


def propose_purpose_bind_from_latest(
    *,
    tenant_id: str = "",
    session_id: str = "",
) -> Dict[str, Any]:
    """从最近 APPLIED 的 sft_promote 或 SFT 状态文件申请 purpose_bind。

    Args:
        tenant_id: 租户。
        session_id: 会话。
    """
    # 1) 最近 APPLIED sft_promote
    for row in list_evolution_proposals(kind="sft_promote", limit=50):
        if str(row.get("status") or "") != STATUS_APPLIED:
            continue
        pl = row.get("payload") or {}
        jid = str(pl.get("job_id") or "").strip()
        if not jid:
            continue
        return maybe_propose_purpose_bind(
            job_id=jid,
            model=str(pl.get("base_model") or pl.get("result_model") or pl.get("model") or ""),
            purpose=str(pl.get("purpose") or "auto"),
            source_proposal_id=str(row.get("id") or ""),
            tenant_id=tenant_id,
            session_id=session_id,
        )
    # 2) SFT auto state
    try:
        from core.utils.paths import get_aiplat_data_dir

        state_path = Path(get_aiplat_data_dir("training")) / "dh_sft_auto_state.json"
        if state_path.is_file():
            st = json.loads(state_path.read_text(encoding="utf-8"))
            if isinstance(st, dict):
                jid = str(st.get("last_job_id") or "").strip()
                if jid:
                    return maybe_propose_purpose_bind(
                        job_id=jid,
                        model=str(st.get("base_model") or ""),
                        purpose="auto",
                        tenant_id=tenant_id,
                        session_id=session_id,
                    )
    except Exception as e:
        return {"ok": False, "reason": f"state_read_failed:{e}"}
    return {"ok": False, "reason": "no_sft_source"}


def _apply_pilot_config(proposal: Dict[str, Any]) -> Dict[str, Any]:
    """试点配置：写入 evo HUMAN_GATE 台账 + 默认沙箱 Canary（不写全局路由）。"""
    payload = dict(proposal.get("payload") or {})
    genome_id = str(payload.get("genome_id") or "").strip()
    if not genome_id:
        return {
            "applied": False,
            "reason": "genome_id_required",
            "production_model_changed": False,
            "production_write": False,
        }
    candidate_id = str(
        payload.get("candidate_id") or f"dh_{proposal.get('id')}_{genome_id}"
    ).strip()
    skill_name = str(payload.get("skill_name") or _pilot_skill_name(genome_id)).strip()
    actor = str(payload.get("actor") or proposal.get("tenant_id") or "xiaozhu").strip()
    evidence = f"dh-evolution:{proposal.get('id')}"
    out: Dict[str, Any] = {
        "applied": False,
        "genome_id": genome_id,
        "candidate_id": candidate_id,
        "skill_name": skill_name,
        "production_model_changed": False,
        "production_write": False,
        "use_global_router": False,
    }
    try:
        from core.harness.evo_compute.candidate_ledger import record_human_gate_decision
        from core.harness.evo_compute.canary_bridge import request_evo_canary_cutover
    except Exception as e:
        out["reason"] = f"evo_import_failed:{e}"
        return out

    ledger = record_human_gate_decision(
        candidate_id=candidate_id,
        status="approved",
        actor=actor,
        evidence_ref=evidence,
        human_gate_passed=True,
        persist=True,
    )
    out["ledger"] = {
        "ok": bool(ledger.get("ok")),
        "production_write": bool(ledger.get("production_write")),
        "error": ledger.get("error") or "",
    }
    if not ledger.get("ok"):
        out["reason"] = f"ledger_failed:{ledger.get('error')}"
        return out

    # 默认沙箱：use_global_router=False → production_write 恒 false
    canary = request_evo_canary_cutover(
        candidate_id=candidate_id,
        skill_name=skill_name,
        version=str(payload.get("version") or f"dh-{proposal.get('id')}"),
        rollout_percentage=int(payload.get("rollout_percentage") or 5),
        actor=actor,
        evidence_ref=evidence,
        from_status="approved",
        use_global_router=False,
        approval_expires_at=int(proposal.get("approval_expires_at") or 0),
        e5_claimed=False,
    )
    out["canary"] = {
        "ok": bool(canary.get("ok")),
        "cutover": bool(canary.get("cutover")),
        "production_write": bool(canary.get("production_write")),
        "error": canary.get("error") or "",
        "source": canary.get("source") or "",
    }
    out["applied"] = bool(canary.get("ok"))
    out["production_write"] = False
    if not canary.get("ok"):
        out["reason"] = f"canary_failed:{canary.get('error')}"
        # 台账已批，仍算部分应用；标记 APPLIED 由上层用 applied 字段
        out["applied"] = True
        out["partial"] = True
        out["note"] = "ledger_ok_canary_sandbox_failed"
    else:
        out["note"] = "ledger_ok_sandbox_canary"
    return out


def propose_pilot_config(
    *,
    genome_id: str,
    title: str = "",
    summary: str = "",
    candidate_id: str = "",
    skill_name: str = "",
    tenant_id: str = "",
    session_id: str = "",
) -> Dict[str, Any]:
    """为 evo 三试点之一创建 pilot_config 待批提案。

    Args:
        genome_id: 如 routing.weights.v1。
        title: 标题。
        summary: 摘要。
        candidate_id: 可选候选 id。
        skill_name: 可选 Skill 键。
        tenant_id: 租户。
        session_id: 会话。
    """
    from core.harness.evo_compute.pilots import PILOT_GENOME_IDS

    gid = (genome_id or "").strip()
    if gid not in PILOT_GENOME_IDS:
        return {
            "ok": False,
            "reason": "unknown_pilot_genome",
            "allowed": list(PILOT_GENOME_IDS),
        }
    # 同 genome 已有待批则复用
    for row in list_evolution_proposals(kind="pilot_config", status=STATUS_HUMAN_GATE, limit=50):
        if str((row.get("payload") or {}).get("genome_id") or "") == gid:
            return {"ok": False, "reason": "already_pending", "proposal": row}
    from core.apps.digital_human.service.evolution_goals import goal_progress_for_kind
    from core.apps.digital_human.service.evolution_optimize import (
        optimize_pilot_genes_sandbox,
    )

    gp = goal_progress_for_kind("pilot_config")
    opt = optimize_pilot_genes_sandbox(gid)
    # 试点提案同步挂一条 Experiment（EV16），便于运营面与受管搜索绑定
    domain_id = "D.knowledge" if gid.startswith("retrieval.") else "D.exec"
    experiment_id = ""
    try:
        from core.apps.digital_human.service.evolution_experiments import (
            create_evolution_experiment,
        )

        exp = create_evolution_experiment(
            domain_id=domain_id,
            genome_id=gid,
            hypothesis=(summary or title or f"pilot sandbox for {gid}")[:500],
            budget_ref=f"budget.evo.pilot.{gid}",
            evaluation_profile="pilot_sandbox_v1",
            owner="platform-oncall",
            risk_class="low",
            production_write_intent=False,
        )
        if exp.get("ok"):
            experiment_id = str((exp.get("experiment") or {}).get("experiment_id") or "")
    except Exception:
        experiment_id = ""
    return create_evolution_proposal(
        kind="pilot_config",
        title=title or f"试点参数：{gid}",
        summary=summary
        or (
            f"待批：将 {gid} 记入 evo 台账并跑沙箱 Canary。"
            "默认不切全局路由（production_write=false）。"
        ),
        payload={
            "genome_id": gid,
            "domain_id": domain_id,
            "experiment_id": experiment_id,
            "budget_ref": f"budget.evo.pilot.{gid}",
            "candidate_id": (candidate_id or "").strip(),
            "skill_name": (skill_name or _pilot_skill_name(gid)).strip(),
            "best_genes": opt.get("best_genes"),
            "sandbox_optimize": {
                "ok": opt.get("ok"),
                "use_global_router": False,
                "production_write": False,
                "e5_claimed": False,
            },
            "goal_id": gp.get("goal_id"),
            "goal_progress": gp,
        },
        tenant_id=tenant_id,
        session_id=session_id,
    )


def ensure_pilot_config_proposals(*, tenant_id: str = "") -> Dict[str, Any]:
    """确保三试点各有一条待批或已存在提案（幂等）。

    Args:
        tenant_id: 租户。
    """
    from core.harness.evo_compute.pilots import PILOT_GENOME_IDS

    created: List[str] = []
    skipped: List[str] = []
    for gid in PILOT_GENOME_IDS:
        r = propose_pilot_config(genome_id=gid, tenant_id=tenant_id)
        if r.get("ok"):
            created.append(gid)
        else:
            skipped.append(gid)
    return {
        "ok": True,
        "created": created,
        "skipped": skipped,
        "pending": pending_human_gate_count(),
    }


def evo_pilot_candidates_brief_line() -> str:
    """简报：evo 台账生产路径候选 + 小朱 pilot 待批。"""
    pilot_pending = [
        p
        for p in list_evolution_proposals(kind="pilot_config", status=STATUS_HUMAN_GATE, limit=20)
    ]
    bits = [f"试点提案待批 {len(pilot_pending)}"]
    try:
        from core.harness.evo_compute.candidate_ledger import (
            list_production_path_candidates,
        )

        listed = list_production_path_candidates(production_path_only=True)
        n = int(listed.get("count") or 0)
        bits.append(f"evo台账路径候选 {n}")
        if listed.get("empty"):
            bits.append("空台账≠无生产流量宣称")
    except Exception:
        bits.append("evo台账(简报未见)")
    titles = "、".join(
        str(p.get("title") or (p.get("payload") or {}).get("genome_id") or p.get("id"))[:20]
        for p in pilot_pending[:2]
    )
    extra = f"；待批：{titles}" if titles else ""
    return "平台试点演化: " + "，".join(bits) + extra + "（沙箱 Canary；不自动 use_global_router）"


def _apply_proposal(proposal: Dict[str, Any]) -> Dict[str, Any]:
    kind = str(proposal.get("kind") or "")
    if kind == "seed_qa":
        return _apply_seed_qa(proposal)
    if kind == "habit_promotion":
        return _apply_habit_promotion(proposal)
    if kind == "constitution_patch":
        return _apply_constitution_patch(proposal)
    if kind == "sft_promote":
        return _apply_sft_promote(proposal)
    if kind == "purpose_bind":
        return _apply_purpose_bind(proposal)
    if kind == "persona_genome":
        return _apply_persona_genome(proposal)
    if kind == "factory_genome":
        return _apply_factory_genome(proposal)
    if kind == "fde_genome":
        return _apply_fde_genome(proposal)
    if kind == "eval_genome":
        return _apply_eval_genome(proposal)
    if kind == "context_genome":
        return _apply_context_genome(proposal)
    if kind == "memory_genome":
        return _apply_memory_genome(proposal)
    if kind == "budget_genome":
        return _apply_budget_genome(proposal)
    if kind == "stage_combo_genome":
        return _apply_stage_combo_genome(proposal)
    if kind == "rrf_fusion_genome":
        return _apply_rrf_fusion_genome(proposal)
    if kind == "population_genome":
        return _apply_population_genome(proposal)
    if kind == "pilot_config":
        return _apply_pilot_config(proposal)
    if kind == "behavior_lesson":
        return _apply_behavior_lesson(proposal)
    if kind in (
        "knowledge_evolve",
        "eval_coverage",
        "fde_evolve",
        "memory_evolve",
        "context_evolve",
    ):
        try:
            from core.apps.digital_human.service.domain_evolution_bridge import (
                apply_domain_evolution_proposal,
            )

            return apply_domain_evolution_proposal(proposal)
        except Exception as e:
            return {
                "applied": False,
                "reason": f"domain_apply_failed:{e}",
                "production_model_changed": False,
                "production_write": False,
            }
    return {"applied": False, "reason": "unknown_kind", "production_model_changed": False}


def _apply_behavior_lesson(proposal: Dict[str, Any]) -> Dict[str, Any]:
    """EV20：人批仅台账确认 promote_draft；MUST NOT 改写 SKILL.md。

    Args:
        proposal: 提案行（payload.rule_id）。
    """
    pl = proposal.get("payload") if isinstance(proposal.get("payload"), dict) else {}
    rule_id = str(pl.get("rule_id") or "").strip()
    try:
        from core.apps.digital_human.service.behavior_validate import (
            mark_behavior_lesson_expression_hg,
        )

        mark_behavior_lesson_expression_hg(
            rule_id=rule_id,
            proposal_id=str(proposal.get("id") or ""),
            hg_status="APPLIED",
        )
    except Exception as e:
        logger.debug("behavior_lesson hg mark failed", exc_info=True)
        return {
            "applied": False,
            "reason": f"hg_mark_failed:{e}",
            "skill_md_auto_write": False,
            "production_model_changed": False,
            "production_write": False,
        }
    return {
        "applied": True,
        "note": (
            "behavior_lesson promote_draft HUMAN_GATE acked; "
            "SKILL.md not rewritten; manual express still operator-owned"
        ),
        "rule_id": rule_id,
        "skill_md_auto_write": False,
        "production_model_changed": False,
        "production_write": False,
        "production_expression": False,
        "e5_claimed": False,
        "certified": False,
    }


def decide_evolution_proposal(
    *,
    decision: str,
    proposal_id: str = "",
    index: Optional[int] = None,
    actor: str = "user",
    apply: bool = True,
    reason: str = "",
    approval_ttl_sec: int = 30 * 86400,
) -> Dict[str, Any]:
    """批准或拒绝提案；批准且 apply=True 时执行有界应用。

    Args:
        decision: approve|reject。
        proposal_id: 提案 id（优先）。
        index: 待批列表 1-based 序号。
        actor: 决策人。
        apply: 批准后是否立刻有界应用。
        reason: 拒绝原因（reject MUST 非空）；批准时可作备注。
        approval_ttl_sec: 批准时效秒数（默认 30 天，对齐附录 C.4）。
    """
    dec = (decision or "").strip().lower()
    if dec in ("批准", "同意", "通过", "yes", "y"):
        dec = "approve"
    if dec in ("拒绝", "驳回", "no", "n"):
        dec = "reject"
    if dec not in ("approve", "reject"):
        return {"ok": False, "reason": "invalid_decision"}

    pid = (proposal_id or "").strip()
    if not pid and index is not None:
        pending = list_evolution_proposals(status=STATUS_HUMAN_GATE, limit=50)
        # list 已是新→旧；第1条 = pending[0]
        i = int(index) - 1
        if i < 0 or i >= len(pending):
            return {"ok": False, "reason": "index_out_of_range", "pending": len(pending)}
        pid = str(pending[i].get("id") or "")
    if not pid:
        return {"ok": False, "reason": "missing_id"}

    target = get_evolution_proposal(pid)
    if not target:
        return {"ok": False, "reason": "not_found"}
    cur = str(target.get("status") or "")
    if cur not in (STATUS_HUMAN_GATE, STATUS_DRAFT):
        return {"ok": False, "reason": "not_pending", "status": cur}

    why = (reason or "").strip()
    if dec == "reject":
        if not why:
            return {"ok": False, "reason": "rejection_reason_required"}

        def _rej(obj: Dict[str, Any]) -> None:
            # 附录 C：人工拒绝用 HUMAN_REJECTED；REJECTED 仅作历史同义词
            obj["status"] = STATUS_HUMAN_REJECTED
            obj["decision"] = {
                "actor": actor,
                "at": int(time.time()),
                "decision": "reject",
                "reason": why[:300],
                "rejection_kind": "human",
            }
            obj["production_model_changed"] = False
            obj["production_write"] = False
            obj["e5_claimed"] = False

        return _update_proposal(pid, _rej)

    # L.5：Owner 不得兼任唯一 Approver（无豁免）
    pl = target.get("payload") if isinstance(target.get("payload"), dict) else {}
    raci_meta: Dict[str, Any] = {}
    try:
        import os

        from core.apps.digital_human.service.evolution_raci import assert_approver_separation

        require_raci = str(os.environ.get("AIPLAT_EVO_REQUIRE_RACI") or "").strip().lower() in (
            "1",
            "true",
            "yes",
            "on",
        )
        raci = assert_approver_separation(
            actor=str(actor or ""),
            genome_id=str(pl.get("genome_id") or ""),
            domain_id=str(pl.get("domain_id") or ""),
            conflict_waiver=bool(pl.get("conflict_waiver")),
            require_named_approver=require_raci,
        )
        raci_meta = raci
        if not raci.get("ok"):
            return {
                "ok": False,
                "reason": raci.get("code") or "evo.raci_conflict",
                "raci": raci,
                "e5_claimed": False,
                "production_write": False,
            }
    except Exception as e:
        raci_meta = {"ok": True, "gap": True, "reason": f"raci_check_skipped:{e}"}

    apply_result: Dict[str, Any] = {"applied": False, "skipped": True}
    if apply:
        apply_result = _apply_proposal(target)
    # 诚实锁：强制字段
    apply_result["production_model_changed"] = False
    apply_result.setdefault("production_write", False)
    apply_result.setdefault("e5_claimed", False)

    now = int(time.time())
    ttl = max(3600, int(approval_ttl_sec or 30 * 86400))

    def _ok(obj: Dict[str, Any]) -> None:
        obj["status"] = STATUS_APPLIED if apply_result.get("applied") else STATUS_APPROVED
        obj["decision"] = {
            "actor": actor,
            "at": now,
            "decision": "approve",
            "reason": why[:300] if why else "",
            "raci": {
                "ok": bool(raci_meta.get("ok")),
                "gap": bool(raci_meta.get("gap")),
                "owner": raci_meta.get("owner") or "",
                "approver": raci_meta.get("approver") or "",
                "waived": bool(raci_meta.get("waived")),
            },
        }
        if raci_meta.get("waived") or pl.get("conflict_waiver"):
            obj.setdefault("exceptions", {})
            if isinstance(obj["exceptions"], dict):
                obj["exceptions"]["conflict_waiver"] = True
        obj["approved_at"] = now
        obj["approval_expires_at"] = now + ttl
        obj["apply_result"] = apply_result
        obj["production_model_changed"] = False
        obj["production_write"] = False
        obj["e5_claimed"] = False

    out = _update_proposal(pid, _ok)
    if out.get("ok"):
        out["apply_result"] = apply_result
        out["production_model_changed"] = False
        out["e5_claimed"] = False
        out["raci"] = raci_meta
    return out


def _bounded_undo(proposal: Dict[str, Any], *, reason: str) -> Dict[str, Any]:
    """按 kind 有界撤销已应用副作用（诚实：不宣称可逆一切）。"""
    kind = str(proposal.get("kind") or "")
    pid = str(proposal.get("id") or "")
    undo: Dict[str, Any] = {"kind": kind, "actions": []}
    if kind == "purpose_bind":
        try:
            from core.apps.digital_human.service.consultant_purpose_bind import void_purpose_bind

            r = void_purpose_bind(proposal_id=pid, reason=reason)
            undo["actions"].append({"void_purpose_bind": r})
        except Exception as e:
            undo["actions"].append({"void_purpose_bind_error": str(e)[:120]})
    elif kind == "persona_genome":
        try:
            from core.apps.digital_human.service.consultant_persona_genome import (
                void_persona_gene_receipt,
            )

            r = void_persona_gene_receipt(
                tenant_id=str(proposal.get("tenant_id") or "default"),
                reason=reason,
            )
            undo["actions"].append({"void_persona_gene_receipt": r})
        except Exception as e:
            undo["actions"].append({"void_persona_gene_error": str(e)[:120]})
    elif kind == "factory_genome":
        try:
            from core.apps.digital_human.service.factory_agent_genome import (
                void_factory_profile_receipt,
            )

            pl = proposal.get("payload") if isinstance(proposal.get("payload"), dict) else {}
            r = void_factory_profile_receipt(
                agent_id=str(pl.get("agent_id") or ""),
                reason=reason,
            )
            undo["actions"].append({"void_factory_profile_receipt": r})
        except Exception as e:
            undo["actions"].append({"void_factory_profile_error": str(e)[:120]})
    elif kind == "fde_genome":
        try:
            from core.apps.digital_human.service.fde_evidence_genome import (
                void_fde_evidence_gene_receipt,
            )

            r = void_fde_evidence_gene_receipt(
                tenant_id=str(proposal.get("tenant_id") or "default"),
                reason=reason,
            )
            undo["actions"].append({"void_fde_evidence_gene_receipt": r})
        except Exception as e:
            undo["actions"].append({"void_fde_evidence_gene_error": str(e)[:120]})
    elif kind == "eval_genome":
        try:
            from core.apps.digital_human.service.eval_retest_genome import (
                void_eval_retest_gene_receipt,
            )

            r = void_eval_retest_gene_receipt(
                tenant_id=str(proposal.get("tenant_id") or "default"),
                reason=reason,
            )
            undo["actions"].append({"void_eval_retest_gene_receipt": r})
        except Exception as e:
            undo["actions"].append({"void_eval_retest_gene_error": str(e)[:120]})
    elif kind == "context_genome":
        try:
            from core.apps.digital_human.service.context_memory_genomes import (
                void_context_layer_gene_receipt,
            )

            r = void_context_layer_gene_receipt(
                tenant_id=str(proposal.get("tenant_id") or "default"),
                reason=reason,
            )
            undo["actions"].append({"void_context_layer_gene_receipt": r})
        except Exception as e:
            undo["actions"].append({"void_context_layer_gene_error": str(e)[:120]})
    elif kind == "memory_genome":
        try:
            from core.apps.digital_human.service.context_memory_genomes import (
                void_memory_compression_gene_receipt,
            )

            r = void_memory_compression_gene_receipt(
                tenant_id=str(proposal.get("tenant_id") or "default"),
                reason=reason,
            )
            undo["actions"].append({"void_memory_compression_gene_receipt": r})
        except Exception as e:
            undo["actions"].append({"void_memory_compression_gene_error": str(e)[:120]})
    elif kind == "budget_genome":
        try:
            from core.apps.digital_human.service.evo_budget_genome import (
                void_evo_budget_gene_receipt,
            )

            r = void_evo_budget_gene_receipt(
                tenant_id=str(proposal.get("tenant_id") or "default"),
                reason=reason,
            )
            undo["actions"].append({"void_evo_budget_gene_receipt": r})
        except Exception as e:
            undo["actions"].append({"void_evo_budget_gene_error": str(e)[:120]})
    elif kind == "stage_combo_genome":
        try:
            from core.apps.digital_human.service.pipeline_stage_combo_genome import (
                void_stage_combo_gene_receipt,
            )

            r = void_stage_combo_gene_receipt(
                tenant_id=str(proposal.get("tenant_id") or "default"),
                reason=reason,
            )
            undo["actions"].append({"void_stage_combo_gene_receipt": r})
        except Exception as e:
            undo["actions"].append({"void_stage_combo_gene_error": str(e)[:120]})
    elif kind == "rrf_fusion_genome":
        try:
            from core.apps.digital_human.service.retrieval_rrf_fusion_genome import (
                void_rrf_fusion_gene_receipt,
            )

            r = void_rrf_fusion_gene_receipt(
                tenant_id=str(proposal.get("tenant_id") or "default"),
                reason=reason,
            )
            undo["actions"].append({"void_rrf_fusion_gene_receipt": r})
        except Exception as e:
            undo["actions"].append({"void_rrf_fusion_gene_error": str(e)[:120]})
    elif kind == "population_genome":
        try:
            from core.apps.digital_human.service.evo_population_genome import (
                void_evo_population_gene_receipt,
            )

            r = void_evo_population_gene_receipt(
                tenant_id=str(proposal.get("tenant_id") or "default"),
                reason=reason,
            )
            undo["actions"].append({"void_evo_population_gene_receipt": r})
        except Exception as e:
            undo["actions"].append({"void_evo_population_gene_error": str(e)[:120]})
    elif kind == "seed_qa":
        # 追加作废标记行，不物理删除审计
        try:
            path = _approved_seed_path()
            path.parent.mkdir(parents=True, exist_ok=True)
            marker = {
                "voided": True,
                "proposal_id": pid,
                "reason": (reason or "")[:200],
                "at": int(time.time()),
            }
            with path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(marker, ensure_ascii=False) + "\n")
            undo["actions"].append({"seed_void_marker": True})
        except Exception as e:
            undo["actions"].append({"seed_void_error": str(e)[:120]})
    elif kind == "pilot_config":
        undo["actions"].append(
            {
                "pilot_note": "sandbox canary only; global router untouched",
                "use_global_router": False,
            }
        )
    else:
        # sft_promote / domain kinds：台账回滚即可（本就不改生产路由/图）
        undo["actions"].append(
            {
                "ledger_only": True,
                "note": "no production routing/ontology auto-apply to reverse",
            }
        )
    undo["production_model_changed"] = False
    undo["e5_claimed"] = False
    return undo


def expire_evolution_proposal(
    *,
    proposal_id: str,
    now: Optional[int] = None,
    actor: str = "system",
) -> Dict[str, Any]:
    """将已过批准时效的 APPROVED 提案标为 EXPIRED（EV02）。

    Args:
        proposal_id: 提案 id。
        now: 当前 unix 秒；缺省用 time.time()。
        actor: 操作人。
    """
    from core.harness.evo_compute.honesty import with_honesty_locks

    pid = (proposal_id or "").strip()
    if not pid:
        return with_honesty_locks({"ok": False, "reason": "missing_id", "expired": False})
    target = get_evolution_proposal(pid)
    if not target:
        return with_honesty_locks({"ok": False, "reason": "not_found", "expired": False})
    cur = str(target.get("status") or "")
    if cur != STATUS_APPROVED:
        return with_honesty_locks(
            {"ok": False, "reason": "not_approved", "status": cur, "expired": False}
        )
    expires = int(target.get("approval_expires_at") or 0)
    ts = int(now if now is not None else time.time())
    if not expires or ts <= expires:
        return with_honesty_locks(
            {
                "ok": True,
                "expired": False,
                "proposal_id": pid,
                "status": cur,
                "approval_expires_at": expires,
            }
        )

    def _exp(obj: Dict[str, Any]) -> None:
        obj["status"] = STATUS_EXPIRED
        obj["decision"] = {
            "actor": actor,
            "at": ts,
            "decision": "expire",
            "reason": "approval_ttl_elapsed",
        }
        obj["production_model_changed"] = False
        obj["production_write"] = False
        obj["e5_claimed"] = False

    out = _update_proposal(pid, _exp)
    out["expired"] = True
    out["status"] = STATUS_EXPIRED
    return with_honesty_locks(out)


def supersede_evolution_proposal(
    *,
    proposal_id: str,
    actor: str = "platform-oncall",
    reason: str = "superseded_by_newer_approval",
) -> Dict[str, Any]:
    """将 APPROVED/APPLIED 提案标为 SUPERSEDED（EV02）。

    Args:
        proposal_id: 提案 id。
        actor: 操作人。
        reason: 替代原因。
    """
    from core.harness.evo_compute.honesty import with_honesty_locks

    pid = (proposal_id or "").strip()
    if not pid:
        return with_honesty_locks({"ok": False, "reason": "missing_id"})
    target = get_evolution_proposal(pid)
    if not target:
        return with_honesty_locks({"ok": False, "reason": "not_found"})
    cur = str(target.get("status") or "")
    if cur not in (STATUS_APPROVED, STATUS_APPLIED):
        return with_honesty_locks(
            {"ok": False, "reason": "not_supersedable", "status": cur}
        )
    why = (reason or "").strip() or "superseded_by_newer_approval"

    def _sup(obj: Dict[str, Any]) -> None:
        obj["status"] = STATUS_SUPERSEDED
        obj["decision"] = {
            "actor": actor,
            "at": int(time.time()),
            "decision": "supersede",
            "reason": why[:300],
        }
        obj["production_model_changed"] = False
        obj["production_write"] = False
        obj["e5_claimed"] = False

    out = _update_proposal(pid, _sup)
    out["status"] = STATUS_SUPERSEDED
    return with_honesty_locks(out)


def apply_approved_evolution_proposal(
    *,
    proposal_id: str,
    actor: str = "user",
    reason: str = "",
) -> Dict[str, Any]:
    """将 APPROVED 提案有界落地为 APPLIED（decide 禁止写 APPLIED）。

    Args:
        proposal_id: 提案 id。
        actor: 操作人。
        reason: 落地理由（审计用）。
    """
    pid = (proposal_id or "").strip()
    if not pid:
        return {"ok": False, "reason": "missing_id"}
    target = get_evolution_proposal(pid)
    if not target:
        return {"ok": False, "reason": "not_found"}
    cur = str(target.get("status") or "")
    if cur == STATUS_APPLIED:
        return {
            "ok": True,
            "idempotent": True,
            "status": STATUS_APPLIED,
            "proposal": target,
            "proposal_id": pid,
            "e5_claimed": False,
            "production_model_changed": False,
        }
    if cur != STATUS_APPROVED:
        return {"ok": False, "reason": "not_approved", "status": cur}

    apply_result = _apply_proposal(target)
    apply_result["production_model_changed"] = False
    apply_result.setdefault("production_write", False)
    apply_result.setdefault("e5_claimed", False)
    why = (reason or "").strip() or "apply"

    if not apply_result.get("applied"):
        # 门失败：保持 APPROVED，可重试
        return {
            "ok": False,
            "kept_approved": True,
            "reason": apply_result.get("reason") or "apply_failed",
            "status": STATUS_APPROVED,
            "proposal_id": pid,
            "proposal": target,
            "apply_result": apply_result,
            "e5_claimed": False,
            "production_model_changed": False,
        }

    def _ap(obj: Dict[str, Any]) -> None:
        obj["status"] = STATUS_APPLIED
        obj["apply_result"] = apply_result
        obj["applied_at"] = int(time.time())
        obj["apply_actor"] = actor
        obj["apply_reason"] = why[:300]
        obj["production_model_changed"] = False
        obj["production_write"] = False
        obj["e5_claimed"] = False

    out = _update_proposal(pid, _ap)
    if out.get("ok"):
        out["apply_result"] = apply_result
        out["status"] = STATUS_APPLIED
        out["production_model_changed"] = False
        out["e5_claimed"] = False
    return out


def rollback_evolution_proposal(
    *,
    proposal_id: str,
    actor: str = "user",
    reason: str = "",
) -> Dict[str, Any]:
    """将已应用提案回滚为 ROLLED_BACK，并尽力有界撤销（仅 APPLIED）。

    Args:
        proposal_id: 提案 id。
        actor: 操作人。
        reason: 纠偏原因（必填建议）。
    """
    pid = (proposal_id or "").strip()
    if not pid:
        return {"ok": False, "reason": "missing_id"}
    target = get_evolution_proposal(pid)
    if not target:
        return {"ok": False, "reason": "not_found"}
    cur = str(target.get("status") or "")
    if cur != STATUS_APPLIED:
        return {"ok": False, "reason": "not_rollbackable", "status": cur}
    why = (reason or "").strip() or "wrong_direction"
    undo = _bounded_undo(target, reason=why)

    def _rb(obj: Dict[str, Any]) -> None:
        obj["status"] = STATUS_ROLLED_BACK
        obj["decision"] = {
            "actor": actor,
            "at": int(time.time()),
            "decision": "rollback",
            "reason": why[:300],
        }
        obj["rollback_result"] = undo
        obj["production_model_changed"] = False

    out = _update_proposal(pid, _rb)
    if out.get("ok"):
        out["rollback_result"] = undo
        out["production_model_changed"] = False
        out["e5_claimed"] = False
    return out


def try_handle_evolution_utterance(
    text: str,
    *,
    actor: str = "user",
) -> Optional[Dict[str, Any]]:
    """若用户话是批准/拒绝指令则处理并返回口述结果，否则 None。

    Args:
        text: 用户原话。
        actor: 决策人。
    """
    parsed = parse_evolution_decide_utterance(text)
    if not parsed:
        return None
    kwargs: Dict[str, Any] = {
        "decision": parsed["decision"],
        "actor": actor,
    }
    if parsed.get("proposal_id"):
        kwargs["proposal_id"] = parsed["proposal_id"]
    if parsed.get("index"):
        kwargs["index"] = int(parsed["index"])
    # 口述拒绝无细因时记台账占位；管理端 API 仍强制要求非空原因
    if parsed["decision"] == "reject":
        kwargs["reason"] = "rejected_via_utterance"
    result = decide_evolution_proposal(**kwargs)
    if not result.get("ok"):
        return {
            "handled": True,
            "ok": False,
            "reply": f"进化提案未能执行：{result.get('reason')}",
            "result": result,
        }
    prop = result.get("proposal") or {}
    st = prop.get("status")
    title = prop.get("title") or prop.get("id")
    if parsed["decision"] == "reject":
        reply = f"已拒绝提案「{title}」。"
    else:
        bits = [f"已批准提案「{title}」（状态 {st}）。"]
        ar = result.get("apply_result") or {}
        if ar.get("guidance"):
            bits.append(str(ar["guidance"]))
        bits.append("未改生产选模。")
        reply = "".join(bits)
    return {"handled": True, "ok": True, "reply": reply, "result": result}
