"""小朱命令 handler 插件：单 command 校验与调用既有实现；不反向 import dispatch 核心业务。

approve_by_index 仅编排 decide→apply（通过再调 dispatch），不写状态迁移。
"""

from __future__ import annotations

import logging
from typing import Any, Dict

from core.apps.digital_human.service.consultant_command_dispatch import DispatchContext

logger = logging.getLogger("aiplat.digital_human.consultant_command_handlers")


def handle_domain_scan(ctx: DispatchContext) -> Dict[str, Any]:
    """扫描领域进化提案。

    Args:
        ctx: dispatch 上下文。
    """
    from core.apps.digital_human.service.domain_evolution_bridge import (
        scan_domain_evolution_proposals,
    )

    scan = scan_domain_evolution_proposals(
        tenant_id=str(ctx.tenant_id or "default"),
        use_fixtures_if_empty=False,
    )
    reply = (
        f"领域进化扫描完成：新建 {len(scan.get('created') or [])}，"
        f"跳过 {len(scan.get('skipped') or [])}，待批 {scan.get('pending')}。"
        "批准只写回执，不宣称 E5、不自动改生产。"
        "要看台账可去「进化运营」。"
    )
    return {
        "ok": True,
        "result_code": "ok",
        "reply": reply,
        "use_global_router": False,
        "status": "HUMAN_GATE",
        "scan": scan,
    }


def handle_pilot_ensure(ctx: DispatchContext) -> Dict[str, Any]:
    """准备/确保试点提案。

    Args:
        ctx: dispatch 上下文。
    """
    from core.apps.digital_human.service.evolution_proposals import (
        ensure_pilot_config_proposals,
    )

    ens = ensure_pilot_config_proposals(tenant_id=str(ctx.tenant_id or "default"))
    reply = (
        f"已处理试点提案：新建 {len(ens.get('created') or [])}，"
        f"跳过 {len(ens.get('skipped') or [])}，"
        f"当前待批 {ens.get('pending')}。"
        "批准后只跑沙箱 Canary，不切全局路由。"
    )
    return {
        "ok": True,
        "result_code": "ok",
        "reply": reply,
        "use_global_router": False,
        "status": "HUMAN_GATE",
        "ensure": ens,
    }


def handle_purpose_bind_propose(ctx: DispatchContext) -> Dict[str, Any]:
    """申请顾问模型绑定提案。

    Args:
        ctx: dispatch 上下文。
    """
    from core.apps.digital_human.service.evolution_proposals import (
        propose_purpose_bind_from_latest,
    )

    pb = propose_purpose_bind_from_latest(
        tenant_id=str(ctx.tenant_id or "default"),
        session_id=ctx.session_id or "",
    )
    if pb.get("ok"):
        prop = pb.get("proposal") or {}
        reply = (
            f"已生成顾问绑定回执待批「{prop.get('title') or prop.get('id')}」。"
            "再批准后只写绑定回执；默认不改选模。"
            "若要顾问热路径读取，需 AIPLAT_DH_PURPOSE_BIND=1。"
        )
        return {
            "ok": True,
            "result_code": "ok",
            "reply": reply,
            "proposal_id": prop.get("id"),
            "status": prop.get("status") or "HUMAN_GATE",
        }
    return {
        "ok": False,
        "result_code": "error",
        "reply": (
            f"未能申请绑定：{pb.get('reason')}。"
            "需要先有已通过的 sft_promote 或已提交的策展微调 Job。"
        ),
        "reason": pb.get("reason"),
    }


def handle_persona_genome_propose(ctx: DispatchContext) -> Dict[str, Any]:
    """申请人格基因提案。

    Args:
        ctx: dispatch 上下文。
    """
    from core.apps.digital_human.service.consultant_persona_genome import (
        propose_consultant_persona_genes,
    )

    pb = propose_consultant_persona_genes(
        tenant_id=str(ctx.tenant_id or "default"),
        session_id=ctx.session_id or "",
    )
    if pb.get("ok"):
        prop = pb.get("proposal") or {}
        reply = (
            f"已生成顾问人格基因待批「{prop.get('title') or prop.get('id')}」。"
            "同意后只写口吻/白话档回执，不改生产选模。"
        )
        return {
            "ok": True,
            "result_code": "ok",
            "reply": reply,
            "proposal_id": prop.get("id"),
            "status": prop.get("status") or "HUMAN_GATE",
        }
    return {
        "ok": False,
        "result_code": "error",
        "reply": f"未能生成人格提案：{pb.get('reason') or '未知原因'}。",
        "reason": pb.get("reason"),
    }


