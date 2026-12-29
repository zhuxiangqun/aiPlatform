"""工厂 HITL 自动预审（L0 结构门 + 可选 L1 Ollaya）。

非目标：不代替人审通过/驳回；默认不自动驳回（§10.4）。
无 Ollaya endpoint 时 L1 诚实标记 skipped。
"""

from __future__ import annotations

import json
import logging
import re
from typing import Any, Dict, List, Optional, Set

_log = logging.getLogger(__name__)


def _stage_agent_id(stage: Any) -> str:
    """从 stage dict / 对象取 agent_id。

    Args:
        stage: PipelineStageConfig 或 dict。
    """
    if stage is None:
        return ""
    if isinstance(stage, dict):
        return str(stage.get("agent_id") or stage.get("id") or "").strip()
    return str(
        getattr(stage, "agent_id", "") or getattr(stage, "id", "") or ""
    ).strip()


def resolve_stage_input_artifact_keys(
    stage: Any = None,
    *,
    stages: Optional[List[Any]] = None,
    stored_keys: Optional[List[Any]] = None,
) -> List[str]:
    """与生成侧同一规则解析上游产物键（配置驱动，不硬编码业务名）。

    优先 ``stored_keys``（预审落盘复用）→ ``stage.input_artifacts`` →
    ``stage.depends_on`` 映射到各依赖阶段的 ``output_artifact`` →
    Agent AGENT.md 契约（``input_artifacts`` ∪ ``depends_on``，与 auto_wire 同 SSOT）。

    Args:
        stage: PipelineStageConfig 或 dict。
        stages: 可选全阶段列表（depends_on → output_artifact 映射用）。
        stored_keys: 已落盘的 input_artifacts（hydrate 复跑优先；空列表不短路）。

    Returns:
        去重后的上游产物键列表（顺序保留）。
    """
    out: List[str] = []

    def _push(raw: Any) -> None:
        for item in raw if isinstance(raw, (list, tuple)) else []:
            s = str(item or "").strip()
            if s and s not in out:
                out.append(s)

    if stored_keys:
        _push(stored_keys)
        if out:
            return out

    if stage is None:
        return out

    inputs = getattr(stage, "input_artifacts", None)
    if inputs is None and isinstance(stage, dict):
        inputs = stage.get("input_artifacts")
    # DB 偶发把 list 存成 JSON 字符串
    if isinstance(inputs, str):
        try:
            parsed = json.loads(inputs)
            inputs = parsed if isinstance(parsed, list) else []
        except Exception:
            inputs = []
    _push(inputs)
    if out:
        return out

    deps = getattr(stage, "depends_on", None)
    if deps is None and isinstance(stage, dict):
        deps = stage.get("depends_on")
    if isinstance(deps, (list, tuple)) and deps and stages:
        by_ref: Dict[str, str] = {}
        for st in stages:
            if st is None:
                continue
            if isinstance(st, dict):
                sid = str(st.get("id") or "").strip()
                aid = str(st.get("agent_id") or "").strip()
                oat = str(st.get("output_artifact") or "").strip()
            else:
                sid = str(getattr(st, "id", "") or "").strip()
                aid = str(getattr(st, "agent_id", "") or "").strip()
                oat = str(getattr(st, "output_artifact", "") or "").strip()
            if not oat:
                continue
            if sid:
                by_ref[sid] = oat
            if aid:
                by_ref[aid] = oat
            by_ref[oat] = oat

        mapped: List[str] = []
        for d in deps:
            ds = str(d or "").strip()
            oat = by_ref.get(ds, "")
            if oat and oat not in mapped:
                mapped.append(oat)
        if mapped:
            return mapped

    # 团队 stage 空声明：回退 Agent 契约（存量团队未 auto_wire 时仍能拿到 prd_data）
    aid = _stage_agent_id(stage)
    if aid:
        try:
            from core.harness.execution.team_stage_wiring import (
                load_agent_wiring_contract,
            )

            contract = load_agent_wiring_contract(aid) or {}
            _push(contract.get("input_artifacts"))
            _push(contract.get("depends_on"))
        except Exception:
            _log.debug(
                "resolve input_artifacts agent contract failed agent=%s",
                aid,
                exc_info=True,
            )
    return out


def factory_hitl_prereview(
    *,
    artifact_key: str = "",
    payload: Any = None,
    stage_id: str = "",
    state: Optional[Dict[str, Any]] = None,
    skip_l1: bool = False,
    stage: Any = None,
    input_artifacts: Optional[List[Any]] = None,
    stages: Optional[List[Any]] = None,
) -> Dict[str, Any]:
    """对人审产物做 L0 结构预审，可选 L1 独立裁决意见。

    Args:
        artifact_key: 待审产物键（prd/architecture/test_cases…）。
        payload: 产物原文或 dict。
        stage_id: 阶段 id。
        state: 可选 pipeline state（读 inventory / 上游 input_artifacts）。
        skip_l1: True 时不做 Ollaya（读时补算预审，避免轮询打网）。
        stage: 可选阶段配置（解析 input_artifacts / depends_on）。
        input_artifacts: 显式上游键（与生成侧同一集合；hydrate 复用落盘值）。
        stages: 可选全阶段列表（depends_on 映射）。

    Returns:
        ``{ok, level0, level1, input_artifacts, recommendation, feedback_blob, auto_reject:false}``。
    """
    key = str(artifact_key or "").strip()
    text = _payload_text(payload)
    obj = _try_obj(text) if text else (_try_obj(payload) if isinstance(payload, dict) else None)

    st = state if isinstance(state, dict) else None
    if st is not None:
        try:
            from core.harness.execution.prd_quality_gate import (
                restore_prd_data_baseline,
            )

            restore_prd_data_baseline(st)
        except Exception:
            _log.debug("restore_prd_data_baseline skipped", exc_info=True)
    input_keys = resolve_stage_input_artifact_keys(
        stage,
        stages=stages,
        stored_keys=input_artifacts,
    )
    l0 = _run_l0(key, text, obj, state=st)
    if skip_l1:
        l1 = {
            "ok": False,
            "status": "skipped",
            "reason": "skip_l1",
            "note": "L0 only (hydrate/read path; independent judge not invoked).",
        }
    else:
        l1 = _run_l1(
            key,
            text,
            l0,
            stage_id=stage_id,
            obj=obj,
            state=st,
            input_artifacts=input_keys,
        )

    findings = list(l0.get("findings") or [])
    severity = str(l0.get("severity") or "info")
    if findings and severity == "info":
        severity = "warn"
    # 为什么：§10.4 预审默认不当法官；除非显式 flag 才允许 auto_reject
    auto_reject = False
    try:
        import os

        if str(os.environ.get("AIPLAT_FACTORY_HITL_PREREVIEW_AUTO_REJECT") or "").strip() in (
            "1",
            "true",
            "yes",
        ):
            auto_reject = severity == "block" and bool(findings)
    except Exception:
        auto_reject = False

    recommendation = "reject" if severity == "block" else ("revise" if findings else "approve")
    if isinstance(l1, dict):
        l1 = _mark_soft_advisory_if_weak(l1)
    feedback_blob = _format_feedback(l0, l1, recommendation=recommendation)

    return {
        "ok": True,
        "artifact_key": key,
        "stage_id": str(stage_id or ""),
        "input_artifacts": list(input_keys),
        "level0": l0,
        "level1": l1,
        "severity": severity,
        "recommendation": recommendation,
        "findings": findings[:30],
        "feedback_blob": feedback_blob,
        "auto_reject": auto_reject,
        # 人点「同意预审建议并驳回」时用：只附反馈，不自动改产物
        "adopt_mode": "reject_with_feedback",
    }


def _store_prereview_by_artifact(
    state: Dict[str, Any],
    result: Dict[str, Any],
    *,
    set_current: bool = False,
) -> None:
    """按产物键归档预审，并挂到产物 dict 上便于回看。

    Args:
        state: pipeline state（原地修改）。
        result: ``factory_hitl_prereview`` 返回值。
        set_current: True 时同步 ``_hitl_prereview``（仅 HITL 暂停路径）。
    """
    if not isinstance(state, dict) or not isinstance(result, dict):
        return
    art_key = str(result.get("artifact_key") or "").strip()
    if set_current:
        state["_hitl_prereview"] = result
    if not art_key:
        return
    bucket = state.get("_hitl_prereviews")
    if not isinstance(bucket, dict):
        bucket = {}
        state["_hitl_prereviews"] = bucket
    bucket[art_key] = result
    # 挂到产物上：阶段产出落盘后仍可从 artifact.prereview 回看
    art = state.get(art_key)
    if isinstance(art, dict):
        art["prereview"] = result
    _write_prereview_sidecar(state)


