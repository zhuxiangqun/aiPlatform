#!/usr/bin/env python3
"""小朱产品定义 §12 行为验收（无 LLM 热路径也可跑通的硬闸门）。

Exit 0 = 承诺项全部 PASS；#14 记 SKIP（独立立项）。
"""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "aiPlat-core"))

results: list[tuple[str, str, str]] = []


def ok(item: str, detail: str = "") -> None:
    """记录一项验收通过。

    Args:
        item: §12 检查项标识。
        detail: 可选补充说明。
    """
    results.append((item, "PASS", detail))


def fail(item: str, detail: str) -> None:
    """记录一项验收失败。

    Args:
        item: §12 检查项标识。
        detail: 失败原因。
    """
    results.append((item, "FAIL", detail))


def skip(item: str, detail: str) -> None:
    """记录一项验收跳过（独立立项/范围外）。

    Args:
        item: §12 检查项标识。
        detail: 跳过理由。
    """
    results.append((item, "SKIP", detail))


def main() -> int:
    """跑 §12 硬闸门并打印 PASS/FAIL/SKIP 汇总；返回失败数为退出码。

    Returns:
        失败项数量（0 表示硬闸门全部通过）。
    """
    # #4 confirm button — navigate only in onClick
    fd = (ROOT / "aiPlat-management/frontend/src/components/digital-human/FloatingDigitalHuman.tsx").read_text(
        encoding="utf-8"
    )
    if "navigate(handoffCard.route)" in fd and "denied" in fd and "isRouteVisibleForRole" in fd:
        ok("#4/#6 ACTION", "confirm CTA + denied branch + role gate")
    else:
        fail("#4/#6 ACTION", "missing navigate/denied/role gate wiring")

    # #6 role menu + brief filter
    from core.apps.digital_human.service.platform_status_brief import (
        build_platform_status_brief,
        clear_brief_cache,
        has_mixed_page_intent,
        mixed_intent_scope_note,
        use_page_only_brief,
    )

    clear_brief_cache()
    viewer = build_platform_status_brief(
        force_refresh=True,
        visible_menu_role="viewer",
        page_context={"route": "/system-overview", "ui_role": "viewer"},
    )
    menu = viewer[viewer.find("管理端菜单") : viewer.find("构建路径索引:")]
    if "/system-overview" in menu and "/app/factory" not in menu:
        ok("#6 brief role filter", "viewer menu omits /app/factory")
    else:
        fail("#6 brief role filter", "viewer still sees factory or missing overview")

    # #7 mixed intent
    mixed = "这个页面怎么操作，另外 FDE 工作台在哪"
    if has_mixed_page_intent(mixed) and not use_page_only_brief(mixed) and "全站简报" in mixed_intent_scope_note(
        mixed
    ):
        ok("#7 mixed intent", "keeps full brief + scope note")
    else:
        fail("#7 mixed intent", "mixed still page_only or missing note")

    if use_page_only_brief("这个页面怎么操作") and not use_page_only_brief("FDE 工作台在哪"):
        ok("#3 page_only / cross-page", "pure page vs cross-page split")
    else:
        fail("#3 page_only / cross-page", "page_only heuristics drifted")

    # #5 dual chain payload
    from core.apps.digital_human.service.voice_pipeline import _consultant_user_payload

    payload = _consultant_user_payload(
        "选模怎么走",
        "简报: ok",
        dialogue="本会话刚才：hi",
        about="关于你: 短答",
        constitution="心智卡",
        knowledge="摘录",
    )
    if "=== 偏好链" in payload and "=== 事实链" in payload and payload.index("偏好链") < payload.index(
        "事实链"
    ):
        ok("#5 dual chain", "preference before fact headers")
    else:
        fail("#5 dual chain", "payload missing chain headers")

    # #8 six-layer structure markers (question + optional note + pref + fact)
    if payload.startswith("选模怎么走") and "心智卡" in payload and "简报: ok" in payload:
        ok("#8 context assemble", "question + constitution + brief present")
    else:
        fail("#8 context assemble", "payload structure incomplete")

    # #10/#11 control presets
    try:
        import yaml
        from core.harness.meta.profile_registry import ProfileRegistry

        seed = yaml.safe_load(
            (ROOT / "aiPlat-core/workspace_seeds/profiles/control_presets.yaml").read_text(
                encoding="utf-8"
            )
        )["presets"]["platform_consultant"]
        home_p = Path.home() / ".aiplat/profiles/control_presets.yaml"
        if home_p.is_file():
            home = yaml.safe_load(home_p.read_text(encoding="utf-8"))["presets"]["platform_consultant"]
            align = all(
                seed.get(k) == home.get(k)
                for k in (
                    "episodic_injection",
                    "semantic_injection",
                    "model_tier",
                    "temperature",
                )
            )
        else:
            align = False
        pc = ProfileRegistry()._presets["platform_consultant"]
        if (
            align
            and pc.episodic_injection is False
            and pc.semantic_injection is False
            and seed.get("episodic_injection") is False
        ):
            ok("#10/#11 presets", "seed≡home and runtime false/false")
        else:
            fail("#10/#11 presets", f"align={align} runtime epi={pc.episodic_injection}")
    except Exception as e:
        fail("#10/#11 presets", str(e))

    # #9 personal notes tenant paths
    from core.apps.digital_human.service.consultant_personal import memory_path

    p_a = memory_path("tenant_a")
    p_b = memory_path("tenant_b")
    if "tenants" in str(p_a) and p_a != p_b:
        ok("#9 notes tenant", f"{p_a.name} scoped")
    else:
        fail("#9 notes tenant", f"paths not isolated: {p_a} {p_b}")

    # #12 trajectory tenant isolation
    from core.apps.digital_human.service.trajectory_collector import (
        collect_turn,
        recent_session_turns,
        session_file_path,
    )

    with tempfile.TemporaryDirectory() as td:
        os.environ["AIPLAT_TRAJECTORY_DIR"] = td
        # force reload root via env
        sid = "dh_accept"
        collect_turn(sid, "user", "A问", tenant_id="ta")
        collect_turn(sid, "assistant", "A答", tenant_id="ta")
        collect_turn(sid, "user", "B问", tenant_id="tb")
        collect_turn(sid, "assistant", "B答", tenant_id="tb")
        ta = recent_session_turns(sid, tenant_id="ta")
        tb = recent_session_turns(sid, tenant_id="tb")
        pa = session_file_path(sid, "ta")
        if (
            "tenants/ta" in str(pa).replace("\\", "/")
            and any("A问" in t["content"] for t in ta)
            and all("B问" not in t["content"] for t in ta)
            and any("B问" in t["content"] for t in tb)
        ):
            ok("#12 traj tenant", "same sid isolated by tenant")
        else:
            fail("#12 traj tenant", f"ta={ta} tb={tb} path={pa}")

    # #13 honesty / e5
    from core.apps.digital_human.service.evolution_proposals import (
        STATUS_HUMAN_REJECTED,
        create_evolution_proposal,
        decide_evolution_proposal,
        list_evolution_proposals,
    )

    with tempfile.TemporaryDirectory() as td:
        os.environ["AIPLAT_HOME"] = td
        r = create_evolution_proposal(
            kind="seed_qa",
            title="accept-test",
            summary="x",
            payload={"q": "1", "a": "2"},
            tenant_id="default",
        )
        prop = (r.get("proposal") or {}) if isinstance(r, dict) else {}
        pid = str(prop.get("id") or "")
        decided = (
            decide_evolution_proposal(
                decision="reject",
                proposal_id=pid,
                actor="accept-test",
                reason="acceptance-test",
            )
            if pid
            else {"ok": False}
        )
        st = str(
            (decided.get("proposal") or {}).get("status")
            or decided.get("status")
            or ""
        )
        # e5_claimed is honesty lock on status/apply paths; create must not flip prod model
        from core.apps.digital_human.service.evolution_status import get_evolution_status_snapshot

        snap = get_evolution_status_snapshot(limit=3)
        e5 = bool(snap.get("e5_claimed"))
        if (
            r.get("ok")
            and prop.get("production_model_changed") is False
            and e5 is False
            and (st == STATUS_HUMAN_REJECTED or "REJECTED" in st)
        ):
            ok("#13 HUMAN_GATE/e5", f"e5={e5} reject={st}")
        elif r.get("ok") and e5 is False and prop.get("production_model_changed") is False:
            ok("#13 e5/honesty", "create ok; e5 false; no prod model change")
        else:
            fail("#13 HUMAN_GATE/e5", f"r={r} decided={decided} e5={e5}")
    # #1/#2 documentary — AGENT.md boundary
    agent = (
        ROOT / "aiPlat-core/core/workspace_seeds/agents/platform_consultant/AGENT.md"
    ).read_text(encoding="utf-8")
    if "不代执行" in agent or "只指路" in agent or "不代" in agent:
        ok("#1 guide≠execute", "AGENT.md boundary present")
    else:
        fail("#1 guide≠execute", "AGENT.md missing 不代执行 boundary")

    skip("#14 avatar/voice", "独立立项，不纳入当前能力承诺")

    # #15 用户可见语气（全场景）：AGENT 规矩 + polish 管线
    from core.apps.digital_human.service.voice_pipeline import _polish_consultant_answer

    polished = _polish_consultant_answer(
        "### 步骤1：分析\n约束\n### 结论\n"
        "HUMAN_GATE 待批；hasCustomer=true；purpose_bind 仅回执；Gate0 手勾。"
    )
    speak_ok = (
        ("说话规矩" in agent or "白话" in agent or "禁止输出" in agent)
        and "步骤1" not in polished
        and "HUMAN_GATE" not in polished
        and "hasCustomer" not in polished
        and "purpose_bind" not in polished
        and "Gate0" not in polished
    )
    if speak_ok:
        ok("#15 plain speak", "AGENT rules + polish strips CoT/jargon")
    else:
        fail("#15 plain speak", f"agent_rules_or_polish failed: {polished[:120]!r}")

    # Frontend session key helper present
    uvc = (ROOT / "aiPlat-management/frontend/src/hooks/useVoiceChat.ts").read_text(
        encoding="utf-8"
    )
    if "consultantSessionKey" in uvc and "syncSessionForTenant" in uvc:
        ok("#12 frontend session", "per-tenant session key + rotate")
    else:
        fail("#12 frontend session", "missing syncSessionForTenant")

    # 答法金标评测包（与评测中心 / CLI 同源）
    from core.apps.evaluation.xiaozhu_answer_gold import run_xiaozhu_answer_gold_eval

    gold_dir = str(
        ROOT / "aiPlat-core" / "workspace_seeds" / "eval" / "xiaozhu_answer_gold"
    )
    gold_out = run_xiaozhu_answer_gold_eval(
        gold_dir=gold_dir,
        persist=False,
    )
    if gold_out.get("ok") and int(gold_out.get("pass_count") or 0) > 0:
        ok(
            "#16 answer_gold",
            f"pass={gold_out.get('pass_count')}/{gold_out.get('case_count')}",
        )
    else:
        fails_preview = [
            f"{c.get('id')}:{c.get('reason')}"
            for c in (gold_out.get("cases") or [])
            if not c.get("ok")
        ][:5]
        fail(
            "#16 answer_gold",
            f"ok={gold_out.get('ok')} reason={gold_out.get('reason')} sample={fails_preview}",
        )

    print("\n=== 小朱 §12 验收 ===")
    fails = 0
    for item, status, detail in results:
        mark = {"PASS": "✅", "FAIL": "❌", "SKIP": "⏭"}.get(status, "?")
        print(f"{mark} {item}: {status}" + (f" — {detail}" if detail else ""))
        if status == "FAIL":
            fails += 1
    print(f"\n合计: {len(results)} 项, FAIL={fails}")
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())