def handle_decide(ctx: DispatchContext) -> Dict[str, Any]:
    """仅批准/拒绝到 APPROVED|HUMAN_REJECTED，不写 APPLIED。

    Args:
        ctx: 须含 decision；可选 proposal_id / index；reject 须 reason。
    """
    from core.apps.digital_human.service.evolution_proposals import decide_evolution_proposal

    p = ctx.params or {}
    decision = str(p.get("decision") or "")
    reason = str(p.get("reason") or "")
    if decision in ("reject", "拒绝", "驳回") and not reason.strip():
        return {
            "ok": False,
            "result_code": "denied",
            "reply": "拒绝提案须填写理由。",
            "reason": "rejection_reason_required",
        }
    if decision in ("approve", "批准", "同意", "通过") and not reason.strip():
        reason = "approve"
    kwargs: Dict[str, Any] = {
        "decision": decision,
        "actor": ctx.actor_id,
        "apply": False,
        "reason": reason,
    }
    if p.get("proposal_id"):
        kwargs["proposal_id"] = str(p["proposal_id"])
    if p.get("index") is not None:
        kwargs["index"] = int(p["index"])
    result = decide_evolution_proposal(**kwargs)
    prop = result.get("proposal") or {}
    st = str(prop.get("status") or "")
    # 幂等：已是目标态
    if not result.get("ok") and result.get("reason") == "not_pending":
        if decision in ("approve", "批准", "同意", "通过") and st in ("APPROVED", "APPLIED"):
            return {
                "ok": True,
                "result_code": "ok",
                "reply": f"提案已是「{st}」，未重复操作。",
                "proposal_id": prop.get("id") or p.get("proposal_id"),
                "status": st,
                "idempotent": True,
            }
        return {
            "ok": False,
            "result_code": "conflict",
            "reply": f"提案状态不允许此操作（{st or result.get('status')}）。",
            "status": st or result.get("status"),
            "reason": result.get("reason"),
        }
    if not result.get("ok"):
        code = "conflict" if result.get("reason") in ("not_pending", "index_out_of_range") else "error"
        return {
            "ok": False,
            "result_code": code,
            "reply": f"进化提案未能执行：{result.get('reason')}",
            "reason": result.get("reason"),
            "status": result.get("status"),
        }
    # 契约：decide 不得落到 APPLIED
    if st == "APPLIED":
        return {
            "ok": False,
            "result_code": "error",
            "reply": "内部错误：decide 不应写 APPLIED。",
            "status": st,
        }
    title = prop.get("title") or prop.get("id")
    if decision in ("reject", "拒绝", "驳回"):
        reply = f"已拒绝提案「{title}」。"
    else:
        reply = f"已批准提案「{title}」（状态 {st}）。未改生产选模。"
    return {
        "ok": True,
        "result_code": "ok",
        "reply": reply,
        "proposal_id": prop.get("id"),
        "status": st,
        "result": result,
    }