def attach_hitl_prereview(
    state: Dict[str, Any],
    *,
    stage: Any = None,
    stages: Optional[List[Any]] = None,
) -> Dict[str, Any]:
    """在 HITL 暂停时写入当前预审，并按产物键归档到 ``_hitl_prereviews``。

    Args:
        state: pipeline state（原地修改）。
        stage: 可选 PipelineStageConfig。
        stages: 可选全阶段列表（``depends_on`` → ``output_artifact`` 映射）。

    Returns:
        预审结果 dict。
    """
    art_key = str(
        state.get("_hitl_output_artifact")
        or (getattr(stage, "output_artifact", "") if stage is not None else "")
        or ""
    ).strip()
    stage_id = str(
        state.get("_hitl_stage_id")
        or (getattr(stage, "id", "") if stage is not None else "")
        or ""
    ).strip()
    payload = state.get(art_key) if art_key else None
    input_keys = resolve_stage_input_artifact_keys(stage, stages=stages)
    result = factory_hitl_prereview(
        artifact_key=art_key,
        payload=payload,
        stage_id=stage_id,
        state=state,
        stage=stage,
        stages=stages,
        input_artifacts=input_keys,
    )
    _store_prereview_by_artifact(state, result, set_current=True)
    return result


def record_stage_artifact_prereview(
    state: Dict[str, Any],
    *,
    stage: Any = None,
    artifact_key: str = "",
    stages: Optional[List[Any]] = None,
) -> Dict[str, Any]:
    """阶段产出落盘后记录预审（非仅 HITL），供每个产物回看。

    与 ``attach_hitl_prereview`` 同引擎；不覆盖 ``_hitl_prereview`` 当前指针。
    无产物键时返回 ``{ok:false}``。

    Args:
        state: pipeline state。
        stage: 可选阶段配置。
        artifact_key: 显式产物键；缺省读 ``stage.output_artifact``。
        stages: 可选全阶段列表（``depends_on`` → ``output_artifact`` 映射）。

    Returns:
        预审结果或 ``{ok:false, reason}``。
    """
    if not isinstance(state, dict):
        return {"ok": False, "reason": "no_state"}
    art_key = str(
        artifact_key
        or (getattr(stage, "output_artifact", "") if stage is not None else "")
        or ""
    ).strip()
    if not art_key or state.get(art_key) is None:
        return {"ok": False, "reason": "no_artifact"}
    # test_report 已有测真报告卡；预审针对设计/用例类产物
    if art_key in ("test_report",):
        return {"ok": False, "reason": "skip_test_report"}
    stage_id = str(
        (getattr(stage, "id", "") if stage is not None else "")
        or (getattr(stage, "agent_id", "") if stage is not None else "")
        or ""
    ).strip()
    try:
        input_keys = resolve_stage_input_artifact_keys(stage, stages=stages)
        result = factory_hitl_prereview(
            artifact_key=art_key,
            payload=state.get(art_key),
            stage_id=stage_id,
            state=state,
            stage=stage,
            stages=stages,
            input_artifacts=input_keys,
        )
        _store_prereview_by_artifact(state, result, set_current=False)
        return result
    except Exception as exc:
        _log.debug("record_stage_artifact_prereview skipped: %s", exc, exc_info=True)
        return {"ok": False, "reason": "prereview_error", "detail": str(exc)[:160]}


def _payload_text(payload: Any) -> str:
    if isinstance(payload, dict):
        raw = payload.get("raw_output")
        if isinstance(raw, str):
            return raw
        try:
            return json.dumps(payload, ensure_ascii=False)
        except Exception:
            return str(payload)
    if isinstance(payload, str):
        return payload
    return "" if payload is None else str(payload)


def _try_obj(text_or_obj: Any) -> Optional[Dict[str, Any]]:
    if isinstance(text_or_obj, dict):
        if isinstance(text_or_obj.get("raw_output"), str):
            nested = _try_obj(text_or_obj["raw_output"])
            return nested if nested is not None else text_or_obj
        return text_or_obj
    if not isinstance(text_or_obj, str):
        return None
    s = text_or_obj.strip()
    if not s.startswith("{"):
        # 尝试从 markdown fence 抽 JSON
        m = re.search(r"\{[\s\S]*\}", s)
        if not m:
            return None
        s = m.group(0)
    try:
        obj = json.loads(s)
        return obj if isinstance(obj, dict) else None
    except Exception:
        return None


def _run_l0(
    key: str,
    text: str,
    obj: Optional[Dict[str, Any]],
    *,
    state: Optional[Dict[str, Any]],
) -> Dict[str, Any]:
    """结构级预审（确定性，无 LLM）。"""
    findings: List[Dict[str, str]] = []
    k = key.lower()

    if not (text or "").strip() and not obj:
        findings.append(
            {
                "code": "empty_artifact",
                "severity": "block",
                "message": "artifact under review is empty",
            }
        )
        return {"ok": False, "severity": "block", "findings": findings}

    if "prd" in k or k.endswith("requirement"):
        fr = None
        if isinstance(obj, dict):
            fr = obj.get("functional_requirements") or obj.get("requirements")
        if isinstance(fr, list) and len(fr) == 0:
            findings.append(
                {
                    "code": "prd_no_fr",
                    "severity": "block",
                    "message": "PRD missing functional_requirements",
                }
            )
        elif fr is None and len(text) < 80:
            findings.append(
                {
                    "code": "prd_too_short",
                    "severity": "warn",
                    "message": "PRD too short; may be a shell",
                }
            )

    if "arch" in k:
        bom = obj.get("capability_bom") if isinstance(obj, dict) else None
        if not isinstance(bom, list) or not bom:
            findings.append(
                {
                    "code": "arch_no_bom",
                    "severity": "warn",
                    "message": "architecture missing capability_bom[]",
                }
            )
        agents = obj.get("agents") if isinstance(obj, dict) else None
        if isinstance(agents, list) and len(agents) == 0:
            findings.append(
                {
                    "code": "arch_no_agents",
                    "severity": "warn",
                    "message": "architecture agents is empty",
                }
            )

    if "test" in k and "report" not in k:
        qs = obj.get("test_questions") if isinstance(obj, dict) else None
        if not isinstance(qs, list) or len(qs) == 0:
            findings.append(
                {
                    "code": "tests_empty",
                    "severity": "block",
                    "message": "test_questions is empty",
                }
            )
        elif isinstance(qs, list):
            empty_assert = 0
            for q in qs[:40]:
                if not isinstance(q, dict):
                    continue
                asserts = q.get("asserts")
                if not isinstance(asserts, list) or not asserts:
                    empty_assert += 1
            if empty_assert:
                findings.append(
                    {
                        "code": "tests_empty_asserts",
                        "severity": "warn",
                        "message": f"{empty_assert} cases missing asserts",
                    }
                )
            remaps: List[str] = []
            try:
                from core.harness.execution.factory_artifact_sanitize import (
                    _realign_true_test_invoke_skill,
                )

                for q in qs[:40]:
                    if not isinstance(q, dict):
                        continue
                    _q2, note = _realign_true_test_invoke_skill(q)
                    if note:
                        remaps.append(str(note))
            except Exception:
                _log.debug("prereview invoke.skill realign skipped", exc_info=True)
            if remaps:
                findings.append(
                    {
                        "code": "wrong_invoke_skill",
                        "severity": "warn",
                        "message": (
                            f"{len(remaps)} case(s) invoke.skill vs Path0 role: "
                            + "; ".join(remaps[:8])
                        ),
                    }
                )

    if "agent_app" in k or k in ("agent_app", "code"):
        if "## FILE:" not in text and "SKILL.md" not in text:
            findings.append(
                {
                    "code": "agent_app_no_files",
                    "severity": "warn",
                    "message": "agent_app has no ## FILE blocks",
                }
            )

    # 邻接：若 state 能读到 app 名，提示仅落盘（不在此改 BOM）
    if isinstance(state, dict):
        try:
            app = str(
                state.get("app_name")
                or state.get("project_id")
                or state.get("factory_app_name")
                or ""
            ).strip()
            arch_key = ""
            for cand in ("architecture", "architecture_design"):
                if state.get(cand):
                    arch_key = cand
                    break
            if app and arch_key:
                from core.harness.maintenance.asset_admit import (
                    list_factory_app_asset_inventory,
                )

                inv = list_factory_app_asset_inventory(
                    app, architecture=state.get(arch_key)
                )
                n = int(inv.get("disk_only_count") or 0)
                if n > 0:
                    names = [
                        f"{x.get('kind')}:{x.get('name')}"
                        for x in (inv.get("disk_only") or [])[:8]
                    ]
                    findings.append(
                        {
                            "code": "disk_only_assets",
                            "severity": "block"
                            if inv.get("deploy_blocked")
                            else "warn",
                            "message": (
                                f"{n} disk-only asset(s) (not in BOM): "
                                + ", ".join(names)
                                + ". Backfill BOM or reject and redo."
                            ),
                        }
                    )
        except Exception:
            _log.debug("prereview disk_only check skipped", exc_info=True)

    sev = "info"
    for f in findings:
        s = str(f.get("severity") or "")
        if s == "block":
            sev = "block"
            break
        if s == "warn":
            sev = "warn"
    return {"ok": True, "severity": sev, "findings": findings}


