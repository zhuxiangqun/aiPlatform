"""Deterministic Factory one-click fix planning (kernel-generic).

Maps test_report bugs → team stage agent_ids using ``output_artifact`` /
``test_execution_mode`` / execution kind — no product skill names.
"""

from __future__ import annotations

import copy
import json
import logging
import re
from typing import Any, Dict, List, Optional, Sequence, Tuple

_log = logging.getLogger(__name__)


def _is_demo_platform_host(url_low: str) -> bool:
    """URL 是否命中媒体 pack 演示平台 host（youtube/bilibili 等）。

    Args:
        url_low: 已小写的 URL/路径。
    """
    low = str(url_low or "")
    if not low:
        return False
    try:
        # 为什么：harness→apps 禁止直导；经 CoreFacade（NORM-LAYER / F2）
        from core.api.core_facade import demo_platform_host_markers

        return any(m in low for m in demo_platform_host_markers())
    except Exception:
        return False


def _skill_has_path0_role(skill: str, role: str) -> bool:
    """``skill`` 是否属 Path0 catalog 指定 role（Harness 勿写死 Skill 实名）。

    Args:
        skill: skill 名或 alias。
        role: 如 ``subtitle`` / ``ingress``。
    """
    sn = str(skill or "").strip()
    r = str(role or "").strip()
    if not sn or not r:
        return False
    try:
        from core.harness.maintenance.asset_boundary import platform_media_skills_for_role

        names = {str(x) for x in platform_media_skills_for_role(r) if str(x).strip()}
        if sn in names:
            return True
        # 为什么：harness→apps 禁止直导；经 CoreFacade（NORM-LAYER / F2）
        from core.api.core_facade import resolve_media_handler_name

        canon = resolve_media_handler_name(sn) or sn
        return bool(canon and canon in names)
    except Exception:
        _log.debug("path0 role lookup skipped skill=%s role=%s", sn, r, exc_info=True)
        return False


def _parse_report(test_report: Any) -> Dict[str, Any]:
    if isinstance(test_report, dict):
        return test_report
    text = str(test_report or "").strip()
    if not text:
        return {}
    if text.startswith("{"):
        try:
            obj = json.loads(text)
            return obj if isinstance(obj, dict) else {}
        except json.JSONDecodeError:
            pass  # noqa: cleanup-best-effort
    start, end = text.find("{"), text.rfind("}")
    if 0 <= start < end:
        try:
            obj = json.loads(text[start : end + 1])
            return obj if isinstance(obj, dict) else {}
        except json.JSONDecodeError:
            return {}
    return {}


def parse_agent_manifest(agent_app: Any) -> Dict[str, Any]:
    """从 agent_app 产物解析 manifest dict（失败返回空）。

    Args:
        agent_app: agent_app raw 文本、JSON dict 或含 raw_output 的包装。
    """
    if isinstance(agent_app, dict):
        if isinstance(agent_app.get("agents"), list) or isinstance(
            agent_app.get("skill_routing"), dict
        ):
            return agent_app
        raw = agent_app.get("raw_output")
        if raw is not None:
            return parse_agent_manifest(raw)
        return {}
    text = str(agent_app or "").strip()
    if not text:
        return {}
    # 跳过 ## FILE 前的推理；优先 agent_manifest.json 块
    try:
        from core.harness.execution.factory_artifact_sanitize import (
            strip_reasoning_preamble,
        )

        text = strip_reasoning_preamble(text)
    except Exception:
        pass  # noqa: cleanup-best-effort
    m = re.search(
        r"##\s*FILE:\s*[^\n]*agent_manifest\.json\s*\n+(.*?)(?=\n##\s*FILE:|\Z)",
        text,
        flags=re.I | re.S,
    )
    blob = m.group(1).strip() if m else text
    start, end = blob.find("{"), blob.rfind("}")
    if 0 <= start < end:
        try:
            obj = json.loads(blob[start : end + 1])
            return obj if isinstance(obj, dict) else {}
        except json.JSONDecodeError:
            return {}
    return {}


def manifest_agent_names(manifest: Dict[str, Any]) -> set:
    """manifest.agents[].name 集合。

    Args:
        manifest: agent_manifest dict。
    """
    out: set = set()
    for a in manifest.get("agents") or []:
        if isinstance(a, dict):
            n = str(a.get("name") or "").strip()
            if n:
                out.add(n)
    return out


def manifest_routing_keys(manifest: Dict[str, Any]) -> set:
    """skill_routing 的 key（可 skill_invoke 的 Skill 名）。

    Args:
        manifest: agent_manifest dict。
    """
    routing = manifest.get("skill_routing")
    if not isinstance(routing, dict):
        return set()
    return {str(k).strip() for k in routing.keys() if str(k).strip()}


def extract_skill_from_bug(bug: Dict[str, Any]) -> str:
    """从 NPH / 缺可执行能力 bug 抽出被调 skill 名。

    Args:
        bug: bug 字典。
    """
    if not isinstance(bug, dict):
        return ""
    for key in ("actual", "title", "suggested_fix", "diagnostic", "reproduction"):
        blob = str(bug.get(key) or "")
        m = re.search(r"no_platform_handler:([^\s;，,]+)", blob, flags=re.I)
        if m:
            return m.group(1).strip()
        m = re.search(r"缺少可执行能力[「`'\"]([^」`'\"]+)[」`'\"]", blob)
        if m:
            return m.group(1).strip()
        m = re.search(r"平台无 handler:\s*([A-Za-z0-9_\-]+)", blob, flags=re.I)
        if m:
            return m.group(1).strip()
    return ""


def is_agent_as_skill_target(
    skill: str,
    manifest: Optional[Dict[str, Any]] = None,
    *,
    agent_app: Any = None,
) -> bool:
    """skill 是否为 Agent 名被误当作 skill_invoke 目标。

    Args:
        skill: 用例/诊断中的 skill 名。
        manifest: 已解析 manifest；缺省时从 agent_app 解析。
        agent_app: agent_app 产物（manifest 为空时用）。
    """
    name = str(skill or "").strip()
    if not name:
        return False
    man = manifest if isinstance(manifest, dict) and manifest else parse_agent_manifest(agent_app)
    if not man:
        return False
    agents = manifest_agent_names(man)
    keys = manifest_routing_keys(man)
    if name not in agents:
        return False
    if name in keys:
        return False
    try:
        # 为什么：harness→apps 禁止直导；经 CoreFacade（NORM-LAYER / F2）
        from core.api.core_facade import resolve_media_handler_name

        if resolve_media_handler_name(name):
            return False
    except Exception:
        pass  # noqa: cleanup-best-effort
    return True


def ingress_skill_for_agent(
    agent_name: str,
    manifest: Dict[str, Any],
) -> str:
    """为误当 Skill 的 Agent 选 ingress Path0 skill（优先 ui_bindings.file_upload）。

    Args:
        agent_name: agents[].name。
        manifest: agent_manifest。
    """
    an = str(agent_name or "").strip()
    routing = manifest.get("skill_routing") if isinstance(manifest.get("skill_routing"), dict) else {}
    ub = manifest.get("ui_bindings") if isinstance(manifest.get("ui_bindings"), dict) else {}
    upload = str(ub.get("file_upload") or ub.get("data_form") or "").strip()
    if upload and upload in routing and upload != an:
        return upload

    agent_meta: Dict[str, Any] = {}
    for a in manifest.get("agents") or []:
        if isinstance(a, dict) and str(a.get("name") or "").strip() == an:
            agent_meta = a
            break
    candidates = [
        str(sk).strip()
        for sk in (agent_meta.get("skills") or agent_meta.get("required_skills") or [])
        if str(sk).strip() and str(sk).strip() in routing and str(sk).strip() != an
    ]
    if not candidates:
        candidates = [
            str(k).strip()
            for k, v in routing.items()
            if str(v).strip() == an and str(k).strip() and str(k).strip() != an
        ]
    # 优先 Path0 ingress / 非 prompt-only
    ranked: List[str] = []
    for c in candidates:
        if _skill_has_path0_role(c, "ingress"):
            ranked.insert(0, c)
        else:
            ranked.append(c)
    if ranked:
        return ranked[0]
    return candidates[0] if candidates else ""


def build_agent_as_skill_remaps(
    test_report: Any = None,
    *,
    agent_app: Any = None,
    manifest: Optional[Dict[str, Any]] = None,
    test_cases: Any = None,
) -> Dict[str, str]:
    """收集 agent名 → ingress skill 的确定性 remaps。

    Args:
        test_report: 测真报告（抽 NPH skill）。
        agent_app: agent_app 产物。
        manifest: 已解析 manifest。
        test_cases: 可选用例（再扫 target_skill）。
    """
    man = manifest if isinstance(manifest, dict) and manifest else parse_agent_manifest(agent_app)
    if not man:
        return {}
    remaps: Dict[str, str] = {}

    def _add(skill: str) -> None:
        sk = str(skill or "").strip()
        if not sk or not is_agent_as_skill_target(sk, man):
            return
        ingress = ingress_skill_for_agent(sk, man)
        if ingress and ingress != sk:
            remaps[sk] = ingress

    for bug in _collect_report_bugs(_parse_report(test_report) if test_report is not None else {}):
        _add(extract_skill_from_bug(bug))

    probe = test_cases
    if isinstance(probe, str):
        try:
            probe = json.loads(probe)
        except json.JSONDecodeError:
            probe = _parse_report(probe)
    if isinstance(probe, dict):
        for q in probe.get("test_questions") or []:
            if not isinstance(q, dict):
                continue
            _add(str(q.get("target_skill") or ""))
            inv = q.get("invoke")
            if isinstance(inv, dict):
                _add(str(inv.get("skill") or ""))
    return remaps