def handle_apply(ctx: DispatchContext) -> Dict[str, Any]:
    """APPROVED → 有界 APPLIED；失败保持 APPROVED。

    Args:
        ctx: 须含 proposal_id 与非空 reason/confirm。
    """
    from core.apps.digital_human.service.evolution_proposals import (
        apply_approved_evolution_proposal,
    )

    p = ctx.params or {}
    reason = str(p.get("reason") or p.get("confirm") or "").strip()
    if not reason:
        return {
            "ok": False,
            "result_code": "denied",
            "reply": "落地（apply）须填写理由或确认项。",
            "reason": "reason_required",
        }
    pid = str(p.get("proposal_id") or "").strip()
    if not pid:
        return {
            "ok": False,
            "result_code": "denied",
            "reply": "缺少提案 id。",
            "reason": "missing_id",
        }
    result = apply_approved_evolution_proposal(
        proposal_id=pid,
        actor=ctx.actor_id,
        reason=reason,
    )
    prop = result.get("proposal") or {}
    st = str(prop.get("status") or result.get("status") or "")
    if result.get("idempotent"):
        return {
            "ok": True,
            "result_code": "ok",
            "reply": f"提案已是「{st}」，未重复落地。",
            "proposal_id": pid,
            "status": st,
            "idempotent": True,
        }
    if not result.get("ok"):
        code = "conflict" if result.get("reason") in ("not_approved", "not_found") else "error"
        # 门失败保持 APPROVED
        if result.get("kept_approved"):
            return {
                "ok": False,
                "result_code": "error",
                "reply": (
                    f"已批准、未落地：{result.get('reason')}。"
                    "可稍后重试 apply。未改生产选模。"
                ),
                "proposal_id": pid,
                "status": "APPROVED",
                "partial_upstream": True,
                "reason": result.get("reason"),
            }
        return {
            "ok": False,
            "result_code": code,
            "reply": f"落地失败：{result.get('reason')}",
            "proposal_id": pid,
            "status": st,
            "reason": result.get("reason"),
        }
    title = prop.get("title") or pid
    ar = result.get("apply_result") or {}
    bits = [f"已落地提案「{title}」（状态 {st}）。"]
    if ar.get("guidance"):
        bits.append(str(ar["guidance"]))
    bits.append("未改生产选模。")
    return {
        "ok": True,
        "result_code": "ok",
        "reply": "".join(bits),
        "proposal_id": pid,
        "status": st,
        "use_global_router": False,
        "apply_result": ar,
    }


def handle_approve_by_index(ctx: DispatchContext) -> Dict[str, Any]:
    """口述「批准/拒绝第N条」：只编排 decide→（批准时）apply，不写状态。

    Args:
        ctx: text 含口令；拒绝不调 apply。
    """
    from core.apps.digital_human.service.consultant_command_dispatch import dispatch
    from core.apps.digital_human.service.evolution_proposals import (
        parse_evolution_decide_utterance,
    )

    parsed = parse_evolution_decide_utterance(ctx.text or "")
    if not parsed:
        return {
            "ok": False,
            "result_code": "not_found",
            "reply": "无法解析批准/拒绝口令。",
        }
    decide_params: Dict[str, Any] = {
        "decision": parsed["decision"],
        "reason": (
            "rejected_via_utterance"
            if parsed["decision"] == "reject"
            else "approve"
        ),
    }
    if parsed.get("proposal_id"):
        decide_params["proposal_id"] = parsed["proposal_id"]
    if parsed.get("index"):
        decide_params["index"] = int(parsed["index"])

    decide_ctx = DispatchContext(
        actor_id=ctx.actor_id,
        tenant_id=ctx.tenant_id,
        scopes=list(ctx.scopes or []),
        session_id=ctx.session_id,
        text=ctx.text,
        params=decide_params,
        idempotency_key=ctx.idempotency_key or f"decide:{ctx.text}",
    )
    d_out = dispatch("evo.decide", decide_ctx)
    if parsed["decision"] == "reject":
        return {
            "ok": bool(d_out.get("ok")),
            "result_code": d_out.get("result_code") or "ok",
            "reply": d_out.get("reply") or "",
            "proposal_id": d_out.get("proposal_id"),
            "status": d_out.get("status"),
            "decide": d_out,
        }
    if not d_out.get("ok"):
        return {
            "ok": False,
            "result_code": d_out.get("result_code") or "error",
            "reply": d_out.get("reply") or "批准失败。",
            "decide": d_out,
            "status": d_out.get("status"),
        }
    pid = str(d_out.get("proposal_id") or "")
    apply_ctx = DispatchContext(
        actor_id=ctx.actor_id,
        tenant_id=ctx.tenant_id,
        scopes=list(ctx.scopes or []),
        session_id=ctx.session_id,
        text=ctx.text,
        params={"proposal_id": pid, "reason": "approve_via_utterance"},
        idempotency_key=f"apply:{pid}",
    )
    a_out = dispatch("evo.apply", apply_ctx)
    if a_out.get("ok"):
        return {
            "ok": True,
            "result_code": "ok",
            "reply": a_out.get("reply") or d_out.get("reply"),
            "proposal_id": pid,
            "status": a_out.get("status"),
            "decide": {"ok": True, "result_code": "ok"},
            "apply": {"ok": True, "result_code": "ok"},
        }
    # decide 成功、apply 失败：不回滚；partial
    return {
        "ok": False,
        "result_code": "partial",
        "reply": (
            f"{d_out.get('reply') or '已批准。'}"
            f"落地未完成：{a_out.get('reason') or a_out.get('reply') or '未知'}。"
            "状态保持已批准，可重试落地。未改生产选模。"
        ),
        "proposal_id": pid,
        "status": "APPROVED",
        "decide": {"ok": True, "result_code": "ok"},
        "apply": {
            "ok": False,
            "result_code": a_out.get("result_code"),
            "reason": a_out.get("reason"),
        },
    }