def _prereview_judge_mode() -> str:
    """L1 开关：``off`` | ``ollaya`` | ``llm``（当前仅 ollaya 接线）。

    环境变量 ``AIPLAT_FACTORY_PREREVIEW_JUDGE``；未设时有 endpoint → ollaya，否则 off。
    """
    import os

    raw = str(os.environ.get("AIPLAT_FACTORY_PREREVIEW_JUDGE") or "").strip().lower()
    if raw in ("0", "off", "false", "no"):
        return "off"
    if raw in ("ollaya", "llm", "on", "1", "true"):
        return "ollaya" if raw in ("on", "1", "true", "ollaya") else raw
    # 默认：有 endpoint 才开
    try:
        from core.harness.decision_shadow.config import load_decision_shadow_config

        return "ollaya" if (load_decision_shadow_config().endpoint or "").strip() else "off"
    except Exception:
        return "off"


def _l1_evidence_summary(
    key: str,
    text: str,
    obj: Optional[Dict[str, Any]],
    *,
    state: Optional[Dict[str, Any]] = None,
) -> str:
    """给 Ollaya 的结构化证据摘要（prd / test_cases / architecture / agent_app）。

    Args:
        key: 产物键。
        text: 原文。
        obj: 解析后的 dict（可空）。
        state: 可选邻接 state。
    """
    lines: List[str] = []
    k = (key or "").lower()

    if ("prd" in k or "requirement" in k) and isinstance(obj, dict):
        fr = obj.get("functional_requirements") or obj.get("requirements")
        us = obj.get("user_stories")
        oq = obj.get("open_questions")
        decisions = obj.get("decisions")
        scope = obj.get("scope")
        constraints = obj.get("constraints")
        lines.append(
            f"title={str(obj.get('title') or '')[:80]!r} "
            f"fr_count={len(fr) if isinstance(fr, list) else 0} "
            f"us_count={len(us) if isinstance(us, list) else 0} "
            f"open_questions={len(oq) if isinstance(oq, list) else 0} "
            f"decisions={len(decisions) if isinstance(decisions, list) else 0}"
        )
        lines.append(
            f"has_scope={bool(scope)} has_constraints={bool(constraints)} "
            f"description_len={len(str(obj.get('description') or ''))}"
        )
        # 嵌套验收 / AC 密度
        ac_n = 0
        thin_fr = 0
        if isinstance(fr, list):
            for item in fr[:40]:
                if not isinstance(item, dict):
                    continue
                ac = (
                    item.get("acceptance_criteria")
                    or item.get("acceptance")
                    or item.get("ac")
                )
                if isinstance(ac, list):
                    ac_n += len(ac)
                elif isinstance(ac, str) and ac.strip():
                    ac_n += 1
                body = str(
                    item.get("description")
                    or item.get("text")
                    or item.get("title")
                    or ""
                )
                if len(body.strip()) < 40:
                    thin_fr += 1
            lines.append(f"nested_ac_count={ac_n} thin_fr_bodies={thin_fr}")
            for item in fr[:8]:
                if not isinstance(item, dict):
                    continue
                fid = str(item.get("id") or item.get("fr_id") or "?")
                title = str(item.get("title") or item.get("name") or "")[:60]
                lines.append(f"  FR {fid}: {title}")
        if isinstance(oq, list) and oq:
            lines.append("open_questions_sample:")
            for q in oq[:6]:
                lines.append(f"  - {str(q)[:100]}")

    if "test" in k and "report" not in k and isinstance(obj, dict):
        qs = obj.get("test_questions")
        if isinstance(qs, list):
            lines.append(f"test_questions_count={len(qs)}")
            skill_hist: Dict[str, int] = {}
            empty_assert = 0
            samples: List[str] = []
            for q in qs[:40]:
                if not isinstance(q, dict):
                    continue
                qid = str(q.get("id") or q.get("qid") or "").strip() or "?"
                inv = q.get("invoke") if isinstance(q.get("invoke"), dict) else {}
                skill = str(inv.get("skill") or q.get("skill") or "").strip() or "(none)"
                skill_hist[skill] = skill_hist.get(skill, 0) + 1
                asserts = q.get("asserts")
                if not isinstance(asserts, list) or not asserts:
                    empty_assert += 1
                role = str(q.get("role") or q.get("path0_role") or "").strip()
                if len(samples) < 12:
                    samples.append(
                        f"{qid}: skill={skill}"
                        + (f" role={role}" if role else "")
                        + f" asserts={len(asserts) if isinstance(asserts, list) else 0}"
                    )
            if skill_hist:
                hist = ", ".join(f"{s}={n}" for s, n in sorted(skill_hist.items())[:16])
                lines.append(f"invoke.skill_histogram: {hist}")
            if empty_assert:
                lines.append(f"cases_missing_asserts={empty_assert}")
            if samples:
                lines.append("sample_cases:")
                lines.extend(f"  - {s}" for s in samples)

    if "arch" in k and isinstance(obj, dict):
        bom = obj.get("capability_bom")
        agents = obj.get("agents")
        routing = obj.get("skill_routing")
        lines.append(
            f"bom_skills={len(bom) if isinstance(bom, list) else 0} "
            f"agents={len(agents) if isinstance(agents, list) else 0} "
            f"routing_keys={len(routing) if isinstance(routing, dict) else 0}"
        )
        if isinstance(bom, list):
            names = [
                str(b.get("name") or "")
                for b in bom[:20]
                if isinstance(b, dict) and b.get("name")
            ]
            if names:
                lines.append("bom_names: " + ", ".join(names))
        if isinstance(agents, list):
            for a in agents[:8]:
                if not isinstance(a, dict):
                    continue
                an = str(a.get("name") or a.get("id") or "?")
                sk = a.get("skills")
                sk_s = ",".join(str(x) for x in sk[:12]) if isinstance(sk, list) else ""
                lines.append(f"agent {an}: skills=[{sk_s}]")

    if "agent_app" in k or k in ("agent_app", "code"):
        file_n = (text or "").count("## FILE:")
        skill_n = (text or "").count("SKILL.md")
        lines.append(f"file_blocks={file_n} skill_md_mentions={skill_n}")
        # 抽技能名线索
        skill_names = re.findall(
            r"(?:skills/|/skills/)([a-zA-Z0-9_\-]+)/SKILL\.md",
            text or "",
        )
        if skill_names:
            uniq = sorted(set(skill_names))[:24]
            lines.append("skill_dirs: " + ", ".join(uniq))

    if isinstance(state, dict):
        for adj in ("architecture", "agent_app", "test_cases", "prd"):
            if adj == key or not state.get(adj):
                continue
            adj_obj = _try_obj(state.get(adj))
            if isinstance(adj_obj, dict) and "test" in adj and "report" not in adj:
                qs = adj_obj.get("test_questions")
                if isinstance(qs, list):
                    lines.append(f"adjacent.{adj}.test_questions_count={len(qs)}")
            elif isinstance(adj_obj, dict) and "arch" in adj:
                bom = adj_obj.get("capability_bom")
                lines.append(
                    f"adjacent.{adj}.bom_count="
                    f"{len(bom) if isinstance(bom, list) else 0}"
                )

    return "\n".join(lines)[:2800]


def _state_artifact_raw_text(state: Optional[Dict[str, Any]], artifact_key: str) -> str:
    """与生成侧一致：从 ``state[key].raw_output``（或等价字段）取上游正文。

    Args:
        state: pipeline state。
        artifact_key: 上游产物键。

    Returns:
        原文；缺失则空串。
    """
    if not isinstance(state, dict):
        return ""
    key = str(artifact_key or "").strip()
    if not key:
        return ""
    val = state.get(key)
    return _payload_text(val)


