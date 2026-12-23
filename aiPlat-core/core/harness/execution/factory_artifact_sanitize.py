"""Deterministic factory artifact sanitizers (kernel-generic).

Triggers belong in PipelineStageConfig fields:
  architecture_mode / test_execution_mode / quality_gate.*
Never match business keywords, agent_id, or skill_name.

P1-retire：可绑/媒体存在性委托 HANDLERS 与 ``list_bindable_capabilities``，
禁止在本文件另维护 canonical 媒体名 frozenset 或封闭工具名单真源。
合同模板 / 字段归属启发式可保留（非存在性 catalog）。
"""
from __future__ import annotations

import json
import logging
import re
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

logger = logging.getLogger(__name__)


def _platform_media_canonical_names() -> Set[str]:
    """Path0 媒体 Skill 规范名集合（HANDLERS SSOT；非工厂私有名单）。

    Returns:
        canonical media skill 名集合；导入失败时为空集。
    """
    try:
        from core.apps.multimodal.media_skill_handlers import (
            list_platform_media_skill_names,
        )

        cat = list_platform_media_skill_names()
        return {str(x) for x in (cat.get("canonical") or []) if str(x).strip()}
    except Exception:
        logger.debug("platform media canonical catalog unavailable", exc_info=True)
        return set()


# 仅当 ToolRegistry / list_bindable 尚未就绪时的冷启动兜底（非可绑真源）
_PLATFORM_TOOL_NAMES_FALLBACK = frozenset(
    {
        "file_operations",
        "knowledge_retrieve",
        "terminal",
        "web_search",
        "browser",
    }
)


def _platform_tool_names() -> Set[str]:
    """可出现在 AGENT required_tools 的工具名（投影自 list_bindable；禁私有封闭表）。

    Returns:
        tool 名集合。
    """
    try:
        from core.harness.maintenance.asset_admit import list_bindable_capabilities

        tools = list_bindable_capabilities(kinds=["tools"]).get("tools") or []
        out = {str(t).strip() for t in tools if str(t).strip()}
        if out:
            return out
    except Exception:
        logger.debug("list_bindable tools for sanitize unavailable", exc_info=True)
    return set(_PLATFORM_TOOL_NAMES_FALLBACK)

_REASONING_HEAD = re.compile(
    r"(?m)^(?:#{1,3}\s*)?(?:步骤\s*[0-9]|分析关键约束|列出\s*[0-9]|方案\s*[ABC]|取舍|"
    r"比较方案|可行方案|Checklist\s*验证|步骤\d|Code Step|Agent Step|"
    r"🛑\s*REGENERATE|REGENERATE WITH FEEDBACK)"
)
_FILE_MARK = re.compile(r"(?m)^#{2,4}\s*FILE:\s*")
_JSON_READY = re.compile(r"(?m)^\s*\{")
_PYTEST_FILE = re.compile(r"(?m)^#{2,4}\s*FILE:\s*.*tests?/.*\.py", re.I)
_REAL_ROUTE_DECO = re.compile(
    r"""@(?:app|router)\.(?:get|post|put|delete|patch)\(\s*['\"]([^'\"]+)['\"]"""
)
_AGENT_DEF_FILE = re.compile(
    r"(?m)^#{2,4}\s*FILE:\s*.*(?:AGENT\.md|SKILL\.md|agent_manifest\.json)",
    re.I,
)


def strip_reasoning_preamble(text: str) -> str:
    """Drop leading step/scheme analysis so the first payload is the artifact.

    Args:
        text: text 参数。
    """
    s = str(text or "")
    if not s.strip():
        return s
    m = _FILE_MARK.search(s)
    if m and m.start() > 0 and _REASONING_HEAD.search(s[: m.start()]):
        return s[m.start() :].lstrip()
    m = re.search(r"(?m)^##\s+\S+", s)
    if m and m.start() > 0 and _REASONING_HEAD.search(s[: m.start()]):
        fm = _FILE_MARK.search(s)
        if fm:
            return s[fm.start() :].lstrip()
        return s[m.start() :].lstrip()
    m = _JSON_READY.search(s)
    if m and m.start() > 0 and _REASONING_HEAD.search(s[: m.start()]):
        return s[m.start() :].lstrip()
    return s


def _parse_json_obj_rest(text: str) -> Tuple[Optional[Dict[str, Any]], str]:
    """Parse first JSON object; tolerate trailing FILE/markdown (raw_decode)."""
    s = str(text or "").strip()
    if s.startswith("```"):
        s = re.sub(r"^```(?:json)?\s*", "", s)
        s = re.sub(r"\s*```\s*$", "", s, count=1).strip()
    start = 0
    if not s.startswith("{"):
        brace = s.find("{")
        if brace < 0:
            return None, str(text or "")
        start = brace
    try:
        obj, idx = json.JSONDecoder().raw_decode(s[start:])
    except json.JSONDecodeError:
        return None, str(text or "")
    if not isinstance(obj, dict):
        return None, str(text or "")
    rest = s[start + idx :]
    return obj, rest


def _try_json_obj(text: str) -> Optional[Dict[str, Any]]:
    obj, _ = _parse_json_obj_rest(text)
    return obj


def _repair_glued_file_headers(text: str) -> str:
    """Ensure ``## FILE:`` markers start on their own line (LLM often glues ``---## FILE:``)."""
    s = str(text or "")
    if not s:
        return s
    return re.sub(r"([^\n])(#{2,4}\s*FILE:\s*)", r"\1\n\2", s)