def handle_rollback(ctx: DispatchContext) -> Dict[str, Any]:
    """仅 APPLIED → ROLLED_BACK。

    Args:
        ctx: proposal_id + reason MUST。
    """
    from core.apps.digital_human.service.evolution_proposals import (
        rollback_evolution_proposal,
    )

    p = ctx.params or {}
    reason = str(p.get("reason") or p.get("confirm") or "").strip()
    if not reason:
        return {
            "ok": False,
            "result_code": "denied",
            "reply": "回滚须填写理由。",
            "reason": "reason_required",
        }
    pid = str(p.get("proposal_id") or "").strip()
    result = rollback_evolution_proposal(
        proposal_id=pid,
        actor=ctx.actor_id,
        reason=reason,
    )
    if not result.get("ok"):
        code = "conflict" if result.get("reason") == "not_rollbackable" else "error"
        return {
            "ok": False,
            "result_code": code,
            "reply": f"回滚失败：{result.get('reason')}",
            "reason": result.get("reason"),
            "status": result.get("status"),
        }
    prop = result.get("proposal") or {}
    return {
        "ok": True,
        "result_code": "ok",
        "reply": f"已回滚提案「{prop.get('title') or pid}」。",
        "proposal_id": pid,
        "status": "ROLLED_BACK",
    }


def handle_feedback_propose(ctx: DispatchContext) -> Dict[str, Any]:
    """口碑/反馈 → 台账提案。

    Args:
        ctx: params.rating = good|bad。
    """
    from core.apps.digital_human.service.evolution_proposals import maybe_propose_from_feedback

    rating = str((ctx.params or {}).get("rating") or "good")
    maybe_propose_from_feedback(
        rating=rating,
        tenant_id=ctx.tenant_id,
        session_id=ctx.session_id or "",
    )
    return {
        "ok": True,
        "result_code": "ok",
        "reply": "已记录反馈；升生产仍须人批。",
        "status": "HUMAN_GATE",
    }


def handle_status_query(ctx: DispatchContext) -> Dict[str, Any]:
    """只读进化状态摘要。

    Args:
        ctx: dispatch 上下文。
    """
    from core.apps.digital_human.service.evolution_status import get_evolution_status_snapshot

    snap = get_evolution_status_snapshot(limit=10)
    pending = snap.get("pending_count")
    if pending is None:
        props = snap.get("proposals") or []
        pending = sum(
            1
            for p in props
            if str((p or {}).get("status") or "") == "HUMAN_GATE"
        )
    reply = (
        f"当前待批约 {pending} 条。"
        "进化为受控提案，不宣称 E5、不自动改生产选模。"
        "详情见「进化运营」页。"
    )
    return {
        "ok": True,
        "result_code": "ok",
        "reply": reply,
        "pending": pending,
        "snapshot_keys": list(snap.keys())[:12] if isinstance(snap, dict) else [],
    }