def assemble_l1_upstream_excerpts(
    state: Optional[Dict[str, Any]],
    input_keys: Optional[List[str]],
    *,
    total_budget: int = 3600,
) -> Dict[str, Any]:
    """按键均分预算装配上游正文（与生成同一证据源；截断≠换源）。

    Args:
        state: pipeline state。
        input_keys: 与生成侧相同的 ``input_artifacts`` 键。
        total_budget: 全部上游正文字符预算。

    Returns:
        ``{text, keys, truncated, missing}``。
    """
    keys = [
        str(k or "").strip()
        for k in (input_keys or [])
        if str(k or "").strip()
    ]
    # 去重保序
    seen: List[str] = []
    for k in keys:
        if k not in seen:
            seen.append(k)
    keys = seen
    if not keys:
        return {
            "text": "(no upstream input_artifacts configured)",
            "keys": [],
            "truncated": False,
            "missing": [],
        }

    budget = max(200, int(total_budget))
    per = max(80, budget // max(1, len(keys)))
    blocks: List[str] = []
    truncated = False
    missing: List[str] = []
    used = 0
    for i, k in enumerate(keys):
        remaining_keys = len(keys) - i
        remaining_budget = max(0, budget - used)
        slot = min(per, remaining_budget // remaining_keys if remaining_keys else remaining_budget)
        if slot <= 0:
            truncated = True
            blocks.append(f"### {k}\n[truncated: budget exhausted]")
            continue
        body = _state_artifact_raw_text(state, k)
        if not (body or "").strip():
            missing.append(k)
            chunk = f"### {k}\n(missing in state)"
            blocks.append(chunk)
            used += len(chunk)
            continue
        body_budget = max(40, slot - len(f"### {k}\n") - 24)
        if len(body) > body_budget:
            truncated = True
            body = body[:body_budget] + "\n[truncated]"
        chunk = f"### {k}\n{body}"
        blocks.append(chunk)
        used += len(chunk)
    return {
        "text": "\n\n".join(blocks),
        "keys": keys,
        "truncated": truncated,
        "missing": missing,
    }


def _extract_req_anchors(obj: Any) -> List[Dict[str, str]]:
    """从产物 dict 抽出可核对锚点（id + 短标题）。

    Args:
        obj: 解析后的产物 dict。

    Returns:
        ``[{kind, id, title}, ...]``；无结构化字段则空。
    """
    if not isinstance(obj, dict):
        return []
    out: List[Dict[str, str]] = []
    fields = (
        ("functional_requirements", "FR"),
        ("requirements", "FR"),
        ("user_stories", "US"),
        ("acceptance_criteria", "AC"),
        ("capability_bom", "BOM"),
    )
    for field, kind in fields:
        items = obj.get(field)
        if not isinstance(items, list):
            continue
        for item in items[:48]:
            if isinstance(item, str) and item.strip():
                out.append(
                    {"kind": kind, "id": "", "title": item.strip()[:120]}
                )
                continue
            if not isinstance(item, dict):
                continue
            if kind == "BOM":
                iid = str(item.get("name") or item.get("id") or "").strip()
                title = str(item.get("kind") or item.get("title") or "")[:80]
            else:
                iid = str(
                    item.get("id")
                    or item.get("fr_id")
                    or item.get("us_id")
                    or item.get("name")
                    or ""
                ).strip()
                title = str(
                    item.get("title")
                    or item.get("name")
                    or item.get("description")
                    or ""
                ).strip()[:120]
            if not iid and not title:
                continue
            out.append({"kind": kind, "id": iid, "title": title})
    return out


def _artifact_haystack(
    text: str,
    obj: Optional[Dict[str, Any]],
) -> str:
    """待审产物可检索正文（原文 + 结构化 id/标题）。

    Args:
        text: 产物原文。
        obj: 解析后的产物 dict。
    """
    parts: List[str] = [str(text or "")]
    for a in _extract_req_anchors(obj):
        if a.get("id"):
            parts.append(str(a["id"]))
        if a.get("title"):
            parts.append(str(a["title"]))
    return "\n".join(parts).lower()


def _token_in_hay(needle: str, hay: str) -> bool:
    """整词匹配，避免 ``FR-1`` 误命中 ``FR-10``。

    Args:
        needle: id 或标题。
        hay: 已小写的检索正文。
    """
    n = str(needle or "").strip().lower()
    if not n or not hay:
        return False
    return (
        re.search(
            r"(?<![A-Za-z0-9_])" + re.escape(n) + r"(?![A-Za-z0-9_])",
            hay,
        )
        is not None
    )


def list_upstream_coverage_gaps(
    state: Optional[Dict[str, Any]],
    input_keys: Optional[List[str]],
    *,
    artifact_text: str = "",
    artifact_obj: Optional[Dict[str, Any]] = None,
    max_points: int = 8,
) -> List[str]:
    """确定性对照上游结构化锚点，列出待审产物未覆盖的可核对缺口。

    不依赖 Ollaya 自由文本；有 id/标题才可列点。定性遗漏仍靠人审全文。
    覆盖语义（原文编号、禁止重编号）由角色/技能种子约束生成侧，本函数只做字面核对。

    Args:
        state: pipeline state。
        input_keys: 与生成相同的上游键。
        artifact_text: 待审产物原文。
        artifact_obj: 待审产物 dict。
        max_points: 最多返回条数。

    Returns:
        中文短句列表（可空）。
    """
    keys = [
        str(k or "").strip()
        for k in (input_keys or [])
        if str(k or "").strip()
    ]
    if not keys or not isinstance(state, dict):
        return []
    hay = _artifact_haystack(artifact_text, artifact_obj)
    points: List[str] = []
    seen: Set[str] = set()
    for uk in keys:
        raw = _state_artifact_raw_text(state, uk)
        uobj = _try_obj(state.get(uk)) if state.get(uk) is not None else None
        if uobj is None and raw:
            uobj = _try_obj(raw)
        src = _GAP_COPY["baseline_src"] if uk == "prd_data" else uk
        if not (raw or "").strip():
            msg = _GAP_COPY["missing_key"].format(src=src, uk=uk)
            if msg not in seen and len(points) < max(1, int(max_points)):
                seen.add(msg)
                points.append(msg)
            continue
        for a in _extract_req_anchors(uobj):
            if len(points) >= max(1, int(max_points)):
                return points
            iid = str(a.get("id") or "").strip()
            title = str(a.get("title") or "").strip()
            kind = str(a.get("kind") or "REQ").strip() or "REQ"
            hit = False
            if iid and _token_in_hay(iid, hay):
                hit = True
            elif title and len(title) >= 4 and _token_in_hay(title, hay):
                hit = True
            if hit:
                continue
            label = iid or title[:48] or "?"
            tip = title[:48] if iid and title and title != iid else ""
            msg = _GAP_COPY["not_covered"].format(src=src, kind=kind, label=label)
            if tip:
                msg += _GAP_COPY["tip_paren"].format(tip=tip)
            if msg in seen:
                continue
            seen.add(msg)
            points.append(msg)
    return points


def _run_l1(
    key: str,
    text: str,
    l0: Dict[str, Any],
    *,
    stage_id: str,
    obj: Optional[Dict[str, Any]] = None,
    state: Optional[Dict[str, Any]] = None,
    input_artifacts: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """可选 Ollaya 独立意见；off / 无 endpoint / 超时 → skipped + 可读文案。

    证据与生成侧同一套 ``input_artifacts`` 正文；只换 typed decide 判断。

    Args:
        key: 产物键。
        text: 产物原文。
        l0: L0 预审结果。
        stage_id: 阶段 id。
        obj: 解析后的产物 dict。
        state: 可选 pipeline state（上游正文）。
        input_artifacts: 与生成相同的上游键集合。
    """
    mode = _prereview_judge_mode()
    if mode == "off":
        return {
            "ok": False,
            "status": "skipped",
            "reason": "judge_off",
            "note": "Independent judge off (AIPLAT_FACTORY_PREREVIEW_JUDGE=off/unset). L0 only.",
        }
    if mode == "llm":
        return {
            "ok": False,
            "status": "skipped",
            "reason": "llm_judge_not_wired",
            "note": "L1=llm not wired; use ollaya or L0 only.",
        }

    import os

    try:
        # 冷启动 Ollaya 偶发 >2.5s；默认 5s，上限 8s
        want = int(os.environ.get("AIPLAT_FACTORY_PREREVIEW_TIMEOUT_MS") or 5000)
    except (TypeError, ValueError):
        want = 5000
    # §B.4：短超时优先，避免拖慢 HITL；冷启放宽上限
    timeout = max(800, min(want, 8000))

    findings = l0.get("findings") or []
    finding_lines = [
        f"- {f.get('code')}: {f.get('message')}"
        for f in findings[:12]
        if isinstance(f, dict)
    ]
    # L0 结构摘要作标注，不替代上游正文
    structural = _l1_evidence_summary(key, text, obj, state=state)
    input_keys = [
        str(k or "").strip()
        for k in (input_artifacts or [])
        if str(k or "").strip()
    ]
    has_upstream = bool(input_keys)
    upstream = assemble_l1_upstream_excerpts(
        state,
        input_keys,
        total_budget=3600 if structural else 4200,
    )
    # 待审产物预算：总 decision_state 上限 7500，留给 upstream + 头尾
    if has_upstream:
        head = (
            "Factory HITL advisory prereview (not final approval).\n"
            "Same evidence as generate; independent typed judge — "
            "does ARTIFACT UNDER REVIEW fulfill UPSTREAM? Do not invent facts.\n"
            f"artifact={key} stage={stage_id}\n"
            f"input_artifacts={input_keys}\n"
            f"upstream_truncated={bool(upstream.get('truncated'))}\n"
        )
        upstream_block = (
            "UPSTREAM (same as generate):\n" + str(upstream.get("text") or "")
        )
        cand_labels = {
            "approve": (
                "Human may approve: fulfills upstream input_artifacts enough to proceed"
            ),
            "revise": (
                "Reject-with-feedback: gaps vs upstream or weak quality; not fatal"
            ),
            "reject": (
                "Material defects vs upstream or incoherent; "
                "human should reject and redo"
            ),
        }
    else:
        head = (
            "Factory HITL advisory prereview (not final approval).\n"
            "ROOT STAGE: no input_artifacts — judge ARTIFACT UNDER REVIEW quality "
            "only. Do NOT invent missing upstream requirements.\n"
            f"artifact={key} stage={stage_id}\n"
            "input_artifacts=[]\n"
        )
        upstream_block = (
            "UPSTREAM (same as generate):\n"
            "(none — root/first stage; no upstream input_artifacts configured)"
        )
        cand_labels = {
            "approve": "Human may approve: coherent enough to proceed",
            "revise": "Reject-with-feedback for targeted fixes; not fatal",
            "reject": "Material defects; human should reject and redo",
        }
    l0_block = (
        "L0 structural notes (annotations only; not a second evidence source):\n"
        + ("\n".join(finding_lines) if finding_lines else "(none)")
    )
    if structural:
        l0_block += "\n" + structural[:1200]
    used = len(head) + len(l0_block) + len(upstream_block) + 80
    art_budget = max(600, 7500 - used)
    art_text = text or ""
    art_truncated = False
    if len(art_text) > art_budget:
        art_truncated = True
        art_text = art_text[:art_budget] + "\n[truncated]"
    state_txt = (
        head
        + upstream_block
        + "\n\nARTIFACT UNDER REVIEW:\n"
        + art_text
        + "\n\n"
        + l0_block
    )
    try:
        from core.harness.decision_shadow import independent_decide
    except Exception:
        return {
            "ok": False,
            "status": "skipped",
            "reason": "decision_shadow_unavailable",
            "note": "Decision client unavailable; L0 only.",
        }

    scored = independent_decide(
        kind="factory_hitl_prereview",
        trigger="factory_hitl_prereview",
        decision_state=state_txt[:7500],
        candidates=["approve", "revise", "reject"],
        candidate_labels=cand_labels,
        query_hash=f"hitl_prereview:{key}:{stage_id}",
        timeout_ms=timeout,
        extra={"has_upstream": has_upstream},
    )
    if not scored.get("ok"):
        drop = str(scored.get("drop_reason") or "ollaya_drop")
        note = "Independent judge returned no result; L0 only."
        if drop in ("endpoint_empty", "ollaya_endpoint_unconfigured"):
            drop = "ollaya_endpoint_unconfigured"
            note = "Ollaya endpoint not configured; L0 only."
        elif "timeout" in drop.lower():
            note = f"Independent judge timed out ({timeout}ms); L0 only; refresh to retry."
        elif "endpoint" in drop.lower() or "down" in drop.lower():
            note = "Independent judge unreachable; L0 only."
        elif drop == "error":
            note = (
                f"Independent judge error/timeout-like ({timeout}ms); "
                "L0 only; refresh to retry."
            )
        return {
            "ok": False,
            "status": "skipped",
            "reason": drop,
            "note": note,
        }
    choice = str(scored.get("shadow_choice") or "").strip().lower()
    if choice not in {"approve", "revise", "reject"}:
        return {
            "ok": False,
            "status": "skipped",
            "reason": "invalid_choice",
            "note": "",
        }
    note = str(
        scored.get("rationale")
        or scored.get("reason")
        or scored.get("explain")
        or ""
    ).strip()
    out: Dict[str, Any] = {
        "ok": True,
        "status": "ok",
        "choice": choice,
        "note": note[:800],
        "reason": "",
    }
    # Ollaya 校准量：把握 / 选项概率 / 可过关 noul / 风险分
    conf = scored.get("confidence")
    if conf is not None:
        try:
            out["confidence"] = float(conf)
        except (TypeError, ValueError):
            out["confidence"] = conf
    probs = scored.get("probs")
    if isinstance(probs, dict) and probs:
        out["probs"] = {
            str(k): float(v)
            for k, v in probs.items()
            if _safe_float(v) is not None
        }
    pn = scored.get("passable_noul")
    if pn is not None:
        fv = _safe_float(pn)
        if fv is not None:
            out["passable_noul"] = fv
    rs = scored.get("risk_score")
    if rs is not None:
        fv = _safe_float(rs)
        if fv is not None:
            out["risk_score"] = fv
    if scored.get("risk_confidence") is not None:
        out["risk_confidence"] = scored.get("risk_confidence")
    if isinstance(scored.get("risk_probs"), dict):
        out["risk_probs"] = scored["risk_probs"]
    if isinstance(scored.get("risk_legend"), dict):
        out["risk_legend"] = scored["risk_legend"]
    concern = str(scored.get("primary_concern") or "").strip()
    concern_probs = (
        scored.get("concern_probs")
        if isinstance(scored.get("concern_probs"), dict)
        else {}
    )
    # 行动为 revise/reject 却给 none：取非 none 最高概率主因（仍无则 other）
    if choice in {"revise", "reject"} and concern in ("", "none"):
        ranked = sorted(
            (
                (str(k), fv)
                for k, v in concern_probs.items()
                for fv in [_safe_float(v)]
                if str(k).strip() not in ("", "none") and fv is not None
            ),
            key=lambda kv: kv[1],
            reverse=True,
        )
        if ranked:
            concern = ranked[0][0]
            out["concern_fallback"] = True
            out["concern_fallback_from"] = "none→top_prob"
        else:
            concern = "other"
            out["concern_fallback"] = True
            out["concern_fallback_from"] = "none→other"
    # 首阶段无上游：禁止残留 upstream_* 主因（旧 sidecar / 模型串题）
    if not has_upstream and concern in {"upstream_gap", "upstream_mismatch"}:
        out["concern_fallback"] = True
        out["concern_fallback_from"] = f"{concern}→thin_spec(no_upstream)"
        concern = "thin_spec"
    if concern:
        out["primary_concern"] = concern
        out["concern_label"] = _concern_label(concern, input_keys=input_keys)
    if concern_probs:
        out["concern_probs"] = concern_probs
    if scored.get("concern_confidence") is not None:
        out["concern_confidence"] = scored.get("concern_confidence")
    # 确定性可核对缺口（与 Ollaya 主因互补；仅列具体 id/标题）。
    # 为什么：无硬缺口时禁止塞定性兜底句——否则 PRD/架构等多产物会显示相同
    # 「可核对缺口」，把「未检出」冒充成缺口（截图回归）。
    if has_upstream:
        gaps = list_upstream_coverage_gaps(
            state,
            input_keys,
            artifact_text=text or "",
            artifact_obj=obj,
            max_points=8,
        )
        if gaps:
            out["gap_points"] = gaps
        else:
            out["gap_points"] = []
    return out


# Gap/soft-advisory copy in English (engine §78b); Factory UI may localize display.
_GAP_COPY = {
    "baseline_src": "confirmed baseline",
    "missing_key": "{src} (key {uk}) missing or empty in state",
    "not_covered": "{src} {kind} '{label}' not found in artifact under review",
    "tip_paren": "({tip})",
    "qualitative": (
        "structured check found no concrete id/title gaps "
        "(qualitative; open full text vs upstream)"
    ),
}
# Stable substrings for matchers (must stay aligned with _GAP_COPY values).
_GAP_MISSING_STATE_MARKER = "missing or empty in state"
_GAP_QUALITATIVE_MARKER = "structured check found no concrete id/title"

_CONCERN_LABELS = {
    "none": "无明显问题",
    "upstream_gap": "相对上游漏覆盖/未兑现",
    "upstream_gap_baseline": "相对确认基线漏覆盖/未兑现",
    "upstream_mismatch": "与上游不一致/漂移",
    "upstream_mismatch_baseline": "与确认基线口径冲突",
    "thin_spec": "规格过薄/像壳子",
    "weak_ac": "验收标准弱或不可测",
    "scope_unclear": "范围/边界不清",
    "incoherent": "内部不一致",
    "downstream_risk": "结构尚可但下游风险高",
    "other": "其他质量问题",
}


def _concern_label(
    code: str,
    *,
    input_keys: Optional[List[str]] = None,
) -> str:
    """主因码 → 中文短标签。

    Args:
        code: primary_concern 枚举。
        input_keys: 上游键；仅 ``prd_data`` 时用「确认基线」措辞。
    """
    c = str(code or "").strip()
    keys = [str(k).strip() for k in (input_keys or []) if str(k).strip()]
    baseline_only = bool(keys) and all(k == "prd_data" for k in keys)
    if c == "upstream_gap" and baseline_only:
        return _CONCERN_LABELS["upstream_gap_baseline"]
    if c == "upstream_mismatch" and baseline_only:
        return _CONCERN_LABELS["upstream_mismatch_baseline"]
    return _CONCERN_LABELS.get(c, c)


def _safe_float(v: Any) -> Optional[float]:
    """可解析为 float 则返回，否则 None。"""
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _format_feedback(
    l0: Dict[str, Any],
    l1: Dict[str, Any],
    *,
    recommendation: str,
) -> str:
    """拼装可直接写入 HITL 驳回反馈的文本。"""
    lines: List[str] = [
        "[auto prereview — advisory only; did not mutate artifact]",
        f"recommendation={recommendation}",
    ]
    for f in l0.get("findings") or []:
        if isinstance(f, dict):
            lines.append(f"- [{f.get('severity')}] {f.get('code')}: {f.get('message')}")
    if l1.get("status") == "ok":
        bits = [f"L1(Ollaya)={l1.get('choice')}"]
        conf = _safe_float(l1.get("confidence"))
        if conf is not None:
            bits.append(f"confidence={conf:.0%}")
        pn = _safe_float(l1.get("passable_noul"))
        if pn is not None:
            bits.append(f"passable={pn:.0%}")
        rs = _safe_float(l1.get("risk_score"))
        if rs is not None:
            bits.append(f"risk={rs:.2f}")
        probs = l1.get("probs") if isinstance(l1.get("probs"), dict) else {}
        if probs:
            ranked = sorted(
                (
                    (str(k), fv)
                    for k, v in probs.items()
                    for fv in [_safe_float(v)]
                    if fv is not None
                ),
                key=lambda kv: kv[1],
                reverse=True,
            )[:3]
            if ranked:
                bits.append(
                    "probs[" + ", ".join(f"{k}={fv:.0%}" for k, fv in ranked) + "]"
                )
        concern = str(l1.get("primary_concern") or "").strip()
        if concern:
            bits.append(
                f"concern={concern}"
                + (
                    f"({l1.get('concern_label')})"
                    if l1.get("concern_label")
                    else ""
                )
            )
        if l1.get("note"):
            bits.append(str(l1.get("note")))
        head, *rest = bits
        lines.append(head + (" — " + "; ".join(rest) if rest else ""))
        gaps = l1.get("gap_points") if isinstance(l1.get("gap_points"), list) else []
        # 定性兜底不是可执行缺口，不得进 MUST fix 列表
        concrete = [
            str(gp or "").strip()
            for gp in gaps
            if str(gp or "").strip()
            and _GAP_QUALITATIVE_MARKER not in str(gp or "")
            and str(gp or "").strip() != str(_GAP_COPY.get("qualitative") or "")
        ]
        if concrete:
            # 为什么：驳回重生成时模型常忽略统计行 / 擅自重编号 FR；缺口须可执行且 id 原文照抄
            lines.append(
                "MUST fix on regenerate — cover each gap below in the new artifact "
                "(do not omit; map to concrete sections/APIs/flows). "
                "Cite PRD requirement IDs verbatim — do not renumber FR/US:"
            )
            for s in concrete[:12]:
                lines.append(f"  - {s}")
        # L0 通过但 L1 不通过：写明冲突，方便人审
        l0_rec = str(recommendation or "").strip().lower()
        l1_ch = str(l1.get("choice") or "").strip().lower()
        if l0_rec == "approve" and l1_ch in ("revise", "reject"):
            lines.append(
                "dissent: L0 structural pass vs L1 advisory "
                f"{l1_ch}"
                + (
                    f" because {l1.get('concern_label') or concern}"
                    if (l1.get("concern_label") or concern)
                    else ""
                )
                + "; human should open artifact — confidence may be low"
            )
    elif l1.get("status") == "skipped":
        lines.append(f"L1 skipped: {l1.get('reason') or l1.get('note') or ''}")
    return "\n".join(lines)[:6000]


def _prereview_sidecar_path(state: Dict[str, Any]) -> str:
    """``output_dir/_hitl_prereviews.json``；无 output_dir 则空串。"""
    import os

    base = str((state or {}).get("output_dir") or "").strip()
    if not base:
        return ""
    return os.path.join(base, "_hitl_prereviews.json")


def _write_prereview_sidecar(state: Dict[str, Any]) -> None:
    """把 ``_hitl_prereviews`` 落到 output_dir，供 get_full_state 重建后回看。"""
    import os

    path = _prereview_sidecar_path(state)
    bucket = (state or {}).get("_hitl_prereviews")
    if not path or not isinstance(bucket, dict) or not bucket:
        return
    try:
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(bucket, fh, ensure_ascii=False, indent=2, default=str)
    except Exception:
        _log.debug("write prereview sidecar skipped", exc_info=True)


def _load_prereview_sidecar(state: Dict[str, Any]) -> Dict[str, Any]:
    """读 sidecar；失败返回空 dict。"""
    import os

    path = _prereview_sidecar_path(state)
    if not path or not os.path.isfile(path):
        return {}
    try:
        with open(path, encoding="utf-8") as fh:
            raw = json.load(fh)
        return raw if isinstance(raw, dict) else {}
    except Exception:
        _log.debug("load prereview sidecar skipped", exc_info=True)
        return {}


def _l1_status(pv: Any) -> str:
    """预审条目的 L1 status（ok / skipped / ''）。"""
    if not isinstance(pv, dict):
        return ""
    l1 = pv.get("level1") if isinstance(pv.get("level1"), dict) else {}
    return str(l1.get("status") or "").strip().lower()


def _l1_reason(pv: Any) -> str:
    """预审条目的 L1 reason。"""
    if not isinstance(pv, dict):
        return ""
    l1 = pv.get("level1") if isinstance(pv.get("level1"), dict) else {}
    return str(l1.get("reason") or "").strip().lower()


def _l1_usable(pv: Any) -> bool:
    """是否已有可展示的 Ollaya L1 结果。"""
    return _l1_status(pv) == "ok"


def _l1_has_calibration(pv: Any) -> bool:
    """L1 是否已带完整 Ollaya 校准量（含主因码）。

    旧版仅 choice / 无 primary_concern 的结果在读路径会补跑一次。
    """
    if not isinstance(pv, dict):
        return False
    l1 = pv.get("level1") if isinstance(pv.get("level1"), dict) else {}
    if str(l1.get("status") or "").strip().lower() != "ok":
        return False
    # 新 schema：必须有主因码（approve 时亦为 none）
    if not str(l1.get("primary_concern") or "").strip():
        return False
    if _safe_float(l1.get("confidence")) is not None:
        return True
    if _safe_float(l1.get("passable_noul")) is not None:
        return True
    probs = l1.get("probs")
    return isinstance(probs, dict) and bool(probs)


def _needs_ollaya_fill(pv: Any) -> bool:
    """是否应补跑 Ollaya（缺 L1，或读路径 skip_l1 占位）。

    已因 judge_off / 未配置 endpoint 诚实跳过的不再反复打网。
    """
    if not isinstance(pv, dict) or not pv:
        return True
    if _l1_usable(pv):
        # 有 choice 但无校准量 → 补跑多题 decide（一次；成功后带 confidence 不再填）
        return not _l1_has_calibration(pv)
    reason = _l1_reason(pv)
    if reason == "skip_l1":
        return True
    if _l1_status(pv) == "skipped" and reason in (
        "judge_off",
        "ollaya_endpoint_unconfigured",
        "decision_shadow_unavailable",
        "llm_not_wired",
    ):
        return False
    if _l1_status(pv) == "skipped":
        # 瞬时失败（超时/error/不可达/HTTP）：读路径再试；成功落盘后不再填
        if reason in ("", "skip_l1", "error", "endpoint_down", "invalid_choice"):
            return True
        if "timeout" in reason or "drop" in reason or reason.startswith("http_"):
            return True
        return False
    return True


def _prefer_prereview(a: Any, b: Any) -> Dict[str, Any]:
    """两份预审择优：优先有可用 L1 的；同档优先带校准量；再取 findings 更全的。"""
    if not isinstance(a, dict):
        return b if isinstance(b, dict) else {}
    if not isinstance(b, dict):
        return a
    if _l1_usable(a) and not _l1_usable(b):
        chosen = a
    elif _l1_usable(b) and not _l1_usable(a):
        chosen = b
    elif _l1_has_calibration(a) and not _l1_has_calibration(b):
        chosen = a
    elif _l1_has_calibration(b) and not _l1_has_calibration(a):
        chosen = b
    else:
        fa = list(a.get("findings") or [])
        fb = list(b.get("findings") or [])
        if len(fb) != len(fa):
            chosen = b if len(fb) > len(fa) else a
        else:
            # 平手：取 b（调用方传入的较新一次，避免 error 占位永久粘住）
            chosen = b
    # 与生成同一证据键：任一方有 input_artifacts 则补到结果上
    other = b if chosen is a else a
    if not (
        isinstance(chosen.get("input_artifacts"), list) and chosen.get("input_artifacts")
    ) and isinstance(other.get("input_artifacts"), list) and other.get("input_artifacts"):
        chosen = dict(chosen)
        chosen["input_artifacts"] = list(other["input_artifacts"])
    return chosen


def _hydrate_l1_budget() -> int:
    """单次 hydrate 最多补跑几次 Ollaya（防轮询拖死）。"""
    import os

    try:
        n = int(os.environ.get("AIPLAT_FACTORY_PREREVIEW_HYDRATE_L1_MAX") or 6)
    except (TypeError, ValueError):
        n = 6
    return max(0, min(n, 12))


def _find_stage_for_artifact(
    artifact_key: str,
    stages: Optional[List[Any]],
) -> Any:
    """按 output_artifact 在阶段表中找 stage。

    Args:
        artifact_key: 产物键。
        stages: 阶段列表。
    """
    key = str(artifact_key or "").strip()
    if not key or not stages:
        return None
    for st in stages:
        if st is None:
            continue
        if isinstance(st, dict):
            oat = str(st.get("output_artifact") or "").strip()
        else:
            oat = str(getattr(st, "output_artifact", "") or "").strip()
        if oat == key:
            return st
    return None


def _gaps_are_missing_baseline(gaps: Any) -> bool:
    """缺口列表是否全是「state 中基线缺失」类诊断（非真实 FR 漏覆盖）。

    Args:
        gaps: ``gap_points`` 列表。
    """
    if not isinstance(gaps, list) or not gaps:
        return False
    return all(_GAP_MISSING_STATE_MARKER in str(g or "") for g in gaps)


def _gaps_are_only_qualitative(gaps: Any) -> bool:
    """缺口是否仅为定性兜底句（无具体 id/标题）。

    Args:
        gaps: ``gap_points`` 列表。
    """
    if not isinstance(gaps, list) or not gaps:
        return True
    q = str(_GAP_COPY.get("qualitative") or "")
    return all(
        str(g or "").strip() == q or _GAP_QUALITATIVE_MARKER in str(g or "")
        for g in gaps
    )


_SOFT_ADVISORY_CONCERN_LABEL = "low-confidence qualitative concern (no hard gaps)"
_SOFT_ADVISORY_TIP = (
    "No hard id/title gaps and low confidence: prefer human approve; "
    "do not auto-reject on this alone."
)
_SOFT_ADVISORY_FEEDBACK_MARKER = "prefer human approve"
_SOFT_UPSTREAM_CONCERNS = frozenset(
    {
        "upstream_gap",
        "upstream_mismatch",
        "upstream_gap_baseline",
        "upstream_mismatch_baseline",
    }
)


def _ensure_soft_advisory_concern_label(l1: Dict[str, Any]) -> Dict[str, Any]:
    """soft_advisory 时把吓人的 upstream_* 文案换成温和标签。

    Args:
        l1: 已（或将）标记 soft_advisory 的 L1。
    """
    concern = str(l1.get("primary_concern") or "").strip()
    if concern not in _SOFT_UPSTREAM_CONCERNS:
        return l1
    if str(l1.get("concern_label") or "").strip() == _SOFT_ADVISORY_CONCERN_LABEL:
        return l1
    out = dict(l1)
    out["concern_label"] = _SOFT_ADVISORY_CONCERN_LABEL
    out["soft_advisory_reason"] = (
        out.get("soft_advisory_reason")
        or "low_confidence_upstream_without_concrete_gaps"
    )
    return out


def _mark_soft_advisory_if_weak(l1: Dict[str, Any]) -> Dict[str, Any]:
    """低把握 + 无硬缺口时打 soft_advisory，避免 UI 推「同意预审并驳回」。

    Args:
        l1: Ollaya L1 dict。
    """
    if not isinstance(l1, dict):
        return l1
    if str(l1.get("status") or "").strip().lower() != "ok":
        return l1
    if l1.get("soft_advisory"):
        return _ensure_soft_advisory_concern_label(l1)
    ch = str(l1.get("choice") or "").strip().lower()
    conf = _safe_float(l1.get("confidence"))
    if ch not in {"reject", "revise"} or conf is None or conf >= 0.4:
        return l1
    if not _gaps_are_only_qualitative(l1.get("gap_points")):
        return l1
    out = dict(l1)
    out["soft_advisory"] = True
    out = _ensure_soft_advisory_concern_label(out)
    tip = _SOFT_ADVISORY_TIP
    note = str(out.get("note") or "").strip()
    if tip not in note:
        out["note"] = f"{note}\n{tip}".strip() if note else tip
    return out


def _apply_soft_advisory_to_prereview(pv: Dict[str, Any]) -> Dict[str, Any]:
    """对整份预审打 soft_advisory 并刷新 feedback_blob。

    Args:
        pv: 预审 dict。
    """
    if not isinstance(pv, dict):
        return pv
    l1 = pv.get("level1") if isinstance(pv.get("level1"), dict) else None
    if not l1:
        return pv
    marked = _mark_soft_advisory_if_weak(l1)
    if marked is l1 and not marked.get("soft_advisory"):
        return pv
    label_ok = (
        str((marked or {}).get("concern_label") or "").strip()
        == _SOFT_ADVISORY_CONCERN_LABEL
        or str((marked or {}).get("primary_concern") or "").strip()
        not in _SOFT_UPSTREAM_CONCERNS
    )
    if (
        marked is l1
        and l1.get("soft_advisory")
        and label_ok
        and _SOFT_ADVISORY_FEEDBACK_MARKER in str(pv.get("feedback_blob") or "")
    ):
        return pv
    out = dict(pv)
    out["level1"] = marked
    out["feedback_blob"] = _format_feedback(
        out.get("level0") or {},
        marked,
        recommendation=str(out.get("recommendation") or "revise"),
    )
    return out


def _should_rerun_l1_after_baseline_restore(
    old_pv: Dict[str, Any],
    patched: Dict[str, Any],
) -> bool:
    """基线从「state 缺失」假缺口刚修好时，旧 Ollaya upstream_* 不可信，宜补跑一次。

    Args:
        old_pv: 修补前预审。
        patched: ``_patch_gap_points_if_missing`` 结果。
    """
    old_l1 = old_pv.get("level1") if isinstance(old_pv.get("level1"), dict) else {}
    new_l1 = patched.get("level1") if isinstance(patched.get("level1"), dict) else {}
    if not _gaps_are_missing_baseline(old_l1.get("gap_points")):
        return False
    if _gaps_are_missing_baseline(new_l1.get("gap_points")):
        return False
    concern = str(new_l1.get("primary_concern") or "").strip()
    return concern in {"upstream_gap", "upstream_mismatch"}


def _should_rerun_l1_stale_upstream_no_concrete_gaps(
    pv: Dict[str, Any],
    state: Dict[str, Any],
) -> bool:
    """已有定性-only 缺口但仍挂 upstream_*：多半是缺基线时的旧裁决，补跑一次。

    Args:
        pv: 当前预审。
        state: 已（或应）含 ``prd_data`` 的 state。
    """
    l1 = pv.get("level1") if isinstance(pv.get("level1"), dict) else {}
    if l1.get("rerun_after_baseline_restore"):
        return False
    concern = str(l1.get("primary_concern") or "").strip()
    if concern not in {"upstream_gap", "upstream_mismatch"}:
        return False
    if not _gaps_are_only_qualitative(l1.get("gap_points")):
        return False
    pd = state.get("prd_data") if isinstance(state, dict) else None
    if not isinstance(pd, dict):
        return False
    return bool(pd.get("title") or pd.get("functional_requirements"))


def _patch_gap_points_if_missing(
    pv: Dict[str, Any],
    *,
    state: Dict[str, Any],
    payload: Any,
) -> Optional[Dict[str, Any]]:
    """读时重算确定性 ``gap_points``（字面 id/标题核对；种子约束生成侧）。

    不重跑 Ollaya。基线已回填后须刷新，避免驳回反馈继续传播接线噪音。

    Args:
        pv: 已有预审 dict。
        state: pipeline state。
        payload: 产物 payload。

    Returns:
        补过的新 dict；无需补则 None。
    """
    l1 = pv.get("level1") if isinstance(pv.get("level1"), dict) else None
    if not l1:
        return None
    old_gaps = l1.get("gap_points") if "gap_points" in l1 else None
    keys = pv.get("input_artifacts")
    input_keys = [str(k).strip() for k in (keys or []) if str(k).strip()] if isinstance(keys, list) else []
    if not input_keys:
        return None
    text = ""
    if isinstance(payload, dict):
        text = str(payload.get("raw_output") or "")
    obj = _try_obj(payload)
    gaps = list_upstream_coverage_gaps(
        state,
        input_keys,
        artifact_text=text,
        artifact_obj=obj,
        max_points=8,
    )
    # 为什么：读路径也禁止再注入定性兜底；旧 sidecar 里的同质「可核对缺口」应清掉
    if gaps == list(old_gaps or []):
        return None
    out = dict(pv)
    l1n = dict(l1)
    l1n["gap_points"] = gaps
    out["level1"] = l1n
    out = _apply_soft_advisory_to_prereview(out)
    out["feedback_blob"] = _format_feedback(
        out.get("level0") or {},
        out.get("level1") or l1n,
        recommendation=str(out.get("recommendation") or "revise"),
    )
    return out


def hydrate_artifact_prereviews(
    state: Dict[str, Any],
    *,
    skip_l1: bool = False,
    fill_missing_l1: bool = True,
    stages: Optional[List[Any]] = None,
) -> Dict[str, Any]:
    """读时补齐 ``_hitl_prereviews``：sidecar 优先，缺则现算；缺 L1 则补 Ollaya。

    为什么：``get_full_state`` 只还原 ``{raw_output, elapsed_sec}``，内存预审会丢。
    用户要求随时能看 Ollaya：读路径对 ``skip_l1`` 占位 / 缺失 L1 补跑一次并写 sidecar，
    之后轮询只读盘，不再打网。
    存量预审若 ``input_artifacts=[]`` 但 Agent 契约有键（如 ``prd_data``），强制重算以免
    UI 永久显示「未配置 input_artifacts」。

    Args:
        state: pipeline state（原地修改）。
        skip_l1: True 时本趟绝不调 Ollaya（仅 L0 / sidecar）。
        fill_missing_l1: 非 skip_l1 时，对缺 L1 的产物补跑独立裁决。
        stages: 可选阶段配置（用于解析/回退 Agent 契约）。

    Returns:
        ``{ok, hydrated, from_sidecar, l1_filled}``。
    """
    if not isinstance(state, dict):
        return {"ok": False, "hydrated": [], "from_sidecar": 0, "l1_filled": []}
    try:
        from core.harness.execution.prd_quality_gate import restore_prd_data_baseline

        restore_prd_data_baseline(state)
    except Exception:
        _log.debug("hydrate restore_prd_data_baseline skipped", exc_info=True)
    stage_list = stages if isinstance(stages, list) else None
    if stage_list is None:
        raw_stages = state.get("_pipeline_stages") or state.get("stages")
        if isinstance(raw_stages, list):
            stage_list = raw_stages
    bucket = state.get("_hitl_prereviews")
    if not isinstance(bucket, dict):
        bucket = {}
        state["_hitl_prereviews"] = bucket
    sidecar = _load_prereview_sidecar(state)
    from_sidecar = 0
    for k, pv in sidecar.items():
        key = str(k or "").strip()
        if not key or not isinstance(pv, dict):
            continue
        if key not in bucket:
            bucket[key] = pv
            from_sidecar += 1
        else:
            bucket[key] = _prefer_prereview(bucket.get(key), pv)
        art = state.get(key)
        if isinstance(art, dict):
            art["prereview"] = bucket[key]
    hydrated: List[str] = []
    l1_filled: List[str] = []
    skip_keys = {"test_report", "testReport"}
    l1_budget = 0 if skip_l1 or not fill_missing_l1 else _hydrate_l1_budget()

    for key, val in list(state.items()):
        k = str(key or "").strip()
        if not k or k.startswith("_") or k in skip_keys:
            continue
        if not isinstance(val, dict):
            continue
        if not (val.get("raw_output") or val.get("test_questions")):
            continue
        existing = bucket.get(k) if isinstance(bucket.get(k), dict) else None
        stage_for_key = _find_stage_for_artifact(k, stage_list)
        # 存量空上游：Agent 契约有键则强制重算（否则 UI 永久「未配置」）
        need_upstream_refresh = False
        if isinstance(existing, dict):
            old_keys = existing.get("input_artifacts")
            old_empty = not (isinstance(old_keys, list) and old_keys)
            if old_empty and stage_for_key is not None:
                resolved = resolve_stage_input_artifact_keys(
                    stage_for_key, stages=stage_list
                )
                if resolved:
                    need_upstream_refresh = True
        need_create = existing is None or need_upstream_refresh
        need_l1 = bool(existing) and (
            _needs_ollaya_fill(existing) or need_upstream_refresh
        )
        force_l1_after_baseline = False  # 基线回填后强制补跑 L1
        if not need_create and not need_l1 and isinstance(existing, dict):
            patched = _patch_gap_points_if_missing(
                existing, state=state, payload=val
            )
            if patched:
                bucket[k] = patched
                val["prereview"] = patched
                hydrated.append(k)
                if (
                    _should_rerun_l1_after_baseline_restore(existing, patched)
                    and l1_budget > 0
                    and not skip_l1
                ):
                    force_l1_after_baseline = True
                    existing = patched
                    need_l1 = True
                else:
                    existing = patched
            if (
                not force_l1_after_baseline
                and not need_l1
                and l1_budget > 0
                and not skip_l1
                and _should_rerun_l1_stale_upstream_no_concrete_gaps(existing, state)
            ):
                force_l1_after_baseline = True
                need_l1 = True
            if not need_create and not need_l1:
                if isinstance(existing, dict):
                    softened = _apply_soft_advisory_to_prereview(existing)
                    if softened is not existing:
                        bucket[k] = softened
                        existing = softened
                        hydrated.append(k)
                    val["prereview"] = existing
                continue
        # 缺整份 → 现算；仅缺 L1 → 在预算内带 Ollaya 重算（覆盖 skip_l1 占位）
        do_l1 = (need_create or need_l1) and l1_budget > 0 and not skip_l1
        if need_l1 and not do_l1 and existing is not None and not need_upstream_refresh:
            # 预算用尽：保留现有（含 skip_l1 占位），下轮再补
            val["prereview"] = existing
            continue
        # 与生成同一证据：优先复用已落盘的非空 input_artifacts；空则让 resolve 回退契约
        stored_inputs = None
        if isinstance(existing, dict) and not need_upstream_refresh:
            raw_in = existing.get("input_artifacts")
            if isinstance(raw_in, (list, tuple)) and raw_in:
                stored_inputs = list(raw_in)
        try:
            result = factory_hitl_prereview(
                artifact_key=k,
                payload=val,
                stage_id=str(
                    (existing or {}).get("stage_id")
                    or _stage_agent_id(stage_for_key)
                    or k
                ),
                state=state,
                skip_l1=not do_l1,
                stage=stage_for_key,
                stages=stage_list,
                input_artifacts=stored_inputs,
            )
        except Exception:
            _log.debug("hydrate prereview failed key=%s", k, exc_info=True)
            continue
        if not isinstance(result, dict) or not result.get("ok"):
            continue
        # 若新结果仍无 L1 但旧结果有 L1，保留旧 L1
        if existing and _l1_usable(existing) and not _l1_usable(result):
            result = dict(result)
            result["level1"] = existing.get("level1")
            result["feedback_blob"] = _format_feedback(
                result.get("level0") or {},
                result["level1"],
                recommendation=str(result.get("recommendation") or "revise"),
            )
        # 键集不因补跑丢失：旧有新无时保留
        if (
            isinstance(existing, dict)
            and isinstance(existing.get("input_artifacts"), list)
            and existing.get("input_artifacts")
            and not (isinstance(result.get("input_artifacts"), list) and result.get("input_artifacts"))
        ):
            result = dict(result)
            result["input_artifacts"] = list(existing["input_artifacts"])
        if force_l1_after_baseline and _l1_usable(result):
            # 基线回填后的补跑：优先用新 L1，勿被旧 upstream_* 校准量粘住
            merged = dict(result)
            if (
                isinstance(existing, dict)
                and isinstance(existing.get("input_artifacts"), list)
                and existing.get("input_artifacts")
                and not (
                    isinstance(merged.get("input_artifacts"), list)
                    and merged.get("input_artifacts")
                )
            ):
                merged["input_artifacts"] = list(existing["input_artifacts"])
        else:
            merged = _prefer_prereview(existing, result) if existing else result
        if (
            force_l1_after_baseline
            and do_l1
            and isinstance(merged, dict)
            and (_l1_usable(merged) or _l1_status(merged) == "skipped")
        ):
            # 仅在补跑出可用/诚实跳过结果时打标，失败则下轮还可再试
            merged = dict(merged)
            l1m = merged.get("level1") if isinstance(merged.get("level1"), dict) else {}
            l1m = dict(l1m)
            l1m["rerun_after_baseline_restore"] = True
            merged["level1"] = l1m
        if isinstance(merged, dict):
            merged = _apply_soft_advisory_to_prereview(merged)
        bucket[k] = merged
        val["prereview"] = merged
        if need_create or force_l1_after_baseline:
            hydrated.append(k)
        if do_l1:
            l1_budget -= 1
            if _l1_usable(merged) or _l1_status(merged) == "skipped":
                l1_filled.append(k)
    if hydrated or from_sidecar or l1_filled:
        _write_prereview_sidecar(state)
    return {
        "ok": True,
        "hydrated": hydrated,
        "from_sidecar": from_sidecar,
        "l1_filled": l1_filled,
    }