def ensure_dual_component_stages(
    page: Dict[str, Any],
    *,
    ui_bindings: Optional[Dict[str, str]] = None,
    primary_component: str = "file_upload",
    secondary_component: str = "data_form",
    secondary_stage_id: str = "secondary_input",
    secondary_title: str = "Additional input",
    secondary_field_name: str = "input_value",
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """If ui_bindings declares both components but page only has primary, add secondary.

    Args:
        page: page 参数。
        ui_bindings: ui_bindings 参数。
        primary_component: primary_component 参数。
        secondary_component: secondary_component 参数。
        secondary_stage_id: secondary_stage 标识。
        secondary_title: secondary_title 参数。
        secondary_field_name: secondary_field_name 参数。
    """
    meta: Dict[str, Any] = {"added_secondary": False, "ok": True}
    if not isinstance(page, dict):
        return page, {**meta, "ok": False}
    bindings = ui_bindings or {}
    if primary_component not in bindings or secondary_component not in bindings:
        return page, meta

    stages = page.get("stages")
    if not isinstance(stages, list):
        return page, meta

    comps = {
        str(s.get("component") or "")
        for s in stages
        if isinstance(s, dict)
    }
    if primary_component in comps and secondary_component in comps:
        return page, meta
    if primary_component not in comps:
        return page, meta

    skill = str(bindings.get(secondary_component) or bindings.get(primary_component) or "")
    if not skill:
        return page, meta

    insert_at = 0
    next_id = "next"
    for i, s in enumerate(stages):
        if isinstance(s, dict) and s.get("component") == primary_component:
            insert_at = i + 1
            next_id = str(s.get("next") or "next")
            s["next"] = secondary_stage_id
            break

    stages.insert(
        insert_at,
        {
            "id": secondary_stage_id,
            "title": secondary_title,
            "skill": skill,
            "component": secondary_component,
            "config": {
                "fields": [
                    {
                        "name": secondary_field_name,
                        "label": secondary_field_name,
                        "type": "text",
                        "required": True,
                    }
                ]
            },
            "next": next_id,
        },
    )
    page["stages"] = stages
    meta["added_secondary"] = True
    return page, meta


def ensure_dual_ingest_stages(
    page: Dict[str, Any],
    *,
    prd_src: Any = None,  # noqa: ARG001 — ignored (legacy API)
    ui_bindings: Optional[Dict[str, str]] = None,
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """Compatibility wrapper: dual file_upload + data_form from ui_bindings only.

    Args:
        page: page 参数。
        prd_src: prd_src 参数。
        ui_bindings: ui_bindings 参数。
    """
    out, meta = ensure_dual_component_stages(
        page,
        ui_bindings=ui_bindings,
        primary_component="file_upload",
        secondary_component="data_form",
        secondary_stage_id="url_import",
        secondary_title="URL input",
        secondary_field_name="url",
    )
    if meta.get("added_secondary"):
        meta["added_data_form"] = True
    return out, meta


_URL_FIELD_HINTS = ("url", "link", "source_url", "video_url", "href")
_INGEST_SKILL_HINTS = (
    "download",
    "upload",
    "ingest",
    "import",
    "fetcher",
    "fetch",
)


def _field_is_url_like(field: Dict[str, Any]) -> bool:
    name = str(field.get("name") or "").lower()
    ftype = str(field.get("type") or "").lower()
    if ftype == "url":
        return True
    return any(h in name for h in _URL_FIELD_HINTS)


def _skill_looks_ingest(skill: str, ingest_skills: set) -> bool:
    s = str(skill or "").strip()
    if not s:
        return True
    if s in ingest_skills:
        return True
    low = s.lower()
    return any(h in low for h in _INGEST_SKILL_HINTS)


def _prior_stage_id(
    stages: List[Any],
    idx: int,
    prefer_components: Tuple[str, ...],
) -> Optional[str]:
    for j in range(idx - 1, -1, -1):
        s = stages[j]
        if not isinstance(s, dict):
            continue
        if str(s.get("component") or "") in prefer_components:
            return str(s.get("id") or "") or None
    for j in range(idx - 1, -1, -1):
        s = stages[j]
        if isinstance(s, dict) and s.get("id"):
            return str(s["id"])
    return None


def ensure_wizard_stage_io(
    page: Dict[str, Any],
    *,
    ui_bindings: Optional[Dict[str, str]] = None,
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """Kernel-generic wizard I/O repair for factory ``app_page.json``.

    Args:
        page: page 参数。
        ui_bindings: ui_bindings 参数。
    """
    meta: Dict[str, Any] = {
        "ok": True,
        "show_when": 0,
        "progress_input": False,
        "progress_skill_remap": False,
        "results_input": False,
    }
    if not isinstance(page, dict):
        return page, {**meta, "ok": False}
    stages = page.get("stages")
    if not isinstance(stages, list):
        return page, meta

    bindings = {str(k): str(v) for k, v in (ui_bindings or {}).items() if k and v}
    ingest_skills = {
        bindings[c]
        for c in ("file_upload", "data_form")
        if c in bindings and bindings[c]
    }
    analysis_skill = (
        bindings.get("result_dashboard")
        or bindings.get("progress_poller")
        or ""
    )

    for i, stage in enumerate(stages):
        if not isinstance(stage, dict):
            continue
        comp = str(stage.get("component") or "")
        cfg = stage.get("config")
        if not isinstance(cfg, dict):
            cfg = {}
            stage["config"] = cfg

        if comp == "data_form":
            fields = cfg.get("fields")
            if isinstance(fields, list):
                has_source_type = any(
                    isinstance(f, dict)
                    and str(f.get("name") or "").lower() in ("source_type", "source")
                    for f in fields
                )
                if has_source_type:
                    for f in fields:
                        if not isinstance(f, dict) or not _field_is_url_like(f):
                            continue
                        sw = f.get("show_when")
                        if not isinstance(sw, dict) or not sw:
                            f["show_when"] = {"source_type": "url"}
                            meta["show_when"] += 1

        elif comp == "progress_poller":
            prior = _prior_stage_id(
                stages, i, ("file_upload", "data_form")
            ) or "upload"
            inp = cfg.get("input")
            if not isinstance(inp, dict):
                inp = {}
                cfg["input"] = inp
            changed = False
            if not str(inp.get("task_id") or "").strip():
                inp["task_id"] = f"{{{{{prior}.task_id}}}}"
                changed = True
            # Generic path wiring (media: video_path; docs/files: file_path)
            has_path = any(
                str(inp.get(k) or "").strip()
                for k in (
                    "video_path",
                    "file_path",
                    "upload_file_path",
                    "local_path",
                    "document_path",
                    "artifact_path",
                )
            )
            if not has_path:
                inp.setdefault("file_path", f"{{{{{prior}.file_path}}}}")
                inp.setdefault("video_path", f"{{{{{prior}.video_path}}}}")
                changed = True
            if changed:
                meta["progress_input"] = True

            cur_skill = str(stage.get("skill") or "").strip()
            # Prefer analysis/report skill when progress still points at ingest
            target = analysis_skill or bindings.get("result_dashboard") or ""
            try:
                from core.apps.multimodal.media_skill_handlers import resolve_media_handler_name

                target = resolve_media_handler_name(target) or target
            except Exception:  # noqa: cleanup-best-effort
                pass
            if target and _skill_looks_ingest(cur_skill, ingest_skills):
                if cur_skill != target:
                    stage["skill"] = target
                    meta["progress_skill_remap"] = True
            elif not cur_skill and target:
                stage["skill"] = target
                meta["progress_skill_remap"] = True
            else:
                # Alias on progress (report_assembly) → canonical catalog name
                try:
                    from core.apps.multimodal.media_skill_handlers import resolve_media_handler_name

                    canon = resolve_media_handler_name(cur_skill)
                    if canon and canon != cur_skill:
                        stage["skill"] = canon
                        meta["progress_skill_remap"] = True
                except Exception:  # noqa: cleanup-best-effort
                    pass

            labels = cfg.get("labels")
            if not isinstance(labels, dict):
                labels = {}
                cfg["labels"] = labels
            labels.setdefault("analyzing", "分析处理中")
            labels.setdefault("processing", "分析处理中")
            labels.setdefault("completed", "已完成")
            labels.setdefault("ready", "素材就绪")
            labels.setdefault("failed", "分析失败")

        elif comp == "result_dashboard":
            prior = _prior_stage_id(stages, i, ("progress_poller",)) or "progress"
            inp = cfg.get("input")
            if not isinstance(inp, dict):
                inp = {}
                cfg["input"] = inp
            changed = False
            if not str(inp.get("task_id") or "").strip():
                inp["task_id"] = f"{{{{{prior}.task_id}}}}"
                changed = True
            has_path = any(
                str(inp.get(k) or "").strip()
                for k in (
                    "video_path",
                    "file_path",
                    "upload_file_path",
                    "local_path",
                    "document_path",
                    "artifact_path",
                )
            )
            if not has_path:
                inp.setdefault("file_path", f"{{{{{prior}.file_path}}}}")
                inp.setdefault("video_path", f"{{{{{prior}.video_path}}}}")
                changed = True
            if changed:
                meta["results_input"] = True
            dash_skill = bindings.get("result_dashboard")
            try:
                from core.apps.multimodal.media_skill_handlers import resolve_media_handler_name

                dash_skill = resolve_media_handler_name(dash_skill) or dash_skill
                cur = str(stage.get("skill") or "").strip()
                canon_cur = resolve_media_handler_name(cur) if cur else None
                if canon_cur and canon_cur != cur:
                    stage["skill"] = canon_cur
                    cur = canon_cur
            except Exception:
                cur = str(stage.get("skill") or "").strip()
            if dash_skill and (
                not cur
                or _skill_looks_ingest(cur, ingest_skills)
            ):
                stage["skill"] = dash_skill

    page["stages"] = stages
    return page, meta


def canonicalize_app_page_media_skills(
    page: Dict[str, Any],
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """Rewrite app_page stage.skill aliases to platform media catalog canonical names.

    Args:
        page: page 参数。
    """
    meta: Dict[str, Any] = {"ok": True, "remapped": {}}
    if not isinstance(page, dict):
        return page, {**meta, "ok": False}
    stages = page.get("stages")
    if not isinstance(stages, list):
        return page, meta
    try:
        from core.apps.multimodal.media_skill_handlers import resolve_media_handler_name
    except Exception as exc:  # noqa: BLE001
        return page, {**meta, "ok": False, "reason": str(exc)[:120]}

    for stage in stages:
        if not isinstance(stage, dict):
            continue
        sk = str(stage.get("skill") or "").strip()
        if not sk:
            continue
        canon = resolve_media_handler_name(sk)
        if canon and canon != sk:
            stage["skill"] = canon
            meta["remapped"][sk] = canon
    return page, meta


def _speech_pipeline_from_src(src: Any) -> str:
    """Best-effort extract decisions.speech_pipeline from PRD / artifact blob."""
    obj: Any = src
    if isinstance(src, dict):
        raw = src.get("raw_output")
        if isinstance(raw, str) and raw.strip().startswith("{"):
            try:
                obj = json.loads(raw)
            except json.JSONDecodeError:
                obj = src
        elif isinstance(raw, dict):
            obj = raw
    if isinstance(obj, str) and obj.strip().startswith("{"):
        try:
            obj = json.loads(obj)
        except json.JSONDecodeError:
            return ""
    if not isinstance(obj, dict):
        return ""
    decisions = obj.get("decisions") if isinstance(obj.get("decisions"), dict) else {}
    sp = str(decisions.get("speech_pipeline") or "").strip().lower()
    if sp:
        return sp
    # Heuristic from FR / description when decisions missing
    blob = json.dumps(obj, ensure_ascii=False)
    if any(k in blob for k in ("语音转写", "ASR", "asr", "speech_to_text", "语音识别")):
        if "不转写" not in blob and "不进行语音到文字" not in blob:
            return "asr"
    if "audio_features_only" in blob or "声学粗标签" in blob or "不转写" in blob:
        return "audio_features_only"
    return ""


def ensure_result_dashboard_sections(
    page: Dict[str, Any],
    *,
    speech_pipeline: str = "",
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """Remap unknown result_dashboard section types to platform-supported ones.

    Args:
        page: page 参数。
        speech_pipeline: speech_pipeline 参数。
    """
    from core.harness.execution.true_test_runtime import (
        RESULT_DASHBOARD_SECTION_TYPES,
        normalize_result_section_type,
    )

    meta: Dict[str, Any] = {"ok": True, "remapped": 0, "filled_defaults": 0}
    sp = str(speech_pipeline or "").strip().lower()
    if isinstance(page, dict):
        meta["speech_pipeline"] = sp or None
    if not isinstance(page, dict):
        return page, {**meta, "ok": False}
    stages = page.get("stages")
    if not isinstance(stages, list):
        return page, meta

    want_transcript = sp in ("asr", "hybrid")
    ban_transcript = sp in ("audio_features_only", "features_only", "none")

    for stage in stages:
        if not isinstance(stage, dict):
            continue
        if str(stage.get("component") or "") != "result_dashboard":
            continue
        cfg = stage.get("config")
        if not isinstance(cfg, dict):
            cfg = {}
            stage["config"] = cfg
        sections = cfg.get("sections")
        if not isinstance(sections, list) or not sections:
            cfg["sections"] = [
                {"key": "metadata", "label": "元数据", "type": "key_value"},
                {"key": "summary", "label": "摘要", "type": "markdown"},
            ]
            meta["filled_defaults"] += 1
            sections = cfg["sections"]

        for sec in sections:
            if not isinstance(sec, dict):
                continue
            raw_t = str(sec.get("type") or "").strip()
            canon = normalize_result_section_type(raw_t)
            if not canon:
                key = str(sec.get("key") or "").lower()
                if any(x in key for x in ("frame", "image", "thumb", "keyframe")):
                    canon = "image_timeline"
                elif any(x in key for x in ("subtitle", "caption", "字幕", "transcript", "转写")):
                    canon = "subtitle_timeline"
                elif any(x in key for x in ("vad", "scene", "segment", "timeline")):
                    canon = "timeline"
                elif any(x in key for x in ("summary", "摘要", "markdown")):
                    canon = "markdown"
                elif any(x in key for x in ("tag", "label")):
                    canon = "tag_cloud"
                else:
                    canon = "key_value"
            if canon not in RESULT_DASHBOARD_SECTION_TYPES:
                canon = "key_value"
            if str(sec.get("type") or "") != canon:
                sec["type"] = canon
                meta["remapped"] += 1
            if not str(sec.get("key") or "").strip():
                sec["key"] = "field"
                meta["remapped"] += 1
            if not str(sec.get("label") or "").strip():
                sec["label"] = str(sec.get("key") or "字段")

        keys = {
            str(s.get("key") or "")
            for s in sections
            if isinstance(s, dict)
        }

        if ban_transcript and "transcript" in keys:
            sections[:] = [
                s
                for s in sections
                if not (isinstance(s, dict) and str(s.get("key") or "") == "transcript")
            ]
            cfg["sections"] = sections
            meta["removed_transcript"] = True
            keys.discard("transcript")

        # Default: content apps with speech/vad get transcript unless explicitly features-only
        need_tx = want_transcript or (
            (not ban_transcript)
            and (not sp)
            and ("speech" in keys or "vad" in keys)
        )
        if need_tx and "transcript" not in keys:
            insert_at = len(sections)
            for i, s in enumerate(sections):
                if isinstance(s, dict) and str(s.get("key") or "") in (
                    "speech",
                    "vad",
                    "subtitle",
                ):
                    insert_at = i + 1
            sections.insert(
                insert_at,
                {
                    "key": "transcript",
                    "label": "语音转写",
                    "type": "subtitle_timeline",
                },
            )
            cfg["sections"] = sections
            meta["filled_defaults"] += 1
            meta["added_transcript"] = True

    return page, meta


def repair_frontend_pages_with_prd(
    raw: str,
    agent_app_src: Any,
    prd_src: Any = None,
) -> Tuple[str, Dict[str, Any]]:
    """Skill inject + dual-component + wizard I/O + section-type repair.

    Args:
        raw: raw 参数。
        agent_app_src: agent_app_src 参数。
        prd_src: prd_src 参数。
    """
    from core.harness.execution.app_page_skill_inject import (
        extract_ui_bindings,
        repair_frontend_pages_raw,
    )

    raw = strip_reasoning_preamble(raw)
    repaired, meta = repair_frontend_pages_raw(raw, agent_app_src)
    page = _try_json_obj(repaired)
    if isinstance(page, dict):
        bindings = extract_ui_bindings(agent_app_src)
        page, dual_meta = ensure_dual_ingest_stages(page, ui_bindings=bindings)
        page, wiz_meta = ensure_wizard_stage_io(page, ui_bindings=bindings)
        page, canon_meta = canonicalize_app_page_media_skills(page)
        sp = _speech_pipeline_from_src(prd_src)
        page, sec_meta = ensure_result_dashboard_sections(page, speech_pipeline=sp)
        meta = {
            **meta,
            **dual_meta,
            "wizard_io": wiz_meta,
            "media_skill_canonical": canon_meta,
            "result_sections": sec_meta,
        }
        repaired = json.dumps(page, ensure_ascii=False, indent=2)
    return repaired, meta


def resolve_architecture_mode(stage: Any, state: Dict[str, Any], stages: Any = None) -> str:
    """resolve_architecture_mode。

    Args:
        stage: stage 参数。
        state: state 参数。
        stages: stages 参数。
    """
    mode = str(getattr(stage, "architecture_mode", "") or "").strip()
    if mode:
        return mode
    mode = str((state or {}).get("architecture_mode") or "").strip()
    if mode:
        return mode
    for s in stages or []:
        m = str(getattr(s, "architecture_mode", "") or "").strip()
        if m:
            return m
    return ""


def extract_real_http_routes(*blobs: Any) -> List[str]:
    """extract_real_http_routes。

    Args:
        blobs: blobs 参数。
    """
    routes: List[str] = []
    seen = set()
    for blob in blobs:
        text = ""
        if isinstance(blob, dict):
            text = str(blob.get("raw_output") or blob.get("markdown") or "")
            if not text:
                text = json.dumps(blob, ensure_ascii=False)
        else:
            text = str(blob or "")
        if _AGENT_DEF_FILE.search(text) and not _REAL_ROUTE_DECO.search(text):
            continue
        for m in _REAL_ROUTE_DECO.finditer(text):
            path = m.group(1)
            if path not in seen:
                seen.add(path)
                routes.append(path)
    return routes


# 架构里把 Skill 目录名误当成 Agent 名时的角色化改写（仅高冲突项）
_SKILL_AS_AGENT_IDENTITY: Dict[str, str] = {
    "report_json_export": "report_aggregator",
}


def _rename_skill_colliding_architecture_agents(obj: Dict[str, Any]) -> Dict[str, str]:
    """Rename agents whose ``name`` is a skill catalog id to a role agent id.

    Args:
        obj: architecture JSON object (mutated in place).

    Returns:
        old→new identity remap (empty if unchanged)。
    """
    agents = obj.get("agents")
    if not isinstance(agents, list):
        return {}
    remap: Dict[str, str] = {}
    for a in agents:
        if not isinstance(a, dict):
            continue
        aname = str(a.get("name") or a.get("id") or "").strip()
        if not aname or aname not in _SKILL_AS_AGENT_IDENTITY:
            continue
        new_name = _SKILL_AS_AGENT_IDENTITY[aname]
        if new_name == aname:
            continue
        a["name"] = new_name
        if a.get("id") == aname:
            a["id"] = new_name
        skills = a.get("skills")
        if isinstance(skills, list) and aname not in [str(x) for x in skills]:
            # 保留对原 Skill 的归属
            a["skills"] = [aname] + [str(x) for x in skills]
        elif not skills:
            a["skills"] = [aname]
        role = str(a.get("role") or "").lower()
        if not role or role == "worker":
            a["role"] = "aggregator"
        remap[aname] = new_name
    if not remap:
        return {}
    routing = obj.get("skill_routing")
    if isinstance(routing, dict):
        for sk, owner in list(routing.items()):
            if str(owner) in remap:
                routing[sk] = remap[str(owner)]
        # report skill 默认路由到改写后的 aggregator
        for old, new in remap.items():
            if old in routing and str(routing.get(old)) in ("", old):
                routing[old] = new
            routing.setdefault(old, new)
    return remap


def sync_architecture_from_agent_app(
    arch_raw: str, agent_app_raw: str
) -> Tuple[str, Dict[str, Any]]:
    """Align architecture agents / skill_routing with agent_app manifest.

    Factory post-gate: agent_app 是落地真相；回写 architecture，避免 UI/后续
    阶段读到与 manifest 不一致的 Agent 名与 routing。

    Args:
        arch_raw: architecture 产物文本（JSON）。
        agent_app_raw: agent_app 多 FILE 产物文本。

    Returns:
        (对齐后的 architecture JSON 文本, meta)。
    """
    meta: Dict[str, Any] = {
        "ok": True,
        "agents_replaced": False,
        "routing_merged": [],
        "unchanged": 0,
    }
    arch = _try_json_obj(strip_reasoning_preamble(arch_raw))
    if not isinstance(arch, dict):
        return arch_raw, {**meta, "ok": False, "reason": "arch_not_json"}

    prefix, blocks = _split_file_blocks(agent_app_raw)
    del prefix  # unused — only need manifest
    man: Optional[Dict[str, Any]] = None
    for header, body in blocks:
        if "agent_manifest.json" not in header:
            continue
        obj, _ = _parse_json_obj_rest(body.strip())
        if isinstance(obj, dict):
            man = obj
            break
    if not isinstance(man, dict):
        return arch_raw, {**meta, "ok": False, "reason": "no_manifest"}

    man_agents = [a for a in (man.get("agents") or []) if isinstance(a, dict)]
    man_routing = (
        {str(k): str(v) for k, v in man["skill_routing"].items()}
        if isinstance(man.get("skill_routing"), dict)
        else {}
    )
    if not man_agents and not man_routing:
        meta["unchanged"] = 1
        return arch_raw, meta

    if man_agents:
        # 以 manifest agents 为准（保留 arch 中无对应的 narrative 字段时仅替换名单）
        aligned: List[Dict[str, Any]] = []
        for a in man_agents:
            entry = {
                "name": str(a.get("name") or a.get("id") or ""),
                "display_name": str(a.get("display_name") or a.get("name") or ""),
                "role": str(a.get("role") or "worker"),
                "skills": list(a.get("skills") or []),
            }
            if a.get("responsibility"):
                entry["responsibility"] = a.get("responsibility")
            elif a.get("description"):
                entry["responsibility"] = a.get("description")
            aligned.append(entry)
        arch["agents"] = aligned
        meta["agents_replaced"] = True

    routing = (
        {str(k): str(v) for k, v in arch["skill_routing"].items()}
        if isinstance(arch.get("skill_routing"), dict)
        else {}
    )
    for sk, owner in man_routing.items():
        if routing.get(sk) != owner:
            meta["routing_merged"].append({"skill": sk, "owner": owner})
        routing[sk] = owner
    arch["skill_routing"] = routing
    arch.setdefault("architecture_mode", "agent")
    arch.setdefault("document_type", "architecture_design")
    return json.dumps(arch, ensure_ascii=False, indent=2), meta


def _ensure_architecture_capability_bom(obj: Dict[str, Any], meta: Dict[str, Any]) -> None:
    """确保 architecture 含 ``capability_bom[]``；缺则从 agents/skills 软合成。

    Args:
        obj: 架构 JSON 对象（原地修改）。
        meta: sanitize meta（写入 synthesized / boundary_hits）。
    """
    bom = obj.get("capability_bom")
    if not isinstance(bom, list):
        bom = []
        agents = obj.get("agents") if isinstance(obj.get("agents"), list) else []
        for a in agents:
            if not isinstance(a, dict):
                continue
            an = str(a.get("name") or a.get("id") or "").strip()
            if not an:
                continue
            bom.append({
                "kind": "agent",
                "name": an,
                "reason": str(a.get("responsibility") or a.get("role") or "agent")[:200],
                "bind_or_create": "create",
            })
            for sk in a.get("skills") or []:
                sn = str(sk).strip()
                if not sn:
                    continue
                bom.append({
                    "kind": "skill",
                    "name": sn,
                    "reason": f"agent {an} required skill",
                    "bind_or_create": "create",
                })
        routing = obj.get("skill_routing") if isinstance(obj.get("skill_routing"), dict) else {}
        seen = {f"{b.get('kind')}:{b.get('name')}" for b in bom}
        for sk in routing:
            sn = str(sk).strip()
            key = f"skill:{sn}"
            if sn and key not in seen:
                bom.append({
                    "kind": "skill",
                    "name": sn,
                    "reason": "skill_routing entry",
                    "bind_or_create": "create",
                })
                seen.add(key)
        obj["capability_bom"] = bom
        meta["capability_bom_synthesized"] = True
    else:
        obj["capability_bom"] = [dict(b) for b in bom if isinstance(b, dict)]

    # 边界规则：reason 与 kind 冲突时记入 meta（硬失败留给 admit / P1b）
    try:
        from core.harness.maintenance.asset_admit import match_boundary_rule

        hits: List[Dict[str, Any]] = []
        for b in obj.get("capability_bom") or []:
            if not isinstance(b, dict):
                continue
            reason = str(b.get("reason") or b.get("notes") or "")
            kind = str(b.get("kind") or "").strip().lower()
            if not reason or not kind:
                continue
            hit = match_boundary_rule(reason, expect_kind=kind)
            if hit and hit.get("mismatch"):
                hits.append({
                    "name": b.get("name"),
                    "kind": kind,
                    "expect_kind": hit.get("expect_kind"),
                    "fail_code": hit.get("fail_code"),
                    "rule_id": hit.get("id"),
                })
        if hits:
            meta["capability_bom_boundary_hits"] = hits[:20]
    except Exception:
        logging.getLogger(__name__).debug(
            "capability_bom boundary check skipped", exc_info=True
        )


def sanitize_architecture_artifact(
    raw: str, *, architecture_mode: str
) -> Tuple[str, Dict[str, Any]]:
    """sanitize_architecture_artifact。

    Args:
        raw: raw 参数。
        architecture_mode: architecture_mode 参数。
    """
    meta: Dict[str, Any] = {"ok": True}
    text = strip_reasoning_preamble(raw)
    mode = (architecture_mode or "").strip().lower()
    if mode != "agent":
        return text, meta

    obj = _try_json_obj(text)
    if not isinstance(obj, dict):
        return text, meta

    # Structural code-mode fields only — narrative security/quality chapters are allowed
    # on agent architecture documents.
    code_keys = (
        "components",
        "api_design",
        "database_schema",
        "deployment",
        "folder_structure",
    )
    has_code = any(obj.get(k) for k in code_keys)
    has_agent = bool(obj.get("agents") or obj.get("skill_routing"))

    if has_agent:
        stripped = [k for k in code_keys if k in obj]
        for k in stripped:
            obj.pop(k, None)
        if stripped:
            meta["stripped_code_fields"] = stripped
        # 覆盖前保留 LLM/上游写出的 mode，供 harness_intent soft-block 判定
        _orig_architecture_mode = str(obj.get("architecture_mode") or "").strip()
        obj["architecture_mode"] = "agent"
        obj.setdefault("document_type", "architecture_design")
        # 将架构附录/skill_routing 中的理想名归一到平台媒体目录名，
        # 避免下游 agent_engineering 与 SKILL 文件名漂移。
        remapped: Dict[str, str] = {}
        routing = obj.get("skill_routing")
        if isinstance(routing, dict):
            new_routing: Dict[str, Any] = {}
            for k, v in routing.items():
                canon = _media_skill_canonical_target(str(k)) or str(k)
                if canon != str(k):
                    remapped[str(k)] = canon
                # 同一 canonical 多别名 → 保留首次，避免抢路由
                if canon not in new_routing:
                    new_routing[canon] = v
            obj["skill_routing"] = new_routing
        agents = obj.get("agents")
        if isinstance(agents, list):
            for a in agents:
                if not isinstance(a, dict):
                    continue
                skills = a.get("skills")
                if not isinstance(skills, list):
                    continue
                seen: set = set()
                kept: List[str] = []
                for sk in skills:
                    canon = _media_skill_canonical_target(str(sk)) or str(sk)
                    if canon != str(sk):
                        remapped[str(sk)] = canon
                    if canon not in seen:
                        seen.add(canon)
                        kept.append(canon)
                a["skills"] = kept
        if remapped:
            meta["skill_names_remapped"] = remapped
        # Phase 0/1：harness_intent 规范化 + soft-block 默认 multi
        try:
            from core.harness.meta.harness_placement import (
                apply_harness_intent_to_architecture,
            )

            apply_harness_intent_to_architecture(
                obj,
                meta,
                original_architecture_mode=_orig_architecture_mode,
            )
        except Exception as e:  # noqa: cleanup-best-effort
            logging.getLogger(__name__).debug(
                "harness_intent normalize skipped: %s", e, exc_info=True
            )
        # Skill 目录名不可直接充当「汇总/报告」Agent 身份（下游 agent_app 用
        # report_aggregator 等角色名）；架构阶段先改写，避免 arch↔manifest 漂移。
        id_remap = _rename_skill_colliding_architecture_agents(obj)
        if id_remap:
            meta["agent_identity_remapped"] = id_remap
        # 归一后同一平台 Skill 不可被两 Agent 争抢；把仅持有该 Skill 的冗余 Agent
        # 并入 skill_routing 已指向的 owner（常见：acoustic → speech_analyzer）。
        # exclusive = HANDLERS canonical（P1-retire：禁硬编码媒体名表）
        routing2 = obj.get("skill_routing") if isinstance(obj.get("skill_routing"), dict) else {}
        owner_of = {str(k): str(v) for k, v in routing2.items()}
        agents2 = obj.get("agents") if isinstance(obj.get("agents"), list) else []
        if agents2 and owner_of:
            exclusive = _platform_media_canonical_names()
            kept_agents: List[Any] = []
            folded: List[Dict[str, str]] = []
            for a in agents2:
                if not isinstance(a, dict):
                    kept_agents.append(a)
                    continue
                aname = str(a.get("name") or a.get("id") or "")
                role = str(a.get("role") or "").lower()
                skills = [str(x) for x in (a.get("skills") or []) if str(x)]
                if not aname or not skills:
                    kept_agents.append(a)
                    continue
                # 编排 / 问答等非媒体 Worker 永不折叠
                if role in ("orchestrator", "coordinator") or "orchestrator" in aname:
                    kept_agents.append(a)
                    continue
                if "qa" in aname or aname.endswith("_qa") or "问答" in str(
                    a.get("display_name") or ""
                ):
                    kept_agents.append(a)
                    continue
                if any(
                    sk.endswith("_qa")
                    or "qa" in sk
                    or sk
                    in (
                        "result_grounded_qa",
                        "citation_binding",
                        "knowledge_retrieve",
                        "video_qa",
                    )
                    for sk in skills
                ):
                    kept_agents.append(a)
                    continue
                # aggregator / report 角色若还挂非 exclusive skill，保留
                if role in ("aggregator",) and not all(sk in exclusive for sk in skills):
                    kept_agents.append(a)
                    continue
                # 若全部 exclusive skills 已被 routing 指给别人，且本人不是任何 routing owner → 折叠
                foreign = {
                    owner_of[sk]
                    for sk in skills
                    if sk in exclusive and sk in owner_of and owner_of[sk] != aname
                }
                if (
                    foreign
                    and aname not in set(owner_of.values())
                    and all(
                        (sk not in exclusive)
                        or (owner_of.get(sk) and owner_of.get(sk) != aname)
                        for sk in skills
                    )
                ):
                    into = sorted(foreign)[0]
                    folded.append({"dropped": aname, "into": into})
                    continue
                kept_agents.append(a)
            if folded:
                obj["agents"] = kept_agents
                meta["folded_duplicate_skill_agents"] = folded
        # P1：capability_bom 字段 + 边界规则软校验（产物对拍在 admit）
        _ensure_architecture_capability_bom(obj, meta)
        return json.dumps(obj, ensure_ascii=False, indent=2), meta

    if has_code:
        repaired = {
            "title": obj.get("title") or "untitled",
            "overview": str(obj.get("overview") or "")[:2000],
            "architecture_mode": "agent",
            "document_type": "architecture_design",
            "context": str(obj.get("overview") or "")[:1500],
            "goals": [],
            "non_goals": [],
            "design_decisions": [],
            "agents": [],
            "skill_routing": {},
            "data_flow": "user → agent → skill → reply",
            "error_handling": "clarify / degrade",
            "_sanitize": {
                "rejected_code_architecture": True,
                "message": "architecture_mode=agent: code-mode fields stripped",
            },
        }
        if isinstance(obj.get("harness_intent"), dict):
            repaired["harness_intent"] = obj["harness_intent"]
        try:
            from core.harness.meta.harness_placement import (
                apply_harness_intent_to_architecture,
            )

            apply_harness_intent_to_architecture(repaired, meta)
        except Exception as e:  # noqa: cleanup-best-effort
            logging.getLogger(__name__).debug(
                "harness_intent normalize skipped: %s", e, exc_info=True
            )
        meta["rejected_code_architecture"] = True
        meta["ok"] = False
        return json.dumps(repaired, ensure_ascii=False, indent=2), meta

    _orig_architecture_mode = str(obj.get("architecture_mode") or "").strip()
    obj.setdefault("architecture_mode", "agent")
    try:
        from core.harness.meta.harness_placement import (
            apply_harness_intent_to_architecture,
        )

        apply_harness_intent_to_architecture(
            obj,
            meta,
            original_architecture_mode=_orig_architecture_mode,
        )
    except Exception as e:  # noqa: cleanup-best-effort
        logging.getLogger(__name__).debug(
            "harness_intent normalize skipped: %s", e, exc_info=True
        )
    return json.dumps(obj, ensure_ascii=False, indent=2), meta


def _normalize_ui_bindings(man: Dict[str, Any]) -> bool:
    """Ensure ui_bindings values are skill_routing keys (not agent ids).

    If a value matches an agent name, remap to the first of that agent's skills
    that appears in skill_routing. Returns True if mutated.
    """
    routing = man.get("skill_routing") if isinstance(man.get("skill_routing"), dict) else {}
    ub = man.get("ui_bindings")
    if not isinstance(ub, dict) or not routing:
        return False
    agents_by_name: Dict[str, Dict[str, Any]] = {}
    for a in man.get("agents") or []:
        if isinstance(a, dict) and a.get("name"):
            agents_by_name[str(a["name"])] = a
    changed = False
    fixed: Dict[str, str] = {}
    for comp, val in list(ub.items()):
        skill = str(val or "").strip()
        if not skill:
            continue
        if skill in routing:
            fixed[str(comp)] = skill
            continue
        agent = agents_by_name.get(skill)
        if agent:
            candidates = [
                str(sk).strip()
                for sk in (agent.get("skills") or agent.get("required_skills") or [])
                if str(sk).strip() in routing
            ]
            used = set(fixed.values())
            # Prefer report-like skills when binding result_dashboard
            if str(comp) == "result_dashboard":
                ranked = sorted(
                    candidates,
                    key=lambda c: (0 if _is_report_like_skill(c) else 1, candidates.index(c)),
                )
                pick = next((c for c in ranked if c not in used), None) or (
                    ranked[0] if ranked else ""
                )
            else:
                pick = next((c for c in reversed(candidates) if c not in used), None) or (
                    candidates[-1] if candidates else ""
                )
            if pick:
                fixed[str(comp)] = pick
                changed = True
            continue
        changed = True  # drop invalid
    if dict(ub) != fixed:
        man["ui_bindings"] = fixed
        return True
    return False


def ensure_manifest_ui_binding_pair(
    raw: str,
    *,
    pair: Optional[Sequence[str]] = None,
) -> Tuple[str, Dict[str, Any]]:
    """If quality_gate declares a component pair and one binding exists, fill the other.

    Args:
        raw: raw 参数。
        pair: pair 参数。
    """
    meta: Dict[str, Any] = {"patched_ui_bindings": False, "normalized_ui_bindings": False}
    text = strip_reasoning_preamble(raw)
    comps = [str(c).strip() for c in (pair or ()) if str(c).strip()]
    # Allow normalize-only when pair incomplete
    if len(comps) != 2:
        comps = []
    primary = comps[0] if comps else ""
    secondary = comps[1] if comps else ""

    parts = re.split(r"(?m)^(#{2,4}\s*FILE:\s*[^\n]+)\n", text)
    if len(parts) == 1:
        return text, meta

    buf: List[str] = [parts[0]]
    i = 1
    patched = False
    normalized = False
    while i < len(parts):
        header = parts[i]
        body = parts[i + 1] if i + 1 < len(parts) else ""
        i += 2
        if "agent_manifest.json" not in header:
            buf.append(header + "\n" + body)
            continue
        body_clean = body.strip()
        fence = False
        rest = ""
        if body_clean.startswith("```"):
            fence = True
            body_clean = re.sub(r"^```(?:json)?\s*", "", body_clean)
            body_clean = re.sub(r"\s*```\s*$", "", body_clean)
        try:
            man = json.loads(body_clean)
        except json.JSONDecodeError:
            start, end = body_clean.find("{"), body_clean.rfind("}")
            if 0 <= start < end:
                try:
                    man = json.loads(body_clean[start : end + 1])
                    rest = body_clean[end + 1 :]
                except json.JSONDecodeError:
                    buf.append(header + "\n" + body)
                    continue
            else:
                buf.append(header + "\n" + body)
                continue
        if not isinstance(man, dict):
            buf.append(header + "\n" + body)
            continue
        if _normalize_ui_bindings(man):
            normalized = True
        ub = man.get("ui_bindings")
        if not isinstance(ub, dict):
            ub = {}
        if primary and secondary:
            left = ub.get(primary)
            right = ub.get(secondary)
            if left and not right:
                ub[secondary] = left
                patched = True
            elif right and not left:
                ub[primary] = right
                patched = True
            if patched:
                man["ui_bindings"] = ub
        dumped = json.dumps(man, ensure_ascii=False, indent=2)
        if fence:
            dumped = "```json\n" + dumped + "\n```"
        buf.append(header + "\n" + dumped + "\n" + (rest or ""))
    meta["patched_ui_bindings"] = patched
    meta["normalized_ui_bindings"] = normalized
    return "".join(buf), meta


def ensure_manifest_dual_ui_bindings(
    raw: str, *, prd_src: Any = None, pair: Optional[Sequence[str]] = None  # noqa: ARG001
) -> Tuple[str, Dict[str, Any]]:
    """Legacy name — completes file_upload/data_form pair when one side exists.

    Args:
        raw: raw 参数。
        prd_src: prd_src 参数。
        pair: pair 参数。
    """
    return ensure_manifest_ui_binding_pair(
        raw, pair=pair or ("file_upload", "data_form")
    )


_REPORT_SKILL_TOKENS = frozenset(
    {"report", "export", "summar", "dashboard", "aggregate", "presentation", "result"}
)
_DEFAULT_REPORT_SKILL = "report_json_export"


def _is_report_like_skill(name: str) -> bool:
    toks = set(re.findall(r"[a-z0-9]+", str(name or "").lower()))
    return bool(toks & _REPORT_SKILL_TOKENS)


def _pick_orchestrator_agent(man: Dict[str, Any]) -> str:
    agents = man.get("agents") if isinstance(man.get("agents"), list) else []
    for a in agents:
        if isinstance(a, dict) and str(a.get("role") or "").lower() == "orchestrator":
            return str(a.get("name") or "")
    for a in agents:
        if isinstance(a, dict) and a.get("name"):
            return str(a["name"])
    return "orchestrator"


def _report_skill_md(app_name: str, skill_name: str) -> str:
    path = f"~/.aiplat/apps/{app_name}/skills/{skill_name}/SKILL.md"
    body = f"""---
name: {skill_name}
description: Aggregate processor outputs into a unified report and export JSON for result_dashboard.
execution_type: prompt
version: 1.0.0
status: enabled
completion_criterion: |
  - Aggregator: build unified report from shared state; task may reach completed only after export succeeds
  - Output includes structured report fields and exportable JSON; degrade missing dimensions without failing whole task
triggers:
  - 查看报告
  - 导出报告
  - 分析结果汇总
effects:
  - type: write
    resources: [filesystem:~/.aiplat/apps/{app_name}/reports]
    idempotent: true
    rollback_available: false
input_schema:
  task_id:
    type: string
    required: true
    description: Task id from ingress
  analysis_results:
    type: object
    required: true
    description: Processor outputs keyed by dimension
output_schema:
  status:
    type: string
    required: true
    description: completed|failed
  report_json:
    type: object
    required: true
    description: Unified report payload for result_dashboard
  report_id:
    type: string
    required: true
    description: Report id for frontend fetch
---
# Report export

## 输入校验
- task_id 必填；analysis_results 须为对象（可含部分维度 unavailable）

## 核心处理
1. 聚合各 processor 维度结果，按时间轴对齐（若有时间字段）
2. 生成可导出 JSON 报告，写入受管 reports 目录
3. 返回 report_id + report_json；本 Skill 为 aggregator，成功后任务可标 completed

## 错误处理
- 全部维度缺失 → status=failed
- 部分维度缺失 → 报告中标注 unavailable，status=completed
"""
    return f"## FILE: {path}\n{body}\n"


# --- Platform catalog Skill contracts (handler SoT; LLM must not redefine) ---

_DOWNLOADER_OUT_KEYS = (
    "media_ref",
    "video_path",
    "segments",
    "duration_seconds",
    "duration_sec",
    "download_status",
)
_REPORT_OUT_KEYS = ("report", "report_json", "timeline", "report_path")
_DOWNLOADER_IMPORT_ONLY_HINTS = (
    "创建分析任务",
    "返回 task_id 与 PENDING",
    "status=PENDING",
    "不创建任务",
    "写入审计日志",
)
_DOWNLOADER_MUST_HINTS = ("下载", "分段", "media_ref", "segments", "duration")
_REPORT_PROGRESS_ONLY_HINTS = (
    "进度查询",
    "询问任务进度",
    "current_stage",
    "block_status",
    "处理到哪一步",
)
_REPORT_MUST_HINTS = ("结构化报告", "时间轴", "timeline", "report_path", "汇聚")


def _schema_has_any(body: str, keys: tuple) -> bool:
    b = body or ""
    for k in keys:
        if re.search(rf"(?m)^(?:\s{{2}}){k}:\s*$", b) or re.search(
            rf"(?m)^\s+-\s*name:\s*{k}\s*$", b
        ):
            return True
        # output_schema nested style: `  media_ref:` under output_schema
        if re.search(rf"(?ms)^output_schema:.*?^\s{{2}}{k}:", b):
            return True
    return False


def _schema_input_required(body: str, field: str) -> bool:
    """True when input_schema marks ``field`` as required: true."""
    b = body or ""
    # Block under input_schema until next top-level key
    m = re.search(r"(?ms)^input_schema:\n(.*?)(?=^[a-z_]+:|\Z)", b)
    block = m.group(1) if m else b
    fm = re.search(
        rf"(?ms)^\s{{2}}{re.escape(field)}:\n(.*?)(?=^\s{{2}}[a-z_]+:|\Z)",
        block,
    )
    if not fm:
        return False
    return bool(re.search(r"(?m)^\s{4}required:\s*true\s*$", fm.group(1)))


def _schema_output_required(body: str, field: str) -> bool:
    """True when output_schema marks ``field`` as required: true（不含同级字段）。

    Args:
        body: SKILL.md 正文。
        field: output_schema 下的字段名。
    """
    b = body or ""
    m = re.search(r"(?ms)^output_schema:\n(.*?)(?=^[a-z_]+:|\Z)", b)
    block = m.group(1) if m else b
    fm = re.search(
        rf"(?ms)^\s{{2}}{re.escape(field)}:\n(.*?)(?=^\s{{2}}[a-z_]+:|\Z)",
        block,
    )
    if not fm:
        return False
    return bool(re.search(r"(?m)^\s{4}required:\s*true\s*$", fm.group(1)))


def _downloader_contract_ok(body: str) -> bool:
    has_media = _schema_has_any(body, ("media_ref", "video_path", "file_path"))
    has_dur = _schema_has_any(body, ("duration_seconds", "duration_sec", "duration"))
    has_seg = _schema_has_any(body, ("segments",))
    has_status = _schema_has_any(body, ("download_status", "status"))
    # skill_routing / orchestrator SOP 依赖音轨与软字幕探测布尔
    has_probe = _schema_has_any(body, ("has_audio",)) and _schema_has_any(
        body, ("has_soft_subtitle", "has_subtitle", "has_subtitle_track")
    )
    text = body or ""
    import_only = sum(1 for h in _DOWNLOADER_IMPORT_ONLY_HINTS if h in text) >= 2
    must = sum(1 for h in _DOWNLOADER_MUST_HINTS if h.lower() in text.lower() or h in text)
    if import_only and must < 2:
        return False
    # Path0 handler auto-creates task_id — must not require it for ingress UI
    if _schema_input_required(body, "task_id"):
        return False
    return bool(has_media and has_dur and has_seg and has_status and has_probe)


def _report_contract_ok(body: str) -> bool:
    has_report = _schema_has_any(body, ("report", "report_json"))
    has_tl = _schema_has_any(body, ("timeline",))
    has_path = _schema_has_any(body, ("report_path",))
    text = body or ""
    progress_only = sum(1 for h in _REPORT_PROGRESS_ONLY_HINTS if h in text) >= 2
    must = sum(1 for h in _REPORT_MUST_HINTS if h.lower() in text.lower() or h in text)
    if progress_only and must < 2:
        return False
    # Handler can create/reuse task_id from media_ref
    if _schema_input_required(body, "task_id") and not _schema_has_any(
        body, ("media_ref", "video_path", "file_path")
    ):
        # task_id-only ingress is OK for poll; still require report outputs
        pass
    if _schema_input_required(body, "tenant_id"):
        return False
    # FR-008 / TQ-019：timeline 须声明且 required（空列表也算存在）。
    # 为什么：勿用「timeline 后任意 required:true」——会误吃同级 report_path 的 required。
    tl_required = _schema_output_required(body, "timeline")
    return bool(has_report and has_tl and has_path and tl_required)


def _frame_contract_ok(body: str) -> bool:
    if _schema_input_required(body, "task_id"):
        return False
    if _schema_input_required(body, "duration_seconds"):
        return False
    if _schema_input_required(body, "tenant_id"):
        return False
    # Must mention keyframes / captions outputs
    has_frames = _schema_has_any(
        body, ("keyframes", "keyframe_count", "captions", "descriptions")
    )
    # vision AGENT SOP 需要场景/高光/分段边界（handler 已同源输出）
    has_scene = _schema_has_any(body, ("scene_tags", "vision_tags", "labels"))
    has_hl = _schema_has_any(body, ("highlights", "highlight"))
    has_bounds = _schema_has_any(body, ("segment_boundaries", "segments"))
    # 测真断言读顶层 segment_tags/start（禁止仅嵌套在 vision 对象）
    has_seg_tags = _schema_has_any(body, ("segment_tags",))
    has_start = _schema_has_any(body, ("start",))
    return bool(
        has_frames and has_scene and has_hl and has_bounds and has_seg_tags and has_start
    )


def _speech_contract_ok(body: str) -> bool:
    if _schema_input_required(body, "task_id"):
        return False
    if _schema_input_required(body, "duration_seconds"):
        return False
    if _schema_input_required(body, "tenant_id"):
        return False
    has_asr = _schema_has_any(body, ("transcript", "transcript_text", "transcript_segments"))
    # ASR + 声学粗标签同属 speech_analyzer（禁止拆独立 acoustic skill）
    has_acoustic = _schema_has_any(
        body,
        (
            "acoustic_labels",
            "acoustic_tags",
            "language_estimate",
            "speaker_count_estimate",
            "emotion_tendency",
        ),
    )
    # 转写/声学双维度状态（无音轨时 transcript_reason≠speech_reason）
    has_dual = _schema_has_any(body, ("transcript_status",)) and _schema_has_any(
        body, ("speech_status",)
    )
    return bool(has_asr and has_acoustic and has_dual)


def _canonical_frame_analyzer_skill_md(app_name: str) -> str:
    return f"""---
name: frame_analyzer
description: >-
  按间隔抽关键帧并生成画面描述/标签、场景标签、高光与分段边界。平台 Path0 handler 执行真实 ffmpeg。
  task_id / duration_seconds / segments 均可选（handler 可自建 task_id、从媒体探测时长）。
  invent 名 video_vision / vision_* 由工厂 normalize 归一为本 Skill。
execution_type: prompt
version: 1.3.0
status: enabled
completion_criterion: |
  - 输出 keyframes（含 timestamp/description）与 keyframe_count
  - 输出 scene_tags / segment_tags / highlights / segment_boundaries（可空列表）
  - 顶层 start / highlight / vision_status（禁止仅嵌套在 vision 对象）
  - 无有效画面标签时降级空列表，不硬失败整单
triggers:
  - 抽帧
  - 画面分析
  - 关键帧
effects:
  - type: write
    resources: [filesystem:~/.aiplat/apps/{app_name}/tasks]
    idempotent: true
    rollback_available: false
input_schema:
  media_ref:
    type: string
    required: false
  video_path:
    type: string
    required: false
  task_id:
    type: string
    required: false
  duration_seconds:
    type: number
    required: false
    description: optional; handler probes media when absent
  interval_sec:
    type: number
    required: false
  segments:
    type: array
    required: false
    description: optional segment bounds for per-segment sampling
  tenant_id:
    type: string
    required: false
output_schema:
  task_id:
    type: string
    required: true
  keyframes:
    type: array
    required: true
  keyframe_count:
    type: number
    required: true
  captions:
    type: array
    required: false
  scene_tags:
    type: array
    required: true
    description: segments with start/end/labels
  segment_tags:
    type: array
    required: true
    description: alias of scene_tags; items with start/end/tags
  highlights:
    type: array
    required: true
    description: items with start/end/summary
  highlight:
    type: string
    required: true
    description: top-level highlight summary for contains asserts
  start:
    type: number
    required: true
    description: top-level start time (seconds)
  segment_boundaries:
    type: array
    required: true
  vision_status:
    type: string
    required: false
  vision_reason:
    type: string
    required: false
  status:
    type: string
    required: true
---
# 画面关键帧分析

## 输入校验
- 需要可解析的 media_ref / video_path（或已有 task 落盘视频）
- duration_seconds / task_id / tenant_id / segments 均为可选

## 核心处理
1. 按 interval_sec（默认 10s）或 segments 抽帧
2. 生成 description/caption 与 scene_tags / segment_tags
3. 输出 keyframes、highlights、segment_boundaries 与顶层 start/highlight

## 错误处理
- 无媒体 → failed 明确提示
- 空标签分段 → 空列表 + 标注，不中断流水线
"""


def _subtitle_contract_ok(body: str) -> bool:
    """Require media_ref (or video_path) ingress + subtitles / skip enum."""
    if _schema_input_required(body, "task_id"):
        return False
    if _schema_input_required(body, "tenant_id"):
        return False
    # 禁止仅声明 media_path 而无 media_ref/video_path（分发层隐性映射）
    has_ref = _schema_has_any(body, ("media_ref", "video_path"))
    has_subs = _schema_has_any(body, ("subtitles", "subtitle", "srt"))
    has_skip = _schema_has_any(body, ("skip_reason", "skipped_reason", "NO_SUBTITLE_TRACK"))
    return bool(has_ref and has_subs and has_skip)


def _canonical_subtitle_extractor_skill_md(app_name: str) -> str:
    return f"""---
name: subtitle_extractor
description: >-
  提取软字幕轨并规范化为 SRT/segments。平台 Path0 handler 执行。
  输入统一用 media_ref / video_path（media_path 为兼容别名）。
  无字幕轨时 skip_reason=NO_SUBTITLE_TRACK（兼写 NO_SOFT_SUBTITLE_TRACK）。
execution_type: prompt
version: 1.3.0
status: enabled
completion_criterion: |
  - 输出 subtitles（含 start_ms/end_ms/text）或空列表
  - 无字幕轨：status=skipped + skip_reason=NO_SUBTITLE_TRACK
triggers:
  - 字幕提取
  - 软字幕
  - SRT
effects:
  - type: write
    resources: [filesystem:~/.aiplat/apps/{app_name}/tasks]
    idempotent: true
    rollback_available: false
input_schema:
  media_ref:
    type: string
    required: false
  video_path:
    type: string
    required: false
  media_path:
    type: string
    required: false
    description: alias of media_ref / video_path
  task_id:
    type: string
    required: false
  tenant_id:
    type: string
    required: false
output_schema:
  task_id:
    type: string
    required: true
  status:
    type: string
    required: true
  subtitles:
    type: array
    required: true
  skip_reason:
    type: string
    required: false
    description: NO_SUBTITLE_TRACK when no soft subtitle track
  skipped_reason:
    type: string
    required: false
---
# 字幕提取

## 输入校验
- media_ref / video_path / media_path 任一可解析（handler coerce 统一）
- task_id / tenant_id 可选

## 核心处理
1. 探测软字幕轨；无轨 → skipped + NO_SUBTITLE_TRACK
2. 提取并规范化为 subtitles / srt

## 错误处理
- 无媒体 → failed
- 无字幕轨 → skipped（不阻断整单）
"""


def _canonical_speech_analyzer_skill_md(app_name: str) -> str:
    return f"""---
name: speech_analyzer
description: >-
  对音轨做 ASR 转写（transcript）与声学粗标签（语种/说话人/情绪/VAD）。
  平台 Path0 handler 执行；task_id / duration_seconds / tenant_id 可选。
  禁止再拆独立 acoustic_tagging Skill。
  无音轨时双写 transcript_status/speech_status=skipped（原因文案可不同）。
execution_type: prompt
version: 1.3.0
status: enabled
completion_criterion: |
  - 输出 transcript（可空）+ transcript_segments
  - 输出 acoustic_labels（language_estimate/speaker_count_estimate/emotion_tendency）
  - 输出 transcript_status / speech_status（completed|skipped|failed）
  - 无音轨时 SKIPPED/空转写；transcript_reason=无可用音轨；speech_reason=该视频无可用音轨
triggers:
  - 语音转写
  - ASR
  - 声学分析
effects:
  - type: write
    resources: [filesystem:~/.aiplat/apps/{app_name}/tasks]
    idempotent: true
    rollback_available: false
input_schema:
  media_ref:
    type: string
    required: false
  video_path:
    type: string
    required: false
  task_id:
    type: string
    required: false
  duration_seconds:
    type: number
    required: false
    description: optional bound for segment clamps; handler probes when absent
  has_audio:
    type: boolean
    required: false
  tenant_id:
    type: string
    required: false
output_schema:
  task_id:
    type: string
    required: true
  transcript:
    type: string
    required: true
  transcript_segments:
    type: array
    required: false
  vad_segments:
    type: array
    required: false
  acoustic_labels:
    type: object
    required: true
    description: language_estimate/speaker_count_estimate/emotion_tendency
  language_estimate:
    type: string
    required: false
  speaker_count_estimate:
    type: number
    required: false
  emotion_tendency:
    type: string
    required: false
  transcript_status:
    type: string
    required: true
    description: completed|skipped|failed
  transcript_reason:
    type: string
    required: false
  speech_status:
    type: string
    required: true
    description: completed|skipped|failed
  speech_reason:
    type: string
    required: false
  status:
    type: string
    required: true
---
# 语音转写与声学分析

## 输入校验
- 需要可解析媒体路径；duration_seconds/task_id/tenant_id 可选
- 分段时间戳若提供：start_sec>=0；若已知 duration 则 end_sec<=duration

## 核心处理
1. ASR → transcript / transcript_segments
2. VAD / 声学粗标签 → acoustic_labels（含 language_estimate 等）
3. 无音轨 → 空转写 + transcript_status/speech_status=skipped（双原因文案）

## 错误处理
- 无媒体 → failed
- 无音轨 → 降级继续
"""


def _canonical_video_downloader_skill_md(app_name: str) -> str:
    return f"""---
name: video_downloader
description: >-
  校验并下载/落盘本地或 URL 视频，探测时长，按 ≤10 分钟切分逻辑分段，输出 media_ref、
  segments、duration_seconds、download_status。含 SSRF/协议/大小校验。平台 Path0 handler 执行真实 ffmpeg/下载。
execution_type: prompt
version: 1.1.0
status: enabled
completion_criterion: |
  - 成功：返回 media_ref + duration_seconds + segments（≤600s）+ download_status
  - SSRF/非 http(s)/超大文件 → failed，不落盘
  - 无来源 → clarify，不创建空任务
triggers:
  - 上传视频
  - 下载视频
  - 导入视频链接
effects:
  - type: write
    resources: [filesystem:~/.aiplat/apps/{app_name}/tasks]
    idempotent: false
    rollback_available: true
input_schema:
  source_type:
    type: string
    required: false
    description: local|url|file|upload
  source_url:
    type: string
    required: false
    description: http(s) URL when source_type=url
  file_path:
    type: string
    required: false
    description: local/upload path
  file_ref:
    type: string
    required: false
    description: alias of file_path
  tenant_id:
    type: string
    required: false
    description: tenant isolation key
  task_id:
    type: string
    required: false
    description: optional existing task id
output_schema:
  task_id:
    type: string
    required: true
  media_ref:
    type: string
    required: true
    description: local path of downloaded/accepted video
  video_path:
    type: string
    required: true
  duration_seconds:
    type: number
    required: true
  segments:
    type: array
    required: true
    description: logical segments ≤10 minutes with start_sec/end_sec/media_ref
  download_status:
    type: string
    required: true
    description: completed|failed|skipped|clarify|pending
  has_audio:
    type: boolean
    required: true
    description: whether an audio track was probed
  has_soft_subtitle:
    type: boolean
    required: true
    description: whether a soft subtitle track was probed
  status:
    type: string
    required: true
---
# 视频下载与分段

## 输入校验
- URL 仅允许 http/https；拒绝 file://、内网 IP、未声明协议
- 本地文件扩展名白名单：mp4/avi/mkv/mov；超限拒绝
- 无 URL 且无本地文件 → clarify（提示补齐来源）

## 核心处理
1. SSRF/格式/大小校验，失败立即返回 download_status=failed
2. URL 下载或本地落盘到租户任务目录，得到 media_ref/video_path
3. probe 时长 → duration_seconds；探测 has_audio / has_soft_subtitle；按 ≤600s 生成 segments
4. 返回 download_status=completed|skipped（或 pending/clarify）

## 错误处理
- SSRF/协议非法 → failed + 明确错误消息
- 下载失败 → failed + 可重试提示
- 无音轨等不影响本 Skill（下游 SKIPPED_*）
"""


def _canonical_report_json_export_skill_md(app_name: str) -> str:
    return f"""---
name: report_json_export
description: >-
  汇聚转写/画面/字幕/语音结果，生成结构化报告与统一时间轴并导出 JSON（report_path）。
  成功后 task_status=completed。ProgressPoller 可重复调用（缓存命中返回同一报告）。
  禁止把本 Skill 写成「仅进度查询」——进度字段可附带，但主输出必须是报告与时间轴。
execution_type: prompt
version: 1.1.0
status: enabled
completion_criterion: |
  - 输出 report + timeline + report_path；成功后 task_status=completed
  - 缺失模态标注 skipped，不阻塞整单
  - 可被 progress_poller 与 result_dashboard 复用
triggers:
  - 生成报告
  - 导出结果
  - 查看分析结果
  - 任务进度
effects:
  - type: write
    resources: [filesystem:~/.aiplat/apps/{app_name}/reports]
    idempotent: true
    rollback_available: false
input_schema:
  task_id:
    type: string
    required: false
    description: optional; handler creates when absent
  media_ref:
    type: string
    required: false
  video_path:
    type: string
    required: false
  tenant_id:
    type: string
    required: false
  frame_result:
    type: object
    required: false
  speech_result:
    type: object
    required: false
  subtitle_result:
    type: object
    required: false
  skip_reasons:
    type: object
    required: false
    description: per-dimension skip reasons from orchestrator
  segments:
    type: array
    required: false
    description: optional segment bounds for timeline merge
output_schema:
  task_id:
    type: string
    required: true
  status:
    type: string
    required: true
  task_status:
    type: string
    required: true
    description: completed when export succeeds
  report:
    type: object
    required: true
  timeline:
    type: array
    required: true
  report_path:
    type: string
    required: true
  keyframes:
    type: array
    required: false
  transcript:
    type: string
    required: false
---
# 报告合成与导出

## 输入校验
- task_id / media_ref 至少其一可解析（handler 可自建 task_id）
- 各模态结果与 skip_reasons/segments 可选；全缺时返回空维度 + skip_reason，**不补跑分析**

## 核心处理
1. 汇聚已有 frame/speech/subtitle（禁止重新执行分析）
2. 生成统一 timeline 与结构化 report；缺失维度写入 skip_reasons
3. 落盘 report_path；task_status/status=completed（aggregator 唯一任务终态）
4. 重复调用可返回缓存（供 progress_poller）

## 错误处理
- 无 task_id → failed
- 部分模态缺失 → 报告内标注，仍 completed
"""


def ensure_platform_media_skill_contracts(raw: str) -> Tuple[str, Dict[str, Any]]:
    """Rewrite catalog SKILL.md bodies that violate platform handler contracts.

    Args:
        raw: raw 参数。
    """
    meta: Dict[str, Any] = {"ok": True, "rewritten": [], "unchanged": 0}
    text = _repair_glued_file_headers(strip_reasoning_preamble(raw))
    parts = re.split(r"(?m)^(#{2,4}\s*FILE:\s*[^\n]+)\n", text)
    if len(parts) == 1:
        return text, {**meta, "ok": False, "reason": "no_file_blocks"}

    # app_name from first skills path or manifest
    app_name = "app"
    m_app = re.search(r"apps/([^/]+)/", text)
    if m_app:
        app_name = m_app.group(1)

    out_parts: List[str] = [parts[0]]
    i = 1
    changed = False
    while i < len(parts):
        header = parts[i]
        body = parts[i + 1] if i + 1 < len(parts) else ""
        i += 2
        m_skill = re.search(r"skills/([^/]+)/SKILL\.md", header)
        if not m_skill:
            out_parts.append(header + "\n" + body)
            continue
        stem = m_skill.group(1)
        try:
            from core.apps.multimodal.media_skill_handlers import resolve_media_handler_name

            canon = resolve_media_handler_name(stem) or stem
        except Exception:
            canon = stem
        new_body = body
        if canon == "video_downloader" and not _downloader_contract_ok(body):
            new_body = _canonical_video_downloader_skill_md(app_name)
            if not new_body.endswith("\n"):
                new_body += "\n"
            meta["rewritten"].append("video_downloader")
            changed = True
            # ensure path stem is canonical
            header = re.sub(
                r"skills/[^/]+/SKILL\.md",
                "skills/video_downloader/SKILL.md",
                header,
            )
        elif canon == "report_json_export" and not _report_contract_ok(body):
            new_body = _canonical_report_json_export_skill_md(app_name)
            if not new_body.endswith("\n"):
                new_body += "\n"
            meta["rewritten"].append("report_json_export")
            changed = True
            header = re.sub(
                r"skills/[^/]+/SKILL\.md",
                "skills/report_json_export/SKILL.md",
                header,
            )
        elif canon == "frame_analyzer" and not _frame_contract_ok(body):
            new_body = _canonical_frame_analyzer_skill_md(app_name)
            if not new_body.endswith("\n"):
                new_body += "\n"
            meta["rewritten"].append("frame_analyzer")
            changed = True
            header = re.sub(
                r"skills/[^/]+/SKILL\.md",
                "skills/frame_analyzer/SKILL.md",
                header,
            )
        elif canon == "speech_analyzer" and not _speech_contract_ok(body):
            new_body = _canonical_speech_analyzer_skill_md(app_name)
            if not new_body.endswith("\n"):
                new_body += "\n"
            meta["rewritten"].append("speech_analyzer")
            changed = True
            header = re.sub(
                r"skills/[^/]+/SKILL\.md",
                "skills/speech_analyzer/SKILL.md",
                header,
            )
        elif canon == "subtitle_extractor" and not _subtitle_contract_ok(body):
            new_body = _canonical_subtitle_extractor_skill_md(app_name)
            if not new_body.endswith("\n"):
                new_body += "\n"
            meta["rewritten"].append("subtitle_extractor")
            changed = True
            header = re.sub(
                r"skills/[^/]+/SKILL\.md",
                "skills/subtitle_extractor/SKILL.md",
                header,
            )
        out_parts.append(header + "\n" + new_body)

    if not changed:
        meta["unchanged"] = 1
        return text, meta
    return "".join(out_parts), meta


# AGENT SOP 常用字段别名 → 平台 SKILL/handler 真名字段（交叉一致性修复）
_AGENT_FIELD_ALIASES: Dict[str, str] = {
    "acoustic_tags": "acoustic_labels",
    "has_subtitle": "has_soft_subtitle",
    "has_subtitle_track": "has_soft_subtitle",
    "has_audio_track": "has_audio",
}


def _split_file_blocks(raw: str) -> Tuple[str, List[Tuple[str, str]]]:
    """Split ``## FILE:`` payload into (prefix, [(header, body), ...]).

    Args:
        raw: 含 FILE 标记的原始产物文本。

    Returns:
        前缀与文件块列表。
    """
    text = _repair_glued_file_headers(strip_reasoning_preamble(raw))
    parts = re.split(r"(?m)^(#{2,4}\s*FILE:\s*[^\n]+)\n", text)
    if len(parts) == 1:
        return text, []
    blocks: List[Tuple[str, str]] = []
    i = 1
    while i < len(parts):
        header = parts[i]
        body = parts[i + 1] if i + 1 < len(parts) else ""
        blocks.append((header, body))
        i += 2
    return parts[0], blocks


def _skill_output_schema_keys(body: str) -> set:
    """Extract top-level output_schema field names from a SKILL.md body.

    Args:
        body: SKILL.md 全文。

    Returns:
        output_schema 顶层键集合。
    """
    m = re.search(r"(?ms)^output_schema:\n((?:[ \t]+.+\n)*)", body or "")
    if not m:
        return set()
    keys = set()
    for line in m.group(1).splitlines():
        km = re.match(r"^  ([A-Za-z_][\w]*)\s*:", line)
        if km:
            keys.add(km.group(1))
    return keys


# SOP 字段应由哪个平台 Skill 的 output_schema 提供（避免误绑到编排类 Skill）。
# 非「可绑存在性」catalog；owner 名须落在 HANDLERS canonical（见校验侧过滤）。
_FIELD_OWNER_SKILLS: Dict[str, Tuple[str, ...]] = {
    "has_audio": ("video_downloader",),
    "has_soft_subtitle": ("video_downloader",),
    "scene_tags": ("frame_analyzer",),
    "segment_tags": ("frame_analyzer",),
    "highlights": ("frame_analyzer",),
    "highlight": ("frame_analyzer",),
    "start": ("frame_analyzer",),
    "segment_boundaries": ("frame_analyzer",),
    "vision_status": ("frame_analyzer",),
    "acoustic_labels": ("speech_analyzer",),
    "acoustic_tags": ("speech_analyzer",),
    "language_estimate": ("speech_analyzer",),
    "speaker_count_estimate": ("speech_analyzer",),
    "emotion_tendency": ("speech_analyzer",),
    "transcript_status": ("speech_analyzer",),
    "speech_status": ("speech_analyzer",),
}


def _agent_required_skills(body: str) -> List[str]:
    """Parse required_skills list from AGENT.md frontmatter.

    Args:
        body: AGENT.md 全文。

    Returns:
        skill 名列表。
    """
    text = body or ""
    # 仅扫描首个 frontmatter 块，避免把正文列表或闭合 --- 误当成 skill
    fm = re.match(r"(?s)^---\n(.*?)\n---\s*\n", text)
    scope = fm.group(1) if fm else text
    # 禁止 DOTALL：`.+` 否则会吞掉 required_tools / scoring_dimensions。
    # 末项可能无尾部换行（紧贴 frontmatter 闭合 ---）。
    m = re.search(
        r"(?m)^required_skills:\n((?:[ \t]*-[ \t]*[^\n]+\n)*(?:[ \t]*-[ \t]*[^\n]+)?)",
        scope,
    )
    if not m:
        return []
    out: List[str] = []
    for x in re.findall(r"(?m)^[ \t]*-[ \t]*[`'\"]?([^\s`'\"]+)", m.group(1)):
        sk = x.strip().strip("`'")
        if not sk or sk in ("-", "--", "---") or sk.startswith("#"):
            continue
        if sk.endswith(":") or sk in _platform_tool_names():
            continue
        out.append(sk)
    return out


def _infer_agent_app_root(
    blocks: List[Tuple[str, str]], man: Optional[Dict[str, Any]]
) -> str:
    """从 FILE 头或 manifest.app_name 推断 ``~/.aiplat/apps/<app>`` 根。

    Args:
        blocks: ``## FILE`` 块列表。
        man: 已解析的 agent_manifest（可空）。
    """
    for header, _body in blocks:
        m = re.search(
            r"(~/?\.aiplat/apps/[^/\s]+|/apps/[^/\s]+)",
            header.replace("\\", "/"),
        )
        if m:
            root = m.group(1).rstrip("/")
            if root.startswith("/apps/"):
                root = "~/.aiplat" + root
            elif root.startswith(".aiplat/"):
                root = "~/" + root
            return root
    app = ""
    if isinstance(man, dict):
        app = str(man.get("app_name") or man.get("name") or "").strip()
    if app:
        return f"~/.aiplat/apps/{app}"
    return "~/.aiplat/apps/app"


def _load_factory_sanitize_skill_body(stem: str) -> Optional[str]:
    """读 ``factory_sanitize/<stem>.SKILL.md`` 种子正文（无则 None）。

    Args:
        stem: skill 目录名 / routing 键。
    """
    name = str(stem or "").strip()
    if not name or "/" in name or ".." in name:
        return None
    try:
        from core.harness.team.factory_seeds import resolve_factory_sanitize_file
    except Exception:
        return None
    path = resolve_factory_sanitize_file(f"{name}.SKILL.md")
    if path is None:
        return None
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return None
    return text if text.strip() else None


def ensure_agent_app_cross_artifact_consistency(raw: str) -> Tuple[str, Dict[str, Any]]:
    """Repair/validate AGENT.md ↔ SKILL schema ↔ manifest after media contracts.

    Auto-repairs:
      - orphan AGENT claiming a skill already owned by another agent (fold refs)
      - field aliases (acoustic_tags → acoustic_labels 等)
      - dual ``completed`` writer claims (orchestrator defers to aggregator/report)
      - AGENT names missing from manifest when they own unique skills (add entry)
      - ``skill_routing`` / ``required_skills`` 缺 SKILL.md 时，若有
        ``factory_sanitize/<name>.SKILL.md`` 种子则注入 FILE（媒体 Path0 目录）

    Remaining mismatches go to ``meta["blocking"]`` (caller may fail the stage).
    ``skill_routing`` / AGENT ``required_skills`` 每个键必须有 ``skills/<name>/SKILL.md``
    FILE；禁止仅靠空 catalog 占位放行。

    Args:
        raw: agent_app 多 FILE 产物文本。

    Returns:
        (修复后文本, meta)。
    """
    meta: Dict[str, Any] = {
        "ok": True,
        "folded_agents": [],
        "field_aliases": [],
        "completed_writer_fixed": False,
        "manifest_agents_added": [],
        "skills_catalog_filled": False,
        "skills_injected_from_sanitize": [],
        "blocking": [],
    }
    prefix, blocks = _split_file_blocks(raw)
    if not blocks:
        return raw, {**meta, "ok": False, "reason": "no_file_blocks"}

    man: Optional[Dict[str, Any]] = None
    man_idx = -1
    man_fence = False
    agent_idxs: List[int] = []
    skill_by_stem: Dict[str, str] = {}

    for i, (header, body) in enumerate(blocks):
        if "agent_manifest.json" in header:
            man_idx = i
            body_clean = body.strip()
            man_fence = body_clean.startswith("```")
            obj, _ = _parse_json_obj_rest(body_clean)
            if isinstance(obj, dict):
                man = obj
        elif re.search(r"AGENT\.md", header, re.I):
            agent_idxs.append(i)
        else:
            m_skill = re.search(r"skills/([^/]+)/SKILL\.md", header)
            if m_skill:
                skill_by_stem[m_skill.group(1)] = body

    routing: Dict[str, str] = {}
    if isinstance(man, dict) and isinstance(man.get("skill_routing"), dict):
        routing = {str(k): str(v) for k, v in man["skill_routing"].items()}

    # Map AGENT name → (index, body)
    agents_fm: Dict[str, Tuple[int, str]] = {}
    for i in agent_idxs:
        body = blocks[i][1]
        nm = re.search(r"(?m)^name:\s+(\S+)", body)
        if nm:
            agents_fm[nm.group(1)] = (i, body)

    # Field alias repair inside AGENT SOP bodies（折叠前先对齐字段名）
    for aname, (idx, body) in list(agents_fm.items()):
        nb = body
        for old, new in _AGENT_FIELD_ALIASES.items():
            if old not in nb:
                continue
            nb2 = re.sub(rf"`{re.escape(old)}`", f"`{new}`", nb)
            nb2 = re.sub(rf"\b{re.escape(old)}\b", new, nb2)
            if nb2 != nb:
                meta["field_aliases"].append(
                    {"agent": aname, "from": old, "to": new}
                )
                nb = nb2
        if nb != body:
            agents_fm[aname] = (idx, nb)
            blocks[idx] = (blocks[idx][0], nb)

    # Fold agents whose required_skills are entirely owned by another agent
    drop_names: List[str] = []
    for aname, (idx, body) in list(agents_fm.items()):
        role_m = re.search(r"(?m)^role:\s+(\S+)", body)
        role = (role_m.group(1) if role_m else "").lower()
        # 编排 Agent 永不折叠（即使 required_skills 与 Worker 重叠）
        if role in ("orchestrator", "coordinator") or "orchestrator" in aname:
            continue
        req = _agent_required_skills(body)
        if not req:
            continue
        # 含问答类 Skill 的 Agent 不折叠
        if any(
            sk.endswith("_qa")
            or sk in ("result_grounded_qa", "citation_binding", "video_qa")
            for sk in req
        ):
            continue
        owners = {routing.get(sk) for sk in req if sk in routing}
        owners.discard(None)
        owners.discard("")
        owners.discard(aname)
        if owners and aname not in set(routing.values()):
            # Orphan AGENT: skills already routed elsewhere (e.g. audio vs speech)
            drop_names.append(aname)
            keep = sorted(owners)[0]
            meta["folded_agents"].append({"dropped": aname, "into": keep})
            # Rewrite references in remaining agent bodies
            for other, (oi, ob) in list(agents_fm.items()):
                if other == aname:
                    continue
                if aname in ob:
                    nb = ob.replace(aname, keep)
                    agents_fm[other] = (oi, nb)
                    blocks[oi] = (blocks[oi][0], nb)

    for aname in drop_names:
        idx, _ = agents_fm.pop(aname)
        blocks[idx] = ("", "")  # mark drop

    # completed writer: orchestrator must not claim sole task-level completed
    for aname, (idx, body) in list(agents_fm.items()):
        role_m = re.search(r"(?m)^role:\s+(\S+)", body)
        role = (role_m.group(1) if role_m else "").lower()
        if "orchestrator" not in aname and role != "orchestrator":
            continue
        if "唯一终态写入点" in body or (
            "唯一" in body and "completed" in body and "置 `completed`" in body
        ):
            nb = body.replace(
                "将任务状态置 `completed`（**唯一终态写入点**）",
                "确认 `report_agent` 已回传 RESULT；任务级 `completed` 仅由 aggregator/"
                "`report_json_export` 写入（编排侧只查询，不抢写终态）",
            )
            nb = re.sub(
                r"收到 `report_agent` 的 RESULT[^。\n]*置 `completed`[^。\n]*",
                "收到 `report_agent` 的 RESULT 后结束编排等待；终态以 report 写入为准",
                nb,
            )
            if nb != body:
                meta["completed_writer_fixed"] = True
                agents_fm[aname] = (idx, nb)
                blocks[idx] = (blocks[idx][0], nb)

    # Manifest: add AGENT names that own unique routed skills but missing from agents[]
    if isinstance(man, dict):
        agents_list = man.get("agents") if isinstance(man.get("agents"), list) else []
        man_names = {
            str(a.get("name") or a.get("id") or "")
            for a in agents_list
            if isinstance(a, dict)
        }
        for aname, (_idx, body) in agents_fm.items():
            if aname in man_names:
                continue
            req = _agent_required_skills(body)
            # Only add if at least one skill is routed to this agent (or unrouted)
            owns = [sk for sk in req if routing.get(sk) in (None, "", aname)]
            if not owns and req:
                # skills owned elsewhere — already folded or leftover; skip add
                continue
            disp = re.search(r"(?m)^display_name:\s*(.+)$", body)
            entry: Dict[str, Any] = {
                "name": aname,
                "display_name": (disp.group(1).strip() if disp else aname),
                "role": "worker",
                "skills": owns or req,
            }
            agents_list.append(entry)
            for sk in entry["skills"]:
                routing.setdefault(sk, aname)
            meta["manifest_agents_added"].append(aname)
            man_names.add(aname)
        man["agents"] = agents_list
        man["skill_routing"] = routing

    # 为什么：Agent 阶段常写 skill_routing/required_skills 却漏 SKILL.md FILE；
    # 对有 factory_sanitize 种子的平台媒体 skill 注入 FILE，避免 videosense 类假阻断。
    needed_stems: set = set(routing.keys())
    for _aname, (_idx, body) in agents_fm.items():
        needed_stems |= set(_agent_required_skills(body))
    missing_stems = sorted(sk for sk in needed_stems if sk and sk not in skill_by_stem)
    if missing_stems:
        app_root = _infer_agent_app_root(blocks, man)
        for sk in missing_stems:
            body = _load_factory_sanitize_skill_body(sk)
            if not body:
                continue
            header = f"## FILE: {app_root}/skills/{sk}/SKILL.md"
            blocks.append((header, body if body.endswith("\n") else body + "\n"))
            skill_by_stem[sk] = body
            meta["skills_injected_from_sanitize"].append(sk)

    if isinstance(man, dict):
        # skills 目录索引：由 SKILL.md 生成，供部署/运行时枚举（不可长期为 null）
        skills_cat = man.get("skills") if isinstance(man.get("skills"), dict) else {}
        if not skills_cat:
            skills_cat = {}
        for stem, sbody in skill_by_stem.items():
            if stem in skills_cat and isinstance(skills_cat.get(stem), dict):
                continue
            desc_m = re.search(
                r"(?ms)^description:\s*(?:>-?\s*)?(.*?)(?=\n[a-z_]+:|\n---|\Z)",
                sbody,
            )
            desc = ""
            if desc_m:
                desc = re.sub(r"\s+", " ", desc_m.group(1)).strip()[:240]
            et_m = re.search(r"(?m)^execution_type:\s*(\S+)", sbody)
            skills_cat[stem] = {
                "name": stem,
                "description": desc,
                "execution_type": (et_m.group(1) if et_m else "prompt"),
            }
            meta["skills_catalog_filled"] = True
        # skill_routing 键必须有 SKILL.md FILE；禁止空 catalog 占位放行
        for sk in list(routing.keys()):
            if sk not in skill_by_stem:
                meta["blocking"].append(
                    f"skill_routing key missing SKILL.md FILE: {sk}"
                )
        man["skills"] = skills_cat
        if not str(man.get("mode") or "").strip():
            man["mode"] = "multi_agent"
        if man_idx >= 0:
            dumped = json.dumps(man, ensure_ascii=False, indent=2)
            if man_fence:
                dumped = "```json\n" + dumped + "\n```\n"
            else:
                dumped = dumped + "\n"
            blocks[man_idx] = (blocks[man_idx][0], dumped)

    # Validate: AGENT required_skills 必须有 SKILL.md FILE（仅有 routing 不够）
    for aname, (_idx, body) in agents_fm.items():
        for sk in _agent_required_skills(body):
            if sk not in skill_by_stem:
                meta["blocking"].append(
                    f"agent:{aname} required_skill missing SKILL.md FILE: {sk}"
                )

    # Validate: known orchestration fields ⊆ owner Skill output_schema
    # （仅当本 Agent 持有该 owner Skill，或正文显式调用该 Skill）
    _canon_media = _platform_media_canonical_names()
    for aname, (_idx, body) in agents_fm.items():
        req = set(_agent_required_skills(body))
        fields = set(re.findall(r"`([a-z][a-z0-9_]{2,})`", body))
        for fld, owners in _FIELD_OWNER_SKILLS.items():
            if fld not in fields and fld not in body:
                continue
            # 别名已改写后仍可能残留旧键名检查
            check_fld = _AGENT_FIELD_ALIASES.get(fld, fld)
            for owner in owners:
                # P1-retire：owner 须是 HANDLERS canonical，否则不当第二套存在性
                if _canon_media and owner not in _canon_media:
                    continue
                if owner not in req and f"`{owner}`" not in body and owner not in body:
                    continue
                if owner not in skill_by_stem:
                    continue
                out_keys = _skill_output_schema_keys(skill_by_stem[owner])
                if not out_keys:
                    continue
                if check_fld in out_keys or fld in out_keys:
                    continue
                # acoustic_labels 对象已声明时，语种/说话人/情绪视为嵌套满足
                if check_fld in (
                    "language_estimate",
                    "speaker_count_estimate",
                    "emotion_tendency",
                    "acoustic_tags",
                ) and "acoustic_labels" in out_keys:
                    continue
                meta["blocking"].append(
                    f"agent:{aname} field `{fld}` not in {owner}.output_schema"
                )

    if meta["blocking"]:
        meta["ok"] = False

    out_parts: List[str] = [prefix]
    for header, body in blocks:
        if not header:
            continue
        out_parts.append(header + "\n" + body)
    return "".join(out_parts), meta


def _media_skill_canonical_target(name: str) -> Optional[str]:
    """Return canonical catalog name when ``name`` is an alias or inventable media skill."""
    n = str(name or "").strip()
    if not n:
        return None
    try:
        from core.apps.multimodal.media_skill_handlers import (
            resolve_media_handler_name,
            suggest_platform_media_skill,
        )
    except Exception:
        return None
    canon = resolve_media_handler_name(n)
    if canon and canon != n:
        return canon
    sug = suggest_platform_media_skill(n)
    return sug if sug and sug != n else None


def _apply_media_skill_remap_to_manifest(
    man: Dict[str, Any], remap: Dict[str, str]
) -> None:
    """In-place rewrite skill_routing / ui_bindings / agents[*].skills via remap."""
    routing = man.get("skill_routing")
    if isinstance(routing, dict):
        new_routing: Dict[str, Any] = {}
        for k, v in routing.items():
            nk = remap.get(str(k), str(k))
            if nk in new_routing and nk != str(k):
                continue
            new_routing[nk] = v
        man["skill_routing"] = new_routing
    ub = man.get("ui_bindings")
    if isinstance(ub, dict):
        for bk, bv in list(ub.items()):
            ub[bk] = remap.get(str(bv), str(bv))
    for a in man.get("agents") or []:
        if not isinstance(a, dict):
            continue
        skills = a.get("skills")
        if isinstance(skills, list):
            seen: set = set()
            new_skills: List[str] = []
            for sk in skills:
                ns = remap.get(str(sk), str(sk))
                if ns not in seen:
                    seen.add(ns)
                    new_skills.append(ns)
            a["skills"] = new_skills


def normalize_media_skill_names(raw: str) -> Tuple[str, Dict[str, Any]]:
    """Remap media skill aliases + invented names onto the platform catalog.

    Args:
        raw: raw 参数。
    """
    meta: Dict[str, Any] = {"ok": True, "remapped": {}, "unchanged": 0}
    text = _repair_glued_file_headers(strip_reasoning_preamble(raw))
    try:
        from core.apps.multimodal.media_skill_handlers import (  # noqa: F401 — catalog probe
            HANDLERS,
        )
    except Exception as exc:  # noqa: BLE001 — optional infra
        return text, {**meta, "ok": False, "reason": f"catalog_unavailable:{exc}"}

    parts = re.split(r"(?m)^(#{2,4}\s*FILE:\s*[^\n]+)\n", text)
    if len(parts) == 1:
        # Plain JSON agent_manifest (deploy / output without FILE wrappers)
        obj, _rest = _parse_json_obj_rest(text)
        if not isinstance(obj, dict):
            return text, {**meta, "ok": False, "reason": "no_file_blocks"}
        remap: Dict[str, str] = {}
        routing = obj.get("skill_routing") if isinstance(obj.get("skill_routing"), dict) else {}
        for k in list(routing.keys()):
            tgt = _media_skill_canonical_target(str(k))
            if tgt:
                remap[str(k)] = tgt
        ub = obj.get("ui_bindings") if isinstance(obj.get("ui_bindings"), dict) else {}
        for v in list(ub.values()):
            tgt = _media_skill_canonical_target(str(v))
            if tgt:
                remap[str(v)] = tgt
        for a in obj.get("agents") or []:
            if not isinstance(a, dict):
                continue
            for sk in list(a.get("skills") or []):
                tgt = _media_skill_canonical_target(str(sk))
                if tgt:
                    remap[str(sk)] = tgt
        if not remap:
            meta["unchanged"] = 1
            return text, meta
        _apply_media_skill_remap_to_manifest(obj, remap)
        meta["remapped"] = dict(remap)
        return json.dumps(obj, ensure_ascii=False, indent=2), meta

    remap = {}

    def _target(name: str) -> Optional[str]:
        return _media_skill_canonical_target(name)

    # First pass: discover remaps from skill_routing / FILE skill dirs
    i = 1
    man: Optional[Dict[str, Any]] = None
    man_header = ""
    man_fence = False
    man_rest = ""
    other_blocks: List[Tuple[str, str]] = []

    while i < len(parts):
        header = parts[i]
        body = parts[i + 1] if i + 1 < len(parts) else ""
        i += 2
        m_skill = re.search(r"skills/([^/]+)/SKILL\.md", header)
        if m_skill:
            old = m_skill.group(1)
            tgt = _target(old)
            if tgt:
                remap[old] = tgt
        if "agent_manifest.json" in header:
            man_header = header
            body_clean = body.strip()
            if body_clean.startswith("```"):
                man_fence = True
            obj, rest = _parse_json_obj_rest(body_clean)
            if isinstance(obj, dict):
                man = obj
                man_rest = rest or ""
                routing = man.get("skill_routing") if isinstance(man.get("skill_routing"), dict) else {}
                for k in list(routing.keys()):
                    tgt = _target(str(k))
                    if tgt:
                        remap[str(k)] = tgt
                ub = man.get("ui_bindings") if isinstance(man.get("ui_bindings"), dict) else {}
                for v in list(ub.values()):
                    tgt = _target(str(v))
                    if tgt:
                        remap[str(v)] = tgt
                for a in man.get("agents") or []:
                    if not isinstance(a, dict):
                        continue
                    for sk in list(a.get("skills") or []):
                        tgt = _target(str(sk))
                        if tgt:
                            remap[str(sk)] = tgt
            else:
                other_blocks.append((header, body))
        else:
            other_blocks.append((header, body))

    # AGENT.md: only rewrite invent names under required_skills: (not free-text / error codes)
    for _h, b in other_blocks:
        if "AGENT.md" not in _h:
            continue
        block = re.search(
            r"(?ms)^required_skills:\s*\n((?:[ \t]+-[ \t]+[^\n]+\n?)+)",
            b,
        )
        if not block:
            continue
        for m in re.finditer(r"(?m)^[ \t]+-[ \t]+([a-zA-Z0-9_\-]+)[ \t]*$", block.group(1)):
            sk = m.group(1)
            tgt = _target(sk)
            if tgt:
                remap[sk] = tgt

    if not remap:
        meta["unchanged"] = 1
        return text, meta

    meta["remapped"] = dict(remap)
    meta["dropped_invent_skill_files"] = []

    # Apply remaps to manifest
    if isinstance(man, dict):
        _apply_media_skill_remap_to_manifest(man, remap)

    out_parts: List[str] = [parts[0]]
    if man_header and isinstance(man, dict):
        dumped = json.dumps(man, ensure_ascii=False, indent=2)
        if man_fence:
            dumped = "```json\n" + dumped + "\n```"
        out_parts.append(man_header + "\n" + dumped + "\n" + (man_rest or ""))
    # 为什么：invent 路径改写到 canon 后可能留下两个 skills/<canon>/ 块；只保留一份
    skill_by_stem: Dict[str, Tuple[str, str]] = {}
    non_skill_blocks: List[Tuple[str, str]] = []
    for h, b in other_blocks:
        nh = h
        for old, new in remap.items():
            nh = nh.replace(f"skills/{old}/", f"skills/{new}/")
        nb = _rewrite_skill_refs_in_markdown(b, remap)
        m_sk = re.search(r"skills/([^/]+)/SKILL\.md", nh)
        if not m_sk:
            non_skill_blocks.append((nh, nb))
            continue
        stem = m_sk.group(1)
        nh = re.sub(
            r"skills/[^/]+/SKILL\.md",
            f"skills/{stem}/SKILL.md",
            nh,
        )
        prev = skill_by_stem.get(stem)
        if prev is None:
            skill_by_stem[stem] = (nh, nb)
        else:
            # Prefer richer body (contracts / longer SOP); invent stub usually shorter
            keep = nb if len(nb or "") >= len(prev[1] or "") else prev[1]
            skill_by_stem[stem] = (nh, keep)
            meta["dropped_invent_skill_files"].append(stem)
    for stem in sorted(skill_by_stem.keys()):
        nh, nb = skill_by_stem[stem]
        out_parts.append(nh + "\n" + nb)
    for nh, nb in non_skill_blocks:
        out_parts.append(nh + "\n" + nb)
    return "".join(out_parts), meta


def _rewrite_skill_refs_in_markdown(body: str, remap: Dict[str, str]) -> str:
    """Rewrite frontmatter name, YAML list items, and `skill` backticks via remap.

    Only applies keys already in ``remap`` (discovered from routing / FILE / required_skills).
    """
    nb = body or ""
    for old, new in remap.items():
        if not old or old == new:
            continue
        # Avoid rewriting ALL_CAPS error codes accidentally added to remap
        if old.isupper() and "_" in old:
            continue
        nb = re.sub(
            rf"(?m)^(name:\s*){re.escape(old)}\s*$",
            rf"\g<1>{new}",
            nb,
        )
        nb = re.sub(
            rf"(?m)^(\s+-\s+){re.escape(old)}\s*$",
            rf"\g<1>{new}",
            nb,
        )
        nb = re.sub(rf"`{re.escape(old)}`", f"`{new}`", nb)
    return _dedupe_required_skills_yaml(nb)


def _dedupe_required_skills_yaml(body: str) -> str:
    """Drop duplicate entries under ``required_skills:`` after invent→canonical remap."""

    def _repl(m: re.Match) -> str:
        seen: set = set()
        lines_out: List[str] = []
        for line in m.group(1).splitlines():
            mm = re.match(r"^([ \t]+-[ \t]+)([a-zA-Z0-9_\-]+)[ \t]*$", line)
            if mm:
                sk = mm.group(2)
                if sk in seen:
                    continue
                seen.add(sk)
            lines_out.append(line)
        block = "\n".join(lines_out)
        if block and not block.endswith("\n"):
            block += "\n"
        return "required_skills:\n" + block

    return re.sub(
        r"(?ms)^required_skills:\s*\n((?:[ \t]+-[ \t]+[^\n]+\n?)+)",
        _repl,
        body or "",
    )


_QA_BODY_HINTS = (
    "问答",
    "citation",
    "citations",
    "video_qa",
    "引用时间戳",
    "timestamp_cite",
    "多模态问答",
    "answer_with_cite",
)
_DOWNLOAD_BODY_HINTS = (
    "下载",
    "download",
    "ssrf",
    "video_url",
    "upload_file",
    "http/https",
    "仅支持 HTTP",
    "file_validate",
)


def _skill_frontmatter_name(body: str) -> Optional[str]:
    m = re.search(r"(?m)^name:\s*([^\s#]+)\s*$", body or "")
    return m.group(1).strip() if m else None


def _set_skill_frontmatter_name(body: str, name: str) -> str:
    if re.search(r"(?m)^name:\s*", body or ""):
        return re.sub(
            r"(?m)^(name:\s*)[^\s#]+\s*$",
            rf"\g<1>{name}",
            body,
            count=1,
        )
    # Insert after opening --- if present
    if (body or "").lstrip().startswith("---"):
        return re.sub(
            r"(?m)^(---\s*\n)",
            rf"\g<1>name: {name}\n",
            body,
            count=1,
        )
    return f"---\nname: {name}\n---\n{body}"


def _body_score(body: str, hints: tuple) -> int:
    b = (body or "").lower()
    raw = body or ""
    return sum(1 for h in hints if h.lower() in b or h in raw)


def _looks_like_mislabeled_video_qa(stem: str, body: str) -> bool:
    """True when FILE is under video_downloader but SOP is Q&A, not ingest."""
    if stem != "video_downloader":
        return False
    qa = _body_score(body, _QA_BODY_HINTS)
    dl = _body_score(body, _DOWNLOAD_BODY_HINTS)
    return qa >= 2 and qa > dl


_SPEECH_ASR_HINTS = (
    "转写",
    "asr",
    "transcript",
    "transcribe",
    "whisper",
    "语音识别",
)
_SPEECH_ACOUSTIC_HINTS = (
    "声学",
    "acoustic",
    "vad",
    "语种",
    "说话人",
    "情绪",
    "speaker",
    "emotion",
    "energy",
)


def _merge_skill_bodies(stem: str, body_a: str, body_b: str) -> str:
    """Prefer richer body; for speech_analyzer merge ASR + acoustic scopes."""
    if not body_a:
        return body_b
    if not body_b:
        return body_a
    if stem != "speech_analyzer":
        return body_a if len(body_a) >= len(body_b) else body_b

    def _has(body: str, hints: tuple) -> bool:
        return _body_score(body, hints) > 0

    a_asr, b_asr = _has(body_a, _SPEECH_ASR_HINTS), _has(body_b, _SPEECH_ASR_HINTS)
    a_ac, b_ac = _has(body_a, _SPEECH_ACOUSTIC_HINTS), _has(body_b, _SPEECH_ACOUSTIC_HINTS)
    # Complementary pair → keep ASR-leaning as base, append acoustic desc clause
    if (a_asr and b_ac and not a_ac) or (b_asr and a_ac and not b_ac):
        primary = body_a if a_asr else body_b
        secondary = body_b if a_asr else body_a
        if _has(primary, _SPEECH_ACOUSTIC_HINTS):
            return primary
        sec_desc = ""
        m = re.search(r"(?m)^description:\s*(.+)$", secondary)
        if m:
            sec_desc = m.group(1).strip()
        clause = "同时输出语种/说话人/情绪等声学标签。"
        if sec_desc and (
            "语种" in sec_desc
            or "声学" in sec_desc
            or "acoustic" in sec_desc.lower()
        ):
            clause = sec_desc
        if re.search(r"(?m)^description:\s*", primary):

            def _append_desc(m: re.Match) -> str:
                base = m.group(2).rstrip("。.;；")
                extra = clause.lstrip("；;")
                end = "" if extra.endswith(("。", ".", "；", ";")) else "。"
                return m.group(1) + base + "；" + extra + end

            return re.sub(
                r"(?m)^(description:\s*)(.+)$",
                _append_desc,
                primary,
                count=1,
            )
        return primary + "\n\n## Acoustic scope\n" + clause + "\n"
    # Same role or both dual → longer
    return body_a if len(body_a) >= len(body_b) else body_b


# 发明型 lifecycle Skill 丢弃名单（反模式 denylist，≠ 可绑 catalog / HANDLERS）
_INVENT_LIFECYCLE_SKILL_DROP = frozenset(
    {
        "task_lifecycle",
        "task_manager",
        "task_store",
        "task_status",
        "task_tracker",
        "audit_logger",
        "lifecycle_manager",
    }
)


def ensure_agent_app_skill_consistency(raw: str) -> Tuple[str, Dict[str, Any]]:
    """Triple consistency: skill_routing key ≡ skills/<stem>/ ≡ frontmatter name.

    Args:
        raw: raw 参数。
    """
    meta: Dict[str, Any] = {
        "ok": True,
        "renamed": {},
        "frontmatter_fixed": [],
        "deduped_stems": [],
        "routing_aligned": False,
        "merged_speech": False,
        "dropped_lifecycle_skills": [],
    }
    text = _repair_glued_file_headers(strip_reasoning_preamble(raw))
    parts = re.split(r"(?m)^(#{2,4}\s*FILE:\s*[^\n]+)\n", text)
    if len(parts) == 1:
        return text, {**meta, "ok": False, "reason": "no_file_blocks"}

    prefix = parts[0]
    man: Optional[Dict[str, Any]] = None
    man_header = ""
    man_fence = False
    man_rest = ""
    skill_blocks: List[Tuple[str, str, str]] = []  # header, body, stem
    other_blocks: List[Tuple[str, str]] = []
    remap: Dict[str, str] = {}
    qa_from_downloader = False

    i = 1
    while i < len(parts):
        header = parts[i]
        body = parts[i + 1] if i + 1 < len(parts) else ""
        i += 2
        m_skill = re.search(r"skills/([^/]+)/SKILL\.md", header)
        if m_skill:
            stem = m_skill.group(1)
            if stem in _INVENT_LIFECYCLE_SKILL_DROP:
                # Drop invented lifecycle skills — progress uses report_json_export;
                # task_id is created by video_downloader / media handlers.
                meta["dropped_lifecycle_skills"].append(stem)
                remap[stem] = "report_json_export"
                continue
            if _looks_like_mislabeled_video_qa(stem, body):
                # Path rename only — do NOT remap video_downloader globally yet
                # (a real ingest skill may still exist under the same stem).
                stem = "video_qa"
                header = re.sub(
                    r"skills/[^/]+/SKILL\.md",
                    "skills/video_qa/SKILL.md",
                    header,
                )
                body = _set_skill_frontmatter_name(body, "video_qa")
                meta["renamed"]["video_downloader→video_qa"] = True
                qa_from_downloader = True
            skill_blocks.append((header, body, stem))
            continue
        if "agent_manifest.json" in header:
            man_header = header
            body_clean = body.strip()
            if body_clean.startswith("```"):
                man_fence = True
            obj, rest = _parse_json_obj_rest(body_clean)
            if isinstance(obj, dict):
                man = obj
                man_rest = rest or ""
            else:
                other_blocks.append((header, body))
        else:
            other_blocks.append((header, body))

    # Align frontmatter name ↔ stem; collect by stem (dedupe / merge)
    by_stem: Dict[str, Tuple[str, str]] = {}
    name_owner: Dict[str, str] = {}
    for header, body, stem in skill_blocks:
        fm = _skill_frontmatter_name(body)
        if fm and fm != stem:
            # Prefer stem (path is SoT after media normalize); fix frontmatter
            body = _set_skill_frontmatter_name(body, stem)
            meta["frontmatter_fixed"].append({"stem": stem, "was": fm})
            fm = stem
        elif not fm:
            body = _set_skill_frontmatter_name(body, stem)
            meta["frontmatter_fixed"].append({"stem": stem, "was": None})
            fm = stem
        # Duplicate frontmatter name on a different stem → fold into first owner
        owner = name_owner.get(fm)
        if owner and owner != stem:
            remap[stem] = owner
            meta["deduped_stems"].append({"dropped": stem, "kept": owner, "name": fm})
            continue
        name_owner[fm] = stem
        prev = by_stem.get(stem)
        header = re.sub(
            r"skills/[^/]+/SKILL\.md",
            f"skills/{stem}/SKILL.md",
            header,
        )
        if prev is None:
            by_stem[stem] = (header, body)
        else:
            merged = _merge_skill_bodies(stem, prev[1], body)
            if stem == "speech_analyzer" and merged != prev[1] and merged != body:
                meta["merged_speech"] = True
            meta["deduped_stems"].append({"dropped_dup_path": stem})
            by_stem[stem] = (header, merged)

    # Only remap video_downloader→video_qa when no real downloader FILE remains
    if qa_from_downloader and "video_downloader" not in by_stem:
        remap["video_downloader"] = "video_qa"

    if isinstance(man, dict) and remap:
        _apply_media_skill_remap_to_manifest(man, remap)
        meta["routing_aligned"] = True

    # Align routing keys that still point at dropped stems / ensure keys ⊆ file stems ∪ prompt-only
    if isinstance(man, dict):
        routing = man.get("skill_routing")
        if isinstance(routing, dict):
            file_stems = set(by_stem.keys())
            new_routing: Dict[str, Any] = {}
            for k, v in routing.items():
                ks = str(k)
                if ks in remap:
                    ks = remap[ks]
                # Keep prompt-only and file stems; drop orphans that duplicate remapped
                if ks in new_routing and ks != str(k):
                    continue
                new_routing[ks] = v
            # Ensure every skill file has a routing entry (bind to first agent if missing)
            agents = man.get("agents") if isinstance(man.get("agents"), list) else []
            default_agent = None
            if agents and isinstance(agents[0], dict):
                default_agent = agents[0].get("name") or agents[0].get("id")
            for stem in file_stems:
                if stem not in new_routing and default_agent:
                    new_routing[stem] = default_agent
                    meta["routing_aligned"] = True
            # skill_routing is SoT for ownership — one skill → one agent
            owner_of = {str(k): str(v) for k, v in new_routing.items()}
            try:
                from core.apps.multimodal.media_skill_handlers import is_prompt_only_skill_name
            except Exception:  # noqa: BLE001

                def is_prompt_only_skill_name(_n: str) -> bool:  # type: ignore
                    return False

            for a in agents:
                if not isinstance(a, dict):
                    continue
                aname = str(a.get("name") or a.get("id") or "")
                skills = a.get("skills")
                if not isinstance(skills, list):
                    continue
                kept: List[str] = []
                seen: set = set()
                for sk in skills:
                    sks = str(sk)
                    # Drop invented names already remapped away / without FILE
                    if sks not in file_stems and not is_prompt_only_skill_name(sks):
                        if sks in remap:
                            sks = remap[sks]
                        else:
                            meta["routing_aligned"] = True
                            continue
                    owner = owner_of.get(sks)
                    if owner and aname and owner != aname:
                        meta["routing_aligned"] = True
                        continue
                    if sks not in seen:
                        seen.add(sks)
                        kept.append(sks)
                # Ensure owner agent lists every skill routed to it
                for sks, owner in owner_of.items():
                    if owner == aname and sks not in seen and (
                        sks in file_stems or is_prompt_only_skill_name(sks)
                    ):
                        kept.append(sks)
                        seen.add(sks)
                        meta["routing_aligned"] = True
                a["skills"] = kept
            # Drop worker agents left with zero skills (e.g. transcription after ownership fold)
            kept_agents: List[Any] = []
            dropped_agents: List[str] = []
            for a in agents:
                if not isinstance(a, dict):
                    kept_agents.append(a)
                    continue
                skills = a.get("skills")
                role = str(a.get("role") or "").lower()
                aname = str(a.get("name") or a.get("id") or "")
                if (
                    isinstance(skills, list)
                    and len(skills) == 0
                    and role in ("worker", "specialist", "")
                    and aname
                    and aname not in set(owner_of.values())
                ):
                    dropped_agents.append(aname)
                    meta["routing_aligned"] = True
                    continue
                kept_agents.append(a)
            if dropped_agents:
                meta["dropped_empty_agents"] = dropped_agents
                man["agents"] = kept_agents
                agents = kept_agents
            # progress_poller on ingest-only → report_json_export when present
            ub = man.get("ui_bindings")
            if isinstance(ub, dict) and "report_json_export" in file_stems:
                prog = str(ub.get("progress_poller") or "")
                if prog in (
                    "video_downloader",
                    "video_import",
                    "video_ingest",
                    "media_import",
                    "task_lifecycle",
                    "task_manager",
                    "task_store",
                    "task_tracker",
                ) or (
                    prog
                    and prog in file_stems
                    and prog
                    not in (
                        "report_json_export",
                        "frame_analyzer",
                        "speech_analyzer",
                        "subtitle_extractor",
                    )
                    and "download" in prog
                ):
                    ub["progress_poller"] = "report_json_export"
                    meta["routing_aligned"] = True
            # Ensure agents[*].skills include video_qa for its routing owner
            if qa_from_downloader and "video_qa" in file_stems:
                for a in agents:
                    if not isinstance(a, dict):
                        continue
                    skills = a.get("skills")
                    owner = owner_of.get("video_qa")
                    aname = str(a.get("name") or a.get("id") or "")
                    if (
                        isinstance(skills, list)
                        and owner == aname
                        and "video_qa" not in skills
                    ):
                        skills.append("video_qa")
                        meta["routing_aligned"] = True
            man["skill_routing"] = new_routing

    changed = bool(
        meta["renamed"]
        or meta["frontmatter_fixed"]
        or meta["deduped_stems"]
        or meta.get("merged_speech")
        or meta.get("dropped_lifecycle_skills")
        or remap
    )
    if not changed and not meta.get("routing_aligned"):
        meta["unchanged"] = 1
        return text, meta

    # Drop glued agent FILE bodies that were stuck after manifest (now in man_rest)
    # — if man_rest still contains ## FILE markers, peel them into other_blocks
    if man_rest and re.search(r"(?m)^#{2,4}\s*FILE:\s*", man_rest):
        rest_parts = re.split(r"(?m)^(#{2,4}\s*FILE:\s*[^\n]+)\n", man_rest)
        man_rest = rest_parts[0]
        j = 1
        while j < len(rest_parts):
            other_blocks.append(
                (rest_parts[j], rest_parts[j + 1] if j + 1 < len(rest_parts) else "")
            )
            j += 2

    out_parts: List[str] = [prefix]
    if man_header and isinstance(man, dict):
        dumped = json.dumps(man, ensure_ascii=False, indent=2)
        if man_fence:
            dumped = "```json\n" + dumped + "\n```"
        trailing = (man_rest or "").strip()
        out_parts.append(
            man_header + "\n" + dumped + ("\n" + trailing + "\n" if trailing else "\n")
        )
    for h, b in other_blocks:
        # Drop AGENT.md for agents removed as empty (nested or flat path)
        dropped = set(meta.get("dropped_empty_agents") or [])
        if dropped:
            m_ag = re.search(r"agents/([^/]+)/AGENT\.md", h)
            if m_ag and m_ag.group(1) in dropped:
                continue
            if re.search(r"(?i)AGENT\.md\s*$", h):
                nm = re.search(r"(?m)^name:\s+(\S+)", b or "")
                if nm and nm.group(1) in dropped:
                    continue
        out_parts.append(h + "\n" + b)
    for stem in sorted(by_stem.keys()):
        h, b = by_stem[stem]
        out_parts.append(h + "\n" + b)
    return "".join(out_parts), meta


def ensure_result_dashboard_skill(raw: str) -> Tuple[str, Dict[str, Any]]:
    """Ensure a report/export skill exists and ui_bindings.result_dashboard points to it.

    Args:
        raw: raw 参数。
    """
    meta: Dict[str, Any] = {"ok": True, "added_skill": False, "bound": False}
    text = strip_reasoning_preamble(raw)
    parts = re.split(r"(?m)^(#{2,4}\s*FILE:\s*[^\n]+)\n", text)
    if len(parts) == 1:
        return text, {**meta, "ok": False, "reason": "no_file_blocks"}

    buf: List[str] = [parts[0]]
    i = 1
    man: Optional[Dict[str, Any]] = None
    man_header = ""
    man_fence = False
    man_rest = ""
    other_blocks: List[Tuple[str, str]] = []
    existing_skill_files: set = set()

    while i < len(parts):
        header = parts[i]
        body = parts[i + 1] if i + 1 < len(parts) else ""
        i += 2
        if "agent_manifest.json" in header:
            man_header = header
            body_clean = body.strip()
            if body_clean.startswith("```"):
                man_fence = True
                body_clean = re.sub(r"^```(?:json)?\s*", "", body_clean)
                body_clean = re.sub(r"\s*```\s*$", "", body_clean)
            try:
                obj = json.loads(body_clean)
            except json.JSONDecodeError:
                start, end = body_clean.find("{"), body_clean.rfind("}")
                if 0 <= start < end:
                    try:
                        obj = json.loads(body_clean[start : end + 1])
                        man_rest = body_clean[end + 1 :]
                    except json.JSONDecodeError:
                        other_blocks.append((header, body))
                        continue
                else:
                    other_blocks.append((header, body))
                    continue
            if isinstance(obj, dict):
                man = obj
            else:
                other_blocks.append((header, body))
        else:
            m = re.search(r"skills/([^/]+)/SKILL\.md", header)
            if m:
                existing_skill_files.add(m.group(1))
            other_blocks.append((header, body))

    if not isinstance(man, dict):
        return text, {**meta, "ok": False, "reason": "no_manifest"}

    _normalize_ui_bindings(man)
    routing = man.setdefault("skill_routing", {})
    if not isinstance(routing, dict):
        routing = {}
        man["skill_routing"] = routing
    ub = man.setdefault("ui_bindings", {})
    if not isinstance(ub, dict):
        ub = {}
        man["ui_bindings"] = ub

    report_skills = [k for k in routing.keys() if _is_report_like_skill(str(k))]
    current = str(ub.get("result_dashboard") or "").strip()
    need_add = False
    skill_name = ""

    if current and current in routing and _is_report_like_skill(current):
        skill_name = current
        meta["bound"] = True
    elif report_skills:
        # Prefer unused report skill
        used = {str(v) for k, v in ub.items() if k != "result_dashboard"}
        skill_name = next((s for s in report_skills if s not in used), report_skills[-1])
        ub["result_dashboard"] = skill_name
        meta["bound"] = True
    else:
        skill_name = _DEFAULT_REPORT_SKILL
        need_add = True
        orch = _pick_orchestrator_agent(man)
        routing[skill_name] = orch
        # Attach to orchestrator agent skills list
        for a in man.get("agents") or []:
            if isinstance(a, dict) and str(a.get("name") or "") == orch:
                skills = a.get("skills")
                if not isinstance(skills, list):
                    skills = []
                    a["skills"] = skills
                if skill_name not in skills:
                    skills.append(skill_name)
                break
        ub["result_dashboard"] = skill_name
        meta["added_skill"] = True
        meta["bound"] = True

    app_name = str(man.get("app_name") or "app").strip() or "app"
    append_file = ""
    if need_add and skill_name not in existing_skill_files:
        append_file = _report_skill_md(app_name, skill_name)

    dumped = json.dumps(man, ensure_ascii=False, indent=2)
    if man_fence:
        dumped = "```json\n" + dumped + "\n```"
    buf.append(man_header + "\n" + dumped + "\n" + (man_rest or ""))
    for h, b in other_blocks:
        buf.append(h + "\n" + b)
    out = "".join(buf)
    if append_file:
        if not out.endswith("\n"):
            out += "\n"
        out += append_file
    return out, meta


def _pick_routed_media_skill(
    routing: Dict[str, str], *candidates: str
) -> str:
    """Prefer a skill present in routing that resolves to a platform media handler."""
    try:
        from core.apps.multimodal.media_skill_handlers import resolve_media_handler_name
    except Exception:
        resolve_media_handler_name = lambda n: None  # type: ignore

    keys = list(routing.keys()) if isinstance(routing, dict) else []
    for c in candidates:
        c = str(c or "").strip()
        if not c:
            continue
        if c in keys and resolve_media_handler_name(c):
            return c
    for c in candidates:
        c = str(c or "").strip()
        if not c:
            continue
        for k in keys:
            if resolve_media_handler_name(k) and resolve_media_handler_name(k) == resolve_media_handler_name(c):
                return k
        if resolve_media_handler_name(c):
            return c
    return str(candidates[0] if candidates else "")


def enrich_media_true_test_questions(
    questions: List[Dict[str, Any]],
    *,
    routing_src: Any = None,
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """Fill missing invoke/asserts for media true-test stubs (FR-AC / conversation).

    Args:
        questions: questions 参数。
        routing_src: routing_src 参数。
    """
    meta: Dict[str, Any] = {"enriched": 0, "skipped": 0}
    routing: Dict[str, str] = {}
    try:
        from core.harness.execution.app_page_skill_inject import extract_skill_routing

        routing = extract_skill_routing(routing_src) or {}
    except Exception:
        routing = {}
    if not routing and isinstance(routing_src, dict):
        nested = routing_src.get("skill_routing")
        if isinstance(nested, dict) and nested:
            routing = {str(k): str(v) for k, v in nested.items() if k}
        else:
            # Accept flat {skill: agent} maps (tests / callers)
            routing = {
                str(k): str(v)
                for k, v in routing_src.items()
                if k
                and k not in ("ui_bindings", "agents", "app_name")
                and isinstance(v, (str, int))
            }

    out: List[Dict[str, Any]] = []
    for q in questions or []:
        if not isinstance(q, dict):
            continue
        q2 = dict(q)
        inv = q2.get("invoke")
        if isinstance(inv, dict) and str(inv.get("skill") or "").strip():
            meta["skipped"] += 1
            out.append(q2)
            continue
        if q2.get("execution") in ("platform_check", "page_smoke") and q2.get("asserts"):
            meta["skipped"] += 1
            out.append(q2)
            continue

        blob = " ".join(
            str(q2.get(k) or "")
            for k in ("question", "min_expectation", "category", "id", "ac_ref")
        ).lower()

        # SSRF / scheme blocks
        if any(x in blob for x in ("内网", "file://", "ssrf", "192.168", "10.x", "169.254")):
            url = "http://192.168.1.10/video.mp4"
            if "file://" in blob:
                url = "file:///tmp/video.mp4"
            q2["execution"] = "platform_check"
            q2["asserts"] = [
                {
                    "type": "platform.ssrf_block",
                    "url": url,
                    "expect_blocked": True,
                }
            ]
            meta["enriched"] += 1
            out.append(q2)
            continue

        # Extension / size file rules
        if any(x in blob for x in (".exe", "扩展名", "白名单", "非视频", "非白名单")):
            q2["execution"] = "platform_check"
            q2["asserts"] = [
                {
                    "type": "platform.file_rules",
                    "file_name": "malware.exe",
                    "file_size": 1024,
                    "allowed_extensions": ["mp4", "avi", "mkv", "mov"],
                    "max_bytes": 524288000,
                    "expect_ok": False,
                }
            ]
            meta["enriched"] += 1
            out.append(q2)
            continue
        if any(x in blob for x in ("500mb", "500 mb", "大小上限", "超过", "file_too_large")):
            too_large = any(x in blob for x in ("超过", "501", "拒绝"))
            size = 525336576 if too_large else 524288000
            q2["execution"] = "platform_check"
            q2["asserts"] = [
                {
                    "type": "platform.file_rules",
                    "file_name": "clip.mp4",
                    "file_size": size,
                    "allowed_extensions": ["mp4", "avi", "mkv", "mov"],
                    "max_bytes": 524288000,
                    "expect_ok": not too_large,
                }
            ]
            meta["enriched"] += 1
            out.append(q2)
            continue

        # Page smoke — structural wizard I/O is mandatory for media frontends
        if any(x in blob for x in ("前端", "页面", "page_smoke", "stage 组件", "报告页", "向导")):
            q2["execution"] = "page_smoke"
            q2["invoke_skills"] = False
            q2["asserts"] = [
                {"type": "stage.component_ok"},
                {"type": "stage.skill_in_routing"},
                {"type": "stage.wizard_io_ok"},
            ]
            meta["enriched"] += 1
            out.append(q2)
            continue

        skill = ""
        params: Dict[str, Any] = {"task_id": str(q2.get("id") or "t-media")}
        asserts: List[Dict[str, Any]] = []

        # Report / timeline alignment before modality keywords (subtitle/speech appear in report text)
        if any(
            x in blob
            for x in ("汇总", "统一报告", "导出", "时间轴对齐", "时间轴同步", "json 格式", "export")
        ) or ("报告" in blob and "画面分析报告" not in blob):
            skill = _pick_routed_media_skill(
                routing, "report_assembly", "report_json_export", "report_aggregator"
            )
            params["video_path"] = "/tmp/videosense/sample.mp4"
            if any(x in blob for x in ("缺失", "占位", "无字幕")) and "字幕/" not in blob:
                asserts = [{"type": "result.contains", "text": "未检测到字幕轨道"}]
            else:
                asserts = [
                    {"type": "result.contains", "text": "timeline"},
                    {"type": "result.contains", "text": "json"},
                ]
        elif any(x in blob for x in ("字幕", "srt", "subtitle")):
            skill = _pick_routed_media_skill(
                routing, "subtitle_extractor", "subtitle_extract", "subtitle_track_extraction"
            )
            no_sub = any(x in blob for x in ("无字幕", "未检测", "缺失"))
            params["video_path"] = (
                "/tmp/videosense/no_subtitle.mp4" if no_sub else "/tmp/videosense/with_subtitle.mp4"
            )
            asserts = (
                [{"type": "result.contains", "text": "未检测到字幕轨道"}]
                if no_sub
                else [
                    {"type": "result.contains", "text": "srt"},
                    {"type": "result.contains", "text": "timeline"},
                ]
            )
        elif any(x in blob for x in ("语音", "vad", "音节", "说话人", "语种", "speech", "audio")):
            skill = _pick_routed_media_skill(
                routing, "speech_analyzer", "speech_acoustic_analysis", "audio_feature_analysis"
            )
            no_audio = any(x in blob for x in ("无语音", "未检测", "缺失", "无音频"))
            params["video_path"] = (
                "/tmp/videosense/no_audio.mp4" if no_audio else "/tmp/videosense/sample.mp4"
            )
            if no_audio:
                asserts = [{"type": "result.contains", "text": "未检测到语音轨道"}]
            elif "音节" in blob or "字/分钟" in blob or "wpm" in blob:
                asserts = [
                    {"type": "result.contains", "text": "syllable_density"},
                    {"type": "result.must_not_contain", "text": "字/分钟"},
                ]
            else:
                asserts = [
                    {"type": "result.contains", "text": "language"},
                    {"type": "result.contains", "text": "speaker_count"},
                    {"type": "result.contains", "text": "emotion"},
                    {"type": "result.contains", "text": "vad"},
                ]
        elif any(x in blob for x in ("关键帧", "画面", "场景切换", "keyframe", "frame")):
            skill = _pick_routed_media_skill(
                routing, "frame_analyzer", "keyframe_extraction", "visual_scene_analysis"
            )
            params["video_path"] = "/tmp/videos/t-v-002_100s.mp4"
            if "10 秒" in blob or "每 10" in blob or "密度" in blob:
                asserts = [
                    {
                        "type": "result.field_equals",
                        "field": "keyframe_density_ok",
                        "value": True,
                    }
                ]
            elif any(x in blob for x in ("损坏", "corrupt", "失败原因", "error")):
                params["video_path"] = "/media/corrupt.mp4"
                asserts = [{"type": "result.contains", "text": "error"}]
            else:
                asserts = [
                    {"type": "result.contains", "text": "keyframes"},
                    {"type": "result.contains", "text": "scene_changes"},
                ]
        elif any(x in blob for x in ("上传", "本地文件", "upload", "task_id")):
            skill = _pick_routed_media_skill(
                routing, "video_ingest", "video_download", "video_downloader"
            )
            params.update(
                {
                    "source_type": "upload",
                    "upload_file_path": "/tmp/uploads/user_video.mp4",
                }
            )
            asserts = [
                {"type": "result.contains", "text": "video_path"},
                {"type": "result.contains", "text": "task_id"},
            ]
        elif any(x in blob for x in ("http", "https", "直链", "下载", "url", "ingest")):
            skill = _pick_routed_media_skill(
                routing, "video_ingest", "video_download", "video_downloader"
            )
            params.update(
                {
                    "source_type": "url",
                    "source_url": "https://example.com/video.mp4",
                }
            )
            asserts = [
                {"type": "result.contains", "text": "video_path"},
                {"type": "result.contains", "text": "metadata"},
            ]

        if skill:
            q2["execution"] = "skill_invoke"
            q2["target_skill"] = skill
            q2["invoke"] = {"skill": skill, "params": params}
            q2["asserts"] = asserts
            meta["enriched"] += 1
        else:
            meta["skipped"] += 1
        out.append(q2)

    # Always ensure one structural page_smoke case when wizard-shaped UI exists
    # (media or any domain — driven by stage graph / ui_bindings, not product names)
    qs2, wmeta = ensure_wizard_io_true_test_case(
        out,
        routing_src=routing_src,
        frontend_pages_src=None,
    )
    if wmeta.get("injected_wizard_io"):
        meta["injected_wizard_io"] = True
        meta["enriched"] = int(meta.get("enriched") or 0) + 1
        out = qs2

    return out, meta


_INGEST_HINTS_FOR_ENRICH = (
    "download",
    "upload",
    "ingest",
    "frame",
    "subtitle",
    "speech",
    "report",
    "video",
    "media",
)


def _page_needs_wizard_io(page: Optional[Dict[str, Any]]) -> bool:
    if not isinstance(page, dict):
        return False
    comps = {
        str(s.get("component") or "")
        for s in (page.get("stages") or [])
        if isinstance(s, dict)
    }
    return "progress_poller" in comps or (
        "file_upload" in comps and "result_dashboard" in comps
    )


def _bindings_need_wizard_io(bindings: Dict[str, str]) -> bool:
    if not bindings:
        return False
    if "progress_poller" in bindings:
        return True
    return "file_upload" in bindings and "result_dashboard" in bindings


def ensure_wizard_io_true_test_case(
    questions: List[Dict[str, Any]],
    *,
    routing_src: Any = None,
    frontend_pages_src: Any = None,
    ui_bindings: Optional[Dict[str, str]] = None,
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """Inject structural ``page_smoke`` + ``stage.wizard_io_ok`` for any wizard app.

    Args:
        questions: questions 参数。
        routing_src: routing_src 参数。
        frontend_pages_src: frontend_pages_src 参数。
        ui_bindings: ui_bindings 参数。
    """
    meta: Dict[str, Any] = {"injected_wizard_io": False, "ok": True}
    out = [q for q in (questions or []) if isinstance(q, dict)]

    has_wizard_smoke = any(
        q.get("execution") == "page_smoke"
        and any(
            isinstance(a, dict) and str(a.get("type") or "") == "stage.wizard_io_ok"
            for a in (q.get("asserts") or [])
        )
        for q in out
    )
    if has_wizard_smoke:
        return out, meta

    bindings = dict(ui_bindings or {})
    if not bindings:
        try:
            from core.harness.execution.app_page_skill_inject import extract_ui_bindings

            bindings = extract_ui_bindings(routing_src) or {}
        except Exception:
            bindings = {}

    page = None
    if frontend_pages_src is not None:
        try:
            from core.harness.execution.app_page_skill_inject import parse_app_page_payload

            if isinstance(frontend_pages_src, dict) and frontend_pages_src.get("stages"):
                page = frontend_pages_src
            else:
                raw = frontend_pages_src
                if isinstance(raw, dict):
                    raw = raw.get("raw_output") or json.dumps(raw, ensure_ascii=False)
                page, _ = parse_app_page_payload(str(raw or ""))
        except Exception:
            page = None

    needs = _page_needs_wizard_io(page) or _bindings_need_wizard_io(bindings)
    if not needs:
        # Fallback: media routing still implies upload→analyze→report wizard
        try:
            from core.harness.execution.app_page_skill_inject import extract_skill_routing
            from core.apps.multimodal.media_skill_handlers import resolve_media_handler_name

            routing = extract_skill_routing(routing_src) or {}
            if not routing and isinstance(routing_src, dict):
                nested = routing_src.get("skill_routing")
                routing = dict(nested) if isinstance(nested, dict) else {
                    str(k): str(v)
                    for k, v in routing_src.items()
                    if k and k not in ("ui_bindings", "agents", "app_name")
                }
            needs = any(resolve_media_handler_name(k) for k in routing.keys())
        except Exception:
            needs = False

    if not needs:
        return out, meta

    out.append(
        {
            "id": "TQ-PAGE-WIZARD-IO",
            "execution": "page_smoke",
            "invoke_skills": False,
            "check_wizard_io": True,
            "category": "boundary",
            "question": "Wizard stage I/O: progress/results inputs and progress skill ≠ ingest",
            "min_expectation": "progress has task_id+path; progress skill is analysis/report when available",
            "asserts": [
                {"type": "stage.component_ok"},
                {"type": "stage.skill_in_routing"},
                {"type": "stage.wizard_io_ok"},
                {"type": "stage.result_sections_ok"},
            ],
        }
    )
    meta["injected_wizard_io"] = True
    return out, meta


def _questions_from_structured_requirements(
    req_src: Any, routing_src: Any = None
) -> List[Dict[str, Any]]:
    doc: Dict[str, Any] = {}
    if isinstance(req_src, dict):
        doc = req_src
        if not doc.get("functional_requirements") and doc.get("raw_output"):
            try:
                from core.harness.execution.prd_markdown import parse_prd_markdown

                doc = parse_prd_markdown(str(doc.get("raw_output")))
            except Exception:  # noqa: cleanup-best-effort
                pass
    routing: Dict[str, str] = {}
    try:
        from core.harness.execution.app_page_skill_inject import extract_skill_routing

        routing = extract_skill_routing(routing_src) or {}
    except Exception:
        routing = {}
    skill_keys = list(routing.keys())
    qs: List[Dict[str, Any]] = []
    for fr in doc.get("functional_requirements") or []:
        if not isinstance(fr, dict):
            continue
        fr_id = str(fr.get("id") or "FR")
        name = str(fr.get("name") or fr_id)
        acs = fr.get("acceptance_criteria") or [f"{name} happy path"]
        target = ""
        fr_tok = set(re.findall(r"[a-z0-9]+", (name + " " + fr_id).lower()))
        best = 0
        for sk in skill_keys:
            ov = len(fr_tok & set(re.findall(r"[a-z0-9]+", sk.lower())))
            if ov > best:
                best = ov
                target = sk
        for i, ac in enumerate(acs[:3], 1):
            cat = "happy_path" if i == 1 else ("boundary" if i == 2 else "exception")
            qs.append(
                {
                    "id": f"{fr_id}-AC{i}",
                    "ac_ref": fr_id,
                    "category": cat,
                    "question": f"Verify [{name}]: {ac}",
                    "min_expectation": str(ac),
                    "target_skill": target,
                }
            )
    return qs


def _normalize_true_test_category(raw: Any) -> str:
    s = str(raw or "").strip().lower()
    mapping = {
        "happy_path": "happy_path",
        "happy": "happy_path",
        "正常流程": "happy_path",
        "正常": "happy_path",
        "exception": "exception",
        "异常流程": "exception",
        "异常": "exception",
        "boundary": "boundary",
        "边界测试": "boundary",
        "边界": "boundary",
        "smoke": "smoke",
        "冒烟": "smoke",
    }
    if s in mapping:
        return mapping[s]
    # Chinese labels without lowercasing help
    c = str(raw or "").strip()
    return mapping.get(c, s or "happy_path")


def _assert_blob(q: Dict[str, Any]) -> str:
    return json.dumps(q.get("asserts") or [], ensure_ascii=False).lower()


def _question_has_transcript_assert(q: Dict[str, Any]) -> bool:
    blob = _assert_blob(q)
    return "transcript" in blob


def ensure_true_test_suite_quality(
    questions: List[Any],
    *,
    speech_pipeline: str = "",
    routing_src: Any = None,
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """Normalize categories, cap SSRF spam, ensure ASR transcript happy-paths.

    Args:
        questions: questions 参数。
        speech_pipeline: speech_pipeline 参数。
        routing_src: routing_src 参数。
    """
    meta: Dict[str, Any] = {
        "ok": True,
        "normalized_category": 0,
        "trimmed_ssrf": 0,
        "injected": [],
    }
    routing: Dict[str, str] = {}
    try:
        from core.harness.execution.app_page_skill_inject import extract_skill_routing

        routing = extract_skill_routing(routing_src) or {}
    except Exception:
        routing = {}

    out: List[Dict[str, Any]] = []
    ssrf_kept = 0
    for q in questions or []:
        if not isinstance(q, dict):
            continue
        q2 = dict(q)
        cat0 = q2.get("category")
        cat = _normalize_true_test_category(cat0)
        if str(cat0 or "") != cat:
            meta["normalized_category"] += 1
        q2["category"] = cat

        asserts = q2.get("asserts") if isinstance(q2.get("asserts"), list) else []
        is_ssrf = any(
            str(a.get("type") or "").lower() in ("platform.ssrf_block", "platform.ssrf_allow")
            for a in asserts
            if isinstance(a, dict)
        )
        if is_ssrf and str(q2.get("execution") or "") == "platform_check":
            if ssrf_kept >= 2:
                meta["trimmed_ssrf"] += 1
                continue
            ssrf_kept += 1
        out.append(q2)

    sp = str(speech_pipeline or "").strip().lower()
    meta["speech_pipeline"] = sp or None

    def _next_id(prefix: str = "TQ-AUTO") -> str:
        n = len(out) + 1
        existing = {str(x.get("id") or "") for x in out}
        while f"{prefix}-{n:03d}" in existing or f"TQ-{n:03d}" in existing:
            n += 1
        return f"{prefix}-{n:03d}"

    if sp in ("asr", "hybrid"):
        has_tx_invoke = any(
            _question_has_transcript_assert(q) and str(q.get("execution") or "") == "skill_invoke"
            for q in out
        )
        speech_skill = _pick_routed_media_skill(
            routing, "speech_analyzer", "speech_acoustic_analysis", "audio_feature_analysis"
        ) or "speech_analyzer"
        report_skill = _pick_routed_media_skill(
            routing, "report_json_export", "report_assembly", "report_aggregator"
        ) or "report_json_export"

        if not has_tx_invoke:
            out.append(
                {
                    "id": _next_id(),
                    "ac_ref": "FR-ASR",
                    "category": "happy_path",
                    "execution": "skill_invoke",
                    "question": "对含音轨视频执行 ASR 转写并返回转写文本",
                    "min_expectation": "结果包含 transcript 字段及转写内容",
                    "target_skill": speech_skill,
                    "invoke": {
                        "skill": speech_skill,
                        "params": {
                            "video_path": "/tmp/media/with_audio.mp4",
                            "task_id": "task-asr-1",
                        },
                    },
                    "asserts": [{"type": "result.contains", "text": "transcript"}],
                    "_sanitize": "injected_asr_transcript",
                }
            )
            meta["injected"].append("asr_speech_transcript")

        has_report_tx = any(
            _question_has_transcript_assert(q)
            and (
                "report" in str(q.get("target_skill") or "").lower()
                or "report" in str((q.get("invoke") or {}).get("skill") or "").lower()
                or "报告" in str(q.get("question") or "")
            )
            for q in out
        )
        if not has_report_tx:
            out.append(
                {
                    "id": _next_id(),
                    "ac_ref": "FR-ASR",
                    "category": "happy_path",
                    "execution": "skill_invoke",
                    "question": "任务完成后导出结构化报告（含转写章节）",
                    "min_expectation": "报告 JSON 含 transcript",
                    "target_skill": report_skill,
                    "invoke": {
                        "skill": report_skill,
                        "params": {
                            "video_path": "/tmp/media/with_audio.mp4",
                            "task_id": "task-asr-report",
                        },
                    },
                    "asserts": [
                        {"type": "result.contains", "text": "transcript"},
                        {"type": "result.status_in", "field": "status", "values": ["completed"]},
                    ],
                    "_sanitize": "injected_asr_report_transcript",
                }
            )
            meta["injected"].append("asr_report_transcript")

    # Soft ratio stats (informational; injects above improve happy_path)
    cats = [_normalize_true_test_category(q.get("category")) for q in out]
    non_smoke = [c for c in cats if c != "smoke"]
    if non_smoke:
        happy = sum(1 for c in non_smoke if c == "happy_path")
        meta["happy_path_ratio"] = round(happy / len(non_smoke), 3)
        meta["counts"] = {
            "happy_path": sum(1 for c in cats if c == "happy_path"),
            "exception": sum(1 for c in cats if c == "exception"),
            "boundary": sum(1 for c in cats if c == "boundary"),
            "smoke": sum(1 for c in cats if c == "smoke"),
            "total": len(cats),
        }
    return out, meta


def sanitize_test_cases_artifact(
    raw: str,
    *,
    architecture_mode: str = "",
    test_execution_mode: str = "",
    requirements_src: Any = None,
    routing_src: Any = None,
    code_blobs: Optional[List[Any]] = None,
    prd_src: Any = None,
    agent_app_src: Any = None,
    frontend_pages_src: Any = None,
) -> Tuple[str, Dict[str, Any]]:
    """sanitize_test_cases_artifact。

    Args:
        raw: raw 参数。
        architecture_mode: architecture_mode 参数。
        test_execution_mode: test_execution_mode 参数。
        requirements_src: requirements_src 参数。
        routing_src: routing_src 参数。
        code_blobs: code_blobs 参数。
        prd_src: prd_src 参数。
        agent_app_src: agent_app_src 参数。
        frontend_pages_src: frontend_pages_src 参数。
    """
    meta: Dict[str, Any] = {"ok": True, "mode": "passthrough"}
    text = strip_reasoning_preamble(raw)
    mode = (architecture_mode or "").strip().lower()
    tem = (test_execution_mode or "").strip().lower()
    req = requirements_src if requirements_src is not None else prd_src
    routing = routing_src if routing_src is not None else agent_app_src
    routes = extract_real_http_routes(*(code_blobs or []))
    looks_pytest = bool(_PYTEST_FILE.search(text) or re.search(r"\bTestClient\b", text))
    obj = _try_json_obj(text)
    has_questions = isinstance(obj, dict) and isinstance(obj.get("test_questions"), list)

    force_agent = (
        mode == "agent"
        or tem in ("agent_conversation", "agent_true_test", "true_test")
        or (not routes and looks_pytest)
    )
    if not force_agent and routes and looks_pytest:
        meta["mode"] = "code_pytest"
        meta["routes"] = routes
        return text, meta

    agent_out_mode = (
        "agent_conversation"
        if tem == "agent_conversation"
        else "agent_true_test"
    )

    def _apply_wizard_smoke(qs: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        if agent_out_mode != "agent_true_test":
            return qs
        qs2, wmeta = ensure_wizard_io_true_test_case(
            qs,
            routing_src=routing,
            frontend_pages_src=frontend_pages_src,
        )
        if wmeta.get("injected_wizard_io"):
            meta["wizard_io_true_test"] = wmeta
        return qs2

    def _apply_suite_quality(qs: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        if agent_out_mode != "agent_true_test":
            return qs
        sp = _speech_pipeline_from_src(prd_src if prd_src is not None else req)
        qs2, qmeta = ensure_true_test_suite_quality(
            qs, speech_pipeline=sp, routing_src=routing
        )
        if qmeta.get("injected") or qmeta.get("trimmed_ssrf") or qmeta.get("normalized_category"):
            meta["suite_quality"] = qmeta
        return qs2

    if has_questions and not looks_pytest:
        if isinstance(obj, dict):
            # Preserve structured true-test fields; upgrade legacy conversation mode label
            if tem != "agent_conversation":
                obj["mode"] = obj.get("mode") if obj.get("mode") in (
                    "agent_true_test",
                    "true_test",
                ) else agent_out_mode
            qs = obj.get("test_questions") or []
            if isinstance(qs, list) and agent_out_mode == "agent_true_test":
                qs2, emeta = enrich_media_true_test_questions(qs, routing_src=routing)
                cur = qs2 if (emeta.get("enriched") or emeta.get("injected_wizard_io")) else list(qs)
                if emeta.get("enriched") or emeta.get("injected_wizard_io"):
                    meta["media_invoke_enrich"] = emeta
                cur = _apply_wizard_smoke(cur)
                obj["test_questions"] = _apply_suite_quality(cur)
            meta["mode"] = str(obj.get("mode") or agent_out_mode)
            return json.dumps(obj, ensure_ascii=False, indent=2), meta
        meta["mode"] = agent_out_mode
        return json.dumps(obj, ensure_ascii=False, indent=2), meta

    if force_agent and (looks_pytest or not has_questions):
        qs = _questions_from_structured_requirements(req, routing)
        if agent_out_mode == "agent_true_test":
            qs, emeta = enrich_media_true_test_questions(qs, routing_src=routing)
            meta["media_invoke_enrich"] = emeta
            qs = _apply_wizard_smoke(qs)
            qs = _apply_suite_quality(qs)
        out = {
            "mode": agent_out_mode,
            "test_questions": qs,
            "_sanitize": {
                "coerced_from_pytest": looks_pytest,
                "reason": "agent test mode or no real HTTP routes in upstream artifacts",
                "real_routes_found": routes,
                "media_invoke_enrich": meta.get("media_invoke_enrich"),
                "wizard_io_true_test": meta.get("wizard_io_true_test"),
                "suite_quality": meta.get("suite_quality"),
            },
        }
        meta["mode"] = agent_out_mode
        meta["coerced_from_pytest"] = looks_pytest
        return json.dumps(out, ensure_ascii=False, indent=2), meta

    return text, meta


def collect_upstream_blobs(state: Dict[str, Any], stage: Any) -> List[Any]:
    """collect_upstream_blobs。

    Args:
        state: state 参数。
        stage: stage 参数。
    """
    keys = getattr(stage, "input_artifacts", None) or []
    out: List[Any] = []
    for k in keys:
        if isinstance(state, dict) and state.get(k) is not None:
            out.append(state.get(k))
    return out


def find_structured_requirements(state: Dict[str, Any], stage: Any) -> Any:
    """find_structured_requirements。

    Args:
        state: state 参数。
        stage: stage 参数。
    """
    gate = getattr(stage, "quality_gate", None) or {}
    key = gate.get("requirements_artifact")
    if key and isinstance(state, dict) and state.get(key) is not None:
        return state.get(key)
    for blob in collect_upstream_blobs(state, stage):
        if isinstance(blob, dict) and blob.get("functional_requirements"):
            return blob
    return None


def resolve_architecture_artifact_key(
    stage: Any, state: Optional[Dict[str, Any]] = None
) -> str:
    """解析 architecture 产物在 state 中的键（配置驱动，禁止硬编码）。

    Args:
        stage: 当前 stage（读 ``quality_gate.architecture_artifact`` / ``input_artifacts``）。
        state: 可选；用于确认 input_artifacts 中哪个键已有内容。

    Returns:
        可读写的 artifact key；无法解析时返回空串。
    """
    gate = getattr(stage, "quality_gate", None) or {}
    key = str(gate.get("architecture_artifact") or "").strip()
    if key:
        return key
    inputs = getattr(stage, "input_artifacts", None) or []
    if not isinstance(inputs, (list, tuple)):
        return ""
    if not isinstance(state, dict):
        return ""
    for k in inputs:
        kk = str(k or "").strip()
        if not kk or state.get(kk) is None:
            continue
        blob = state.get(kk)
        raw = ""
        if isinstance(blob, dict):
            if blob.get("agents") is not None or blob.get("skill_routing") is not None:
                return kk
            raw = str(blob.get("raw_output") or "")
        else:
            raw = str(blob or "")
        # 架构产物常见特征：agents 列表 + skill_routing
        if '"agents"' in raw and "skill_routing" in raw:
            return kk
    return ""


def pick_routing_blob(state: Dict[str, Any], stage: Any) -> Any:
    """pick_routing_blob。

    Args:
        state: state 参数。
        stage: stage 参数。
    """
    gate = getattr(stage, "quality_gate", None) or {}
    key = gate.get("routing_artifact")
    if key and isinstance(state, dict) and state.get(key) is not None:
        return state.get(key)
    for blob in collect_upstream_blobs(state, stage):
        raw = ""
        if isinstance(blob, dict):
            if blob.get("ui_bindings") or blob.get("skill_routing"):
                return blob
            raw = str(blob.get("raw_output") or "")
        else:
            raw = str(blob or "")
        if "ui_bindings" in raw or "skill_routing" in raw:
            return blob
    blobs = collect_upstream_blobs(state, stage)
    return blobs[0] if blobs else None


def apply_stage_output_sanitizers(
    *,
    stage: Any,
    state: Dict[str, Any],
    result: str,
    elapsed_sec: float,
) -> Tuple[str, Dict[str, Any], Dict[str, Any]]:
    """Config-driven post-process. Returns (result, artifact_dict, meta).

    Args:
        stage: stage 参数。
        state: state 参数。
        result: result 参数。
        elapsed_sec: elapsed_sec 参数。
    """
    gate = getattr(stage, "quality_gate", None) or {}
    out = result
    art: Dict[str, Any] = {"raw_output": out, "elapsed_sec": elapsed_sec}
    meta: Dict[str, Any] = {}
    arch_mode = resolve_architecture_mode(stage, state)
    stage_arch = str(getattr(stage, "architecture_mode", "") or "").strip()
    tem = str(getattr(stage, "test_execution_mode", "") or "").strip()

    if gate.get("finalize_structured_doc") or gate.get("finalize_prd"):
        try:
            from core.harness.execution.prd_quality_gate import materialize_prd_artifact

            prd_art = materialize_prd_artifact(out, elapsed_sec=elapsed_sec)
            if isinstance(prd_art, dict) and (
                prd_art.get("functional_requirements") or prd_art.get("title")
            ):
                art = prd_art
                out = str(prd_art.get("raw_output") or out)
                meta["finalize_structured_doc"] = True
        except Exception:  # noqa: cleanup-best-effort
            pass

    if gate.get("sanitize_architecture"):
        fixed, ameta = sanitize_architecture_artifact(
            out, architecture_mode=arch_mode or stage_arch
        )
        if fixed != out:
            out = fixed
            art = {"raw_output": out, "elapsed_sec": elapsed_sec, "sanitize": ameta}
            meta["architecture"] = ameta

    pair = gate.get("ensure_ui_binding_pair")
    if pair or gate.get("ensure_dual_ui_bindings"):
        pair_list = pair if isinstance(pair, (list, tuple)) else ("file_upload", "data_form")
        fixed, mmeta = ensure_manifest_ui_binding_pair(out, pair=pair_list)
        if mmeta.get("patched_ui_bindings") or mmeta.get("normalized_ui_bindings") or fixed != out:
            out = fixed
            art = {"raw_output": out, "elapsed_sec": elapsed_sec, "sanitize": mmeta}
            meta["ui_bindings"] = mmeta

    if gate.get("ensure_result_dashboard_skill"):
        fixed, dmeta = ensure_result_dashboard_skill(out)
        if dmeta.get("added_skill") or dmeta.get("bound") or fixed != out:
            out = fixed
            art = {"raw_output": out, "elapsed_sec": elapsed_sec, "sanitize": dmeta}
            meta["result_dashboard_skill"] = dmeta

    if gate.get("normalize_media_skill_names"):
        fixed, nmeta = normalize_media_skill_names(out)
        if nmeta.get("remapped") or fixed != out:
            out = fixed
            art = {"raw_output": out, "elapsed_sec": elapsed_sec, "sanitize": nmeta}
            meta["normalize_media_skill_names"] = nmeta

    if gate.get("ensure_agent_app_skill_consistency") or gate.get("normalize_media_skill_names"):
        fixed, cmeta = ensure_agent_app_skill_consistency(out)
        if (
            cmeta.get("renamed")
            or cmeta.get("frontmatter_fixed")
            or cmeta.get("deduped_stems")
            or cmeta.get("routing_aligned")
            or cmeta.get("merged_speech")
            or cmeta.get("dropped_lifecycle_skills")
            or fixed != out
        ):
            out = fixed
            art = {"raw_output": out, "elapsed_sec": elapsed_sec, "sanitize": cmeta}
            meta["ensure_agent_app_skill_consistency"] = cmeta

    if (
        gate.get("ensure_platform_media_skill_contracts")
        or gate.get("normalize_media_skill_names")
        or gate.get("ensure_agent_app_skill_consistency")
    ):
        fixed, pmeta = ensure_platform_media_skill_contracts(out)
        if pmeta.get("rewritten") or fixed != out:
            out = fixed
            art = {"raw_output": out, "elapsed_sec": elapsed_sec, "sanitize": pmeta}
            meta["ensure_platform_media_skill_contracts"] = pmeta

    if (
        gate.get("ensure_agent_app_cross_artifact_consistency")
        or gate.get("ensure_platform_media_skill_contracts")
        or gate.get("normalize_media_skill_names")
        or gate.get("ensure_agent_app_skill_consistency")
    ):
        fixed, xmeta = ensure_agent_app_cross_artifact_consistency(out)
        if (
            xmeta.get("folded_agents")
            or xmeta.get("field_aliases")
            or xmeta.get("completed_writer_fixed")
            or xmeta.get("manifest_agents_added")
            or xmeta.get("skills_catalog_filled")
            or xmeta.get("skills_injected_from_sanitize")
            or xmeta.get("blocking")
            or fixed != out
        ):
            out = fixed
            art = {"raw_output": out, "elapsed_sec": elapsed_sec, "sanitize": xmeta}
            meta["ensure_agent_app_cross_artifact_consistency"] = xmeta
            if xmeta.get("blocking") and gate.get(
                "fail_on_agent_app_contract", True
            ):
                meta["contract_blocking"] = list(xmeta.get("blocking") or [])

    # Agent 工厂：交叉契约开启时默认回写 architecture（即便团队 YAML 漏配 sync 键）
    _want_arch_sync = bool(gate.get("sync_architecture_from_agent_app"))
    if not _want_arch_sync and (
        gate.get("ensure_agent_app_cross_artifact_consistency")
        or gate.get("ensure_platform_media_skill_contracts")
        or gate.get("ensure_agent_app_skill_consistency")
    ):
        _am = (arch_mode or stage_arch or "").strip().lower()
        if _am == "agent" or "## FILE:" in str(out or ""):
            _want_arch_sync = True
    if _want_arch_sync and isinstance(state, dict):
        _arch_key = resolve_architecture_artifact_key(stage, state)
        arch_blob = state.get(_arch_key) if _arch_key else None
        arch_text = ""
        if isinstance(arch_blob, dict):
            arch_text = str(arch_blob.get("raw_output") or "")
        elif isinstance(arch_blob, str):
            arch_text = arch_blob
        if _arch_key and arch_text.strip():
            fixed_arch, ameta = sync_architecture_from_agent_app(arch_text, out)
            if (
                ameta.get("agents_replaced")
                or ameta.get("routing_merged")
                or fixed_arch != arch_text
            ):
                elapsed = 0.0
                if isinstance(arch_blob, dict):
                    try:
                        elapsed = float(arch_blob.get("elapsed_sec") or 0.0)
                    except (TypeError, ValueError):
                        elapsed = 0.0
                    state[_arch_key] = {
                        **dict(arch_blob),
                        "raw_output": fixed_arch,
                        "elapsed_sec": elapsed,
                        "sanitize_sync": ameta,
                    }
                else:
                    state[_arch_key] = {
                        "raw_output": fixed_arch,
                        "elapsed_sec": 0.0,
                        "sanitize_sync": ameta,
                    }
                meta["sync_architecture_from_agent_app"] = ameta
                # 同步写回 output_dir/{artifact}.json，避免磁盘与 state 漂移
                out_dir = str(state.get("output_dir") or "").strip()
                if out_dir:
                    try:
                        import os as _os_sync

                        _os_sync.makedirs(out_dir, exist_ok=True)
                        _ap = _os_sync.path.join(out_dir, f"{_arch_key}.json")
                        with open(_ap, "w", encoding="utf-8") as _af:
                            _af.write(fixed_arch if fixed_arch.endswith("\n") else fixed_arch + "\n")
                        ameta["wrote_architecture_file"] = _ap
                    except Exception:
                        logging.getLogger("aiplat.factory_sanitize").debug(
                            "sync architecture artifact file write skipped", exc_info=True
                        )

    # P1b：按 BOM create 补齐 tool/mcp draft FILE（默认非 schedulable）
    _app_name_emit = ""
    _arch_blob = None
    if isinstance(state, dict):
        _app_name_emit = str(
            state.get("app_name")
            or state.get("project_id")
            or state.get("factory_app_name")
            or ""
        ).strip()
        _ak = resolve_architecture_artifact_key(stage, state)
        if _ak:
            _arch_blob = state.get(_ak)
    _want_emit = bool(gate.get("emit_bom_capability_drafts"))
    if not _want_emit and (
        gate.get("admit_agent_app_receipt")
        or gate.get("ensure_agent_app_cross_artifact_consistency")
    ):
        _want_emit = "## FILE:" in str(out or "") and _arch_blob is not None
    if _want_emit and "## FILE:" in str(out or ""):
        try:
            from core.harness.maintenance.asset_admit import emit_bom_capability_drafts

            fixed, emeta = emit_bom_capability_drafts(
                out, architecture=_arch_blob, app_name=_app_name_emit,
            )
            if fixed != out or emeta.get("emitted"):
                out = fixed
                elapsed_sec = float(art.get("elapsed_sec") or elapsed_sec or 0.0) if isinstance(art, dict) else elapsed_sec
                art = dict(art) if isinstance(art, dict) else {"raw_output": out, "elapsed_sec": elapsed_sec}
                art["raw_output"] = out
                meta["emit_bom_capability_drafts"] = emeta
        except Exception:
            logging.getLogger("aiplat.factory_sanitize").debug(
                "emit_bom_capability_drafts skipped", exc_info=True
            )

    # P1：agent_app 产物写入并检查 admit 回执；存在性名单已 P1-retire 委托 HANDLERS/list_bindable
    _want_admit = bool(gate.get("admit_agent_app_receipt"))
    if not _want_admit and (
        gate.get("ensure_agent_app_cross_artifact_consistency")
        or gate.get("ensure_agent_app_skill_consistency")
        or gate.get("normalize_media_skill_names")
        or gate.get("ensure_platform_media_skill_contracts")
    ):
        _want_admit = "## FILE:" in str(out or "")
    if _want_admit and "## FILE:" in str(out or ""):
        try:
            from core.harness.maintenance.asset_admit import admit_agent_app_artifact

            _app_name = _app_name_emit
            _batch = admit_agent_app_artifact(
                out, app_name=_app_name, architecture=_arch_blob, scope="app",
            )
            meta["admit_receipt"] = {
                "batch_id": _batch.get("batch_id"),
                "bom_ok": _batch.get("bom_ok"),
                "hard_fail": _batch.get("hard_fail"),
                "chat_preview_ok": _batch.get("chat_preview_ok"),
                "full_ok": _batch.get("full_ok"),
                "asset_count": len(_batch.get("assets") or []),
                "fail_code": _batch.get("fail_code"),
                "bom_mismatches": list(_batch.get("bom_mismatches") or [])[:20],
            }
            art = dict(art) if isinstance(art, dict) else {"raw_output": out, "elapsed_sec": elapsed_sec}
            art["admit_receipt"] = meta["admit_receipt"]
            art["admit_batch"] = _batch
            # 有 BOM 且不匹配 / hard_fail：记入 blocking（受 fail_on_* 控制）
            _admit_blocking: List[str] = []
            if _batch.get("bom_ok") is False:
                _admit_blocking.append("bom_product_mismatch")
            if _batch.get("fail_code"):
                _admit_blocking.append(str(_batch.get("fail_code")))
            for _mm in _batch.get("bom_mismatches") or []:
                if isinstance(_mm, dict) and _mm.get("fail_code"):
                    _admit_blocking.append(str(_mm["fail_code"]))
            if _admit_blocking and (
                gate.get("fail_on_admit_receipt")
                or (gate.get("fail_on_agent_app_contract") and _batch.get("bom_mismatches"))
            ):
                meta["contract_blocking"] = list(
                    dict.fromkeys(list(meta.get("contract_blocking") or []) + _admit_blocking)
                )
        except Exception:
            logging.getLogger("aiplat.factory_sanitize").debug(
                "admit_agent_app_receipt skipped", exc_info=True
            )

    if gate.get("repair_app_page"):
        aa = pick_routing_blob(state, stage)
        fixed, rmeta = repair_frontend_pages_with_prd(
            out, aa or {}, (state or {}).get("prd")
        )
        wiz = rmeta.get("wizard_io") if isinstance(rmeta, dict) else {}
        if (
            fixed != out
            or rmeta.get("added_data_form")
            or rmeta.get("filled")
            or rmeta.get("replaced")
            or (isinstance(wiz, dict) and any(
                wiz.get(k)
                for k in (
                    "show_when",
                    "progress_input",
                    "progress_skill_remap",
                    "results_input",
                )
            ))
        ):
            out = fixed
            art = {"raw_output": out, "elapsed_sec": elapsed_sec, "skill_inject": rmeta}
            meta["repair_app_page"] = rmeta
        elif rmeta.get("ok") and rmeta.get("routing_keys"):
            art = dict(art)
            art["skill_inject"] = rmeta
            meta["repair_app_page"] = rmeta

    run_tests = bool(gate.get("sanitize_test_cases")) or tem in (
        "agent_conversation",
        "agent_true_test",
        "true_test",
    )
    if run_tests and tem != "pytest":
        blobs = collect_upstream_blobs(state, stage)
        fixed, tmeta = sanitize_test_cases_artifact(
            out,
            architecture_mode=arch_mode or stage_arch,
            test_execution_mode=tem
            or (
                "agent_true_test"
                if (arch_mode or stage_arch) == "agent"
                else ""
            ),
            requirements_src=find_structured_requirements(state, stage),
            routing_src=pick_routing_blob(state, stage),
            code_blobs=blobs,
            frontend_pages_src=(state or {}).get("frontend_pages"),
        )
        if fixed != out or tmeta.get("coerced_from_pytest"):
            out = fixed
            art = {"raw_output": out, "elapsed_sec": elapsed_sec, "sanitize": tmeta}
            meta["test_cases"] = tmeta

    if not meta:
        art = {"raw_output": out, "elapsed_sec": elapsed_sec}
    return out, art, meta