def handle_srs_delivery_review(ctx: DispatchContext) -> Dict[str, Any]:
    """口令触发 SRS 交付前审阅（与交付计划门禁同一 Skill）。

    Args:
        ctx: params 可含 requirement_text / depth / title / customer_namespace；
            或 page_data.requirement_text。
    """
    import asyncio

    params = dict(ctx.params or {})
    text = str(params.get("requirement_text") or "").strip()
    if not text:
        page = params.get("page_data")
        if isinstance(page, dict):
            text = str(page.get("requirement_text") or page.get("requirementText") or "").strip()
        elif isinstance(page, str) and len(page.strip()) >= 20:
            text = page.strip()
    if len(text) < 20:
        return {
            "ok": False,
            "result_code": "need_input",
            "reply": (
                "要审阅需求，请先在「交付计划」载入/粘贴正文，"
                "或口令附带 requirement_text（≥20 字）。"
            ),
        }

    depth = str(params.get("depth") or "").strip().lower()
    utter = str(ctx.text or "")
    if not depth:
        depth = "deep" if ("重点章" in utter or "重评" in utter) else "standard"
    if depth not in ("standard", "deep"):
        depth = "standard"

    async def _run() -> Dict[str, Any]:
        from core.api.core_facade import review_fde_requirement_for_delivery

        return await review_fde_requirement_for_delivery(
            requirement_text=text,
            customer_namespace=str(params.get("customer_namespace") or "").strip(),
            title=str(params.get("title") or "").strip(),
            depth=depth,
        )

    try:
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            loop = None
        if loop and loop.is_running():
            import concurrent.futures

            with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                out = pool.submit(lambda: asyncio.run(_run())).result(timeout=180)
        else:
            out = asyncio.run(_run())
    except Exception as e:
        logger.exception("srs_delivery_review command failed")
        return {
            "ok": False,
            "result_code": "error",
            "reply": f"审阅失败：{str(e)[:120]}",
        }

    review = out.get("review") if isinstance(out, dict) else None
    if not isinstance(review, dict):
        return {
            "ok": False,
            "result_code": "error",
            "reply": "审阅未返回结果。",
        }
    rd = str(review.get("readiness") or "")
    score = review.get("score")
    gaps = review.get("gaps") or []
    gap_n = len(gaps) if isinstance(gaps, list) else 0
    mode = str(out.get("mode") or review.get("mode") or "")
    reply = (
        f"需求审阅完成：readiness={rd}，分={score}，缺口 {gap_n} 条"
        f"（depth={depth}，mode={mode}）。"
    )
    if rd == "ready":
        reply += "可作为基准，可生成交付计划。"
    elif rd == "insufficient":
        reply += "资料不足，建议先补文档或确认风险后再生成。"
    else:
        reply += "有缺口：请在交付计划页核对后勾选确认再生成。"
    return {
        "ok": True,
        "result_code": "ok",
        "reply": reply,
        "review": review,
        "text_sha256": out.get("text_sha256"),
        "mode": mode,
        "depth": depth,
        "skill": "srs_delivery_review",
    }


def handle_srs_delivery_review(ctx: DispatchContext) -> Dict[str, Any]:
    """口令触发 SRS 交付前审阅（与 HTTP 门禁同一 Skill）。

    Args:
        ctx: params.requirement_text 或 page 载荷中的需求正文；
            params.depth = standard|deep。
    """
    import asyncio

    from core.api.core_facade import review_fde_requirement_for_delivery

    params = ctx.params if isinstance(ctx.params, dict) else {}
    text = str(
        params.get("requirement_text")
        or params.get("requirement")
        or params.get("page_requirement_text")
        or ""
    ).strip()
    if len(text) < 20:
        return {
            "ok": False,
            "result_code": "need_input",
            "reply": (
                "要审阅需求，请先在「交付计划」页粘贴/上传正文，"
                "或口令时带上 requirement_text（≥20 字）。"
                "与画面「审阅需求 / 重点章重评」同一套 srs_delivery_review。"
            ),
        }
    depth = str(params.get("depth") or "standard").strip().lower()
    if "重点章" in (ctx.text or "") or "deep" in (ctx.text or "").lower():
        depth = "deep"
    if depth not in ("standard", "deep"):
        depth = "standard"
    title = str(params.get("title") or "").strip()
    ns = str(params.get("customer_namespace") or ctx.tenant_id or "").strip()

    async def _run() -> Dict[str, Any]:
        return await review_fde_requirement_for_delivery(
            requirement_text=text,
            customer_namespace=ns,
            title=title,
            depth=depth,
        )

    try:
        try:
            asyncio.get_running_loop()
            # 已在事件循环中：用新线程跑，避免嵌套 loop
            import concurrent.futures

            with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                data = pool.submit(lambda: asyncio.run(_run())).result(timeout=180)
        except RuntimeError:
            data = asyncio.run(_run())
    except Exception as e:
        logger.exception("srs_delivery_review command failed")
        return {
            "ok": False,
            "result_code": "error",
            "reply": f"审阅失败：{str(e)[:120]}",
        }

    review = (data or {}).get("review") if isinstance(data, dict) else {}
    if not isinstance(review, dict):
        review = {}
    rd = str(review.get("readiness") or "?")
    score = review.get("score")
    gaps = review.get("gaps") or []
    gap_n = len(gaps) if isinstance(gaps, list) else 0
    mode = str((data or {}).get("mode") or review.get("mode") or "")
    reply = (
        f"已审阅（{depth}）：readiness={rd}，分={score}，缺口约 {gap_n} 条"
        f"{f'，mode={mode}' if mode else ''}。"
        "与交付计划页「审阅需求」同一 Skill；ready 可直接生成，"
        "否则请核对缺口后勾选确认再生成。"
    )
    return {
        "ok": bool((data or {}).get("ok", True)),
        "result_code": "ok",
        "reply": reply,
        "readiness": rd,
        "score": score,
        "gap_count": gap_n,
        "depth": depth,
        "mode": mode,
        "text_sha256": (data or {}).get("text_sha256"),
    }