def bugs_are_agent_as_skill_dominant(
    test_report: Any,
    *,
    agent_app: Any = None,
    manifest: Optional[Dict[str, Any]] = None,
) -> bool:
    """NPH 类 bug 中多数是 agent-as-skill（应用确定性改写用例路径）。

    Args:
        test_report: 测真报告。
        agent_app: agent_app 产物。
        manifest: 已解析 manifest。
    """
    man = manifest if isinstance(manifest, dict) and manifest else parse_agent_manifest(agent_app)
    if not man:
        return False
    bugs = _collect_report_bugs(_parse_report(test_report))
    if not bugs:
        return False
    agent_hits = 0
    nph_hits = 0
    for bug in bugs:
        sk = extract_skill_from_bug(bug)
        blob = " ".join(
            str(bug.get(k) or "")
            for k in ("diagnostic", "title", "actual", "suggested_fix")
        ).lower()
        is_nph = (
            str(bug.get("diagnostic") or "") == "no_platform_handler"
            or "no_platform_handler" in blob
            or "缺少可执行" in blob
        )
        if is_nph or sk:
            nph_hits += 1
        if sk and is_agent_as_skill_target(sk, man):
            agent_hits += 1
    if agent_hits <= 0:
        return False
    # 多数或全部 NPH 都是 agent-as-skill
    return agent_hits >= max(1, (nph_hits + 1) // 2)


def _agent_for_artifacts(
    team_stages: Sequence[Dict[str, Any]],
    artifacts: Sequence[str],
    fallback: str,
) -> str:
    wanted = {str(a) for a in artifacts}
    for s in team_stages or []:
        if not isinstance(s, dict):
            continue
        art = str(s.get("output_artifact") or "").strip()
        if art in wanted:
            aid = str(s.get("agent_id") or "").strip()
            if aid:
                return aid
    return fallback


def _resolve_team_agents(
    team_stages: Sequence[Dict[str, Any]],
) -> Dict[str, str]:
    """Map logical roles → agent_id from team config (empty fallback = unresolved)."""
    return {
        "code": _agent_for_artifacts(
            team_stages, ("code",), ""
        ),
        "frontend": _agent_for_artifacts(
            team_stages, ("frontend_pages", "app_page"), ""
        ),
        "agent_app": _agent_for_artifacts(
            team_stages, ("agent_app", "agents"), ""
        ),
        "qa": _agent_for_artifacts(
            team_stages, ("test_cases", "test_questions"), ""
        ),
        # 测执：只认 skill_name / output_artifact=test_report。
        # 禁止用 test_execution_mode.startswith("agent_")——QA 阶段也是
        # agent_true_test，会把用例生成阶段误当成执行器，一键修复从 QA 重建。
        "executor": next(
            (
                str(s.get("agent_id") or "").strip()
                for s in (team_stages or [])
                if isinstance(s, dict)
                and (
                    str(s.get("skill_name") or "") == "test_executor"
                    or str(s.get("output_artifact") or "") == "test_report"
                    or str(s.get("agent_id") or "").strip() == "test_executor"
                )
                and str(s.get("agent_id") or "").strip()
                and str(s.get("output_artifact") or "") != "test_cases"
                and str(s.get("skill_name") or "") != "test_case_generation"
            ),
            "",
        ),
    }


def filter_fix_plan_freeze_test_cases(
    fix_plan: Sequence[Any],
    team_stages: Optional[Sequence[Dict[str, Any]]] = None,
    *,
    regenerate_test_cases: bool = False,
) -> List[str]:
    """Drop qa/test_cases stages from one-click fix_plan unless explicitly opted in.

    Args:
        fix_plan: fix_plan 参数。
        team_stages: team_stages 参数。
        regenerate_test_cases: regenerate_test_cases 参数。
    """
    plan = [str(x).strip() for x in (fix_plan or []) if str(x).strip()]
    if regenerate_test_cases:
        return plan
    agents = _resolve_team_agents(list(team_stages or []))
    qa_id = str(agents.get("qa") or "").strip()
    blocked = {qa_id} if qa_id else set()
    # Also block by output_artifact name if plan uses artifact ids
    for s in team_stages or []:
        if not isinstance(s, dict):
            continue
        art = str(s.get("output_artifact") or "").strip()
        aid = str(s.get("agent_id") or "").strip()
        if art in ("test_cases", "test_questions"):
            if aid:
                blocked.add(aid)
            blocked.add(art)
    return [x for x in plan if x not in blocked]


FROZEN_TEST_CASE_ARTIFACTS = ("test_cases", "test_questions")


def _bug_execution_hint(bug: Dict[str, Any]) -> str:
    for key in ("execution", "mode", "kind"):
        v = str(bug.get(key) or "").strip()
        if v:
            return v
    blob = " ".join(
        str(bug.get(k) or "")
        for k in ("suggested_fix", "title", "reproduction", "actual", "test_id")
    )
    m = re.search(r"execution\s*=\s*([a-z_]+)", blob, re.I)
    if m:
        return m.group(1).lower()
    for kind in ("page_smoke", "skill_invoke", "platform_check", "conversation", "pytest"):
        if kind in blob.lower():
            return kind
    return ""


def _agent_label(
    team_stages: Sequence[Dict[str, Any]],
    agent_id: str,
    role_key: str = "",
) -> str:
    """阶段展示名：只读团队配置，不内嵌业务中文角色表（NORM-KERNEL-001）。

    Args:
        team_stages: 团队阶段配置（可含 agent_name / display_name）。
        agent_id: agent 标识。
        role_key: 逻辑角色键（agent_app/frontend/…）；仅在无 agent_id 时作回退。
    """
    aid = str(agent_id or "").strip()
    for s in team_stages or []:
        if not isinstance(s, dict):
            continue
        if str(s.get("agent_id") or "").strip() == aid:
            name = str(
                s.get("agent_name") or s.get("display_name") or ""
            ).strip()
            if name:
                return name
    # 为什么：展示文案属 AGENT.md/团队配置；harness 只回退稳定 id，不写中文角色字典
    return aid or str(role_key or "").strip() or "?"


def _failures_blob(bug: Dict[str, Any]) -> str:
    """Normalize bug.failures (list/str) for contract matching."""
    raw = bug.get("failures")
    if isinstance(raw, (list, tuple)):
        return " ".join(str(x) for x in raw)
    return str(raw or "")


def _collect_report_bugs(report: Dict[str, Any]) -> List[Dict[str, Any]]:
    """从 test_report 抽出 bug 列表（含 diagnostics 转合成 bug）。

    Args:
        report: 已解析的报告 dict。
    """
    bs = report.get("bug_summary") if isinstance(report.get("bug_summary"), dict) else {}
    bugs = [b for b in list(bs.get("bugs") or []) if isinstance(b, dict)]
    if not bugs and isinstance(report.get("results"), list):
        for r in report["results"]:
            if isinstance(r, dict) and r.get("result") in ("FAIL", "ERROR", "TIMEOUT"):
                bugs.append(
                    {
                        "id": str(r.get("id") or ""),
                        "test_id": r.get("id"),
                        "execution": r.get("execution") or r.get("mode"),
                        "suggested_fix": r.get("evidence") or r.get("reason") or "",
                        "actual": r.get("failures") or "",
                        "failures": r.get("failures") or [],
                    }
                )
    # 为什么：旧报告 bug 行常缺 execution/failures；从 test_results 回填，归因才能区分 qa vs agent
    by_tid: Dict[str, Dict[str, Any]] = {}
    for r in list(report.get("test_results") or []) + list(report.get("results") or []):
        if not isinstance(r, dict):
            continue
        tid = str(r.get("id") or r.get("test_id") or "").strip()
        if tid:
            by_tid[tid] = r
    for b in bugs:
        tid = str(b.get("test_id") or b.get("id") or "").strip()
        # BUG-001 ↔ TQ-004：title/test_id 可能只挂 TQ
        if tid.upper().startswith("BUG-") and not by_tid.get(tid):
            m = re.search(r"\((TQ-[^)]+)\)", str(b.get("title") or ""), flags=re.I)
            if m:
                tid = m.group(1).strip()
        src = by_tid.get(tid) or by_tid.get(str(b.get("test_id") or "").strip())
        if not src:
            continue
        if not str(b.get("execution") or "").strip():
            b["execution"] = src.get("execution") or src.get("mode") or ""
        if not b.get("failures") and src.get("failures") is not None:
            b["failures"] = src.get("failures")
        if not str(b.get("actual") or "").strip() and src.get("evidence"):
            b["actual"] = src.get("evidence")
    meta = report.get("meta") if isinstance(report.get("meta"), dict) else {}
    # 为什么：bug_summary 已含 no_platform 时再拼 meta.diagnostics 会把芯片计数翻倍（19→35）
    already_nph = any(
        str(b.get("diagnostic") or "").strip() == "no_platform_handler"
        or "no_platform_handler" in str(b.get("suggested_fix") or "").lower()
        or "缺少可执行" in str(b.get("title") or "")
        for b in bugs
    )
    if not already_nph:
        for d in list(meta.get("diagnostics") or []):
            if not isinstance(d, dict):
                continue
            code = str(d.get("code") or "").strip()
            if code != "no_platform_handler" and "no_platform_handler" not in str(
                d.get("suggested_fix") or ""
            ).lower():
                continue
            bugs.append(
                {
                    "id": f"DIAG-{code or 'media'}",
                    "test_id": d.get("test_id") or "",
                    "diagnostic": "no_platform_handler",
                    "suggested_fix": d.get("suggested_fix") or code,
                    "actual": d.get("skill") or "",
                }
            )
    return bugs


def _contract_roles_for_bug(
    bug: Dict[str, Any],
    *,
    manifest: Optional[Dict[str, Any]] = None,
) -> Tuple[List[str], str]:
    """契约：单条 bug → 逻辑角色键列表 + 原因。

    Args:
        bug: bug 字典。
        manifest: 可选 agent_manifest（用于识别 agent-as-skill）。

    Returns:
        ``(role_keys, reason)``；platform_check 等返回空列表。
    """
    kind = _bug_execution_hint(bug)
    fail_blob = _failures_blob(bug).lower()
    blob = " ".join(
        [
            str(bug.get(k) or "")
            for k in ("suggested_fix", "title", "actual", "reproduction", "diagnostic")
        ]
        + [fail_blob]
    ).lower()
    diag = str(bug.get("diagnostic") or "").strip()

    actual = str(bug.get("actual") or "")
    # 机器失败码优先：platform 主检查 :ok 但附加了 unknown_platform_assert → 归测试经理
    if "unknown_platform_assert" in fail_blob or re.search(
        r"\bunknown_assert\b", fail_blob
    ):
        return ["qa"], "unknown_assert_qa"
    # 纯 platform_check（无未知断言）不归因阶段；接线/防护属平台侧
    if kind == "platform_check":
        return [], "platform_check_skip"
    # 为什么：evidence 已是 platform.*:ok 且无 failures 时，大白话模板常误写「不支持」——勿归因
    if re.search(r"platform\.\w+:ok\b", actual, flags=re.I) and not fail_blob.strip():
        return [], "platform_assert_ok_skip"
    if any(
        x in blob
        for x in (
            "断言平台不认识",
            "unknown_assert",
            "unknown_platform_assert",
            "assert schema",
            "contract_blocking",
            "测试用例写了平台还不支持",
        )
    ):
        return ["qa"], "unknown_assert_qa"
    # 为什么：用例把 Agent 名当成 skill_invoke 目标 → 责任在测试用例，不在 Agent 工程师
    sk = extract_skill_from_bug(bug)
    if sk and is_agent_as_skill_target(sk, manifest):
        return ["qa"], "agent_as_skill"
    if "agent_as_skill" in blob or "agent-as-skill" in blob:
        return ["qa"], "agent_as_skill"
    if diag == "no_platform_handler" or "no_platform_handler" in blob:
        return ["agent_app"], "no_platform_handler"
    if any(
        x in blob
        for x in (
            "orchestrator",
            "不可执行",
            "executable capability",
            "lacks executable",
            "缺可执行",
            "as_skill",
        )
    ):
        return ["agent_app"], "missing_executable_capability"
    if kind == "page_smoke" or "ui_bindings" in blob or "page_smoke" in blob:
        return ["frontend", "agent_app"], "page_smoke_bindings"
    _fe_needles = [
        "result_section_type_unsupported",
        "result_sections_empty",
        "result_sections_ok",
        "skill_alias_not_canonical",
    ]
    try:
        # 为什么：harness→apps 禁止直导；经 CoreFacade（NORM-LAYER / F2）
        from core.api.core_facade import media_fix_plan_frontend_needles

        _fe_needles.extend(media_fix_plan_frontend_needles())
    except Exception:
        _log.debug("media_fix_plan_frontend_needles skipped", exc_info=True)
    if any(x in blob for x in _fe_needles):
        return ["frontend"], "result_dashboard_frontend"
    if kind in ("skill_invoke", "conversation") or any(
        x in blob
        for x in (
            "skill_invoke",
            "missing:",
            "skill/",
            "agent_app",
            "技能调用",
            "field ",
            "status '",
            "status_in:",
            "field_eq:",
        )
    ):
        return ["agent_app"], "skill_or_conversation"
    roles: List[str] = []
    if any(k in blob for k in ("组件", "表单", "上传", "页面", "按钮", "会话")):
        roles.append("frontend")
    if any(k in blob for k in ("接口", "后端", "校验", "jwt", "401", "404", "pytest")):
        roles.extend(["code", "agent_app"])
    if roles:
        # 去重保序
        seen: set = set()
        out = []
        for r in roles:
            if r not in seen:
                seen.add(r)
                out.append(r)
        return out, "heuristic_keywords"
    return ["agent_app"], "fallback_agent_app"


def blame_bugs_from_report(
    test_report: Any,
    team_stages: Optional[Sequence[Dict[str, Any]]] = None,
    *,
    invoke_ollaya: bool = True,
    artifact_fingerprints: Optional[Dict[str, Any]] = None,
    agent_app: Any = None,
) -> Dict[str, Any]:
    """测真 Bug 契约归因；多责任时可选 Ollaya 独立裁决。

    Args:
        test_report: 报告 dict 或 JSON 文本。
        team_stages: 团队阶段配置。
        invoke_ollaya: 多责任时是否尝试 Ollaya（单测可关）。
        artifact_fingerprints: 可选产物指纹（artifact → 摘要），供 Ollaya。
        agent_app: 可选 agent_app（识别 agent-as-skill）。

    Returns:
        ``blame_by_bug`` / ``stage_counts`` / ``recommended_from`` /
        ``confidence`` / ``failed_stage_ids`` / ``ollaya_note``。
    """
    report = _parse_report(test_report)
    stages_list = list(team_stages or [])
    agents = _resolve_team_agents(stages_list)
    manifest = parse_agent_manifest(agent_app) if agent_app is not None else {}
    if not manifest and isinstance(artifact_fingerprints, dict):
        manifest = parse_agent_manifest(artifact_fingerprints.get("agent_app"))
    bs = report.get("bug_summary") if isinstance(report.get("bug_summary"), dict) else {}

    # pytest → 单一 code 责任
    if (
        report.get("test_mode") == "pytest"
        or (isinstance(report.get("header"), dict) and report["header"].get("test_mode") == "pytest")
        or (isinstance(bs, dict) and isinstance(bs.get("failed_tests"), list) and bs.get("failed_tests"))
    ):
        code_id = str(agents.get("code") or "").strip()
        blame_by_bug: List[Dict[str, Any]] = []
        if code_id and (int(bs.get("total_bugs") or 0) > 0 or bs.get("failed_tests")):
            blame_by_bug.append(
                {
                    "bug_id": "pytest",
                    "owner_agent_id": code_id,
                    "owner_label": _agent_label(stages_list, code_id, "code"),
                    "reason": "pytest_failed",
                    "source": "contract",
                }
            )
        return {
            "blame_by_bug": blame_by_bug,
            "stage_counts": {code_id: len(blame_by_bug)} if code_id and blame_by_bug else {},
            "recommended_from": code_id if blame_by_bug else "",
            "recommended_label": _agent_label(stages_list, code_id, "code") if blame_by_bug else "",
            "confidence": "high" if blame_by_bug else "low",
            "failed_stage_ids": [code_id] if code_id and blame_by_bug else [],
            "ollaya_note": "",
            "ambiguous": False,
        }

    bugs = _collect_report_bugs(report)
    blame_by_bug = []
    stage_counts: Dict[str, int] = {}
    owners_seen: set = set()

    for i, bug in enumerate(bugs):
        roles, reason = _contract_roles_for_bug(bug, manifest=manifest or None)
        bug_id = str(bug.get("id") or bug.get("test_id") or f"BUG-{i + 1}")
        if not roles:
            continue
        # 单 bug 多角色：先记主角色（第一个），候选留给歧义汇总
        primary_role = roles[0]
        owner = str(agents.get(primary_role) or "").strip()
        if not owner:
            continue
        owners_seen.add(owner)
        for role in roles:
            oid = str(agents.get(role) or "").strip()
            if oid:
                owners_seen.add(oid)
        stage_counts[owner] = int(stage_counts.get(owner) or 0) + 1
        blame_by_bug.append(
            {
                "bug_id": bug_id,
                "owner_agent_id": owner,
                "owner_label": _agent_label(stages_list, owner, primary_role),
                "reason": reason,
                "source": "contract",
                "candidate_roles": roles,
            }
        )

    failed = sorted(owners_seen)
    ambiguous = len(failed) >= 2
    confidence = "high" if failed and not ambiguous else ("low" if not failed else "low")
    recommended = failed[0] if len(failed) == 1 else ""
    ollaya_note = ""

    # 多数票：主责任显著领先时不必等 Ollaya（芯片仍可展示次责任）
    if ambiguous and stage_counts:
        ranked = sorted(stage_counts.items(), key=lambda kv: (-int(kv[1]), str(kv[0])))
        top_id, top_n = ranked[0][0], int(ranked[0][1])
        second_n = int(ranked[1][1]) if len(ranked) > 1 else 0
        total_n = sum(int(v) for v in stage_counts.values())
        if top_n >= max(2, second_n * 2) and top_n >= max(1, (total_n * 3 + 4) // 5):
            recommended = str(top_id)
            confidence = "high"

    if ambiguous and invoke_ollaya and confidence != "high":
        try:
            from core.harness.execution.factory_blame_judge import (
                judge_factory_blame_owner,
            )

            judged = judge_factory_blame_owner(
                blame_by_bug=blame_by_bug,
                candidate_agents=failed,
                team_stages=stages_list,
                artifact_fingerprints=artifact_fingerprints or {},
            )
            if judged and judged.get("owner_agent_id") in failed:
                recommended = str(judged["owner_agent_id"])
                confidence = "high"
                ollaya_note = str(judged.get("note") or "")
                for row in blame_by_bug:
                    cands: List[str] = []
                    for r in row.get("candidate_roles") or []:
                        oid = str(agents.get(str(r)) or "").strip()
                        if oid:
                            cands.append(oid)
                    if not cands:
                        cands = [str(row.get("owner_agent_id") or "")]
                    if recommended in cands:
                        row["owner_agent_id"] = recommended
                        row["owner_label"] = _agent_label(
                            stages_list, recommended, ""
                        )
                        row["source"] = "ollaya"
                stage_counts = {}
                for row in blame_by_bug:
                    oid = str(row.get("owner_agent_id") or "")
                    if oid:
                        stage_counts[oid] = int(stage_counts.get(oid) or 0) + 1
        except Exception:
            _log.debug("factory blame ollaya skipped", exc_info=True)
            confidence = "low"
            recommended = failed[0] if failed else ""

    if not recommended and failed:
        recommended = failed[0]

    rec_label = ""
    if recommended:
        # 反查 role
        role_key = ""
        for rk, aid in agents.items():
            if aid == recommended:
                role_key = rk
                break
        rec_label = _agent_label(stages_list, recommended, role_key)

    return {
        "blame_by_bug": blame_by_bug,
        "stage_counts": stage_counts,
        "recommended_from": recommended,
        "recommended_label": rec_label,
        "confidence": confidence if failed else "low",
        "failed_stage_ids": failed,
        "ollaya_note": ollaya_note,
        "ambiguous": ambiguous,
    }


def derive_failed_stages_from_report(
    test_report: Any,
    team_stages: Optional[Sequence[Dict[str, Any]]] = None,
) -> List[str]:
    """Return agent_ids that should be regenerated for this report.

    Args:
        test_report: test_report 参数。
        team_stages: team_stages 参数。
    """
    blame = blame_bugs_from_report(
        test_report, team_stages, invoke_ollaya=False
    )
    return list(blame.get("failed_stage_ids") or [])


def build_feedback_from_report(test_report: Any, *, max_chars: int = 12000) -> str:
    """Compact feedback string for regenerate (prefer bug_summary JSON).

    Args:
        test_report: test_report 参数。
        max_chars: max_chars 参数。
    """
    report = _parse_report(test_report)
    bs = report.get("bug_summary")
    if isinstance(bs, dict) and bs:
        text = json.dumps({"bug_summary": bs}, ensure_ascii=False)
    elif isinstance(test_report, str) and test_report.strip():
        text = test_report.strip()
    else:
        text = json.dumps(report, ensure_ascii=False) if report else ""
    if len(text) > max_chars:
        return text[:max_chars]
    return text


def extract_media_skill_remaps_from_report(test_report: Any) -> Dict[str, str]:
    """委托 media pack：invented→catalog remaps（垂直语义不进 harness）。

    Args:
        test_report: 测真报告 JSON / raw。
    """
    # 为什么：harness→apps 禁止直导；经 CoreFacade（NORM-LAYER / F2）
    from core.api.core_facade import (
        extract_media_skill_remaps_from_report as _extract,
    )

    return _extract(test_report)



def _parse_test_cases_obj(test_cases: Any) -> Tuple[Optional[Dict[str, Any]], bool]:
    """Parse test_cases blob → ``(dict_or_None, text_mode)``."""
    if isinstance(test_cases, dict):
        if isinstance(test_cases.get("test_questions"), list) or isinstance(
            test_cases.get("test_cases"), list
        ):
            return test_cases, False
        raw = test_cases.get("raw_output")
        if raw is not None:
            return _parse_test_cases_obj(raw)
        return None, False
    if isinstance(test_cases, str):
        raw = test_cases.strip()
        if not raw:
            return None, True
        try:
            obj = json.loads(raw)
            return (obj if isinstance(obj, dict) else None), True
        except json.JSONDecodeError:
            start, end = raw.find("{"), raw.rfind("}")
            if 0 <= start < end:
                try:
                    obj = json.loads(raw[start : end + 1])
                    return (obj if isinstance(obj, dict) else None), True
                except json.JSONDecodeError:
                    return None, True
            return None, True
    return None, False


def failing_true_test_ids(test_report: Any) -> List[str]:
    """从测真报告提取失败用例 id（去重保序）。

    Args:
        test_report: 测真报告 JSON / raw。

    Returns:
        失败 ``TQ-*`` 等 id 列表。
    """
    report = _parse_report(test_report)
    out: List[str] = []
    seen: set = set()
    for r in list(report.get("test_results") or []):
        if not isinstance(r, dict) or r.get("result") not in ("FAIL", "ERROR", "TIMEOUT"):
            continue
        tid = str(r.get("id") or "").strip()
        if tid and tid not in seen:
            seen.add(tid)
            out.append(tid)
    if out:
        return out
    bs = report.get("bug_summary") if isinstance(report.get("bug_summary"), dict) else {}
    for b in list(bs.get("bugs") or []):
        if not isinstance(b, dict):
            continue
        tid = str(b.get("test_id") or "").strip()
        if not tid:
            m = re.search(r"\((TQ-[^)]+)\)", str(b.get("title") or ""), flags=re.I)
            tid = m.group(1).strip() if m else ""
        if tid and tid not in seen:
            seen.add(tid)
            out.append(tid)
    return out


def collect_invoke_role_realigns(
    test_cases: Any,
    *,
    only_ids: Optional[Any] = None,
) -> Dict[str, str]:
    """Collect per-question Path0 role realigns from test_cases.

    Uses sanitize ``_infer_true_test_role`` / ``_realign_true_test_invoke_skill``
    (question / modalities / assert needles → role → ``default_by_role``).
    Factory-generic: no product skill-name literals.

    为什么：同一 ingress 名常被多题错绑到不同 role，不能压成扁平 ``old→new``
    （会丢 frame/subtitle/speech 分叉）；键用用例 id。

    Args:
        test_cases: test_cases JSON / raw / wrapper.
        only_ids: 若给定，仅收集这些用例 id（通常为报告失败集，防整包误伤）。

    Returns:
        ``{qid: "old→new"}``（仅会改写的题）。
    """
    obj, _ = _parse_test_cases_obj(test_cases)
    if not isinstance(obj, dict):
        return {}
    qs = obj.get("test_questions") or obj.get("test_cases") or []
    if not isinstance(qs, list):
        return {}
    id_filter: Optional[set] = None
    if only_ids is not None:
        id_filter = {str(x).strip() for x in list(only_ids or []) if str(x).strip()}
        if not id_filter:
            return {}
    try:
        from core.harness.execution.factory_artifact_sanitize import (
            _realign_true_test_invoke_skill,
        )
    except Exception:
        return {}
    remaps: Dict[str, str] = {}
    for q in qs:
        if not isinstance(q, dict):
            continue
        qid = str(q.get("id") or "").strip() or "?"
        if id_filter is not None and qid not in id_filter:
            continue
        inv = q.get("invoke") if isinstance(q.get("invoke"), dict) else {}
        old = str(inv.get("skill") or q.get("target_skill") or "").strip()
        q2, note = _realign_true_test_invoke_skill(q)
        if not note:
            continue
        inv2 = q2.get("invoke") if isinstance(q2.get("invoke"), dict) else {}
        new = str(inv2.get("skill") or q2.get("target_skill") or "").strip()
        if new and new != old:
            remaps[qid] = f"{old or '∅'}→{new}"
    return remaps


def realign_test_cases_invoke_roles(
    test_cases: Any,
    *,
    only_ids: Optional[Any] = None,
) -> Tuple[Any, Dict[str, str], int]:
    """Apply Path0 role realign to test_question invoke.skill.

    Args:
        test_cases: test_cases 参数。
        only_ids: 若给定，仅改写这些用例 id（一键修复必须传失败集，禁止整包改写）。

    Returns:
        ``(fixed_blob, remaps old→new, change_count)``。
    """
    obj, text_mode = _parse_test_cases_obj(test_cases)
    if not isinstance(obj, dict):
        return test_cases, {}, 0
    qs = obj.get("test_questions") or obj.get("test_cases") or []
    if not isinstance(qs, list):
        return test_cases, {}, 0
    id_filter: Optional[set] = None
    if only_ids is not None:
        id_filter = {str(x).strip() for x in list(only_ids or []) if str(x).strip()}
        if not id_filter:
            return test_cases, {}, 0
    try:
        from core.harness.execution.factory_artifact_sanitize import (
            _realign_true_test_invoke_skill,
        )
    except Exception:
        return test_cases, {}, 0
    remaps: Dict[str, str] = {}
    n = 0
    out_qs: List[Any] = []
    for q in qs:
        if not isinstance(q, dict):
            out_qs.append(q)
            continue
        qid = str(q.get("id") or "").strip()
        if id_filter is not None and qid not in id_filter:
            out_qs.append(q)
            continue
        inv = q.get("invoke") if isinstance(q.get("invoke"), dict) else {}
        old = str(inv.get("skill") or q.get("target_skill") or "").strip()
        q2, note = _realign_true_test_invoke_skill(q)
        if note:
            inv2 = q2.get("invoke") if isinstance(q2.get("invoke"), dict) else {}
            new = str(inv2.get("skill") or q2.get("target_skill") or "").strip()
            if old and new and old != new:
                remaps.setdefault(old, new)
            n += 1
            out_qs.append(q2)
        else:
            out_qs.append(q)
    if "test_questions" in obj:
        obj["test_questions"] = out_qs
    else:
        obj["test_cases"] = out_qs
    if text_mode:
        return json.dumps(obj, ensure_ascii=False, indent=2), remaps, n
    return obj, remaps, n


def bugs_need_invoke_role_realign(
    test_report: Any,
    test_cases: Any,
) -> bool:
    """True when failing cases' invoke.skill would change under Path0 role realign.

    Args:
        test_report: 测真报告。
        test_cases: 当前用例产物。
    """
    obj, _ = _parse_test_cases_obj(test_cases)
    if not isinstance(obj, dict):
        return False
    qs = obj.get("test_questions") or obj.get("test_cases") or []
    if not isinstance(qs, list):
        return False
    by_id = {
        str(q.get("id") or "").strip(): q
        for q in qs
        if isinstance(q, dict) and str(q.get("id") or "").strip()
    }
    if not by_id:
        return False
    fail_ids = failing_true_test_ids(test_report)
    if not fail_ids:
        # 无失败 ID 时：整包若有可改写则仍可走确定性（预览/重生后）
        return bool(collect_invoke_role_realigns(test_cases))
    try:
        from core.harness.execution.factory_artifact_sanitize import (
            _realign_true_test_invoke_skill,
        )
    except Exception:
        return False
    hit = 0
    for tid in fail_ids:
        q = by_id.get(tid)
        if not q:
            continue
        _q2, note = _realign_true_test_invoke_skill(q)
        if note:
            hit += 1
    # only_ids 已限制改写范围：失败集里 ≥1 条可对齐即可走确定性路径
    # （其余失败常是 fixture/断言问题，不应抬高半数门槛把 CTA 挡掉）
    return hit >= 1


def remap_skill_names_in_test_cases(test_cases: Any, remaps: Dict[str, str]) -> Tuple[Any, int]:
    """Rewrite invoke.skill / target_skill in agent_true_test cases. Returns (obj, count).

    Args:
        test_cases: test_cases 参数。
        remaps: remaps 参数。
    """
    if not remaps:
        return test_cases, 0
    obj, text_mode = _parse_test_cases_obj(test_cases)
    if not isinstance(obj, dict):
        return test_cases, 0
    qs = obj.get("test_questions") or obj.get("test_cases") or []
    if not isinstance(qs, list):
        return test_cases, 0
    n = 0
    for q in qs:
        if not isinstance(q, dict):
            continue
        for key in ("target_skill", "skill"):
            v = str(q.get(key) or "").strip()
            if v in remaps:
                q[key] = remaps[v]
                n += 1
        inv = q.get("invoke")
        if isinstance(inv, dict):
            v = str(inv.get("skill") or "").strip()
            if v in remaps:
                inv["skill"] = remaps[v]
                n += 1
    if text_mode:
        return json.dumps(obj, ensure_ascii=False, indent=2), n
    return obj, n


def _extract_missing_assert_needles(test_report: Any) -> List[str]:
    """Collect missing:<needle> tokens from bug_summary / test_results."""
    report = _parse_report(test_report)
    needles: List[str] = []
    seen = set()

    def _add(blob: str) -> None:
        for m in re.finditer(r"missing:([A-Za-z0-9_\.\-]+)", blob or ""):
            n = m.group(1)
            if n not in seen:
                seen.add(n)
                needles.append(n)

    bs = report.get("bug_summary") if isinstance(report.get("bug_summary"), dict) else {}
    for bug in list(bs.get("bugs") or []):
        if not isinstance(bug, dict):
            continue
        _add(
            " ".join(
                str(bug.get(k) or "")
                for k in ("diagnostic", "title", "actual", "suggested_fix", "reproduction")
            )
        )
    for r in list(report.get("test_results") or []):
        if not isinstance(r, dict):
            continue
        _add(str(r.get("evidence") or ""))
        fails = r.get("failures")
        if isinstance(fails, list):
            for f in fails:
                _add(str(f))
        elif fails:
            _add(str(fails))
    return needles


# Assert needle → platform handler field（媒体叙事名见 media_assert_needle_aliases）
_ASSERT_NEEDLE_ALIASES: Dict[str, str] = {
    "export_format": "export_json",
    "export_formats": "export_json",
}


def _assert_needle_aliases() -> Dict[str, str]:
    """平台 + 媒体 pack 的 contains 针别名表。

    Returns:
        needle→canonical 合并表。
    """
    out = dict(_ASSERT_NEEDLE_ALIASES)
    try:
        # 为什么：harness→apps 禁止直导；经 CoreFacade（NORM-LAYER / F2）
        from core.api.core_facade import media_assert_needle_aliases

        out.update(media_assert_needle_aliases())
    except Exception:
        _log.debug("media_assert_needle_aliases skipped", exc_info=True)
    return out


def align_result_assert_needles(test_cases: Any, test_report: Any = None) -> Tuple[Any, int]:
    """Rewrite result.contains needles that drift from platform handler field names.

    Args:
        test_cases: test_cases 参数。
        test_report: test_report 参数。
    """
    missing = set(_extract_missing_assert_needles(test_report))
    if not missing:
        return test_cases, 0
    text_mode = False
    obj = test_cases
    if isinstance(test_cases, str):
        text_mode = True
        raw = test_cases.strip()
        try:
            obj = json.loads(raw)
        except json.JSONDecodeError:
            start, end = raw.find("{"), raw.rfind("}")
            if 0 <= start < end:
                try:
                    obj = json.loads(raw[start : end + 1])
                except json.JSONDecodeError:
                    return test_cases, 0
            else:
                return test_cases, 0
    if not isinstance(obj, dict):
        return test_cases, 0
    obj = copy.deepcopy(obj)
    qs = obj.get("test_questions") or obj.get("test_cases") or []
    if not isinstance(qs, list):
        return test_cases, 0
    n = 0
    for q in qs:
        if not isinstance(q, dict):
            continue
        asserts = q.get("asserts")
        if not isinstance(asserts, list):
            continue
        for a in asserts:
            if not isinstance(a, dict):
                continue
            typ = str(a.get("type") or "").strip().lower()
            if typ not in ("result.contains", "contains"):
                continue
            key = "text" if "text" in a else ("value" if "value" in a else None)
            if not key:
                continue
            needle = str(a.get(key) or "")
            alias = _assert_needle_aliases().get(needle)
            if not alias or alias == needle:
                continue
            if needle not in missing:
                continue
            a[key] = alias
            n += 1
    if n == 0:
        return test_cases, 0
    if text_mode:
        return json.dumps(obj, ensure_ascii=False, indent=2), n
    return obj, n


def apply_no_platform_handler_fixes(
    *,
    agent_app_raw: str = "",
    test_cases: Any = None,
    test_report: Any = None,
    remaps: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    """Deterministic remap for no_platform_handler (no LLM).

    Args:
        agent_app_raw: agent_app_raw 参数。
        test_cases: test_cases 参数。
        test_report: test_report 参数。
        remaps: remaps 参数。
    """
    from core.harness.execution.factory_artifact_sanitize import (
        ensure_agent_app_skill_consistency,
        ensure_platform_media_skill_contracts,
        normalize_media_skill_names,
        strip_reasoning_preamble,
    )

    remaps = dict(remaps or {}) or extract_media_skill_remaps_from_report(test_report)
    # 合并 agent-as-skill → ingress（只改 test_cases，禁止写进 agent_app 正文）
    agent_remaps = build_agent_as_skill_remaps(
        test_report, agent_app=agent_app_raw, test_cases=test_cases
    )
    for old, new in agent_remaps.items():
        remaps.setdefault(old, new)
    media_remaps = {k: v for k, v in remaps.items() if k not in agent_remaps}
    meta: Dict[str, Any] = {
        "remaps": remaps,
        "agent_as_skill_remaps": dict(agent_remaps),
        "agent_app_changed": False,
        "test_cases_changed": 0,
    }

    aa = strip_reasoning_preamble(str(agent_app_raw or ""))
    # Drop regenerate feedback banner if FILE blocks follow
    if "REGENERATE WITH FEEDBACK" in aa and "## FILE:" in aa:
        idx = aa.find("## FILE:")
        if idx > 0:
            aa = aa[idx:]
    if media_remaps:
        fixed, nmeta = normalize_media_skill_names(aa)
        # Also force explicit remaps from report (even if already aliased)
        for old, new in media_remaps.items():
            if old == new:
                continue
            fixed = fixed.replace(f"skills/{old}/", f"skills/{new}/")
            fixed = re.sub(
                rf'(["\']){re.escape(old)}\1',
                rf"\1{new}\1",
                fixed,
            )
            fixed = re.sub(
                rf"(?m)^(name:\s*){re.escape(old)}\s*$",
                rf"\g<1>{new}",
                fixed,
            )
        if fixed != aa or nmeta.get("remapped"):
            meta["agent_app_changed"] = True
            meta["normalize"] = nmeta
            aa = fixed
    else:
        fixed, nmeta = normalize_media_skill_names(aa)
        if fixed != aa or nmeta.get("remapped"):
            meta["agent_app_changed"] = True
            meta["normalize"] = nmeta
            aa = fixed

    fixed, cmeta = ensure_agent_app_skill_consistency(aa)
    if (
        fixed != aa
        or cmeta.get("renamed")
        or cmeta.get("deduped_stems")
        or cmeta.get("routing_aligned")
        or cmeta.get("merged_speech")
        or cmeta.get("dropped_lifecycle_skills")
    ):
        meta["agent_app_changed"] = True
        meta["consistency"] = cmeta
        aa = fixed

    fixed, pmeta = ensure_platform_media_skill_contracts(aa)
    if fixed != aa or pmeta.get("rewritten"):
        meta["agent_app_changed"] = True
        meta["contracts"] = pmeta
        aa = fixed

    tc_out = test_cases
    if test_cases is not None:
        # Enrich remaps for any remaining invented media names in cases
        try:
            # 为什么：harness→apps 禁止直导；经 CoreFacade（NORM-LAYER / F2）
            from core.api.core_facade import (
                resolve_media_handler_name,
                suggest_platform_media_skill,
            )

            probe = test_cases
            if isinstance(probe, str):
                try:
                    probe = json.loads(probe)
                except json.JSONDecodeError:
                    probe = {}
            if isinstance(probe, dict):
                for q in probe.get("test_questions") or []:
                    if not isinstance(q, dict):
                        continue
                    skill = ""
                    if isinstance(q.get("invoke"), dict):
                        skill = str(q["invoke"].get("skill") or "")
                    skill = skill or str(q.get("target_skill") or "")
                    if skill and skill not in remaps:
                        resolved = resolve_media_handler_name(skill) or suggest_platform_media_skill(skill)
                        # Only remap when resolved to a *different* catalog name
                        if resolved and resolved != skill:
                            # 为什么：harness→apps 禁止直导；经 CoreFacade（NORM-LAYER / F2）
                            from core.api.core_facade import resolve_platform_media_skill

                            canon = resolve_platform_media_skill(resolved) or resolved
                            remaps[skill] = canon
        except Exception:
            pass  # noqa: cleanup-best-effort
        tc_out, n = remap_skill_names_in_test_cases(test_cases, remaps)
        meta["test_cases_changed"] = n
        # 题意/modalities 与 invoke.skill 错绑：逐条改到 Path0 role（不可用全局 remaps）
        tc_out_r, n_realign = realign_true_test_invoke_skills(tc_out)
        meta["modality_skill_realigned"] = n_realign
        if n_realign:
            meta["test_cases_changed"] = int(meta.get("test_cases_changed") or 0) + n_realign
            tc_out = tc_out_r
        # Always normalize media params (source→url/file_path + fixture remap)
        tc_out2, n2 = normalize_true_test_media_params(tc_out)
        meta["params_normalized"] = n2
        if n2:
            meta["test_cases_changed"] = int(meta.get("test_cases_changed") or 0) + n2
        tc_out = tc_out2
        # Align result.contains needles (export_format→export_json, …)
        tc_out3, n3 = align_result_assert_needles(tc_out, test_report)
        meta["asserts_aligned"] = n3
        if n3:
            meta["test_cases_changed"] = int(meta.get("test_cases_changed") or 0) + n3
        tc_out = tc_out3
        meta["remaps"] = remaps

    return {
        "status": "ok"
        if (
            meta["agent_app_changed"]
            or meta["test_cases_changed"]
            or remaps
            or meta.get("params_normalized")
            or meta.get("asserts_aligned")
        )
        else "noop",
        "agent_app_raw": aa,
        "test_cases": tc_out,
        "meta": meta,
    }


def realign_true_test_invoke_skills(test_cases: Any) -> Tuple[Any, int]:
    """按题意/modalities 把错绑到 ingress 的 invoke.skill 改到 Path0 role default。

    工厂通用：委托 sanitize ``_realign_true_test_invoke_skill``，不写死产品 Skill 名。

    Args:
        test_cases: test_cases dict / JSON 文本。

    Returns:
        ``(改写后用例, 改写条数)``。
    """
    from core.harness.execution.factory_artifact_sanitize import (
        _realign_true_test_invoke_skill,
    )

    text_mode = False
    obj = test_cases
    if isinstance(test_cases, str):
        text_mode = True
        raw = test_cases.strip()
        try:
            obj = json.loads(raw)
        except json.JSONDecodeError:
            start, end = raw.find("{"), raw.rfind("}")
            if 0 <= start < end:
                try:
                    obj = json.loads(raw[start : end + 1])
                except json.JSONDecodeError:
                    return test_cases, 0
            else:
                return test_cases, 0
    if not isinstance(obj, dict):
        return test_cases, 0
    obj = copy.deepcopy(obj)
    qs = obj.get("test_questions") or obj.get("test_cases") or []
    if not isinstance(qs, list):
        return test_cases, 0
    n = 0
    out: List[Any] = []
    for q in qs:
        if not isinstance(q, dict):
            out.append(q)
            continue
        q2, note = _realign_true_test_invoke_skill(q)
        if note:
            n += 1
        out.append(q2)
    if "test_questions" in obj:
        obj["test_questions"] = out
    elif "test_cases" in obj:
        obj["test_cases"] = out
    if n == 0:
        return test_cases, 0
    if text_mode:
        return json.dumps(obj, ensure_ascii=False, indent=2), n
    return obj, n


def bugs_are_media_handler_fixable(test_report: Any) -> bool:
    """True when failures are media skill_invoke field gaps (handler remappable).

    Args:
        test_report: test_report 参数。
    """
    if bugs_are_no_platform_handler_only(test_report):
        return True
    report = _parse_report(test_report)
    bs = report.get("bug_summary") if isinstance(report.get("bug_summary"), dict) else {}
    bugs = list(bs.get("bugs") or [])
    if not bugs:
        return False
    try:
        # 为什么：harness→apps 禁止直导；经 CoreFacade（NORM-LAYER / F2）
        from core.api.core_facade import media_handler_fix_signals

        media_signals = list(media_handler_fix_signals())
    except Exception:
        media_signals = []
        _log.debug("media_handler_fix_signals skipped", exc_info=True)
    if not media_signals:
        return False
    non_media = 0
    media = 0
    for bug in bugs:
        if not isinstance(bug, dict):
            non_media += 1
            continue
        fail_parts: List[str] = []
        fails = bug.get("failures")
        if isinstance(fails, (list, tuple)):
            fail_parts.extend(str(x) for x in fails)
        elif fails:
            fail_parts.append(str(fails))
        blob = " ".join(
            [
                str(bug.get(k) or "")
                for k in (
                    "diagnostic",
                    "title",
                    "actual",
                    "suggested_fix",
                    "reproduction",
                    "execution",
                )
            ]
            + fail_parts
        ).lower()
        if any(s.lower() in blob for s in media_signals):
            media += 1
        else:
            non_media += 1
    return media > 0 and non_media == 0


def normalize_true_test_media_params(test_cases: Any) -> Tuple[Any, int]:
    """Normalize invoke params: source→url/file_path, remap fixture paths.

    Args:
        test_cases: test_cases 参数。
    """
    # 为什么：harness→apps 禁止直导；经 CoreFacade（NORM-LAYER / F2）
    from core.api.core_facade import coerce_media_invoke_params, remap_fixture_path
    from core.harness.execution.true_test_runtime import enrich_media_invoke_from_asserts

    obj = test_cases
    text_mode = False
    if isinstance(test_cases, str):
        text_mode = True
        raw = test_cases.strip()
        try:
            obj = json.loads(raw)
        except json.JSONDecodeError:
            start, end = raw.find("{"), raw.rfind("}")
            if 0 <= start < end:
                try:
                    obj = json.loads(raw[start : end + 1])
                except json.JSONDecodeError:
                    return test_cases, 0
            else:
                return test_cases, 0
    if not isinstance(obj, dict):
        return test_cases, 0
    qs = obj.get("test_questions") or obj.get("test_cases") or []
    if not isinstance(qs, list):
        return test_cases, 0
    n = 0
    try:
        from core.harness.maintenance.asset_boundary import get_true_test_enrich_gates

        _enrich_gates = get_true_test_enrich_gates()
    except Exception:
        _log.debug("true_test enrich gates load skipped", exc_info=True)
        _enrich_gates = {}
    _fa = _enrich_gates.get("fixture_aliases") or {}
    _assert_rewrites = _enrich_gates.get("assert_text_rewrites") or {}
    for q in qs:
        if not isinstance(q, dict):
            continue
        inv = q.get("invoke")
        if not isinstance(inv, dict):
            continue
        params = inv.get("params")
        if not isinstance(params, dict):
            continue
        before = json.dumps(params, sort_keys=True)
        skill = str(inv.get("skill") or q.get("target_skill") or "")
        asserts = q.get("asserts") or q.get("assertions") or []
        enriched = enrich_media_invoke_from_asserts(params, asserts, skill=skill)
        params.clear()
        params.update(enriched)
        # Coerce first so claimed_duration is captured from path tokens, then remap
        coerced = coerce_media_invoke_params(params)
        params.clear()
        params.update(coerced)
        blob = " ".join(
            str(q.get(k) or "")
            for k in ("question", "min_expectation", "id", "ac_ref", "category")
        ).lower()
        for key in (
            "video_path",
            "file_path",
            "local_path",
            "url",
            "source",
            "source_path",
            "source_url",
            "source_ref",
            "media_ref",
            "file_ref",
            "upload_file_path",
        ):
            if not params.get(key):
                continue
            raw_v = str(params[key])
            low = raw_v.lower()
            # 虚构对象存储 / 任务路径 → 按题意选本地 fixture 别名
            if low.startswith("s3://") or (
                "://" in low
                and not low.startswith(("http://", "https://", "upload://", "file://"))
            ):
                # 通用 fixture 别名（YAML true_test_enrich_gates）；禁 /tmp/<app>
                def _alias(kind: str) -> str:
                    # 仅 YAML fixture_aliases；无别名则保留原值（禁硬编码 s3://media）
                    return str(_fa.get(kind) or raw_v)

                if any(x in blob for x in ("no_audio", "silent", "noaudio")):
                    raw_v = _alias("no_audio")
                elif any(x in blob for x in ("no_subtitle", "nosub", "missing_subtitle")):
                    raw_v = _alias("no_subtitle")
                elif _skill_has_path0_role(skill, "subtitle"):
                    raw_v = _alias("with_subtitle")
                else:
                    raw_v = _alias("sample")
            # 快乐路径平台页 → example.com 非直链（保留「建任务」语义；直链 .mp4 会强制下载）
            elif _is_demo_platform_host(low) and not any(
                x in low
                for x in (
                    "unreachable",
                    "timeout",
                    "fail",
                    "404",
                    "not-downloadable",
                    "invalid_video",
                    "invalid-video",
                    "invalid_video_id",
                )
            ):
                raw_v = "https://example.com/watch?v=demo"
            params[key] = remap_fixture_path(raw_v, "media")
            # 若仍是 URL 但 remap 成了本地路径，同步到 video_path 便于 handler
            mapped = params[key]
            if (
                key in ("url", "source_url", "source", "file_ref", "media_ref")
                and isinstance(mapped, str)
                and mapped.startswith("/")
            ):
                params.setdefault("video_path", mapped)
                params.setdefault("file_path", mapped)
        # FR-001 建任务期望 queued：避免 remap 后被当成直链立即下载
        _is_ingress = False
        try:
            from core.harness.maintenance.asset_boundary import (
                platform_media_skills_for_role,
            )

            _is_ingress = str(skill or "").strip() in platform_media_skills_for_role(
                "ingress"
            )
        except Exception:
            _is_ingress = False
        if _is_ingress and any(
            x in blob for x in ("queued", "create_task", "task_id")
        ) and not any(x in blob for x in ("failed", "downloading", "analyzing", "download_done")):
            params.setdefault("create_only", True)
            params.setdefault("queue_only", True)
        # 跳过文案对齐 Path0 handler（测真断言常抄 PRD 口语）
        asserts = q.get("asserts")
        if isinstance(asserts, list):
            new_asserts = []
            changed_a = False
            for a in asserts:
                if not isinstance(a, dict):
                    new_asserts.append(a)
                    continue
                a2 = dict(a)
                text = str(a2.get("text") or "")
                mapped = _assert_rewrites.get(text) if isinstance(_assert_rewrites, dict) else None
                if mapped and mapped != text:
                    a2["text"] = mapped
                    changed_a = True
                new_asserts.append(a2)
            if changed_a:
                q["asserts"] = new_asserts
                n += 1
        after = json.dumps(params, sort_keys=True)
        if after != before:
            n += 1
    if text_mode:
        return json.dumps(obj, ensure_ascii=False, indent=2), n
    return obj, n


def bugs_are_no_platform_handler_only(test_report: Any) -> bool:
    """True when every bug is a no_platform_handler diagnostic (safe for deterministic fix).

    Args:
        test_report: test_report 参数。
    """
    report = _parse_report(test_report)
    bs = report.get("bug_summary") if isinstance(report.get("bug_summary"), dict) else {}
    bugs = list(bs.get("bugs") or [])
    if not bugs:
        # diagnostics-only
        meta = report.get("meta") if isinstance(report.get("meta"), dict) else {}
        diags = list(meta.get("diagnostics") or [])
        return bool(diags) and all(
            isinstance(d, dict) and str(d.get("code") or "") == "no_platform_handler" for d in diags
        )
    for bug in bugs:
        if not isinstance(bug, dict):
            return False
        blob = " ".join(
            str(bug.get(k) or "")
            for k in ("diagnostic", "title", "actual", "suggested_fix")
        ).lower()
        if "no_platform_handler" not in blob and "平台无 handler" not in blob:
            return False
    return True


def bugs_are_assert_alias_only(test_report: Any) -> bool:
    """True when every failure is ``missing:<prd_alias>`` that maps to a schema needle.

    为什么：这类失败应只对齐测例断言并重跑执行器，禁止当实现 bug 重写 Agent。

    Args:
        test_report: test_report 参数。
    """
    needles = _extract_missing_assert_needles(test_report)
    if not needles:
        return False
    # 必须全部可映射；夹杂不可映射 missing 则不是纯断言漂移
    aliases = _assert_needle_aliases()
    if not all(n in aliases for n in needles):
        return False
    report = _parse_report(test_report)
    bs = report.get("bug_summary") if isinstance(report.get("bug_summary"), dict) else {}
    bugs = list(bs.get("bugs") or [])
    results = list(report.get("test_results") or [])
    # 至少有一条 FAIL，且 FAIL 的 failures 仅含可映射 missing:
    fail_rows = [
        r
        for r in results
        if isinstance(r, dict) and str(r.get("result") or "").upper() == "FAIL"
    ]
    if not fail_rows and not bugs:
        return False

    def _row_alias_only(row: Dict[str, Any]) -> bool:
        fails = row.get("failures")
        blob_parts: List[str] = []
        if isinstance(fails, list):
            blob_parts.extend(str(f) for f in fails)
        elif fails:
            blob_parts.append(str(fails))
        for k in ("reason", "evidence", "actual"):
            if row.get(k):
                blob_parts.append(str(row.get(k)))
        blob = " ".join(blob_parts)
        found = set(re.findall(r"missing:([A-Za-z0-9_\.\-]+)", blob))
        if not found:
            # bug_summary 行可能只有 suggested_fix 带 missing:
            return False
        return all(n in aliases for n in found)

    if fail_rows:
        return all(_row_alias_only(r) for r in fail_rows)
    for bug in bugs:
        if not isinstance(bug, dict):
            return False
        blob = " ".join(
            str(bug.get(k) or "")
            for k in ("actual", "suggested_fix", "title", "reproduction")
        )
        found = set(re.findall(r"missing:([A-Za-z0-9_\.\-]+)", blob))
        if not found or not all(n in aliases for n in found):
            return False
    return True


def _attach_blame_fields(plan: Dict[str, Any], blame: Dict[str, Any]) -> Dict[str, Any]:
    """把 blame 摘要字段合并进 fix plan。

    Args:
        plan: plan_fix_from_report 结果。
        blame: blame_bugs_from_report 结果。
    """
    plan = dict(plan)
    plan["blame_by_bug"] = list(blame.get("blame_by_bug") or [])
    plan["stage_counts"] = dict(blame.get("stage_counts") or {})
    plan["recommended_from"] = str(blame.get("recommended_from") or "")
    plan["recommended_label"] = str(blame.get("recommended_label") or "")
    plan["confidence"] = str(blame.get("confidence") or "low")
    plan["ambiguous"] = bool(blame.get("ambiguous"))
    plan["ollaya_note"] = str(blame.get("ollaya_note") or "")
    if blame.get("fixable_bug_ids") is not None:
        plan["fixable_bug_ids"] = list(blame.get("fixable_bug_ids") or [])
    if blame.get("fixable_count") is not None:
        plan["fixable_count"] = int(blame.get("fixable_count") or 0)
    if blame.get("other_bug_count") is not None:
        plan["other_bug_count"] = int(blame.get("other_bug_count") or 0)
    return plan


def plan_fix_from_report(
    run_id: str,
    test_report: Any,
    team_stages: Optional[Sequence[Dict[str, Any]]] = None,
    *,
    regenerate_test_cases: bool = False,
    invoke_ollaya: bool = True,
    artifact_fingerprints: Optional[Dict[str, Any]] = None,
    agent_app: Any = None,
    test_cases: Any = None,
) -> Dict[str, Any]:
    """Hybrid plan: derive failed stages → build_fix_plan (root-cause prefer).

    Args:
        run_id: 运行 ID。
        test_report: test_report 参数。
        team_stages: team_stages 参数。
        regenerate_test_cases: regenerate_test_cases 参数。
        invoke_ollaya: 多责任时是否调用 Ollaya。
        artifact_fingerprints: 可选产物指纹。
        agent_app: 可选 agent_app（识别/改写 agent-as-skill）。
        test_cases: 可选用例（invoke.skill↔role 错绑检测）。
    """
    from core.harness.execution.decision_trace import build_fix_plan

    agents = _resolve_team_agents(list(team_stages or []))
    report = _parse_report(test_report)
    bs = report.get("bug_summary") if isinstance(report.get("bug_summary"), dict) else {}
    stages_list = list(team_stages or [])
    aa = agent_app
    tc = test_cases
    if isinstance(artifact_fingerprints, dict):
        if aa is None:
            aa = artifact_fingerprints.get("agent_app")
        if tc is None:
            tc = artifact_fingerprints.get("test_cases")
    man = parse_agent_manifest(aa) if aa is not None else {}

    # 断言叙事名漂移：只对齐 test_cases + 重跑执行器（优先于 media remap）
    if bugs_are_assert_alias_only(test_report):
        total = int(
            bs.get("total_bugs")
            or len(bs.get("bugs") or [])
            or len(_extract_missing_assert_needles(test_report))
            or 1
        )
        executor = str(agents.get("executor") or "").strip() or "test_executor"
        blame = {
            "blame_by_bug": [
                {
                    "bug_id": "assert_alias",
                    "owner_agent_id": executor,
                    "owner_label": _agent_label(stages_list, executor, "executor"),
                    "reason": "assert_alias_align",
                    "source": "contract",
                }
            ],
            "stage_counts": {executor: total},
            "recommended_from": executor,
            "recommended_label": _agent_label(stages_list, executor, "executor"),
            "confidence": "high",
            "failed_stage_ids": [executor],
            "ollaya_note": "",
            "ambiguous": False,
        }
        return _attach_blame_fields(
            {
                "status": "ok",
                "mode": "deterministic_assert_align",
                "failed_stage_ids": [executor],
                "fix_plan": [executor],
                "total_bugs": total,
                "missing_needles": sorted(_extract_missing_assert_needles(test_report)),
                "feedback": build_feedback_from_report(test_report),
                "regenerate_test_cases": False,
                "preserve_artifacts": [
                    "agent_app",
                    "frontend_pages",
                    "architecture",
                    "prd",
                    *FROZEN_TEST_CASE_ARTIFACTS,
                ],
            },
            blame,
        )

    # Agent 名被当成 skill_invoke 目标：只改 test_cases + 重测（禁止重跑 agent_engineer）
    if bugs_are_agent_as_skill_dominant(test_report, agent_app=aa, manifest=man or None):
        remaps = build_agent_as_skill_remaps(
            test_report, agent_app=aa, manifest=man or None
        )
        total = int(bs.get("total_bugs") or len(bs.get("bugs") or []) or max(1, len(remaps)))
        executor = str(agents.get("executor") or "").strip() or "test_executor"
        qa_id = str(agents.get("qa") or "").strip()
        # 推荐展示指向测试经理（根因在用例）；实际 fix_plan 只重跑执行器
        owner_id = qa_id or executor
        owner_role = "qa" if qa_id else "executor"
        blame = {
            "blame_by_bug": [
                {
                    "bug_id": "agent_as_skill",
                    "owner_agent_id": owner_id,
                    "owner_label": _agent_label(stages_list, owner_id, owner_role),
                    "reason": "agent_as_skill",
                    "source": "contract",
                }
            ],
            "stage_counts": {owner_id: total},
            "recommended_from": owner_id,
            "recommended_label": _agent_label(stages_list, owner_id, owner_role),
            "confidence": "high",
            "failed_stage_ids": [owner_id],
            "ollaya_note": "",
            "ambiguous": False,
        }
        return _attach_blame_fields(
            {
                "status": "ok",
                "mode": "deterministic_agent_as_skill_remap",
                "failed_stage_ids": [owner_id],
                "fix_plan": [executor],
                "total_bugs": total,
                "remaps": remaps,
                "feedback": build_feedback_from_report(test_report),
                "regenerate_test_cases": False,
                "preserve_artifacts": [
                    "agent_app",
                    "frontend_pages",
                    "architecture",
                    "prd",
                    *FROZEN_TEST_CASE_ARTIFACTS,
                ],
            },
            blame,
        )

    # invoke.skill 与题意/modalities role 错绑：只改失败用例 + 重测（禁止重跑 AE / 整包误伤）
    if bugs_need_invoke_role_realign(test_report, tc):
        fail_ids = failing_true_test_ids(test_report)
        remaps = collect_invoke_role_realigns(
            tc, only_ids=fail_ids if fail_ids else None
        )
        # §S3：一键只声称可改绑子集；禁止用「整包 total_bugs」冒充角色不一致条数
        fixable_ids = sorted(str(k) for k in (remaps or {}).keys() if str(k).strip())
        fixable_n = len(fixable_ids) or max(1, len(remaps or {}))
        all_bugs = int(
            bs.get("total_bugs") or len(bs.get("bugs") or []) or fixable_n
        )
        executor = str(agents.get("executor") or "").strip() or "test_executor"
        qa_id = str(agents.get("qa") or "").strip()
        owner_id = qa_id or executor
        owner_role = "qa" if qa_id else "executor"
        owner_label = _agent_label(stages_list, owner_id, owner_role)
        blame_rows: List[Dict[str, Any]] = []
        for tid in fixable_ids:
            blame_rows.append(
                {
                    "bug_id": tid,
                    "test_id": tid,
                    "owner_agent_id": owner_id,
                    "owner_label": owner_label,
                    "reason": "wrong_invoke_skill",
                    "fail_class": "wrong_invoke_skill",
                    "source": "contract",
                }
            )
        if not blame_rows:
            blame_rows.append(
                {
                    "bug_id": "wrong_invoke_skill",
                    "owner_agent_id": owner_id,
                    "owner_label": owner_label,
                    "reason": "wrong_invoke_skill",
                    "fail_class": "wrong_invoke_skill",
                    "source": "contract",
                }
            )
        blame = {
            "blame_by_bug": blame_rows,
            "stage_counts": {owner_id: fixable_n},
            "recommended_from": owner_id,
            "recommended_label": owner_label,
            "confidence": "high",
            "failed_stage_ids": [owner_id],
            "ollaya_note": "",
            "ambiguous": False,
            "fixable_bug_ids": fixable_ids,
            "fixable_count": fixable_n,
            "other_bug_count": max(0, all_bugs - fixable_n),
        }
        return _attach_blame_fields(
            {
                "status": "ok",
                "mode": "deterministic_invoke_skill_realign",
                "failed_stage_ids": [owner_id],
                "fix_plan": [executor],
                # CTA 计数 = 可改绑条数；全量失败数放 total_bugs_all
                "total_bugs": fixable_n,
                "total_bugs_all": all_bugs,
                "fixable_bug_ids": fixable_ids,
                "fixable_count": fixable_n,
                "remaps": remaps,
                "feedback": build_feedback_from_report(test_report),
                "regenerate_test_cases": False,
                "preserve_artifacts": [
                    "agent_app",
                    "frontend_pages",
                    "architecture",
                    "prd",
                    *FROZEN_TEST_CASE_ARTIFACTS,
                ],
            },
            blame,
        )

    # Prefer deterministic media remap path — no LLM regenerate of agent_engineer
    if bugs_are_media_handler_fixable(test_report):
        remaps = extract_media_skill_remaps_from_report(test_report)
        # Also remap any invoke skills found via suggest when remaps empty
        if not remaps:
            try:
                # 为什么：harness→apps 禁止直导；经 CoreFacade（NORM-LAYER / F2）
                from core.api.core_facade import (
                    resolve_media_handler_name,
                    suggest_platform_media_skill,
                )

                report = _parse_report(test_report)
                for r in list(report.get("test_results") or []):
                    if not isinstance(r, dict):
                        continue
                    # evidence may embed skill name
                    ev = str(r.get("evidence") or "")
                    m = re.search(r"prompt_skill_skip_structured_asserts:([^\s;]+)", ev)
                    if m:
                        sk = m.group(1)
                        sug = resolve_media_handler_name(sk) or suggest_platform_media_skill(sk)
                        if sug and sug != sk:
                            remaps[sk] = sug
            except Exception:
                pass  # noqa: cleanup-best-effort
        agents = _resolve_team_agents(list(team_stages or []))
        report = _parse_report(test_report)
        bs = report.get("bug_summary") if isinstance(report.get("bug_summary"), dict) else {}
        total = int(bs.get("total_bugs") or len(bs.get("bugs") or []) or max(1, len(remaps)))
        executor = str(agents.get("executor") or "").strip() or "test_executor"
        blame = {
            "blame_by_bug": [
                {
                    "bug_id": "media_remap",
                    "owner_agent_id": executor,
                    "owner_label": _agent_label(stages_list, executor, "executor"),
                    "reason": "deterministic_media_remap",
                    "source": "contract",
                }
            ],
            "stage_counts": {executor: total},
            "recommended_from": executor,
            "recommended_label": _agent_label(stages_list, executor, "executor"),
            "confidence": "high",
            "failed_stage_ids": [executor],
            "ollaya_note": "",
            "ambiguous": False,
        }
        return _attach_blame_fields(
            {
                "status": "ok",
                "mode": "deterministic_media_remap",
                "failed_stage_ids": [executor],
                "fix_plan": [executor],
                "total_bugs": total,
                "remaps": remaps,
                "feedback": build_feedback_from_report(test_report),
                "regenerate_test_cases": False,
                "preserve_artifacts": list(FROZEN_TEST_CASE_ARTIFACTS),
            },
            blame,
        )

    blame = blame_bugs_from_report(
        test_report,
        team_stages,
        invoke_ollaya=invoke_ollaya,
        artifact_fingerprints=artifact_fingerprints,
        agent_app=aa,
    )
    failed = list(blame.get("failed_stage_ids") or [])
    if not failed:
        return _attach_blame_fields(
            {
                "status": "no_bugs",
                "failed_stage_ids": [],
                "fix_plan": [],
                "total_bugs": 0,
                "feedback": "",
            },
            blame,
        )
    report = _parse_report(test_report)
    bs = report.get("bug_summary") if isinstance(report.get("bug_summary"), dict) else {}
    total = int(
        bs.get("total_bugs")
        or len(bs.get("bugs") or [])
        or len(blame.get("blame_by_bug") or [])
        or len(failed)
    )
    # 高置信单一推荐优先；否则用 decision_trace / failed 列表
    rec = str(blame.get("recommended_from") or "").strip()
    if blame.get("confidence") == "high" and rec:
        fix_plan = [rec]
    else:
        fix_plan = build_fix_plan(run_id, failed, None) or list(failed)
    fix_plan = filter_fix_plan_freeze_test_cases(
        fix_plan,
        team_stages,
        regenerate_test_cases=regenerate_test_cases,
    )
    return _attach_blame_fields(
        {
            "status": "ok",
            "mode": "regen_impl",
            "failed_stage_ids": failed,
            "fix_plan": list(fix_plan),
            "total_bugs": total,
            "feedback": build_feedback_from_report(test_report),
            "regenerate_test_cases": bool(regenerate_test_cases),
            "preserve_artifacts": (
                [] if regenerate_test_cases else list(FROZEN_TEST_CASE_ARTIFACTS)
            ),
        },
        blame,
    )