def handle_srs_delivery_review(ctx: DispatchContext) -> Dict[str, Any]:
    """小朱口令：调用与交付计划门禁同一套 srs_delivery_review Skill。

    Args:
        ctx: params 可含 requirement_text / depth / title / customer_namespace；
            也可从 params.page_data 字符串里取「需求正文」段。
    """
    import asyncio
    import re

    params = ctx.params if isinstance(ctx.params, dict) else {}
    text = str(params.get("requirement_text") or "").strip()
    if not text:
        page = str(params.get("page_data") or "")
        m = re.search(r"需求正文[：:]\s*(.+)$", page, re.S)
        if m:
            text = m.group(1).strip()
        elif len(page) >= 20:
            text = page.strip()
    if len(text) < 20:
        return {
            "ok": False,
            "result_code": "need_input",
            "reply": (
                "要审阅需求，请先在「交付计划」页粘贴/上传正文，"
                "或在口令里附上需求正文（≥20字）。与页面「审阅需求」同一 Skill。"
            ),
        }

    depth = str(params.get("depth") or "").strip().lower()
    if "重点章" in (ctx.text or ""):
        depth = "deep"
    if depth not in ("standard", "deep"):
        depth = "standard"

    async def _run() -> Dict[str, Any]:
        from core.api.core_facade import review_fde_requirement_for_delivery

        return await review_fde_requirement_for_delivery(
            requirement_text=text,
            customer_namespace=str(params.get("customer_namespace") or "").strip(),
            title=str(params.get("title") or "").strip(),
            depth=depth,
        )

    try:
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            loop = None
        if loop and loop.is_running():
            # 同步 handler 内：用独立线程跑协程，避免嵌套 loop
            import concurrent.futures

            with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                data = pool.submit(lambda: asyncio.run(_run())).result(timeout=180)
        else:
            data = asyncio.run(_run())
    except Exception as e:
        logger.exception("srs_delivery_review command failed")
        return {
            "ok": False,
            "result_code": "error",
            "reply": f"审阅失败：{str(e)[:120]}",
        }

    review = (data or {}).get("review") if isinstance(data, dict) else {}
    if not isinstance(review, dict):
        review = {}
    rd = str(review.get("readiness") or "?")
    score = review.get("score")
    gaps = review.get("gaps") or []
    gap_n = len(gaps) if isinstance(gaps, list) else 0
    mode = str((data or {}).get("mode") or review.get("mode") or "")
    reply = (
        f"需求审阅完成（Skill srs_delivery_review，{depth}）："
        f"readiness={rd}，分={score}，缺口约 {gap_n} 条"
        f"{'，mode=' + mode if mode else ''}。"
    )
    if rd == "ready":
        reply += "资料可作为基准，可在交付计划页生成计划。"
    elif rd == "insufficient":
        reply += "资料偏弱，建议先补文档或勾选风险确认后再生成。"
    else:
        reply += "有缺口：请核对后勾选确认再生成计划；也可说「重点章重评」。"

    return {
        "ok": bool((data or {}).get("ok", True)),
        "result_code": "ok",
        "reply": reply,
        "readiness": rd,
        "score": score,
        "depth": depth,
        "mode": mode,
        "text_sha256": (data or {}).get("text_sha256"),
        "skill": "srs_delivery_review",
    }
