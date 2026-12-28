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
import os
import re
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

logger = logging.getLogger(__name__)


def _platform_media_canonical_names() -> Set[str]:
    """Path0 媒体 Skill 规范名集合（HANDLERS SSOT；非工厂私有名单）。

    Returns:
        canonical media skill 名集合；导入失败时为空集。
    """
    try:
        from core.apps.multimodal.media_pack_api import (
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


def unwrap_factory_llm_envelope(text: str) -> str:
    """剥掉 oneshot LLM 常见的 ``{"type":"done","answer":"..."}`` 外壳。

    ``execution_backend=llm`` 不走 ReAct unwrap；模型常把 ``## FILE:`` 塞进
    ``answer``。也处理 answer 内字面量 ``\\n`` 导致 FILE 头与正文粘连的情况。

    Args:
        text: 阶段原始产出（可能是合法 JSON、破损 JSON，或纯 FILE 文本）。

    Returns:
        可交给 ``## FILE:`` 分割器的纯文本；无法识别外壳时原样返回。
    """
    s = str(text or "")
    if not s.strip():
        return s

    def _unescape_file_payload(body: str) -> str:
        """当正文仍含字面量 ``\\n## FILE:`` 时还原换行与引号。"""
        b = str(body or "")
        if "\\n## FILE:" not in b and "\\n---" not in b and '\\"' not in b[:400]:
            # 已是真实换行的 FILE 块，或无需转义
            if _FILE_MARK.search(b) or b.lstrip().startswith("{"):
                return b
        if "\\n" not in b and '\\"' not in b:
            return b
        # 顺序：先护住真实反斜杠，再还原 JSON 常见转义
        out = b.replace("\\\\", "\x00")
        out = (
            out.replace("\\n", "\n")
            .replace("\\r", "\r")
            .replace("\\t", "\t")
            .replace('\\"', '"')
        )
        return out.replace("\x00", "\\")

    # 1) 合法 JSON 外壳
    try:
        obj, rest = _parse_json_obj_rest(s)
        if isinstance(obj, dict):
            typ = str(obj.get("type") or "").strip().lower()
            ans = obj.get("answer")
            if ans is None:
                ans = obj.get("text") or obj.get("response")
            if isinstance(ans, str) and ans.strip():
                if typ in ("done", "final", "response", "") or (
                    "## FILE:" in ans or "\\n## FILE:" in ans
                ):
                    payload = _unescape_file_payload(ans)
                    # 尾部若还有 FILE 块（少见），拼上
                    rest_s = str(rest or "").strip()
                    if rest_s and _FILE_MARK.search(rest_s):
                        return payload.rstrip() + "\n" + rest_s.lstrip()
                    return payload
    except Exception:
        logging.getLogger(__name__).debug(
            "unwrap_factory_llm_envelope json path skipped", exc_info=True
        )

    # 2) 破损 JSON：真实换行打断了 answer 字符串（json.loads 失败）
    m = re.match(
        r'^\s*\{\s*"type"\s*:\s*"(?:done|final|response)"\s*,\s*"answer"\s*:\s*"',
        s,
    )
    if m:
        inner = s[m.end() :]
        # 去掉末尾可能的 "} 或 "}
        inner = re.sub(r'"\s*\}\s*$', "", inner)
        return _unescape_file_payload(inner)

    # 3) 已是 FILE 文本，但仍含字面量转义
    if "\\n## FILE:" in s or s.lstrip().startswith("## FILE:"):
        return _unescape_file_payload(s)
    return s


def strip_reasoning_preamble(text: str) -> str:
    """Drop leading step/scheme analysis so the first payload is the artifact.

    Args:
        text: text 参数。
    """
    s = unwrap_factory_llm_envelope(str(text or ""))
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
    """Parse first JSON object; tolerate trailing FILE/markdown (raw_decode).

    构建期：LLM 常在中文字符串内塞未转义 ``"``，先 raw_decode，失败再走
    ``parse_json`` 确定性修复（任意 app 通用）。
    """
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
        try:
            from core.utils.json_utils import parse_json

            repaired = parse_json(s[start:])
        except Exception:
            logging.getLogger(__name__).debug(
                "json_utils.parse_json skipped", exc_info=True
            )
            repaired = None
        if isinstance(repaired, dict):
            return repaired, ""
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


def _wizard_has_dual_source_ingress(stages: List[Any]) -> bool:
    """是否同时存在 source_type 选择器的 data_form 与 file_upload（双入口）。

    Args:
        stages: app_page.stages 列表。
    """
    has_source_form = False
    has_upload = False
    for s in stages:
        if not isinstance(s, dict):
            continue
        comp = str(s.get("component") or "")
        if comp == "file_upload":
            has_upload = True
        if comp != "data_form":
            continue
        cfg = s.get("config") if isinstance(s.get("config"), dict) else {}
        fields = cfg.get("fields") if isinstance(cfg.get("fields"), list) else []
        if any(
            isinstance(f, dict)
            and str(f.get("name") or "").lower() in ("source_type", "source")
            for f in fields
        ):
            has_source_form = True
    return has_source_form and has_upload


def _next_stage_id_by_component(
    stages: List[Any],
    from_idx: int,
    component: str,
) -> Optional[str]:
    """从 from_idx 之后找首个指定 component 的 stage id。

    Args:
        stages: stages 列表。
        from_idx: 当前 stage 下标。
        component: 目标 component。
    """
    for j in range(from_idx + 1, len(stages)):
        s = stages[j]
        if isinstance(s, dict) and str(s.get("component") or "") == component:
            sid = str(s.get("id") or "").strip()
            return sid or None
    return None


def _next_file_upload_id(stages: List[Any], from_idx: int) -> Optional[str]:
    """从当前 data_form 之后找 file_upload 阶段 id。"""
    return _next_stage_id_by_component(stages, from_idx, "file_upload")


def _next_progress_id(stages: List[Any], from_idx: int) -> Optional[str]:
    """从当前阶段之后找 progress_poller 阶段 id。"""
    return _next_stage_id_by_component(stages, from_idx, "progress_poller")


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
        "stage_show_when": 0,
        "next_when": 0,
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

    # 双入口（data_form 含 source_type + file_upload）：完整结构须阶段条件，而非仅字段 show_when
    dual_ingress = _wizard_has_dual_source_ingress(stages)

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
                    if dual_ingress:
                        # source → URL 直达 progress；upload 仅本地上传
                        upload_id = _next_file_upload_id(stages, i) or "upload"
                        progress_id = _next_progress_id(stages, i) or "progress"
                        nw = stage.get("next_when")
                        if not isinstance(nw, list) or not nw:
                            stage["next_when"] = [
                                {"when": {"source_type": "url"}, "next": progress_id},
                                {
                                    "when": {"source_type": "upload"},
                                    "next": upload_id,
                                },
                            ]
                            meta["next_when"] += 1
                        if not str(stage.get("next") or "").strip():
                            stage["next"] = upload_id

        elif comp == "file_upload" and dual_ingress:
            sw = stage.get("show_when")
            if not isinstance(sw, dict) or not sw:
                stage["show_when"] = {"source_type": "upload"}
                meta["stage_show_when"] += 1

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
                from core.apps.multimodal.media_pack_api import resolve_media_handler_name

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
                    from core.apps.multimodal.media_pack_api import resolve_media_handler_name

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
            # 对外五态 labels（queued/running/…）；旧词仅兼容兜底
            labels.setdefault("queued", "排队中")
            labels.setdefault("running", "分析中")
            labels.setdefault("completed", "已完成")
            labels.setdefault("completed_with_skips", "已完成（部分跳过）")
            labels.setdefault("failed", "分析失败")
            labels.setdefault("analyzing", labels.get("running") or "分析中")
            labels.setdefault("processing", labels.get("running") or "分析中")
            labels.setdefault("pending", labels.get("queued") or "排队中")
            labels.setdefault("ready", labels.get("queued") or "排队中")
            stages_list = cfg.get("stages")
            if isinstance(stages_list, list) and stages_list:
                legacy = {"pending", "processing", "processed", "analyzing", "ready"}
                if any(str(x) in legacy for x in stages_list):
                    cfg["stages"] = [
                        "queued",
                        "running",
                        "completed",
                        "completed_with_skips",
                        "failed",
                    ]
                    meta["progress_stages_five_state"] = True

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
                from core.apps.multimodal.media_pack_api import resolve_media_handler_name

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
        from core.apps.multimodal.media_pack_api import resolve_media_handler_name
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
    """Best-effort extract decisions.speech_pipeline（启发式在 media pack）。

    Args:
        src: PRD / artifact 源。
    """
    try:
        from core.apps.multimodal.media_pack_api import (
            parse_prd_obj,
            resolve_speech_pipeline_from_obj,
        )

        return resolve_speech_pipeline_from_obj(parse_prd_obj(src))
    except Exception:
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
        normalize_result_section_type,
        result_dashboard_section_types,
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

    try:
        from core.apps.multimodal.media_pack_api import (
            is_asr_required_pipeline,
            is_features_only_pipeline,
        )

        want_transcript = is_asr_required_pipeline(sp)
        ban_transcript = is_features_only_pipeline(sp)
    except Exception:
        # pack 不可用时不做垂直 ASR 推断
        want_transcript = False
        ban_transcript = False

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
            try:
                from core.apps.multimodal.media_pack_api import (
                    media_default_dashboard_sections,
                )

                defaults = [dict(x) for x in media_default_dashboard_sections()]
            except Exception:
                defaults = []
            if not defaults:
                defaults = [
                    {"key": "metadata", "label": "Metadata", "type": "key_value"},
                    {"key": "summary", "label": "Summary", "type": "markdown"},
                ]
            cfg["sections"] = defaults
            meta["filled_defaults"] += 1
            sections = cfg["sections"]

        for sec in sections:
            if not isinstance(sec, dict):
                continue
            raw_t = str(sec.get("type") or "").strip()
            canon = normalize_result_section_type(raw_t)
            if not canon:
                key = str(sec.get("key") or "").lower()
                # 媒体 section 启发式（含中文合同词）仅 pack 开时生效
                try:
                    from core.apps.multimodal.media_pack_api import (
                        media_section_key_type_hints,
                    )

                    for needles, typ in media_section_key_type_hints():
                        if any(x in key for x in needles):
                            canon = typ
                            break
                except Exception:
                    logging.getLogger(__name__).debug(
                        "media_section_key_type_hints skipped", exc_info=True
                    )
                if not canon:
                    if any(x in key for x in ("summary", "markdown")):
                        canon = "markdown"
                    elif any(x in key for x in ("tag", "label")):
                        canon = "tag_cloud"
                    else:
                        canon = "key_value"
            if canon not in result_dashboard_section_types():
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
            try:
                from core.apps.multimodal.media_pack_api import (
                    default_transcript_section,
                )

                tx_sec = dict(default_transcript_section())
            except Exception:
                # pack 不可用时回落平台横切 type（勿写媒体专用 subtitle_timeline）
                tx_sec = {
                    "key": "transcript",
                    "label": "transcript",
                    "type": "markdown",
                }
            sections.insert(insert_at, tx_sec)
            cfg["sections"] = sections
            meta["filled_defaults"] += 1
            meta["added_transcript"] = True

    return page, meta


def ensure_side_chat_from_ui_bindings(
    page: Dict[str, Any],
    *,
    ui_bindings: Optional[Dict[str, str]] = None,
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """若 ``ui_bindings.chat_panel`` 已声明问答 Skill，则开启 ``side_chat``（构建期）。

    不强制插入独立 ``chat_panel`` stage；侧栏聊天即可满足问答入口。
    与具体 app 名无关，只看 bindings / routing。

    Args:
        page: frontend / app_page JSON 对象。
        ui_bindings: 组件→skill；缺省读 ``page.ui_bindings``。

    Returns:
        ``(page, meta)``。
    """
    meta: Dict[str, Any] = {"ok": True, "side_chat_enabled": False}
    if not isinstance(page, dict):
        meta["ok"] = False
        return page, meta
    bindings = {
        str(k): str(v)
        for k, v in (
            ui_bindings
            if isinstance(ui_bindings, dict)
            else (page.get("ui_bindings") if isinstance(page.get("ui_bindings"), dict) else {})
        ).items()
        if k and v
    }
    chat_skill = str(bindings.get("chat_panel") or "").strip()
    if not chat_skill:
        # routing 里有 Path0 role=qa / ``*_qa`` 时也视为问答能力
        routing = page.get("skill_routing") if isinstance(page.get("skill_routing"), dict) else {}
        for sk in routing.keys():
            s = str(sk).strip()
            if _is_qa_skill_name(s):
                chat_skill = s
                break
    if not chat_skill:
        return page, meta
    sc = page.get("side_chat") if isinstance(page.get("side_chat"), dict) else {}
    changed = False
    if not sc.get("enabled"):
        sc["enabled"] = True
        changed = True
    if not str(sc.get("skill") or "").strip():
        sc["skill"] = chat_skill
        changed = True
    page["side_chat"] = sc
    # 同步 ui_bindings.chat_panel，避免只有 side_chat 无绑定
    ub = page.get("ui_bindings") if isinstance(page.get("ui_bindings"), dict) else {}
    if not str(ub.get("chat_panel") or "").strip():
        ub = dict(ub)
        ub["chat_panel"] = chat_skill
        page["ui_bindings"] = ub
        changed = True
        meta["chat_panel_bound"] = chat_skill
    if changed:
        meta["side_chat_enabled"] = True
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
        page, chat_meta = ensure_side_chat_from_ui_bindings(page, ui_bindings=bindings)
        meta = {
            **meta,
            **dual_meta,
            "wizard_io": wiz_meta,
            "media_skill_canonical": canon_meta,
            "result_sections": sec_meta,
            "side_chat": chat_meta,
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


def _skill_as_agent_identity(skill_name: str) -> str:
    """Path0 skill 名误作 Agent 时的改写：优先 ``{role}_agent``（YAML + catalog roles）。

    Args:
        skill_name: 与 Path0 skill 撞车的 agent 名。
    """
    sn = str(skill_name or "").strip()
    if not sn:
        return "worker_agent"
    roles: List[str] = []
    preferred: List[str] = []
    try:
        from core.apps.multimodal.media_pack_api import (
            list_platform_media_skill_names,
        )
        from core.harness.maintenance.asset_boundary import get_factory_skill_policy

        cat = list_platform_media_skill_names()
        rmap = cat.get("roles") if isinstance(cat.get("roles"), dict) else {}
        roles = [str(x) for x in (rmap.get(sn) or [])]
        preferred = list(
            (get_factory_skill_policy().get("skill_as_agent_role_preferred") or [])
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "skill_as_agent_identity catalog skipped", exc_info=True
        )
    for role in preferred:
        if role in roles:
            return f"{role}_agent"
    if roles:
        return f"{str(roles[0])}_agent"
    return f"{sn}_agent"


def _rename_skill_colliding_architecture_agents(obj: Dict[str, Any]) -> Dict[str, str]:
    """Rename agents whose ``name`` is a Path0 skill catalog id to a role agent id.

    Args:
        obj: architecture JSON object (mutated in place).

    Returns:
        old→new identity remap (empty if unchanged)。
    """
    agents = obj.get("agents")
    if not isinstance(agents, list):
        return {}
    catalog = _platform_media_canonical_names()
    if not catalog:
        return {}
    remap: Dict[str, str] = {}
    for a in agents:
        if not isinstance(a, dict):
            continue
        aname = str(a.get("name") or a.get("id") or "").strip()
        if not aname or aname not in catalog:
            continue
        new_name = _skill_as_agent_identity(aname)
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
            # 用 Path0 首个 role；未知则 worker 保持由上层决定
            try:
                from core.apps.multimodal.media_pack_api import (
                    list_platform_media_skill_names,
                )

                rs = (list_platform_media_skill_names().get("roles") or {}).get(aname) or []
                a["role"] = str(rs[0]) if rs else "worker"
            except Exception:
                a["role"] = "worker"
        remap[aname] = new_name
    if not remap:
        return {}
    routing = obj.get("skill_routing")
    if isinstance(routing, dict):
        for sk, owner in list(routing.items()):
            if str(owner) in remap:
                routing[sk] = remap[str(owner)]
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

    # 以 manifest routing 为真相：删掉架构里无路由绑定的孤儿 skill
    old_routing = (
        {str(k): str(v) for k, v in arch["skill_routing"].items()}
        if isinstance(arch.get("skill_routing"), dict)
        else {}
    )
    routing = dict(man_routing)
    for sk, owner in man_routing.items():
        if old_routing.get(sk) != owner:
            meta["routing_merged"].append({"skill": sk, "owner": owner})
    dropped = sorted(set(old_routing) - set(man_routing))
    if dropped:
        meta["routing_orphans_dropped"] = dropped
    arch["skill_routing"] = routing

    # 叙事/BOM 中残留的孤儿问答 skill → 标注或剔除，避免 AD-004 与落地漂移
    _qa_names = _skills_for_role("qa")
    _qa_dropped = any(_is_qa_skill_name(x) for x in dropped)
    _qa_in_man = any(_is_qa_skill_name(x) for x in man_routing.keys())
    if _qa_dropped or (not _qa_in_man and _text_claims_interactive_qa(arch)):
        bom = arch.get("capability_bom") if isinstance(arch.get("capability_bom"), list) else []
        if bom:
            arch["capability_bom"] = [
                b
                for b in bom
                if not (
                    isinstance(b, dict)
                    and _is_qa_skill_name(str(b.get("name") or "").strip())
                )
            ]
            meta["bom_qa_orphans_dropped"] = True
        decs = arch.get("design_decisions")
        if isinstance(decs, list):
            _qa_def = _default_skill_for_role("qa") or "qa"
            note = (
                f"（工厂同步）落地 manifest 无 {_qa_def} / chat QA Skill；"
                "本期不交付 chat 入口，以报告 Skill 为准。"
            )
            try:
                from core.apps.multimodal.media_pack_api import (
                    media_qa_commitment_needles,
                )

                _qa_commit = media_qa_commitment_needles()
            except Exception:
                _qa_commit = ()
            for d in decs:
                if not isinstance(d, dict):
                    continue
                blob = json.dumps(d, ensure_ascii=False)
                if any(q in blob for q in _qa_names) or any(
                    n in blob for n in _qa_commit
                ):
                    rat = str(d.get("rationale") or d.get("decision") or "")
                    if "落地 manifest 无" not in rat:
                        d["rationale"] = (rat + " " + note).strip()
                        meta["design_decisions_qa_note"] = True
        meta["qa_claims_reconciled"] = True

    # 为什么：AE 落地不会写 invent lifecycle FILE；若不在此清 BOM，admit 仍 mismatch。
    _prune_invent_lifecycle_skills_from_bom(arch, meta)
    # BOM skill create 且既不在 manifest routing、也不在落地 skill 目录 → 孤儿剔除
    product_skills = set(man_routing.keys())
    for header, _body in blocks:
        m_sk = re.search(r"skills/([^/]+)/SKILL\.md", header)
        if m_sk:
            product_skills.add(m_sk.group(1))
    bom2 = arch.get("capability_bom") if isinstance(arch.get("capability_bom"), list) else []
    if bom2 and product_skills:
        pruned: List[Dict[str, Any]] = []
        orphan_skills: List[str] = []
        for b in bom2:
            if not isinstance(b, dict):
                pruned.append(b)
                continue
            if (
                str(b.get("kind") or "").lower() == "skill"
                and str(b.get("bind_or_create") or "create").strip().lower() == "create"
            ):
                sn = str(b.get("name") or "").strip()
                if sn and sn not in product_skills:
                    orphan_skills.append(sn)
                    continue
            pruned.append(b)
        if orphan_skills:
            arch["capability_bom"] = pruned
            meta["bom_product_orphans_dropped"] = orphan_skills[:20]

    # §10 / 迭代 A：落地有 Skill 但 BOM 未开单 → 回写 create，消灭「仅落盘」
    bom3 = arch.get("capability_bom") if isinstance(arch.get("capability_bom"), list) else []
    bom_skill_names = {
        str(b.get("name") or "").strip()
        for b in bom3
        if isinstance(b, dict) and str(b.get("kind") or "").lower() == "skill"
    }
    backfilled: List[str] = []
    for sn in sorted(product_skills):
        if not sn or sn in bom_skill_names:
            continue
        bom3.append(
            {
                "kind": "skill",
                "name": sn,
                "bind_or_create": "create",
                "reason": "ae_disk_backfill",
            }
        )
        bom_skill_names.add(sn)
        backfilled.append(sn)
    if backfilled:
        arch["capability_bom"] = bom3
        meta["bom_disk_backfilled"] = backfilled[:40]
        meta["agents_replaced"] = True  # 触发写回 state/磁盘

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
                    "owner": an,
                })
        routing = obj.get("skill_routing") if isinstance(obj.get("skill_routing"), dict) else {}
        seen = {f"{b.get('kind')}:{b.get('name')}" for b in bom}
        for sk, owner in routing.items():
            sn = str(sk).strip()
            key = f"skill:{sn}"
            if sn and key not in seen:
                item = {
                    "kind": "skill",
                    "name": sn,
                    "reason": "skill_routing entry",
                    "bind_or_create": "create",
                }
                ow = str(owner or "").strip()
                if ow:
                    item["owner"] = ow
                bom.append(item)
                seen.add(key)
        obj["capability_bom"] = bom
        meta["capability_bom_synthesized"] = True
    else:
        obj["capability_bom"] = [dict(b) for b in bom if isinstance(b, dict)]

    # 媒体别名归一 + 单 Agent 名对齐 + 假 bind 剔除（先于 cardinality）
    _normalize_architecture_capability_bom(obj, meta)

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


def _normalize_architecture_capability_bom(
    obj: Dict[str, Any], meta: Dict[str, Any]
) -> None:
    """架构 BOM 归一：媒体 Skill 别名、单 Agent 名对齐、假 bind 从 BOM 剔除。

    Args:
        obj: 架构 JSON（原地修改 ``capability_bom`` / ``skill_routing``）。
        meta: sanitize meta；假 bind 写入 ``capability_bom_binds_dropped``。
    """
    from core.harness.maintenance.asset_admit import (
        FAIL_PLATFORM_CLAIM_UNRESOLVED,
        list_bindable_capabilities,
        normalize_asset_kind,
    )

    remapped: Dict[str, str] = {}
    bom_in = obj.get("capability_bom")
    if not isinstance(bom_in, list):
        return

    def _canon_skill(name: str) -> str:
        n = str(name or "").strip()
        if not n:
            return n
        # Path0 HANDLERS aliases（含 role=qa invent 名）为唯一别名真源
        tgt = _media_skill_canonical_target(n)
        return tgt or n

    new_bom: List[Dict[str, Any]] = []
    seen: set = set()
    for b in bom_in:
        if not isinstance(b, dict):
            continue
        item = dict(b)
        kind = normalize_asset_kind(str(item.get("kind") or ""))
        name = str(item.get("name") or "").strip()
        action = str(item.get("bind_or_create") or "create").strip().lower() or "create"
        if not kind or not name:
            continue
        item["kind"] = kind
        item["bind_or_create"] = action
        if kind == "skill" and action == "create":
            canon = _canon_skill(name)
            if canon != name:
                remapped[name] = canon
                item["name"] = canon
                name = canon
        key = f"{kind}:{name}:{action}"
        if key in seen:
            continue
        seen.add(key)
        new_bom.append(item)

    # 单 Agent：BOM create 名与 agents[0] 对齐（防 orchestrator vs agent 漂移）
    agents = obj.get("agents") if isinstance(obj.get("agents"), list) else []
    agent_names = [
        str(a.get("name") or a.get("id") or "").strip()
        for a in agents
        if isinstance(a, dict) and str(a.get("name") or a.get("id") or "").strip()
    ]
    agent_creates = [
        b for b in new_bom
        if b.get("kind") == "agent" and b.get("bind_or_create") == "create"
    ]
    if len(agent_names) == 1 and len(agent_creates) == 1:
        wanted = agent_names[0]
        old = str(agent_creates[0].get("name") or "")
        if old and wanted and old != wanted:
            remapped[old] = wanted
            agent_creates[0]["name"] = wanted

    # owner 字段跟随 agent remap
    if remapped:
        for b in new_bom:
            if not isinstance(b, dict):
                continue
            for ok in ("owner", "agent", "agent_id"):
                ov = str(b.get(ok) or "").strip()
                if ov and ov in remapped:
                    b[ok] = remapped[ov]

    obj["capability_bom"] = new_bom
    if remapped:
        meta["capability_bom_skill_remapped"] = remapped

    # 非法 bind：架构阶段即 blocking（勿等到 Agent 工程师）
    try:
        cat = list_bindable_capabilities()
        bindable: set = set()
        for bucket in ("media", "tools", "mcp_tools", "engine_skills"):
            for x in cat.get(bucket) or []:
                sx = str(x)
                bindable.add(sx.split(".")[-1] if bucket == "mcp_tools" else sx)
                bindable.add(sx)
    except Exception:
        logging.getLogger(__name__).debug(
            "bindable catalog load skipped", exc_info=True
        )
        bindable = set()

    # Drop fake bind claims that miss catalog (do not hard-block the pipeline).
    # Hard-block only trains invented bind names; honesty = drop unresolved claims.
    kept_bom: List[Dict[str, Any]] = []
    dropped_binds: List[Dict[str, Any]] = []
    for b in new_bom:
        if str(b.get("bind_or_create") or "").lower() != "bind":
            kept_bom.append(b)
            continue
        target = str(b.get("bind_target") or b.get("name") or "").strip()
        if bindable and target and target not in bindable:
            dropped_binds.append({
                "kind": b.get("kind"),
                "name": b.get("name"),
                "bind_target": target,
                "fail_code": FAIL_PLATFORM_CLAIM_UNRESOLVED,
                "action": "dropped_from_bom",
            })
            continue
        kept_bom.append(b)
    obj["capability_bom"] = kept_bom
    if dropped_binds:
        meta["capability_bom_binds_dropped"] = dropped_binds[:20]

    # 构建期：未进 ToolRegistry 的 invent「*_guard / ssrf / upload_*」Tool create
    # 多半是把 security 叙述误开成空壳 draft；有平台媒体 Skill 时写入 security 即可。
    # 与具体 app 名无关——只看 bindable 投影 + 命名形态。
    tool_bindable: set = set()
    try:
        for x in (list_bindable_capabilities().get("tools") or []):
            sx = str(x).strip()
            if sx:
                tool_bindable.add(sx)
                tool_bindable.add(sx.split(".")[-1])
    except Exception:
        logging.getLogger(__name__).debug(
            "tool bindable catalog skipped", exc_info=True
        )
    has_media_skill = False
    try:
        media_names = _platform_media_canonical_names() or set()
    except Exception:
        media_names = set()
    for b in kept_bom:
        if not isinstance(b, dict):
            continue
        if str(b.get("kind") or "").lower() != "skill":
            continue
        n = str(b.get("name") or "").strip()
        if n and (n in media_names or _media_skill_canonical_target(n)):
            has_media_skill = True
            break
    if has_media_skill and kept_bom:
        kept2: List[Dict[str, Any]] = []
        dropped_guards: List[Dict[str, Any]] = []
        for b in kept_bom:
            if not isinstance(b, dict):
                kept2.append(b)
                continue
            if (
                str(b.get("kind") or "").lower() == "tool"
                and str(b.get("bind_or_create") or "create").lower() == "create"
            ):
                tn = str(b.get("name") or "").strip().lower()
                if tn and tn not in tool_bindable and _looks_like_invent_security_tool(tn):
                    dropped_guards.append(
                        {
                            "kind": "tool",
                            "name": b.get("name"),
                            "action": "dropped_security_narrative",
                        }
                    )
                    continue
            kept2.append(b)
        if dropped_guards:
            obj["capability_bom"] = kept2
            meta["capability_bom_security_tools_dropped"] = dropped_guards[:20]

    _prune_invent_lifecycle_skills_from_bom(obj, meta)

    # 单一真源：从 BOM 覆盖派生 skill_routing / agents[].skills（消灭双写孤儿）
    try:
        from core.harness.maintenance.asset_admit import apply_bom_derived_routing

        apply_bom_derived_routing(obj, meta)
    except Exception:
        logging.getLogger(__name__).debug(
            "skill_routing derive from bom skipped", exc_info=True
        )


def _looks_like_invent_security_tool(name: str) -> bool:
    """True when invent tool is security-guard OR Path0-internal media helper.

    Path0 媒体能力由 ``media_skill_handlers`` 执行；BOM 开 ``media_probe`` /
    ``frame_extractor`` 等 create 只会落 needs_impl draft，与可运行事实冲突。

    Args:
        name: lowercased tool id.
    """
    n = str(name or "").strip().lower()
    if not n:
        return False
    if n.endswith("_guard") or n.endswith("_guards"):
        return True
    if "ssrf" in n:
        return True
    # upload_*_guard / file_upload_guard 等；禁止仅因 upload_ 前缀误删
    if "upload" in n and "guard" in n:
        return True
    # Path0 内部 helper：名单在 asset_boundary_rules.yaml factory_skill_policy
    try:
        from core.harness.maintenance.asset_boundary import get_factory_skill_policy

        internal = {
            str(x).strip().lower()
            for x in (get_factory_skill_policy().get("path0_internal_tool_creates") or [])
        }
        if n in internal:
            return True
    except Exception:
        logging.getLogger(__name__).debug(
            "path0_internal_tool_creates policy skipped", exc_info=True
        )
    return False


def _prune_invent_lifecycle_skills_from_bom(
    obj: Dict[str, Any], meta: Dict[str, Any]
) -> None:
    """从 ``capability_bom`` 剔除/收敛发明型 lifecycle skill（原地修改）。

    策略来自 ``asset_boundary_rules.yaml`` + Path0 ``roles``/``default_by_role``，
    禁止 harness 写死聚合 Skill 实名。架构 sanitize 与 AE→architecture 回写共用。

    Args:
        obj: 含 ``capability_bom`` 的架构 dict。
        meta: sanitize/sync meta。
    """
    from core.harness.maintenance.asset_boundary import (
        get_factory_skill_policy,
        is_invent_lifecycle_skill_name,
        platform_media_skills_for_role,
        remap_target_for_invent_lifecycle,
    )

    cur_bom = obj.get("capability_bom") if isinstance(obj.get("capability_bom"), list) else []
    if not cur_bom:
        return
    skill_names = {
        str(b.get("name") or "").strip()
        for b in cur_bom
        if isinstance(b, dict)
        and str(b.get("kind") or "").lower() == "skill"
        and str(b.get("name") or "").strip()
    }
    pol = get_factory_skill_policy()
    role = str(pol.get("drop_invent_prefix_when_role_present") or "aggregator").strip()
    aggregator_names = {x.lower() for x in platform_media_skills_for_role(role)}
    has_aggregator = bool({x.lower() for x in skill_names} & aggregator_names)
    remap_target = remap_target_for_invent_lifecycle()
    kept_lc: List[Dict[str, Any]] = []
    dropped_lc: List[Dict[str, Any]] = []
    remapped_lc: Dict[str, str] = {}
    for b in cur_bom:
        if not isinstance(b, dict):
            kept_lc.append(b)
            continue
        if str(b.get("kind") or "").lower() != "skill":
            kept_lc.append(b)
            continue
        sn = str(b.get("name") or "").strip()
        sn_l = sn.lower()
        # 已是 Path0 aggregator：保留
        if sn_l in aggregator_names:
            kept_lc.append(b)
            continue
        invent = is_invent_lifecycle_skill_name(sn, bom_skill_names=skill_names)
        if not invent:
            kept_lc.append(b)
            continue
        if has_aggregator or not remap_target:
            dropped_lc.append(
                {
                    "kind": "skill",
                    "name": sn,
                    "action": "dropped_invent_lifecycle",
                }
            )
            continue
        item = dict(b)
        item["name"] = remap_target
        remapped_lc[sn] = remap_target
        has_aggregator = True
        skill_names.add(remap_target)
        kept_lc.append(item)
    if not dropped_lc and not remapped_lc:
        return
    seen_sk: set = set()
    deduped: List[Dict[str, Any]] = []
    for b in kept_lc:
        if not isinstance(b, dict):
            deduped.append(b)
            continue
        if str(b.get("kind") or "").lower() == "skill":
            key = (
                str(b.get("name") or "").strip(),
                str(b.get("bind_or_create") or "create").strip().lower(),
            )
            if key[0] and key in seen_sk:
                continue
            if key[0]:
                seen_sk.add(key)
        deduped.append(b)
    obj["capability_bom"] = deduped
    if dropped_lc:
        meta["capability_bom_lifecycle_skills_dropped"] = dropped_lc[:20]
    if remapped_lc:
        meta["capability_bom_lifecycle_skills_remapped"] = remapped_lc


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
                    _is_qa_skill_name(sk) or sk == "knowledge_retrieve"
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
        # BOM 开单硬闸：默认 ≤1 agent create（team 不豁免；显式 waiver 除外）
        try:
            from core.harness.maintenance.asset_admit import (
                FAIL_BOM_MULTI_AGENT,
                validate_bom_agent_cardinality,
            )

            _card = validate_bom_agent_cardinality(
                obj.get("capability_bom"), architecture=obj
            )
            meta["bom_agent_cardinality"] = {
                "ok": _card.get("ok"),
                "agent_create_count": _card.get("agent_create_count"),
                "team_create_count": _card.get("team_create_count"),
                "max_agent_create": _card.get("max_agent_create"),
                "waived": _card.get("waived"),
            }
            if not _card.get("ok"):
                meta["ok"] = False
                _blocking = list(meta.get("contract_blocking") or [])
                _blocking.append(FAIL_BOM_MULTI_AGENT)
                for _mm in _card.get("mismatches") or []:
                    if isinstance(_mm, dict) and _mm.get("fail_code"):
                        _blocking.append(str(_mm["fail_code"]))
                meta["contract_blocking"] = list(dict.fromkeys(_blocking))
                meta["bom_agent_cardinality"]["mismatches"] = list(
                    _card.get("mismatches") or []
                )[:5]
        except Exception:
            logging.getLogger("aiplat.factory_sanitize").debug(
                "bom agent cardinality check skipped", exc_info=True
            )
        # 构建期质量：responsibility ≥80（SKILL 合同）；短则记警告，不编造补字
        _short_resp: List[Dict[str, Any]] = []
        for _a in obj.get("agents") or []:
            if not isinstance(_a, dict):
                continue
            _resp = str(_a.get("responsibility") or "").strip()
            _an = str(_a.get("name") or _a.get("id") or "").strip()
            if _an and len(_resp) < 80:
                _short_resp.append({"name": _an, "len": len(_resp), "min": 80})
        if _short_resp:
            meta["agents_responsibility_short"] = _short_resp[:20]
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


def _ingress_skill_for_agent_name(man: Dict[str, Any], agent_name: str) -> str:
    """Agent 名 → 可 skill_invoke 的 ingress skill（与 fix_plan 同源启发式）。

    Args:
        man: agent_manifest。
        agent_name: agents[].name。
    """
    an = str(agent_name or "").strip()
    if not an:
        return ""
    try:
        from core.harness.execution.factory_fix_plan import ingress_skill_for_agent

        return str(ingress_skill_for_agent(an, man) or "").strip()
    except Exception:
        logging.getLogger(__name__).debug(
            "ingress_skill_for_agent import/call skipped", exc_info=True
        )
    routing = man.get("skill_routing") if isinstance(man.get("skill_routing"), dict) else {}
    ub = man.get("ui_bindings") if isinstance(man.get("ui_bindings"), dict) else {}
    upload = str(ub.get("file_upload") or ub.get("data_form") or "").strip()
    if upload and upload in routing and upload != an:
        return upload
    for k, v in routing.items():
        if str(v).strip() == an and str(k).strip() and str(k).strip() != an:
            return str(k).strip()
    return ""


def normalize_test_case_agent_as_skill_targets(
    questions: List[Any],
    *,
    agent_app_src: Any = None,
    routing_src: Any = None,
) -> Tuple[List[Any], Dict[str, Any]]:
    """把 test_questions 里误写的 Agent 名改成 skill_routing key。

    Args:
        questions: test_questions 列表。
        agent_app_src: agent_app / manifest。
        routing_src: 可选 routing 来源（回落 agent_app）。

    Returns:
        ``(questions, meta)``；meta 含 ``rewritten`` 计数。
    """
    meta: Dict[str, Any] = {"rewritten": 0, "remaps": {}}
    try:
        from core.harness.execution.factory_fix_plan import (
            is_agent_as_skill_target,
            parse_agent_manifest,
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "agent_as_skill helpers unavailable", exc_info=True
        )
        return questions, meta

    man = parse_agent_manifest(agent_app_src if agent_app_src is not None else routing_src)
    if not man:
        man = parse_agent_manifest(routing_src)
    if not man:
        return questions, meta

    out: List[Any] = []
    for q in questions or []:
        if not isinstance(q, dict):
            out.append(q)
            continue
        q2 = dict(q)
        changed = False
        for key in ("target_skill", "skill"):
            sk = str(q2.get(key) or "").strip()
            if sk and is_agent_as_skill_target(sk, man):
                ingress = _ingress_skill_for_agent_name(man, sk)
                if ingress and ingress != sk:
                    q2[key] = ingress
                    meta["remaps"][sk] = ingress
                    meta["rewritten"] = int(meta["rewritten"]) + 1
                    changed = True
        inv = q2.get("invoke")
        if isinstance(inv, dict):
            inv2 = dict(inv)
            sk = str(inv2.get("skill") or "").strip()
            if sk and is_agent_as_skill_target(sk, man):
                ingress = _ingress_skill_for_agent_name(man, sk)
                if ingress and ingress != sk:
                    inv2["skill"] = ingress
                    q2["invoke"] = inv2
                    meta["remaps"][sk] = ingress
                    meta["rewritten"] = int(meta["rewritten"]) + 1
                    changed = True
            elif changed:
                q2["invoke"] = inv2 if inv2 != inv else inv
        out.append(q2)
    return out, meta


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


def _default_skill_for_role(role: str) -> str:
    """Path0 ``default_by_role[role]``；catalog 不可用时空串（Harness 勿写死实名）。"""
    try:
        from core.harness.maintenance.asset_boundary import (
            default_platform_skill_for_role,
        )

        return str(default_platform_skill_for_role(role) or "").strip()
    except Exception:
        logging.getLogger(__name__).debug(
            "default skill for role unavailable role=%s", role, exc_info=True
        )
        return ""


def _default_aggregator_skill() -> str:
    """Path0 ``default_by_role[aggregator]`` 快捷入口。"""
    return _default_skill_for_role("aggregator")


def _skills_for_role(role: str) -> Set[str]:
    """Path0 role → canonical+alias 名集合。"""
    try:
        from core.harness.maintenance.asset_boundary import platform_media_skills_for_role

        return {str(x) for x in platform_media_skills_for_role(role) if str(x).strip()}
    except Exception:
        logging.getLogger(__name__).debug(
            "skills_for_role unavailable role=%s", role, exc_info=True
        )
        return set()


def _skill_has_role(name: str, role: str) -> bool:
    """``name``（或其 Path0 resolve）是否属给定 role。"""
    sn = str(name or "").strip()
    if not sn:
        return False
    names = _skills_for_role(role)
    if sn in names:
        return True
    try:
        from core.apps.multimodal.media_pack_api import resolve_media_handler_name

        canon = resolve_media_handler_name(sn) or sn
    except Exception:
        canon = sn
    return bool(canon and canon in names)


def _is_qa_skill_name(name: str) -> bool:
    """问答 / chat Skill：Path0 role=qa，或 ``*_qa`` 命名约定。"""
    s = str(name or "").strip()
    if not s:
        return False
    if s.endswith("_qa") or s.endswith("-qa"):
        return True
    return _skill_has_role(s, "qa")


def _is_report_like_skill(name: str) -> bool:
    sn = str(name or "").strip()
    if not sn:
        return False
    try:
        from core.harness.maintenance.asset_boundary import platform_media_skills_for_role

        if sn in platform_media_skills_for_role("aggregator"):
            return True
    except Exception:
        logging.getLogger(__name__).debug(
            "aggregator role lookup skipped", exc_info=True
        )
    toks = set(re.findall(r"[a-z0-9]+", sn.lower()))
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
    """Invent 报告壳：读 ``factory_sanitize/report_skill_generic.SKILL.md``（非 harness 内嵌）。

    Args:
        app_name: 应用目录名。
        skill_name: 写入 FILE 路径与 frontmatter name 的 skill 名。
    """
    path = f"~/.aiplat/apps/{app_name}/skills/{skill_name}/SKILL.md"
    sk = str(skill_name or "report_export").strip() or "report_export"
    body = _load_factory_sanitize_skill_body("report_skill_generic", app_name=app_name) or ""
    if body:
        body = body.replace("{{skill_name}}", sk)
        body = re.sub(r"(?m)^name:\s*.*$", f"name: {sk}", body, count=1)
    else:
        # 种子缺失时最小壳，避免空 FILE
        body = (
            f"---\nname: {sk}\ndescription: report export\n"
            "execution_type: prompt\nstatus: enabled\n---\n# Report export\n"
        )
    if not body.endswith("\n"):
        body += "\n"
    return f"## FILE: {path}\n{body}"


# --- Platform catalog Skill contracts（校验器在 apps/multimodal pack；harness 只派发） ---


def _media_role_contract_ok(role: str, body: str) -> bool:
    """委托 ``media_pack_contract_ok``（Path0 合同启发式不进 harness）。

    Args:
        role: Path0 role（ingress/vision/speech/subtitle/aggregator）。
        body: SKILL.md 正文。

    Returns:
        True 表示契约通过；未知 role / 导入失败时 False（勿静默放行）。
    """
    try:
        from core.apps.multimodal.media_pack_contracts import media_pack_contract_ok

        ok = media_pack_contract_ok(role, body)
    except Exception:
        return False
    if ok is None:
        return False
    return bool(ok)


def _downloader_contract_ok(body: str) -> bool:
    """ingress 契约（pack validator）。"""
    return _media_role_contract_ok("ingress", body)


def _report_contract_ok(body: str) -> bool:
    """aggregator 契约（pack validator）。"""
    return _media_role_contract_ok("aggregator", body)


def _frame_contract_ok(body: str) -> bool:
    """vision 契约（pack validator）。"""
    return _media_role_contract_ok("vision", body)


def _speech_contract_ok(body: str) -> bool:
    """speech 契约（pack validator）。"""
    return _media_role_contract_ok("speech", body)


def _subtitle_contract_ok(body: str) -> bool:
    """subtitle 契约（pack validator）。"""
    return _media_role_contract_ok("subtitle", body)


def _factory_canonical_rewrite_enabled() -> bool:
    """Force/extra flag for Path0 contract SSOT rewrite (Path0 already rewrites by default).

    Returns:
        True when ``AIPLAT_FACTORY_CANONICAL_REWRITE`` is 1/true/yes/on.
    """
    return (os.environ.get("AIPLAT_FACTORY_CANONICAL_REWRITE") or "").strip().lower() in (
        "1",
        "true",
        "yes",
        "on",
    )


def _factory_path0_contract_block_only() -> bool:
    """Debug: Path0 契约不过只 blocking、不套平台 SSOT（默认关闭）。

    Returns:
        True when ``AIPLAT_FACTORY_PATH0_CONTRACT_BLOCK=1``.
    """
    return (os.environ.get("AIPLAT_FACTORY_PATH0_CONTRACT_BLOCK") or "").strip().lower() in (
        "1",
        "true",
        "yes",
        "on",
    )


def ensure_platform_media_skill_contracts(raw: str) -> Tuple[str, Dict[str, Any]]:
    """Align Path0-bound SKILL.md to platform handler contracts (SSOT).

    北极星区分：
    - **bind 平台媒体 catalog**：契约归平台，不过则套 ``factory_sanitize`` 种子（不是替角色交 create）。
    - **自建非 Path0 Skill**：不在此函数整文件替写。
    调试：``AIPLAT_FACTORY_PATH0_CONTRACT_BLOCK=1`` → 只 blocking 不套 SSOT。

    Args:
        raw: Agent 工程原始 FILE 块文本。

    Returns:
        (文本, meta)：``rewritten`` 为套用了平台契约的 skill；仅 debug block 模式才有 ``contract_blocking``。
    """
    meta: Dict[str, Any] = {
        "ok": True,
        "rewritten": [],
        "blocked": [],
        "contract_blocking": [],
        "unchanged": 0,
        "rewrite_mode": "path0_bind_ssot",
    }
    if not _media_pack_active():
        return raw, {**meta, "ok": True, "reason": "media_pack_disabled", "skipped": True}
    text = _repair_glued_file_headers(strip_reasoning_preamble(raw))
    parts = re.split(r"(?m)^(#{2,4}\s*FILE:\s*[^\n]+)\n", text)
    if len(parts) == 1:
        return text, {**meta, "ok": False, "reason": "no_file_blocks"}

    app_name = "app"
    m_app = re.search(r"apps/([^/]+)/", text)
    if m_app:
        app_name = m_app.group(1)

    block_only = _factory_path0_contract_block_only()
    if block_only:
        meta["rewrite_mode"] = "block"
    elif _factory_canonical_rewrite_enabled():
        meta["rewrite_mode"] = "canonical_rewrite"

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
            from core.apps.multimodal.media_pack_api import resolve_media_handler_name

            canon = resolve_media_handler_name(stem) or stem
        except Exception:
            canon = stem
        new_body = body
        fail_name = ""
        fail_role = ""
        # 契约校验按 Path0 role 派发；启发式在 apps/multimodal pack
        _roles_for_canon: List[str] = []
        try:
            from core.apps.multimodal.media_pack_api import (
                list_platform_media_skill_names,
            )

            _rm = (list_platform_media_skill_names().get("roles") or {}).get(canon) or []
            _roles_for_canon = [str(x) for x in _rm]
        except Exception:
            _roles_for_canon = []
        try:
            from core.apps.multimodal.media_pack_contracts import media_pack_contract_roles

            _contract_roles = list(media_pack_contract_roles())
        except Exception:
            _contract_roles = ["ingress", "aggregator", "vision", "speech", "subtitle"]
        for _role in _contract_roles:
            if _role not in _roles_for_canon:
                continue
            if not _media_role_contract_ok(_role, body):
                fail_name, fail_role = canon, _role
                break

        if fail_name:
            if block_only:
                meta["blocked"].append(fail_name)
                meta["contract_blocking"].append(f"media_skill_contract:{fail_name}")
                meta["ok"] = False
            else:
                # Path0 bind：种子 SSOT（role → default_by_role → factory_sanitize）
                new_body = _pack_skill_contract_md(fail_role, app_name)
                if not new_body.strip():
                    meta["blocked"].append(fail_name)
                    meta["contract_blocking"].append(f"media_skill_contract:{fail_name}")
                    meta["ok"] = False
                else:
                    if not new_body.endswith("\n"):
                        new_body += "\n"
                    meta["rewritten"].append(fail_name)
                    changed = True
                    header = re.sub(
                        r"skills/[^/]+/SKILL\.md",
                        f"skills/{fail_name}/SKILL.md",
                        header,
                    )
        out_parts.append(header + "\n" + new_body)

    if not changed and not meta["blocked"]:
        meta["unchanged"] = 1
        return text, meta
    if not changed:
        return text, meta
    return "".join(out_parts), meta


def _agent_field_aliases() -> Dict[str, str]:
    """AGENT/测真字段别名表（YAML ``media_pack_field_policy.agent_field_aliases``）。"""
    try:
        from core.harness.maintenance.asset_boundary import get_media_pack_field_policy

        return dict(get_media_pack_field_policy().get("agent_field_aliases") or {})
    except Exception:
        logging.getLogger(__name__).debug("media pack field aliases load skipped", exc_info=True)
        return {}

# AGENT SOP 中的状态值短语（非整字段名）
_AGENT_SOP_PHRASE_ALIASES: Tuple[Tuple[str, str], ...] = (
    (r"speech_status\s*=\s*none", "speech_status=skipped"),
    (r"speech_status\s*∈\s*\{[^}]*\bnone\b", "speech_status ∈ {skipped"),
    # 对外任务五态：禁止 pending/processing/processed 作终态语义
    (r"(?i)\bstatus\s*[=:→]\s*`?pending`?", "status=queued"),
    (r"(?i)\bstatus\s*[=:→]\s*`?ready`?", "status=queued"),
    (r"(?i)\bstatus\s*[=:→]\s*`?processing`?", "status=running"),
    (r"(?i)\bstatus\s*[=:→]\s*`?analyzing`?", "status=running"),
    (r"(?i)\bstatus\s*[=:→]\s*`?processed`?", "status=running"),
    (r"(?i)\btask_status\s*[=:→]\s*`?pending`?", "task_status=queued"),
    (r"(?i)\btask_status\s*[=:→]\s*`?processing`?", "task_status=running"),
    (r"(?i)\btask_status\s*[=:→]\s*`?processed`?", "task_status=running"),
    (r"(?i)成功\s*→\s*`?pending`?", "成功 → `queued`"),
    (r"(?i)进行中\s*→\s*`?processing`?", "进行中 → `running`"),
)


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


def _skill_input_schema_keys(body: str) -> set:
    """Extract top-level input_schema field names from a SKILL.md body.

    Args:
        body: SKILL.md 全文。

    Returns:
        input_schema 顶层键集合。
    """
    m = re.search(r"(?ms)^input_schema:\n((?:[ \t]+.+\n)*)", body or "")
    if not m:
        return set()
    keys = set()
    for line in m.group(1).splitlines():
        km = re.match(r"^  ([A-Za-z_][\w]*)\s*:", line)
        if km:
            keys.add(km.group(1))
    return keys


def _sop_input_key_aliases() -> Dict[str, str]:
    """SOP/UI 入参别名（YAML ``media_pack_field_policy.sop_input_key_aliases``）。"""
    try:
        from core.harness.maintenance.asset_boundary import get_media_pack_field_policy

        return dict(get_media_pack_field_policy().get("sop_input_key_aliases") or {})
    except Exception:
        logging.getLogger(__name__).debug("sop input key aliases load skipped", exc_info=True)
        return {}

# 入库 Skill 缺省入参（轻量补键，非整文件替写）
_INGRESS_OPTIONAL_INPUT_SNIPPET = """  source_url:
    type: string
    required: false
    description: HTTP(S) media URL
  file_path:
    type: string
    required: false
    description: uploaded or local media path (not returned to clients)
  file_ref:
    type: string
    required: false
    description: alias of file_path
"""


def _ensure_ingress_input_schema_keys(body: str) -> Tuple[str, List[str]]:
    """Ensure downloader-like Skill declares source_url/file_path input keys.

    Args:
        body: SKILL.md 正文。

    Returns:
        (新正文, 补入的键名列表)。
    """
    keys = _skill_input_schema_keys(body)
    need: List[str] = []
    if "source_url" not in keys and "url" not in keys:
        need.append("source_url")
    if "file_path" not in keys and "file_ref" not in keys and "upload_file_path" not in keys:
        need.append("file_path")
    if not need:
        return body or "", []
    text = body or ""
    m = re.search(r"(?ms)^(input_schema:\n)", text)
    if not m:
        # 无 input_schema 时插在 frontmatter 后或文首
        inject = "input_schema:\n" + _INGRESS_OPTIONAL_INPUT_SNIPPET
        if text.lstrip().startswith("---"):
            end = text.find("\n---", 3)
            if end > 0:
                end2 = end + 4
                return text[:end2] + "\n" + inject + text[end2:], need
        return inject + text, need
    # 插到 input_schema: 下一行
    insert_at = m.end()
    return text[:insert_at] + _INGRESS_OPTIONAL_INPUT_SNIPPET + text[insert_at:], need


def _rewrite_agent_task_status_vocab(body: str) -> Tuple[str, List[str]]:
    """Rewrite legacy task-status tokens in AGENT SOP to PRD five-state vocab.

    Args:
        body: AGENT.md 正文。

    Returns:
        (改写后正文, 改写说明列表)。
    """
    notes: List[str] = []
    nb = body or ""
    # backtick-quoted status tokens in state-machine sections
    repls = (
        ("`pending`", "`queued`", "pending→queued"),
        ("`ready`", "`queued`", "ready→queued"),
        ("`processing`", "`running`", "processing→running"),
        ("`analyzing`", "`running`", "analyzing→running"),
        ("`processed`", "`running`", "processed→running"),
        ('"pending"', '"queued"', "pending→queued"),
        ('"processing"', '"running"', "processing→running"),
        ('"processed"', '"running"', "processed→running"),
        ("'pending'", "'queued'", "pending→queued"),
        ("'processing'", "'running'", "processing→running"),
        ("'processed'", "'running'", "processed→running"),
    )
    for old, new, tag in repls:
        if old in nb:
            nb2 = nb.replace(old, new)
            if nb2 != nb:
                notes.append(tag)
                nb = nb2
    return nb, notes


def _team_description_needs_orchestrator_note(desc: str, stage_count: int) -> bool:
    """True when Team copy claims multi-stage but YAML has a single stage.

    Args:
        desc: team description 文案。
        stage_count: stages 列表长度。
    """
    if stage_count != 1:
        return False
    d = desc or ""
    multi_hints = ("多阶段", "多 stage", "并行流水线", "多 Agent 流水线", "多个阶段")
    orch_hints = ("Orchestrator 内", "orchestrator 内", "单 stage", "单stage", "内调用 Skill", "内调 Skill")
    if any(h in d for h in multi_hints) and not any(h in d for h in orch_hints):
        return True
    return False


def _field_owner_roles() -> Dict[str, Tuple[str, ...]]:
    """SOP 字段 → Path0 role（YAML ``media_pack_field_policy.field_owner_roles``）。"""
    try:
        from core.harness.maintenance.asset_boundary import get_media_pack_field_policy

        raw = get_media_pack_field_policy().get("field_owner_roles") or {}
        if not isinstance(raw, dict):
            return {}
        return {
            str(k): tuple(str(r) for r in (v if isinstance(v, (list, tuple)) else [v]))
            for k, v in raw.items()
            if str(k).strip()
        }
    except Exception:
        logging.getLogger(__name__).debug("field owner roles load skipped", exc_info=True)
        return {}


def _field_owner_skill_names(field: str) -> Tuple[str, ...]:
    """字段归属 Skill：按 role → Path0 default + aliases。"""
    roles = _field_owner_roles().get(str(field or "").strip()) or ()
    out: List[str] = []
    seen: set = set()
    for role in roles:
        d = _default_skill_for_role(role)
        if d and d not in seen:
            seen.add(d)
            out.append(d)
        for n in sorted(_skills_for_role(role)):
            if n not in seen:
                seen.add(n)
                out.append(n)
    return tuple(out)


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


def _rewrite_required_skills_list(body: str, skills: Sequence[str]) -> str:
    """将 AGENT.md frontmatter 的 ``required_skills`` 整表替换为 ``skills``（保序去重）。

    Args:
        body: AGENT.md 全文。
        skills: 目标 skill 名列表。

    Returns:
        替换后的全文；无 ``required_skills`` 块时原样返回。
    """
    names = [str(s).strip() for s in (skills or []) if str(s).strip()]
    if not names:
        return body or ""
    block = "\n".join(f"  - {n}" for n in names) + "\n"
    new_body, n = re.subn(
        r"(?ms)^required_skills:\s*\n(?:[ \t]+-[ \t]+[^\n]+\n?)+",
        f"required_skills:\n{block}",
        body or "",
        count=1,
    )
    return new_body if n else (body or "")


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


def _load_factory_sanitize_skill_body(
    stem: str, *, app_name: str = "app", skill_name: str = ""
) -> Optional[str]:
    """读 ``factory_sanitize/<stem>.SKILL.md`` 种子正文（媒体合同 SSOT；无则 None）。

    Args:
        stem: skill 目录名 / routing 键。
        app_name: 替换种子中 ``{{app_name}}``（effects 路径）。
        skill_name: 替换 ``{{skill_name}}``（invent 壳 frontmatter name）。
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
    if not text.strip():
        return None
    app = str(app_name or "app").strip() or "app"
    # 禁路径穿越：仅允许安全 app 名片段
    if "/" in app or ".." in app or "\\" in app:
        app = "app"
    sk = str(skill_name or "").strip() or name
    if "/" in sk or ".." in sk or "\\" in sk:
        sk = name
    return text.replace("{{app_name}}", app).replace("{{skill_name}}", sk)


def _media_pack_active() -> bool:
    """媒体垂直 pack 是否启用（``AIPLAT_MEDIA_PACK``；默认开）。

    Returns:
        False 时跳过 Path0 合同套种 / 媒体 sanitize 注入。
    """
    try:
        from core.apps.multimodal.media_pack_api import media_pack_enabled

        return bool(media_pack_enabled())
    except Exception:
        return True


def _is_path0_media_stem(stem: str) -> bool:
    """``stem`` 是否属 Path0 媒体 catalog（含 alias → canonical）。

    Args:
        stem: skill 目录名。
    """
    sn = str(stem or "").strip()
    if not sn:
        return False
    try:
        from core.apps.multimodal.media_pack_api import (
            list_platform_media_skill_names,
            resolve_media_handler_name,
        )

        cat = list_platform_media_skill_names() or {}
        names = {
            str(x).strip()
            for x in (cat.get("all") or cat.get("canonical") or [])
            if str(x).strip()
        }
        canon = str(resolve_media_handler_name(sn) or sn).strip()
        return sn in names or (canon in names if canon else False)
    except Exception:
        return False


def _pack_skill_contract_md(role: str, app_name: str = "app") -> str:
    """按 Path0 role 加载媒体合同 SKILL.md（种子真源，非 harness 内嵌）。

    Args:
        role: ingress / vision / speech / subtitle / aggregator / qa 等。
        app_name: 写入 effects 资源路径的应用名。

    Returns:
        SKILL.md 正文；pack 关闭 / catalog 或种子缺失时为空串。
    """
    if not _media_pack_active():
        return ""
    r = str(role or "").strip().lower()
    if r in ("aggregator", "completed_writer", "report"):
        sk = _default_aggregator_skill()
    else:
        sk = _default_skill_for_role(r)
    if not sk:
        return ""
    return str(_load_factory_sanitize_skill_body(sk, app_name=app_name) or "")


def normalize_agent_app_layout(
    raw: str, *, architecture: Any = None
) -> Tuple[str, Dict[str, Any]]:
    """归一 Agent FILE 路径，并在单 Agent 时与 BOM create 名对齐。

    - 扁平 ``apps/{app}/AGENT.md`` → ``apps/{app}/agents/{name}/AGENT.md``
    - 架构 BOM 仅 1 个 agent create 且产物仅 1 个 AGENT 时，强制改名为 BOM 名
      （防 LLM 自创名 vs BOM Agent 名漂移导致 bom_product_mismatch）

    Args:
        raw: agent_app 多 FILE 文本（可含 done/answer 外壳；本函数会 unwrap）。
        architecture: 可选 architecture 对象 / raw_output，用于提取 BOM agent 名。

    Returns:
        (修复后文本, meta)。
    """
    meta: Dict[str, Any] = {
        "ok": True,
        "flat_agent_paths_fixed": [],
        "agent_renamed_to_bom": None,
    }
    text = unwrap_factory_llm_envelope(str(raw or ""))
    prefix, blocks = _split_file_blocks(text)
    if not blocks:
        return text if text != raw else raw, {**meta, "ok": False, "reason": "no_file_blocks"}

    bom_agent = ""
    try:
        from core.harness.maintenance.asset_admit import extract_capability_bom

        creates = [
            str(b.get("name") or "").strip()
            for b in (extract_capability_bom(architecture) or [])
            if isinstance(b, dict)
            and str(b.get("kind") or "").lower() == "agent"
            and str(b.get("bind_or_create") or "create").lower() == "create"
            and str(b.get("name") or "").strip()
        ]
        if len(creates) == 1:
            bom_agent = creates[0]
    except Exception:
        logging.getLogger(__name__).debug(
            "normalize_agent_app_layout bom extract skipped", exc_info=True
        )

    agent_idxs: List[int] = []
    for i, (header, _body) in enumerate(blocks):
        if re.search(r"AGENT\.md", header, re.I):
            agent_idxs.append(i)

    # 单 Agent + BOM 名单点：统一改名
    rename_from = ""
    rename_to = bom_agent
    if bom_agent and len(agent_idxs) == 1:
        body0 = blocks[agent_idxs[0]][1]
        nm = re.search(r"(?m)^name:\s*(\S+)", body0)
        cur = (nm.group(1) if nm else "").strip()
        if cur and cur != bom_agent:
            rename_from = cur

    new_blocks: List[Tuple[str, str]] = []
    for i, (header, body) in enumerate(blocks):
        h = header
        b = body
        if re.search(r"AGENT\.md", header, re.I):
            nm = re.search(r"(?m)^name:\s*(\S+)", body)
            name = (nm.group(1) if nm else "").strip()
            if rename_from and name == rename_from:
                b = re.sub(
                    r"(?m)^name:\s*\S+",
                    f"name: {rename_to}",
                    b,
                    count=1,
                )
                name = rename_to
                meta["agent_renamed_to_bom"] = {
                    "from": rename_from,
                    "to": rename_to,
                }
            # 扁平路径 → agents/{name}/AGENT.md
            hm = re.match(r"(#{2,4}\s*FILE:\s*)(.+)$", header.strip())
            if hm and name:
                path = hm.group(2).strip().replace("\\", "/")
                if "/agents/" not in path and path.endswith("AGENT.md"):
                    # ~/.aiplat/apps/foo/AGENT.md 或 apps/foo/AGENT.md
                    m_app = re.search(r"((?:~/\.aiplat/)?apps/[^/]+)/AGENT\.md$", path)
                    if m_app:
                        new_path = f"{m_app.group(1)}/agents/{name}/AGENT.md"
                        h = f"{hm.group(1)}{new_path}"
                        meta["flat_agent_paths_fixed"].append(
                            {"from": path, "to": new_path}
                        )
                elif "/agents/" in path and rename_from:
                    # 目录名也跟着 BOM 名走
                    new_path = re.sub(
                        rf"/agents/{re.escape(rename_from)}/",
                        f"/agents/{rename_to}/",
                        path,
                    )
                    if new_path != path:
                        h = f"{hm.group(1)}{new_path}"
        elif "agent_manifest.json" in header and rename_from and rename_to:
            # manifest / routing 中的旧 Agent 名一并替换
            b2 = b.replace(rename_from, rename_to)
            if b2 != b:
                b = b2
        new_blocks.append((h, b))

    if rename_from and rename_to:
        # skill_routing 值、其它块中的旧名（保守：整文替换仅限标识符边界）
        rebuilt_parts: List[str] = []
        if prefix:
            rebuilt_parts.append(prefix)
        for h, b in new_blocks:
            if "agent_manifest.json" in h or re.search(r"AGENT\.md", h, re.I):
                rebuilt_parts.append(f"{h}\n{b}")
            else:
                b2 = re.sub(
                    rf"\b{re.escape(rename_from)}\b", rename_to, b
                )
                rebuilt_parts.append(f"{h}\n{b2}")
        out = "".join(
            p if p.endswith("\n") else p + "\n" for p in rebuilt_parts
        )
        return out, meta

    if meta["flat_agent_paths_fixed"]:
        out_parts: List[str] = []
        if prefix:
            out_parts.append(prefix)
        for h, b in new_blocks:
            out_parts.append(f"{h}\n{b}")
        out = "".join(p if p.endswith("\n") else p + "\n" for p in out_parts)
        return out, meta

    return text if text != raw else raw, meta


def prune_deployed_app_to_manifest(
    app_home: str, *, manifest: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """按当前 ``agent_manifest`` 剪掉历史孤儿 Agent/Skill 目录（工厂 deploy 用）。

    只删 ``agents/<name>/`` 与 ``skills/<name>/`` 中**未出现在本轮 manifest** 的目录；
    不删 tools/mcps。manifest 缺 agents 或 skill_routing 时安全跳过（防误杀）。
    若存在 ``agents/*/AGENT.md``，顺带删除根目录扁平 ``AGENT.md`` 残留。

    Args:
        app_home: 应用根（如 ``~/.aiplat/apps/<app_name>``）。
        manifest: 可选已解析 manifest；缺省读 ``app_home/agent_manifest.json``。

    Returns:
        ``{ok, removed_agents, removed_skills, removed_root_agent_md, skipped}``。
    """
    import os
    import shutil
    from pathlib import Path as _Path

    meta: Dict[str, Any] = {
        "ok": True,
        "removed_agents": [],
        "removed_skills": [],
        "removed_root_agent_md": False,
        "skipped": None,
    }
    root = _Path(os.path.expanduser(str(app_home or "").strip()))
    if not root.is_dir():
        meta["ok"] = False
        meta["skipped"] = "app_home_missing"
        return meta

    man = manifest
    if not isinstance(man, dict):
        mp = root / "agent_manifest.json"
        if not mp.is_file():
            meta["ok"] = False
            meta["skipped"] = "manifest_missing"
            return meta
        try:
            man = json.loads(mp.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            meta["ok"] = False
            meta["skipped"] = "manifest_unreadable"
            return meta
    if not isinstance(man, dict):
        meta["ok"] = False
        meta["skipped"] = "manifest_invalid"
        return meta

    keep_agents: set = set()
    for a in man.get("agents") or []:
        if isinstance(a, dict):
            n = str(a.get("name") or a.get("id") or "").strip()
            if n:
                keep_agents.add(n)
    routing = man.get("skill_routing") if isinstance(man.get("skill_routing"), dict) else {}
    keep_skills: set = {str(k).strip() for k in routing.keys() if str(k).strip()}
    for a in man.get("agents") or []:
        if not isinstance(a, dict):
            continue
        for sk in a.get("skills") or []:
            s = str(sk).strip()
            if s:
                keep_skills.add(s)
    cat = man.get("skills")
    if isinstance(cat, dict):
        keep_skills |= {str(k).strip() for k in cat.keys() if str(k).strip()}

    # 安全闸：没有任何 keep 集合时不剪（避免空 manifest 清空目录）
    if not keep_agents and not keep_skills:
        meta["ok"] = False
        meta["skipped"] = "empty_keep_set"
        return meta

    agents_dir = root / "agents"
    if keep_agents and agents_dir.is_dir():
        for p in sorted(agents_dir.iterdir()):
            if not p.is_dir():
                continue
            if p.name in keep_agents:
                continue
            try:
                shutil.rmtree(p)
                meta["removed_agents"].append(p.name)
            except OSError as e:
                logging.getLogger(__name__).warning(
                    "prune orphan agent failed %s: %s", p, e
                )

    skills_dir = root / "skills"
    if keep_skills and skills_dir.is_dir():
        for p in sorted(skills_dir.iterdir()):
            if not p.is_dir():
                continue
            if p.name in keep_skills:
                continue
            try:
                shutil.rmtree(p)
                meta["removed_skills"].append(p.name)
            except OSError as e:
                logging.getLogger(__name__).warning(
                    "prune orphan skill failed %s: %s", p, e
                )

    # 扁平根 AGENT.md：本轮已有 agents/<name>/AGENT.md 时删除残留
    root_agent = root / "AGENT.md"
    if root_agent.is_file() and keep_agents:
        has_nested = any(
            (agents_dir / n / "AGENT.md").is_file() for n in keep_agents
        )
        if has_nested:
            try:
                root_agent.unlink()
                meta["removed_root_agent_md"] = True
            except OSError as e:
                logging.getLogger(__name__).warning(
                    "prune root AGENT.md failed: %s", e
                )

    return meta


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
        "status_vocab_rewrites": [],
        "team_description_rewritten": False,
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

    # 入库 Skill：轻量补 file_path/source_url（避免 LLM 漏键 + local_path 分发假拦）
    meta.setdefault("ingress_keys_injected", [])
    try:
        from core.apps.multimodal.media_pack_api import resolve_media_handler_name
    except Exception:
        resolve_media_handler_name = lambda n: None  # type: ignore
    for i, (header, body) in enumerate(list(blocks)):
        m_skill = re.search(r"skills/([^/]+)/SKILL\.md", header)
        if not m_skill:
            continue
        stem = m_skill.group(1)
        canon = resolve_media_handler_name(stem) or stem
        if not _skill_has_role(canon, "ingress"):
            continue
        new_body, injected = _ensure_ingress_input_schema_keys(body)
        if injected:
            blocks[i] = (header, new_body)
            skill_by_stem[stem] = new_body
            meta["ingress_keys_injected"].append({"skill": stem, "keys": injected})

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
        for old, new in _agent_field_aliases().items():
            if old not in nb:
                continue
            nb2 = re.sub(rf"`{re.escape(old)}`", f"`{new}`", nb)
            nb2 = re.sub(rf"\b{re.escape(old)}\b", new, nb2)
            if nb2 != nb:
                meta["field_aliases"].append(
                    {"agent": aname, "from": old, "to": new}
                )
                nb = nb2
        for pat, repl in _AGENT_SOP_PHRASE_ALIASES:
            nb2 = re.sub(pat, repl, nb)
            if nb2 != nb:
                meta["field_aliases"].append(
                    {"agent": aname, "from": pat, "to": repl, "kind": "phrase"}
                )
                nb = nb2
        # 对外五态词表：`pending`/`processing`/`processed` → queued/running
        nb2, vocab_notes = _rewrite_agent_task_status_vocab(nb)
        if vocab_notes:
            meta["status_vocab_rewrites"].append(
                {"agent": aname, "notes": vocab_notes}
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
        if any(_is_qa_skill_name(sk) for sk in req):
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
            _agg_sk = _default_aggregator_skill() or "aggregator"
            nb = body.replace(
                "将任务状态置 `completed`（**唯一终态写入点**）",
                "确认 `report_agent` 已回传 RESULT；任务级 `completed` 仅由 aggregator/"
                f"`{_agg_sk}` 写入（编排侧只查询，不抢写终态）",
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
        # agents[].skills ≡ skill_routing 中指向该 agent 的键（补漏写）
        for a in agents_list:
            if not isinstance(a, dict):
                continue
            an = str(a.get("name") or a.get("id") or "").strip()
            if not an:
                continue
            owned = [
                str(sk)
                for sk, owner in routing.items()
                if str(owner or "").strip() == an and str(sk).strip()
            ]
            cur = [str(x).strip() for x in (a.get("skills") or []) if str(x).strip()]
            merged: List[str] = []
            seen_m: set = set()
            for sk in cur + owned:
                if sk and sk not in seen_m:
                    seen_m.add(sk)
                    merged.append(sk)
            if merged != cur:
                a["skills"] = merged
                meta["manifest_agents_skills_aligned"] = True
        man["agents"] = agents_list
        man["skill_routing"] = routing

    # 构建期：AGENT.md required_skills ≡ skill_routing 指向该 agent 的键（补漏写）
    for aname, (aidx, body) in list(agents_fm.items()):
        owned = [
            str(sk)
            for sk, owner in routing.items()
            if str(owner or "").strip() == aname and str(sk).strip()
        ]
        if not owned:
            continue
        cur = _agent_required_skills(body)
        merged_req: List[str] = []
        seen_r: set = set()
        for sk in cur + owned:
            if sk and sk not in seen_r:
                seen_r.add(sk)
                merged_req.append(sk)
        if merged_req == cur:
            continue
        new_body = _rewrite_required_skills_list(body, merged_req)
        if new_body != body:
            agents_fm[aname] = (aidx, new_body)
            blocks[aidx] = (blocks[aidx][0], new_body)
            meta["agent_required_skills_aligned"] = True

    # 为什么：Agent 阶段常写 skill_routing/required_skills 却漏 SKILL.md FILE；
    # 对有 factory_sanitize 种子的平台媒体 skill 注入 FILE，避免缺 FILE 假阻断。
    # pack 关闭时不注入 Path0 媒体种子（非媒体工厂安装面可选）。
    needed_stems: set = set(routing.keys())
    for _aname, (_idx, body) in agents_fm.items():
        needed_stems |= set(_agent_required_skills(body))
    missing_stems = sorted(sk for sk in needed_stems if sk and sk not in skill_by_stem)
    if missing_stems:
        app_root = _infer_agent_app_root(blocks, man)
        pack_on = _media_pack_active()
        for sk in missing_stems:
            if not pack_on and _is_path0_media_stem(sk):
                continue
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
        for fld in _field_owner_roles():
            if fld not in fields and fld not in body:
                continue
            owners = _field_owner_skill_names(fld)
            # 别名已改写后仍可能残留旧键名检查
            check_fld = _agent_field_aliases().get(fld, fld)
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
                # acoustic_labels 对象已声明时，语种/说话人/情绪视为嵌套满足（字段属 pack）
                try:
                    from core.apps.multimodal.media_pack_api import (
                        media_acoustic_nested_fields,
                    )

                    _nested = media_acoustic_nested_fields()
                except Exception:
                    _nested = frozenset()
                try:
                    from core.apps.multimodal.media_pack_api import (
                        media_acoustic_labels_key,
                    )

                    _ac_key = media_acoustic_labels_key()
                except Exception:
                    _ac_key = ""
                if _ac_key and check_fld in _nested and _ac_key in out_keys:
                    continue
                meta["blocking"].append(
                    f"agent:{aname} field `{fld}` not in {owner}.output_schema"
                )

    # Validate: SOP/分发键 ⊆ 下游 Skill input_schema（含别名表）
    # 为什么：Orchestrator 会同时写入库键(file_path/source_url)与分析键(media_ref)；
    # 禁止把全文键拿去对每个 required_skill 做笛卡尔积 —— 否则 frame/subtitle
    # 会被误拦「file_path not in input_schema」。入库键只校验声明了入库入参的 Skill。
    _INGRESS_DISPATCH_KEYS = frozenset(
        {
            "upload_file_path",
            "file_path",
            "file_ref",
            "source_url",
            "source_type",
            "local_path",
            "video_url",
        }
    )
    _INGRESS_SCHEMA_MARKERS = frozenset(
        {
            "file_path",
            "file_ref",
            "upload_file_path",
            "source_url",
            "source_type",
        }
    )
    _MEDIA_DISPATCH_KEYS = frozenset(
        {"media_ref", "media_path", "video_path"}
    )
    for aname, (_idx, body) in agents_fm.items():
        req = set(_agent_required_skills(body))
        keys = set(re.findall(r"`([a-z][a-z0-9_]{2,})`", body or ""))
        for m in re.finditer(
            r"(?:传入|携带|分发|参数)[：:\s]*`?([a-z][a-z0-9_]{2,})`?",
            body or "",
        ):
            keys.add(m.group(1))
        for sk in req:
            if sk not in skill_by_stem:
                continue
            in_keys = _skill_input_schema_keys(skill_by_stem[sk])
            if not in_keys:
                continue
            is_ingress_skill = bool(in_keys & _INGRESS_SCHEMA_MARKERS)
            is_media_skill = bool(in_keys & {"media_ref", "video_path", "media_path"})
            suspect = {
                k
                for k in keys
                if k in (_INGRESS_DISPATCH_KEYS | _MEDIA_DISPATCH_KEYS)
            }
            for k in sorted(suspect):
                canon = _sop_input_key_aliases().get(k, k)
                if k in in_keys or canon in in_keys:
                    continue
                # 入库键：仅对 downloader/ingress Skill 硬拦；processor 忽略
                if k in _INGRESS_DISPATCH_KEYS or canon in _INGRESS_DISPATCH_KEYS:
                    if not is_ingress_skill:
                        continue
                # 媒体路径键：仅对声明 media_ref/video_path 的 Skill 硬拦
                elif k in _MEDIA_DISPATCH_KEYS or canon in _MEDIA_DISPATCH_KEYS:
                    if not is_media_skill:
                        continue
                # 别名族任一已在 schema → 放行（local_path/upload_file_path → file_path）
                alias_family = {
                    a
                    for a, c in _sop_input_key_aliases().items()
                    if c == canon
                } | {canon, k}
                if alias_family & in_keys:
                    continue
                if k in ("upload_file_path", "local_path"):
                    meta["blocking"].append(
                        f"agent:{aname} dispatch key `{k}` "
                        f"not in {sk}.input_schema (use file_path / file_ref)"
                    )
                else:
                    meta["blocking"].append(
                        f"agent:{aname} dispatch key `{k}` not in {sk}.input_schema"
                    )

    # 残留对外状态词（rewrite 后仍出现赋值语义）→ blocking
    _LEGACY_STATUS = ("pending", "processing", "processed")
    for aname, (_idx, body) in agents_fm.items():
        for tok in _LEGACY_STATUS:
            if re.search(
                rf"(?i)(?:status|task_status)\s*[=:→]\s*[`'\"]?{tok}[`'\"]?",
                body or "",
            ):
                meta["blocking"].append(
                    f"agent:{aname} legacy task status `{tok}` "
                    "(want queued|running|completed|completed_with_skips|failed)"
                )

    # Team YAML：单 stage 却写多阶段文案 → 改写 description
    for ti, (header, body) in enumerate(list(blocks)):
        if "team.yaml" not in header and "team.yml" not in header:
            continue
        doc = None
        try:
            import yaml  # type: ignore

            doc = yaml.safe_load(body) if (body or "").strip() else None
        except Exception:
            doc = None
        if isinstance(doc, dict):
            stages = doc.get("stages")
            stage_count = len(stages) if isinstance(stages, list) else 0
            desc = str(doc.get("description") or "")
        else:
            stages_m = re.search(r"(?ms)^stages:\s*\n((?:[ \t]+-.+\n)+)", body or "")
            stage_count = (
                len(re.findall(r"(?m)^[ \t]+-", stages_m.group(1))) if stages_m else 0
            )
            desc_m = re.search(r"(?m)^description:\s*[>\-|]*\s*(.+)$", body or "")
            desc = desc_m.group(1).strip() if desc_m else ""
        if not _team_description_needs_orchestrator_note(desc, stage_count):
            continue
        note = "单 stage，流水线在 Orchestrator 内调用 Skills"
        if isinstance(doc, dict):
            doc["description"] = f"{desc.rstrip()}；{note}" if desc else note
            try:
                import yaml  # type: ignore

                new_body = yaml.safe_dump(doc, allow_unicode=True, sort_keys=False)
            except Exception:
                new_body = re.sub(
                    r"(?m)^description:\s*.*$",
                    f"description: {note}",
                    body or "",
                    count=1,
                )
        elif re.search(r"(?m)^description:", body or ""):
            new_body = re.sub(
                r"(?m)^description:\s*.*$",
                f"description: {note}",
                body or "",
                count=1,
            )
        else:
            new_body = f"description: {note}\n" + (body or "")
        if not new_body.endswith("\n"):
            new_body += "\n"
        blocks[ti] = (header, new_body)
        meta["team_description_rewritten"] = True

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
        from core.apps.multimodal.media_pack_api import (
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
        from core.apps.multimodal.media_pack_api import (  # noqa: F401 — catalog probe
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


def _media_body_hints(kind: str) -> tuple:
    """媒体 SKILL 正文启发式（pack）；关 pack 时空。"""
    try:
        from core.apps.multimodal.media_pack_api import media_skill_body_hints

        return tuple(media_skill_body_hints(kind))
    except Exception:
        return ()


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


def _looks_like_mislabeled_ingress_as_qa(stem: str, body: str) -> bool:
    """True when FILE path is ingress role but SOP is Q&A, not ingest.

    Args:
        stem: skill 目录名。
        body: SKILL.md 正文。
    """
    if not _skill_has_role(stem, "ingress"):
        return False
    qa_h, dl_h = _media_body_hints("qa"), _media_body_hints("download")
    if not qa_h:
        return False
    qa = _body_score(body, qa_h)
    dl = _body_score(body, dl_h) if dl_h else 0
    return qa >= 2 and qa > dl


def _merge_skill_bodies(stem: str, body_a: str, body_b: str) -> str:
    """Prefer richer body; for speech-role skills merge ASR + acoustic scopes."""
    if not body_a:
        return body_b
    if not body_b:
        return body_a
    if not _skill_has_role(stem, "speech"):
        return body_a if len(body_a) >= len(body_b) else body_b

    asr_h = _media_body_hints("speech_asr")
    ac_h = _media_body_hints("speech_acoustic")
    if not asr_h and not ac_h:
        return body_a if len(body_a) >= len(body_b) else body_b

    def _has(body: str, hints: tuple) -> bool:
        return bool(hints) and _body_score(body, hints) > 0

    a_asr, b_asr = _has(body_a, asr_h), _has(body_b, asr_h)
    a_ac, b_ac = _has(body_a, ac_h), _has(body_b, ac_h)
    # Complementary pair → keep ASR-leaning as base, append acoustic desc clause
    if (a_asr and b_ac and not a_ac) or (b_asr and a_ac and not b_ac):
        primary = body_a if a_asr else body_b
        secondary = body_b if a_asr else body_a
        if _has(primary, ac_h):
            return primary
        sec_desc = ""
        m = re.search(r"(?m)^description:\s*(.+)$", secondary)
        if m:
            sec_desc = m.group(1).strip()
        try:
            from core.apps.multimodal.media_pack_api import (
                media_speech_merge_acoustic_clause,
                media_speech_merge_desc_markers,
            )

            clause = media_speech_merge_acoustic_clause()
            markers = media_speech_merge_desc_markers()
        except Exception:
            clause, markers = "", ()
        if not clause:
            return body_a if len(body_a) >= len(body_b) else body_b
        if sec_desc and any(x.lower() in sec_desc.lower() for x in markers):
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
            try:
                from core.harness.maintenance.asset_boundary import (
                    is_invent_lifecycle_skill_name,
                    remap_target_for_invent_lifecycle,
                )

                _invent_lc = is_invent_lifecycle_skill_name(stem)
            except Exception:
                _invent_lc = False
            if _invent_lc:
                # Drop invent lifecycle FILE；进度/终态归 Path0 aggregator role
                meta["dropped_lifecycle_skills"].append(stem)
                _tgt = ""
                try:
                    _tgt = str(remap_target_for_invent_lifecycle() or "").strip()
                except Exception:
                    _tgt = ""
                if _tgt:
                    remap[stem] = _tgt
                continue
            if _looks_like_mislabeled_ingress_as_qa(stem, body):
                # Path rename only — do NOT remap ingress globally yet
                # (a real ingest skill may still exist under the same stem).
                _qa = _default_skill_for_role("qa")
                _ing = _default_skill_for_role("ingress") or stem
                if _qa:
                    stem = _qa
                    header = re.sub(
                        r"skills/[^/]+/SKILL\.md",
                        f"skills/{_qa}/SKILL.md",
                        header,
                    )
                    body = _set_skill_frontmatter_name(body, _qa)
                    meta["renamed"][f"{_ing}→{_qa}"] = True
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
            if (
                _skill_has_role(stem, "speech")
                and merged != prev[1]
                and merged != body
            ):
                meta["merged_speech"] = True
            meta["deduped_stems"].append({"dropped_dup_path": stem})
            by_stem[stem] = (header, merged)

    # Only remap ingress→qa when no real ingress FILE remains
    _ing_def = _default_skill_for_role("ingress")
    _qa_def = _default_skill_for_role("qa")
    if (
        qa_from_downloader
        and _ing_def
        and _qa_def
        and not any(_skill_has_role(s, "ingress") for s in by_stem)
    ):
        remap[_ing_def] = _qa_def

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
                from core.apps.multimodal.media_pack_api import is_prompt_only_skill_name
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
            # progress_poller ↔ aggregator role Skill 双写一致（有报告时强制）
            ub = man.get("ui_bindings")
            report_stem = None
            try:
                from core.harness.maintenance.asset_boundary import (
                    platform_media_skills_for_role,
                )

                _agg = platform_media_skills_for_role("aggregator")
            except Exception:
                _agg = set()
            for cand in sorted(_agg):
                if cand in file_stems:
                    report_stem = cand
                    break
            if report_stem is None:
                _def = _default_aggregator_skill()
                if _def and _def in file_stems:
                    report_stem = _def
            if report_stem is None:
                for st in file_stems:
                    if _is_report_like_skill(st):
                        report_stem = st
                        break
            if isinstance(ub, dict) and report_stem:
                prog = str(ub.get("progress_poller") or "")
                dash = str(ub.get("result_dashboard") or "")
                # 已 remap 到报告 / dashboard 指向报告时，progress 必须同值
                if dash == report_stem and prog != report_stem:
                    ub["progress_poller"] = report_stem
                    meta["routing_aligned"] = True
                    meta["progress_poller_aligned"] = report_stem
                elif prog != report_stem:
                    try:
                        from core.harness.maintenance.asset_boundary import (
                            is_invent_lifecycle_skill_name,
                        )

                        _prog_invent = is_invent_lifecycle_skill_name(prog)
                    except Exception:
                        _prog_invent = False
                    if (
                        _skill_has_role(prog, "ingress")
                        or _prog_invent
                        or (prog and ("download" in prog or "ingest" in prog or "import" in prog))
                        or (prog and prog != dash)
                    ):
                        ub["progress_poller"] = report_stem
                        meta["routing_aligned"] = True
                        meta["progress_poller_aligned"] = report_stem
            # Ensure agents[*].skills include qa skill for its routing owner
            _qa_stem = next(
                (s for s in file_stems if _is_qa_skill_name(s)),
                _default_skill_for_role("qa"),
            )
            if qa_from_downloader and _qa_stem and _qa_stem in file_stems:
                for a in agents:
                    if not isinstance(a, dict):
                        continue
                    skills = a.get("skills")
                    owner = owner_of.get(_qa_stem)
                    aname = str(a.get("name") or a.get("id") or "")
                    if (
                        isinstance(skills, list)
                        and owner == aname
                        and _qa_stem not in skills
                    ):
                        skills.append(_qa_stem)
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


def _is_report_or_ingest_skill_name(name: str) -> bool:
    """True when skill is report/export or media ingest (invalid chat_panel target).

    Args:
        name: skill 名。
    """
    s = str(name or "").strip().lower()
    if not s:
        return False
    if "report" in s or "export" in s or "summar" in s:
        return True
    if any(x in s for x in ("download", "ingest", "import", "upload")):
        return True
    try:
        from core.apps.multimodal.media_pack_api import resolve_media_handler_name
        from core.harness.maintenance.asset_boundary import platform_media_skills_for_role

        canon = resolve_media_handler_name(s) or s
        # report/ingest：Path0 aggregator ∪ ingress（及任意 Path0 canonical）
        if canon in platform_media_skills_for_role("aggregator"):
            return True
        if canon in platform_media_skills_for_role("ingress"):
            return True
        return canon in _platform_media_canonical_names()
    except Exception:
        return "report" in s or "export" in s or "download" in s


def _text_claims_interactive_qa(*blobs: Any) -> bool:
    """Detect product claims for interactive Q&A (architecture/PRD/AGENT).

    Args:
        blobs: 任意文本或对象。
    """
    parts: List[str] = []
    for b in blobs:
        if b is None:
            continue
        if isinstance(b, dict):
            parts.append(json.dumps(b, ensure_ascii=False)[:8000])
        else:
            parts.append(str(b)[:8000])
    text = "\n".join(parts)
    # 不含 chat_panel 键名本身——避免「误绑报告」被当成产品承诺而强注 QA
    # 产品中文/AD 承诺针属 media pack；关 pack 时仅靠 role=qa skill 名
    needles: List[str] = []
    try:
        from core.apps.multimodal.media_pack_api import media_qa_commitment_needles

        needles.extend(media_qa_commitment_needles())
    except Exception:
        logging.getLogger(__name__).debug(
            "media_qa_commitment_needles skipped", exc_info=True
        )
    needles.extend(sorted(_skills_for_role("qa")))
    return any(n in text for n in needles)


def ensure_qa_chat_panel_consistency(
    raw: str,
    *,
    architecture_src: Any = None,
    prd_src: Any = None,
) -> Tuple[str, Dict[str, Any]]:
    """Align chat_panel / Path0 role=qa：禁止聊天绑报告；有问答承诺则注入 qa 默认 Skill。

    规则：
    1. ``chat_panel`` 绑报告/入库 Skill → 有 QA Skill 则改绑；有问答承诺则注入
       Path0 ``default_by_role[qa]``；否则删除 ``chat_panel``（避免假入口）。
    2. 架构/PRD/AGENT 声称问答但 routing 无 QA Skill → 注入 qa 种子 FILE
       并写入 routing / agents[*].skills / chat_panel。

    Args:
        raw: agent_app 多 FILE 文本。
        architecture_src: 可选架构产物（检测问答承诺）。
        prd_src: 可选 PRD 产物。

    Returns:
        (修复后文本, meta)。
    """
    meta: Dict[str, Any] = {
        "ok": True,
        "chat_panel_fixed": False,
        "chat_panel_removed": False,
        "qa_skill_injected": False,
    }
    text = _repair_glued_file_headers(strip_reasoning_preamble(raw))
    if "## FILE:" not in text and "agent_manifest" not in text:
        return text, {**meta, "ok": False, "reason": "no_manifest"}

    prefix, blocks = _split_file_blocks(text)
    man: Optional[Dict[str, Any]] = None
    man_idx = -1
    man_fence = False
    file_stems: Set[str] = set()
    for i, (header, body) in enumerate(blocks):
        if "agent_manifest.json" in header:
            man_idx = i
            body_clean = body.strip()
            man_fence = body_clean.startswith("```")
            obj, _ = _parse_json_obj_rest(body_clean)
            if isinstance(obj, dict):
                man = obj
        m_skill = re.search(r"skills/([^/]+)/SKILL\.md", header)
        if m_skill:
            file_stems.add(m_skill.group(1))

    if not isinstance(man, dict) or man_idx < 0:
        return text, {**meta, "ok": False, "reason": "no_manifest"}

    routing = (
        {str(k): str(v) for k, v in man["skill_routing"].items()}
        if isinstance(man.get("skill_routing"), dict)
        else {}
    )
    ub = man.get("ui_bindings") if isinstance(man.get("ui_bindings"), dict) else {}
    ub = {str(k): str(v) for k, v in ub.items() if k and v}
    agents = man.get("agents") if isinstance(man.get("agents"), list) else []

    qa_stems = [
        s for s in list(routing.keys()) + list(file_stems) if _is_qa_skill_name(s)
    ]
    qa_pick = ""
    _qa_def = _default_skill_for_role("qa")
    if _qa_def and (_qa_def in qa_stems or _qa_def in file_stems):
        qa_pick = _qa_def
    elif qa_stems:
        qa_pick = qa_stems[0]
    claim = _text_claims_interactive_qa(text, architecture_src, prd_src)
    chat = str(ub.get("chat_panel") or "").strip()
    # 仅产品承诺（架构/PRD/AGENT）才注入 QA；误绑报告本身不足以开单
    need_qa = bool(claim)

    append_body = ""
    if need_qa and not qa_pick:
        if not _qa_def:
            meta["ok"] = False
            meta["blocking"] = ["qa_claimed_but_path0_qa_role_missing"]
        else:
            seed = _load_factory_sanitize_skill_body(_qa_def)
            if seed:
                app_name = str(man.get("app_name") or "app").strip() or "app"
                seed = seed.replace("{{app_name}}", app_name)
                if not seed.endswith("\n"):
                    seed += "\n"
                append_body = (
                    f"## FILE: ~/.aiplat/apps/{app_name}/skills/{_qa_def}/SKILL.md\n"
                    + seed
                )
                file_stems.add(_qa_def)
                qa_pick = _qa_def
                orch = _pick_orchestrator_agent(man)
                routing[_qa_def] = orch
                for a in agents:
                    if not isinstance(a, dict):
                        continue
                    an = str(a.get("name") or "")
                    role = str(a.get("role") or "").lower()
                    if an == orch or role in ("orchestrator", "coordinator"):
                        skills = a.get("skills")
                        if not isinstance(skills, list):
                            skills = []
                            a["skills"] = skills
                        if _qa_def not in skills:
                            skills.append(_qa_def)
                        break
                meta["qa_skill_injected"] = True
            else:
                meta["ok"] = False
                meta["blocking"] = [f"qa_claimed_but_{_qa_def}_seed_missing"]

    if chat and _is_report_or_ingest_skill_name(chat):
        if qa_pick:
            ub["chat_panel"] = qa_pick
            meta["chat_panel_fixed"] = True
            meta["chat_panel_was"] = chat
        else:
            ub.pop("chat_panel", None)
            meta["chat_panel_removed"] = True
            meta["chat_panel_was"] = chat
    elif need_qa and qa_pick and not chat:
        ub["chat_panel"] = qa_pick
        meta["chat_panel_fixed"] = True

    man["ui_bindings"] = ub
    man["skill_routing"] = routing
    man["agents"] = agents

    dumped = json.dumps(man, ensure_ascii=False, indent=2)
    if man_fence:
        dumped = "```json\n" + dumped + "\n```\n"
    else:
        dumped = dumped + "\n"
    blocks[man_idx] = (blocks[man_idx][0], dumped)

    out_parts: List[str] = [prefix] if prefix else []
    for h, b in blocks:
        if not h:
            continue
        out_parts.append(h + "\n" + b)
    out = "".join(out_parts)
    if append_body:
        if not out.endswith("\n"):
            out += "\n"
        out += append_body
    return out, meta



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
        skill_name = _default_aggregator_skill()
        if not skill_name:
            meta["ok"] = False
            meta["reason"] = "no_path0_aggregator"
            return raw, meta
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

    # 构建期：routing 含问答 Skill 时补 ui_bindings.chat_panel（供 side_chat / 前端）
    if not str(ub.get("chat_panel") or "").strip():
        qa_pick = ""
        for sk in routing.keys():
            s = str(sk).strip()
            if _is_qa_skill_name(s):
                qa_pick = s
                break
        if qa_pick:
            ub["chat_panel"] = qa_pick
            meta["chat_panel_bound"] = qa_pick
    man["ui_bindings"] = ub
    man["skill_routing"] = routing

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
        from core.apps.multimodal.media_pack_api import resolve_media_handler_name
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


def _pick_routed_for_role(routing: Dict[str, str], role: str) -> str:
    """按 Path0 role 从 routing/catalog 选 skill（Harness 不写死实名候选表）。

    Args:
        routing: skill→owner。
        role: 如 ``aggregator`` / ``ingress`` / ``vision``。
    """
    cands: Tuple[str, ...] = ()
    try:
        from core.harness.maintenance.asset_boundary import (
            platform_media_skills_for_role,
        )

        cands = tuple(sorted(platform_media_skills_for_role(role)))
    except Exception:
        logging.getLogger(__name__).debug(
            "pick routed for role skipped role=%s", role, exc_info=True
        )
        cands = ()
    picked = _pick_routed_media_skill(routing, *cands) if cands else ""
    return picked or _default_skill_for_role(role)


def _enrich_fixture_alias(kind: str) -> str:
    """通用 fixture 别名（YAML ``true_test_enrich_gates.fixture_aliases``）。

    Args:
        kind: sample / no_audio / no_subtitle / with_subtitle / corrupt。
    """
    try:
        from core.harness.maintenance.asset_boundary import get_true_test_enrich_gates

        aliases = get_true_test_enrich_gates().get("fixture_aliases") or {}
        hit = str(aliases.get(str(kind or "").strip().lower()) or "").strip()
        if hit:
            return hit
    except Exception:
        logging.getLogger(__name__).debug("enrich fixture alias skipped", exc_info=True)
    # 为什么：禁止 Python 硬兜底发明垂直 s3://media；别名仅来自 YAML（pack 开时并入）
    return ""


def _blob_hits_tokens(blob: str, tokens: Any) -> bool:
    """blob 是否命中配置 token 列表（英文契约词，非整句产品中文）。"""
    b = str(blob or "").lower()
    for t in list(tokens or []):
        tok = str(t or "").strip().lower()
        if tok and tok in b:
            return True
    return False


def _enrich_role_from_blob(blob: str, signals: Dict[str, Any]) -> str:
    """按 YAML role blob_tokens 推断 enrich 目标 role（aggregator 优先于 modality）。"""
    # aggregator 先于 subtitle/speech：报告题干常罗列多模态字段名
    for role in ("aggregator", "vision", "subtitle", "speech", "ingress", "qa"):
        spec = signals.get(role) if isinstance(signals.get(role), dict) else {}
        tokens = list(spec.get("blob_tokens") or []) if isinstance(spec, dict) else []
        if _blob_hits_tokens(blob, tokens):
            return role
    return ""


def enrich_media_true_test_questions(
    questions: List[Dict[str, Any]],
    *,
    routing_src: Any = None,
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """Fill missing invoke/asserts for media true-test stubs (FR-AC / conversation).

    信号与 fixture 来自 ``true_test_role_signals`` / ``true_test_enrich_gates``；
    禁止产品中文题干匹配、禁止 ``/tmp/<app>`` 路径硬编码。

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

    try:
        from core.harness.maintenance.asset_boundary import (
            get_true_test_enrich_gates,
            get_true_test_role_signals,
        )

        signals = get_true_test_role_signals()
        gates = get_true_test_enrich_gates()
    except Exception:
        signals, gates = {}, {}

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

        # SSRF / scheme blocks（配置 token，非产品中文）
        if _blob_hits_tokens(blob, gates.get("ssrf_tokens")):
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

        if _blob_hits_tokens(blob, gates.get("file_ext_tokens")):
            try:
                from core.apps.multimodal.media_pack_api import (
                    media_allowed_video_extensions,
                    media_max_upload_bytes,
                )

                _exts = list(media_allowed_video_extensions())
                _max_b = int(media_max_upload_bytes() or 0)
            except Exception:
                _exts, _max_b = [], 0
            if _exts and _max_b:
                q2["execution"] = "platform_check"
                q2["asserts"] = [
                    {
                        "type": "platform.file_rules",
                        "file_name": "malware.exe",
                        "file_size": 1024,
                        "allowed_extensions": _exts,
                        "max_bytes": _max_b,
                        "expect_ok": False,
                    }
                ]
                meta["enriched"] += 1
            else:
                meta["skipped"] += 1
            out.append(q2)
            continue
        if _blob_hits_tokens(blob, gates.get("file_size_tokens")):
            try:
                from core.apps.multimodal.media_pack_api import (
                    media_allowed_video_extensions,
                    media_max_upload_bytes,
                )

                _exts = list(media_allowed_video_extensions())
                _max_b = int(media_max_upload_bytes() or 0)
            except Exception:
                _exts, _max_b = [], 0
            if _exts and _max_b:
                too_large = any(
                    x in blob for x in ("501", "reject", "deny", "too_large", "exceed")
                )
                size = _max_b + 1048576 if too_large else _max_b
                q2["execution"] = "platform_check"
                q2["asserts"] = [
                    {
                        "type": "platform.file_rules",
                        "file_name": f"clip.{_exts[0]}",
                        "file_size": size,
                        "allowed_extensions": _exts,
                        "max_bytes": _max_b,
                        "expect_ok": not too_large,
                    }
                ]
                meta["enriched"] += 1
            else:
                meta["skipped"] += 1
            out.append(q2)
            continue

        if _blob_hits_tokens(blob, gates.get("page_smoke_tokens")):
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
        role = _enrich_role_from_blob(blob, signals)

        if role:
            try:
                from core.apps.multimodal.media_pack_api import media_enrich_role_case

                plan = media_enrich_role_case(role, blob)
            except Exception:
                plan = None
            if isinstance(plan, dict):
                skill = _pick_routed_for_role(routing, role)
                asserts = list(plan.get("asserts") or [])
                extra = dict(plan.get("params") or {})
                kind = str(plan.get("fixture_kind") or "").strip()
                path_key = str(plan.get("fixture_param_key") or "").strip()
                if kind:
                    alias = _enrich_fixture_alias(kind)
                    if path_key:
                        extra[path_key] = alias
                    else:
                        params["video_path"] = alias
                params.update(extra)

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
            from core.apps.multimodal.media_pack_api import resolve_media_handler_name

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


# 常见「仅 input_schema」键：禁止出现在 result.contains（平台横切；媒体 interval/video_url 见 pack）
# 须在 strengthen_true_test_guardrail_asserts 之前定义。
_TRUE_TEST_INPUT_ONLY_NEEDLES: frozenset = frozenset(
    {
        "tenant_id",
        "source_url",
        "source_type",
        "file_path",
        "file_ref",
        "upload_file_path",
        "local_path",
        "url",
    }
)


def _true_test_input_only_needles() -> frozenset:
    """平台 + 媒体 pack 的 input-only contains 禁针。"""
    out = set(_TRUE_TEST_INPUT_ONLY_NEEDLES)
    try:
        from core.apps.multimodal.media_pack_api import media_input_only_needles

        out |= set(media_input_only_needles())
    except Exception:
        logging.getLogger(__name__).debug(
            "media_input_only_needles skipped", exc_info=True
        )
    return frozenset(out)

# 测真断言 type 白名单（与 test_case_generation SOP / true_test_runtime 对齐）
_TRUE_TEST_ALLOWED_ASSERT_TYPES: frozenset = frozenset(
    {
        "platform.ssrf_block",
        "platform.url_blocked",
        "platform.ssrf_allow",
        "platform.url_allowed",
        "platform.file_rules",
        "platform.file_validate",
        "result.contains",
        "contains",
        "result.must_not_contain",
        "must_not_contain",
        "result.field_equals",
        "field_equals",
        "result.field_in",
        "field_in",
        "result.status_in",
        "status_in",
        "result.error_code",
        "error_code",
        "stage.component_known",
        "stage.skill_in_routing",
        "stage.result_sections_ok",
    }
)


def _infer_true_test_role(q: Dict[str, Any]) -> str:
    """从 modalities / analysis / 断言针 / 字段归属 / action / status 推断 Path0 role。

    信号来自 ``true_test_role_signals`` + pack ``media_pack_true_test.role_signals``
    + ``media_pack_field_policy.field_owner_roles``。禁止扫题干产品中文；
    禁止裸子串 ``ask``（会命中 task_id）。

    Args:
        q: 单条 test_question。

    Returns:
        ``vision`` / ``subtitle`` / ``speech`` / ``qa`` / ``aggregator`` / ``ingress`` / ``""``。
    """
    inv = q.get("invoke") if isinstance(q.get("invoke"), dict) else {}
    params = inv.get("params") if isinstance(inv.get("params"), dict) else {}
    mods_raw = params.get("modalities") or params.get("modality") or []
    if isinstance(mods_raw, str):
        mods_raw = [mods_raw]
    mods = {str(m).strip().lower() for m in (mods_raw or []) if str(m).strip()}
    # QA 常用 params.analysis 而非 modalities；与 YAML modalities 对齐
    analysis_raw = params.get("analysis")
    if isinstance(analysis_raw, str):
        analysis_raw = [analysis_raw]
    if isinstance(analysis_raw, (list, tuple)):
        mods |= {str(m).strip().lower() for m in analysis_raw if str(m).strip()}
    try:
        aliases = _agent_field_aliases()
        mapped = set()
        for tok in list(mods):
            alt = str(aliases.get(tok) or "").strip().lower()
            if alt:
                mapped.add(alt)
        mods |= mapped
    except Exception:
        logging.getLogger(__name__).debug(
            "analysis alias map skipped", exc_info=True
        )
    action = str(params.get("action") or "").strip().lower()

    assert_fields: set = set()
    assert_needles: set = set()
    status_vals: set = set()
    for a in list(q.get("asserts") or []) + list(q.get("assertions") or []):
        if not isinstance(a, dict):
            continue
        for k in ("field", "path"):
            fv = str(a.get(k) or "").strip().lower()
            if fv:
                assert_fields.add(fv)
                assert_needles.add(fv)
        for k in ("text", "value"):
            tv = str(a.get(k) or "").strip().lower()
            if tv:
                assert_needles.add(tv)
        for k in ("in", "values"):
            opts = a.get(k)
            if isinstance(opts, (list, tuple)):
                for x in opts:
                    sv = str(x).strip().lower()
                    if sv:
                        status_vals.add(sv)
                        assert_needles.add(sv)

    try:
        from core.harness.maintenance.asset_boundary import get_true_test_role_signals

        signals = get_true_test_role_signals()
    except Exception:
        signals = {}

    def _spec(role: str) -> Dict[str, List[str]]:
        s = signals.get(role) if isinstance(signals.get(role), dict) else {}
        return s if isinstance(s, dict) else {}

    # 1) action → aggregator（get_report 等契约动作）
    agg_actions = {str(x).lower() for x in (_spec("aggregator").get("actions") or [])}
    if action and action in agg_actions:
        return "aggregator"
    agg_fields = {str(x).lower() for x in (_spec("aggregator").get("assert_fields") or [])}
    if assert_fields & agg_fields:
        return "aggregator"

    # 2) 分析侧断言针 / 字段归属 / modalities（多 role 时针优先，避免报告字段枚举误绑）
    analysis_roles = ("vision", "subtitle", "speech", "qa")
    mod_hits: List[str] = []
    for role in ("vision", "subtitle", "speech"):
        role_mods = {str(x).lower() for x in (_spec(role).get("modalities") or [])}
        if mods & role_mods:
            mod_hits.append(role)
    # 一次请求多个分析 role（如 analysis=[speech, frame, subtitle]）→ aggregator
    # 为什么：单一 speech/vision 默认 skill 不会产出其它模态字段（TQ-013 类假失败）
    if len(mod_hits) >= 2:
        return "aggregator"

    needle_hits: Dict[str, int] = {}
    owners = _field_owner_roles()
    for fld in set(assert_fields) | set(assert_needles):
        for role in owners.get(str(fld).strip()) or ():
            r = str(role).strip().lower()
            if r in analysis_roles:
                needle_hits[r] = int(needle_hits.get(r) or 0) + 1
    for role in analysis_roles:
        needles = {str(x).lower() for x in (_spec(role).get("assert_needles") or [])}
        hit = 0
        for n in needles:
            if not n:
                continue
            if n in assert_needles:
                hit += 1
                continue
            # transcript ⊆ transcript_segments；keyframe ⊆ keyframes
            if any(n in x or x in n for x in assert_needles if x and len(n) >= 3):
                hit += 1
        # skip_reason 需配合 modality 消歧
        if role in ("subtitle", "speech") and (
            "skip_reason" in assert_needles or "skipped_reason" in assert_needles
        ):
            role_mods = {str(x).lower() for x in (_spec(role).get("modalities") or [])}
            if mods & role_mods:
                hit += 1
        if hit:
            needle_hits[role] = int(needle_hits.get(role) or 0) + hit
    if needle_hits:
        best = max(needle_hits.values())
        winners = [r for r, c in needle_hits.items() if c == best]
        if len(winners) == 1:
            return winners[0]

    if len(mod_hits) == 1:
        return mod_hits[0]

    # 3) ingress：status 生命周期断言 + task_id 字段；且无分析针/单 modality
    ing = _spec("ingress")
    ing_status = {str(x).lower() for x in (ing.get("status_values") or [])}
    ing_fields = {str(x).lower() for x in (ing.get("assert_fields") or [])}
    has_analysis = bool(needle_hits) or len(mod_hits) == 1
    if (
        not has_analysis
        and (status_vals & ing_status)
        and (assert_fields & ing_fields or "task_id" in assert_needles)
    ):
        return "ingress"

    # 4) qa：仅配置 blob_tokens（chat/qa 整词），禁止裸 ask
    qa_tokens = [str(x).lower() for x in (_spec("qa").get("blob_tokens") or []) if str(x).strip()]
    if qa_tokens:
        blob = " ".join(
            [
                str(q.get("question") or ""),
                str(q.get("min_expectation") or ""),
                str(q.get("category") or ""),
            ]
        ).lower()
        # 整词边界：避免 task_id / task 误命中
        for tok in qa_tokens:
            if len(tok) <= 2:
                if re.search(rf"(?<![a-z0-9_]){re.escape(tok)}(?![a-z0-9_])", blob):
                    return "qa"
            elif tok in blob:
                return "qa"
    return ""


def _realign_true_test_invoke_skill(
    q: Dict[str, Any],
    *,
    role_default_fn: Any = None,
) -> Tuple[Dict[str, Any], str]:
    """若 invoke.skill 与题意/modalities 角色不一致，改写到 Path0 role default。

    仅在当前 skill 为空、属 ingress、或不属于目标 role 时改写。

    Args:
        q: 单条用例（原地拷贝后返回）。
        role_default_fn: 可选 ``role → skill``；默认走 asset_boundary。

    Returns:
        ``(新用例, 改写说明或空串)``。
    """
    q2 = dict(q)
    want = _infer_true_test_role(q2)
    if not want:
        return q2, ""
    if role_default_fn is None:
        try:
            from core.harness.maintenance.asset_boundary import (
                default_platform_skill_for_role,
            )

            role_default_fn = default_platform_skill_for_role
        except Exception:
            return q2, ""
    tgt = str(role_default_fn(want) or "").strip()
    if not tgt:
        return q2, ""
    inv = dict(q2.get("invoke") or {}) if isinstance(q2.get("invoke"), dict) else {}
    cur = str(inv.get("skill") or q2.get("target_skill") or "").strip()
    if cur and _skill_has_role(cur, want):
        return q2, ""
    # 已是其它分析 role 且与题意冲突：仍改写（题意优先）
    # 已正确则上面已返回
    if cur == tgt:
        return q2, ""
    inv["skill"] = tgt
    q2["invoke"] = inv
    q2["target_skill"] = tgt
    qid = str(q2.get("id") or "?")
    return q2, f"{qid}:skill {cur or '∅'}→{tgt}({want})"


def strengthen_true_test_guardrail_asserts(
    questions: List[Dict[str, Any]],
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """强化跳过/抽帧/受理态断言，避免仅 contains:skipped 假绿。

    抽帧补强只注入 output 侧字段（keyframes）；interval 写入 invoke.params。
    并剥掉 result.contains 中的入参-only 针（全应用）。
    按题意/modalities 把错绑到 ingress 的 invoke.skill 改写到 Path0 role。

    Args:
        questions: test_questions 列表。

    Returns:
        (改写后列表, meta)。
    """
    meta: Dict[str, Any] = {
        "ok": True,
        "strengthened": [],
        "warnings": [],
        "improvements": [],
    }
    out: List[Dict[str, Any]] = []
    # 平台横切 skip 针；NO_* 轨道码来自 media pack
    skip_needles: List[str] = ["skipped_reason", "skip_reason"]
    try:
        from core.apps.multimodal.media_pack_api import media_skip_assert_needles

        skip_needles.extend(media_skip_assert_needles())
    except Exception:
        logging.getLogger(__name__).debug(
            "media_skip_assert_needles skipped", exc_info=True
        )
    try:
        from core.harness.maintenance.asset_boundary import (
            get_true_test_enrich_gates,
            get_true_test_role_signals,
        )

        _gates = get_true_test_enrich_gates()
        _signals = get_true_test_role_signals()
    except Exception:
        _gates, _signals = {}, {}
    skip_tokens = list(
        _gates.get("skip_tokens") or ("skip", "silent", "skipped")
    )
    # interval 仅来自 media pack YAML（pack 关则空 → 不注入抽帧默认秒）
    interval_tokens = list(_gates.get("interval_tokens") or [])
    try:
        _dis = _gates.get("default_interval_sec")
        default_interval_sec = int(_dis) if _dis is not None else 0
    except (TypeError, ValueError):
        default_interval_sec = 0
    security_tokens = list(
        _gates.get("security_sla_tokens") or ("aes", "kms", "p95", "sla", "encrypt")
    )
    ac_ref_by_role = _gates.get("ac_ref_by_role") if isinstance(_gates.get("ac_ref_by_role"), dict) else {}

    def _ac_label(role: str) -> str:
        # 标签来自 enrich YAML（媒体 ac_ref 仅 pack 开时并入）；无表则 FR-{ROLE}
        return str(ac_ref_by_role.get(role) or f"FR-{role.upper()}")

    # FR ac_ref ↔ target_skill：Path0 default_by_role + YAML ac_ref_by_role
    def _role_default(role: str) -> str:
        try:
            from core.harness.maintenance.asset_boundary import (
                default_platform_skill_for_role,
            )

            return str(default_platform_skill_for_role(role) or "").strip()
        except Exception:
            return ""

    _fr_vision = _role_default("vision")
    _fr_speech = _role_default("speech")
    _fr_sub = _role_default("subtitle")
    _fr_agg = _role_default("aggregator")
    _fr_ing = _role_default("ingress")
    _fr_qa = _role_default("qa")
    fr_skill_hints = (
        ("vision", tuple(x for x in (_fr_vision, "vision", "frame") if x)),
        ("speech", tuple(x for x in (_fr_speech, "speech", "asr") if x)),
        ("subtitle", tuple(x for x in (_fr_sub, "subtitle") if x)),
        ("report", tuple(x for x in (_fr_agg, "report", "aggregator") if x)),
        ("download", tuple(x for x in (_fr_ing, "download", "ingest") if x)),
    )

    for q in questions or []:
        if not isinstance(q, dict):
            continue
        q2, realign_note = _realign_true_test_invoke_skill(q, role_default_fn=_role_default)
        if realign_note:
            # §10.2 迭代 A：invoke 错绑 → warn+写回（不阶段失败）；B 再升 hard
            meta["strengthened"].append(realign_note)
            meta.setdefault("warnings", []).append(f"invoke_realign:{realign_note}")
            meta.setdefault("invoke_skill_realign", []).append(realign_note)
        asserts = list(q2.get("asserts") or []) if isinstance(q2.get("asserts"), list) else []
        qid = str(q2.get("id") or "?")
        blob = " ".join(
            [
                str(q2.get("question") or ""),
                str(q2.get("min_expectation") or ""),
                str(q2.get("ac_ref") or ""),
                str(q2.get("category") or ""),
            ]
        ).lower()
        inv = q2.get("invoke") if isinstance(q2.get("invoke"), dict) else {}
        skill = str(inv.get("skill") or q2.get("target_skill") or "").lower()

        # --- skip 类：禁止仅 contains:skipped ---
        is_skip_topic = (
            _blob_hits_tokens(blob, skip_tokens)
            or _skill_has_role(skill, "speech")
            or _skill_has_role(skill, "subtitle")
            or "subtitle" in skill
        )
        if is_skip_topic and asserts:
            has_strong = False
            only_weak_skipped = False
            new_asserts = []
            for a in asserts:
                if not isinstance(a, dict):
                    new_asserts.append(a)
                    continue
                a2 = dict(a)
                typ = str(a2.get("type") or "").lower()
                needle = str(a2.get("text") or a2.get("value") or "").strip()
                # 合同字段用 skip_reason（YAML alias）；禁止再注入 PRD 别名 skipped_reason
                _skip_canon = str(
                    (_agent_field_aliases().get("skipped_reason") or "skip_reason")
                ).strip() or "skip_reason"
                if typ in ("result.contains", "contains") and needle.lower() in (
                    "skipped",
                    "skip",
                    "skipped_reason",
                ):
                    only_weak_skipped = True
                    # upgrade → 规范名
                    a2["text"] = _skip_canon
                    a2["type"] = "result.contains"
                    only_weak_skipped = False
                    has_strong = True
                    meta["strengthened"].append(
                        f"{qid}:skipped→{_skip_canon}"
                    )
                if any(n.lower() in needle for n in skip_needles) or typ in (
                    "result.field_equals",
                    "field_equals",
                ):
                    has_strong = True
                new_asserts.append(a2)
            if only_weak_skipped or (
                is_skip_topic
                and not has_strong
                and _blob_hits_tokens(blob, skip_tokens)
            ):
                _skip_canon = str(
                    (_agent_field_aliases().get("skipped_reason") or "skip_reason")
                ).strip() or "skip_reason"
                new_asserts.append(
                    {"type": "result.contains", "text": _skip_canon}
                )
                meta["strengthened"].append(f"{qid}:inject_{_skip_canon}")
            asserts = new_asserts

        # --- vision：补出参 keyframes；interval 只写 invoke.params（垂直语义在 pack）---
        try:
            from core.apps.multimodal.media_pack_api import (
                media_default_keyframes_contains_assert,
                media_pack_enabled as _media_pack_on,
                media_vision_interval_input_needles,
                media_vision_output_needles,
                media_vision_weak_needles,
            )

            _vision_pack = bool(_media_pack_on())
            _vision_out = media_vision_output_needles()
            _vision_weak = media_vision_weak_needles()
            _vision_iv = media_vision_interval_input_needles()
            _kf_assert = media_default_keyframes_contains_assert()
        except Exception:
            _vision_pack = False
            _vision_out = ()
            _vision_weak = frozenset()
            _vision_iv = frozenset()
            _kf_assert = None
        if _vision_pack:
            _vision_blob_hit = False
            try:
                from core.harness.maintenance.asset_boundary import (
                    get_true_test_role_signals,
                )

                _vs = get_true_test_role_signals().get("vision") or {}
                _vision_blob_hit = _blob_hits_tokens(
                    blob, list(_vs.get("blob_tokens") or []) + ["interval"]
                )
            except Exception:
                _vision_blob_hit = (
                    "interval" in blob or "keyframe" in blob or "frame" in blob
                )
            is_frame = _skill_has_role(skill, "vision") or _vision_blob_hit
            if is_frame:
                cleaned: List[Any] = []
                for a in asserts:
                    if not isinstance(a, dict):
                        cleaned.append(a)
                        continue
                    typ = str(a.get("type") or "").lower()
                    needle = str(a.get("text") or a.get("value") or "").strip().lower()
                    if typ in ("result.contains", "contains") and needle in _vision_iv:
                        meta["strengthened"].append(f"{qid}:drop_input_only:{needle}")
                        continue
                    cleaned.append(a)
                asserts = cleaned
                has_out = False
                for a in asserts:
                    if not isinstance(a, dict):
                        continue
                    needle = str(
                        a.get("text") or a.get("value") or a.get("field") or ""
                    )
                    if any(n in needle.lower() for n in _vision_out):
                        has_out = True
                        break
                only_weak = False
                if len(asserts) == 1 and isinstance(asserts[0], dict):
                    n0 = str(asserts[0].get("text") or "").lower()
                    if n0 in _vision_weak:
                        only_weak = True
                if (only_weak or not has_out) and _kf_assert:
                    asserts = list(asserts) + [dict(_kf_assert)]
                    meta["strengthened"].append(f"{qid}:frame_keyframes")
                # 默认 interval：写入 invoke.params，不验结果键名（需 pack 给出秒数）
                if (
                    default_interval_sec > 0
                    and interval_tokens
                    and _blob_hits_tokens(blob, interval_tokens)
                ):
                    inv2 = dict(inv) if inv else {}
                    params = (
                        dict(inv2.get("params") or {})
                        if isinstance(inv2.get("params"), dict)
                        else {}
                    )
                    if not any(k in params for k in _vision_iv):
                        params["interval_sec"] = default_interval_sec
                        inv2["params"] = params
                        if not inv2.get("skill") and skill:
                            inv2["skill"] = skill
                        q2["invoke"] = inv2
                        meta["strengthened"].append(
                            f"{qid}:invoke_interval_sec={default_interval_sec}"
                        )

        # --- 通用：剥掉未知 assert type + 入参-only contains 针 ---
        _input_only = _true_test_input_only_needles()
        if asserts:
            cleaned2: List[Any] = []
            dropped_in = False
            for a in asserts:
                if not isinstance(a, dict):
                    cleaned2.append(a)
                    continue
                typ = str(a.get("type") or "").strip().lower()
                needle = str(a.get("text") or a.get("value") or "").strip()
                if typ and typ not in _TRUE_TEST_ALLOWED_ASSERT_TYPES:
                    # 未知 platform.* / 臆造类型 → 丢弃（防 unknown_platform_assert）
                    meta["strengthened"].append(f"{qid}:drop_unknown_assert:{typ}")
                    dropped_in = True
                    continue
                if typ in ("result.contains", "contains") and needle in _input_only:
                    meta["strengthened"].append(f"{qid}:drop_input_only:{needle}")
                    dropped_in = True
                    continue
                cleaned2.append(a)
            if dropped_in:
                asserts = cleaned2

        # --- 受理/ingress：期望 queued/running，禁止 pending 成功 ---
        _ing_tokens = list((_signals.get("ingress") or {}).get("blob_tokens") or []) or [
            "queued",
            "download",
            "upload",
            "ingest",
        ]
        is_ingress = _skill_has_role(skill, "ingress") or _blob_hits_tokens(
            blob, _ing_tokens
        )
        if is_ingress and asserts:
            new_asserts = []
            for a in asserts:
                if not isinstance(a, dict):
                    new_asserts.append(a)
                    continue
                a2 = dict(a)
                needle = str(a2.get("text") or a2.get("value") or "").lower()
                vals = a2.get("values") if isinstance(a2.get("values"), list) else []
                if needle == "pending" or "pending" in [str(v).lower() for v in vals]:
                    if a2.get("values"):
                        a2["values"] = [
                            ("queued" if str(v).lower() == "pending" else v) for v in vals
                        ]
                    else:
                        a2["text"] = "queued"
                    meta["strengthened"].append(f"{qid}:pending→queued")
                new_asserts.append(a2)
            asserts = new_asserts

        # --- FR 粗校验 + 按 Skill 自动纠正错位 ac_ref ---
        ac = str(q2.get("ac_ref") or "")
        _skill_fr_fix = tuple(
            (sk, lab)
            for sk, lab in (
                (_fr_vision, _ac_label("vision")),
                (_fr_speech, _ac_label("speech")),
                (_fr_sub, _ac_label("subtitle")),
                (_fr_agg, _ac_label("aggregator")),
                (_fr_ing, _ac_label("ingress")),
                (_fr_qa, _ac_label("qa")),
            )
            if sk
        )
        if skill:
            for sk_part, fr_label in _skill_fr_fix:
                if sk_part in skill:
                    wrong = False
                    if not ac:
                        wrong = True
                    else:
                        for hint, skill_parts in fr_skill_hints:
                            if hint in ac and not any(sp in skill for sp in skill_parts):
                                wrong = True
                                break
                    if wrong and ac != fr_label:
                        meta["strengthened"].append(
                            f"{qid}:ac_ref {ac or 'empty'}→{fr_label}"
                        )
                        q2["ac_ref"] = fr_label
                        ac = fr_label
                    break
        if ac and skill:
            for hint, skill_parts in fr_skill_hints:
                if hint in ac or hint in blob:
                    if not any(sp in skill for sp in skill_parts):
                        meta["warnings"].append(
                            f"{qid}: ac_ref/topic `{hint}` vs target_skill={skill}"
                        )
                    break

        # SSRF/超大文件平台题：并列 App error_code 断言（防仅 platform 假绿）
        is_plat = any(
            str(a.get("type") or "").lower().startswith("platform.")
            for a in asserts
            if isinstance(a, dict)
        )
        if is_plat and (
            _blob_hits_tokens(blob, _gates.get("ssrf_tokens"))
            or _blob_hits_tokens(blob, _gates.get("file_size_tokens"))
        ):
            has_ec = any(
                "error_code" in str(a.get("text") or a.get("field") or "").lower()
                or "invalid_source" in str(a.get("text") or a.get("value") or "").lower()
                or "file_too_large" in str(a.get("text") or a.get("value") or "").lower()
                for a in asserts
                if isinstance(a, dict)
            )
            if not has_ec:
                code = (
                    "FILE_TOO_LARGE"
                    if _blob_hits_tokens(blob, _gates.get("file_size_tokens"))
                    else "INVALID_SOURCE"
                )
                asserts = list(asserts) + [
                    {"type": "result.contains", "text": "error_code"},
                    {"type": "result.contains", "text": code},
                ]
                meta["strengthened"].append(f"{qid}:inject_error_code:{code}")

        # P1 安全/SLA 未覆盖标注（不阻塞）
        if _blob_hits_tokens(blob, security_tokens):
            meta["improvements"].append(f"{qid}:security_or_sla_not_covered")
            q2.setdefault("_meta", {})
            if isinstance(q2["_meta"], dict):
                q2["_meta"]["coverage_gap"] = "security_or_sla_not_covered"

        q2["asserts"] = asserts
        out.append(q2)

    # 套件级：默认标注加密/SLA 未覆盖（P1，不阻塞）
    if not any("security_or_sla" in str(x) for x in (meta.get("improvements") or [])):
        meta["improvements"].append("suite:security_encryption_and_sla_not_covered")

    return out, meta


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

    try:
        from core.apps.multimodal.media_pack_api import (
            is_asr_required_pipeline as _asr_req,
            media_pack_enabled as _media_on,
        )

        # 为什么：ASR 注入题是媒体垂直测真；pack 关则不写 FR/题干进 harness 路径
        _want_asr = bool(_media_on()) and _asr_req(sp)
    except Exception:
        _want_asr = False
    if _want_asr:
        has_tx_invoke = any(
            _question_has_transcript_assert(q) and str(q.get("execution") or "") == "skill_invoke"
            for q in out
        )
        speech_skill = _pick_routed_for_role(routing, "speech")
        report_skill = _pick_routed_for_role(routing, "aggregator")
        # 与 enrich 路径同源：YAML ac_ref_by_role；无表则 FR-{ROLE}（禁字面 FR-SPEECH）
        try:
            from core.harness.maintenance.asset_boundary import (
                get_true_test_enrich_gates,
            )

            _ac_by_role = get_true_test_enrich_gates().get("ac_ref_by_role") or {}
        except Exception:
            _ac_by_role = {}
        if not isinstance(_ac_by_role, dict):
            _ac_by_role = {}
        _speech_role = "speech"
        speech_ac = str(
            _ac_by_role.get(_speech_role) or f"FR-{_speech_role.upper()}"
        )

        if not has_tx_invoke:
            out.append(
                {
                    "id": _next_id(),
                    "ac_ref": speech_ac,
                    "category": "happy_path",
                    "execution": "skill_invoke",
                    "question": "Run ASR on a video with audio and return transcript",
                    "min_expectation": "result contains transcript field",
                    "target_skill": speech_skill,
                    "invoke": {
                        "skill": speech_skill,
                        "params": {
                            "video_path": _enrich_fixture_alias("sample"),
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
                or _skill_has_role(
                    str((q.get("invoke") or {}).get("skill") or q.get("target_skill") or ""),
                    "aggregator",
                )
            )
            for q in out
        )
        if not has_report_tx:
            out.append(
                {
                    "id": _next_id(),
                    "ac_ref": speech_ac,
                    "category": "happy_path",
                    "execution": "skill_invoke",
                    "question": "export report JSON including transcript section",
                    "min_expectation": "report contains transcript",
                    "target_skill": report_skill,
                    "invoke": {
                        "skill": report_skill,
                        "params": {
                            "video_path": _enrich_fixture_alias("sample"),
                            "task_id": "task-asr-report",
                            "action": "get_report",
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


def rewrite_true_test_field_aliases(
    questions: List[Dict[str, Any]],
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """把测例 asserts / 文案中的 PRD 叙事字段改成 Skill schema 名。

    为什么：AGENT 别名已修，但 LLM 生成的 ``result.contains: frame_labels`` 仍会
    直接落盘；enrich 对已有 invoke 的题会跳过，必须在 sanitize 再收口。

    Args:
        questions: ``test_questions`` 列表。

    Returns:
        (改写后列表, meta)；``rewritten`` 为改写次数。
    """
    meta: Dict[str, Any] = {"rewritten": 0, "details": []}
    out: List[Dict[str, Any]] = []

    def _rewrite_str(s: str) -> str:
        nb = s
        for old, new in _agent_field_aliases().items():
            if old not in nb:
                continue
            nb2 = re.sub(rf"`{re.escape(old)}`", f"`{new}`", nb)
            nb2 = re.sub(rf"\b{re.escape(old)}\b", new, nb2)
            nb = nb2
        return nb

    for q in questions or []:
        if not isinstance(q, dict):
            continue
        q2 = dict(q)
        changed = False
        for key in ("question", "min_expectation", "description"):
            raw = q2.get(key)
            if isinstance(raw, str) and raw:
                nw = _rewrite_str(raw)
                if nw != raw:
                    q2[key] = nw
                    changed = True
        asserts = q2.get("asserts")
        if isinstance(asserts, list):
            new_asserts: List[Any] = []
            for a in asserts:
                if not isinstance(a, dict):
                    new_asserts.append(a)
                    continue
                a2 = dict(a)
                for tk in ("text", "value", "field", "path"):
                    tv = a2.get(tk)
                    if isinstance(tv, str) and tv.strip():
                        # 整字段名精确替换（contains 针）；路径则走通用改写
                        mapped = _agent_field_aliases().get(tv.strip())
                        if mapped and mapped != tv.strip():
                            a2[tk] = mapped
                            changed = True
                        else:
                            nw = _rewrite_str(tv)
                            if nw != tv:
                                a2[tk] = nw
                                changed = True
                new_asserts.append(a2)
            q2["asserts"] = new_asserts
        if changed:
            meta["rewritten"] += 1
            meta["details"].append(
                {"id": str(q2.get("id") or ""), "aliases": True}
            )
        out.append(q2)
    return out, meta


# 测真 contains 针允许的平台横切键（非业务 Skill 专属字段）
_TRUE_TEST_CROSS_CUTTING_NEEDLES: frozenset = frozenset(
    {
        "task_id",
        "status",
        "ok",
        "error",
        "error_message",
        "error_code",
        "message",
        "reason",
        "skip_reason",
        "skipped_reason",
        "raw",
    }
)
# 入参-only 针表见模块前部 `_TRUE_TEST_INPUT_ONLY_NEEDLES`（strengthen / enforce 共用）


def _skill_schemas_from_agent_app_src(agent_app_src: Any) -> Dict[str, set]:
    """从 agent_app 多 FILE 文本提取 ``skill_stem → output_schema 键``。

    Args:
        agent_app_src: agent_app 产物（str / dict.raw_output）。

    Returns:
        skill 目录名（无后缀）→ 顶层 output_schema 键集合。
    """
    text = ""
    if isinstance(agent_app_src, dict):
        text = str(agent_app_src.get("raw_output") or "")
    elif isinstance(agent_app_src, str):
        text = agent_app_src
    if not text.strip():
        return {}
    _prefix, blocks = _split_file_blocks(text)
    out: Dict[str, set] = {}
    for header, body in blocks:
        hm = re.search(r"FILE:\s*(.+)$", header or "", re.I)
        if not hm:
            continue
        path = hm.group(1).strip().strip("`").strip().replace("\\", "/")
        if "SKILL.md" not in path:
            continue
        # apps/x/skills/frame_analyzer/SKILL.md → frame_analyzer
        parts = path.split("/")
        stem = ""
        for i, p in enumerate(parts):
            if p == "skills" and i + 1 < len(parts):
                stem = parts[i + 1]
                break
        if not stem and len(parts) >= 2:
            stem = parts[-2]
        if not stem:
            continue
        keys = _skill_output_schema_keys(body)
        if keys:
            out[stem] = keys
    return out


def enforce_true_test_assert_schema(
    questions: List[Dict[str, Any]],
    *,
    agent_app_src: Any = None,
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """断言针硬闸：改写后仍残留 PRD 叙事别名 → blocking。

    Schema 未命中只记 ``warnings``（``timeline`` 等常靠同义词命中，不宜硬拦）。
    为什么：同义词不能当主路径；落盘断言必须是契约名，否则执行器会报
    ``missing:frame_labels`` 并诱使一键修复重写 Agent。

    Args:
        questions: ``test_questions`` 列表（应已跑过 ``rewrite_true_test_field_aliases``）。
        agent_app_src: 可选；有则附加 schema 未命中警告。

    Returns:
        (questions, meta)；``blocking`` 非空时 ``ok=False``。
    """
    meta: Dict[str, Any] = {
        "ok": True,
        "blocking": [],
        "warnings": [],
        "checked": 0,
    }
    schemas = _skill_schemas_from_agent_app_src(agent_app_src)
    alias_targets = set(_agent_field_aliases().values())
    prd_aliases = set(_agent_field_aliases().keys())
    out: List[Dict[str, Any]] = []

    for q in questions or []:
        if not isinstance(q, dict):
            continue
        q2 = dict(q)
        inv = q2.get("invoke") if isinstance(q2.get("invoke"), dict) else {}
        skill = str(
            inv.get("skill")
            or q2.get("target_skill")
            or q2.get("skill")
            or ""
        ).strip()
        skill_keys = schemas.get(skill) if skill else None
        asserts = q2.get("asserts")
        if not isinstance(asserts, list):
            out.append(q2)
            continue
        kept: List[Any] = []
        for a in asserts:
            if not isinstance(a, dict):
                kept.append(a)
                continue
            typ = str(a.get("type") or "").strip().lower()
            if typ not in ("result.contains", "contains"):
                kept.append(a)
                continue
            needle = str(a.get("text") or a.get("value") or "").strip()
            if not needle or "." in needle:
                kept.append(a)
                continue
            meta["checked"] += 1
            # 入参-only：剥掉（与 strengthen 双保险），不记 blocking 以免重复假红
            if needle in _TRUE_TEST_INPUT_ONLY_NEEDLES:
                meta["warnings"].append(
                    f"assert:{q2.get('id') or '?'} dropped input-only contains `{needle}`"
                )
                continue
            if needle in prd_aliases:
                # 出生门禁：别名直接改写为规范名（不再只 blocking 卡住流水线）
                want = str(_agent_field_aliases().get(needle) or "").strip()
                if want and want != needle:
                    a2 = dict(a)
                    if "text" in a2:
                        a2["text"] = want
                    if "value" in a2 and str(a2.get("value") or "").strip() == needle:
                        a2["value"] = want
                    meta["warnings"].append(
                        f"assert:{q2.get('id') or '?'} alias `{needle}`→`{want}`"
                    )
                    kept.append(a2)
                    continue
                meta["blocking"].append(
                    f"assert:{q2.get('id') or '?'} contains `{needle}` "
                    f"(PRD alias; want `{_agent_field_aliases().get(needle)}`)"
                )
                kept.append(a)
                continue
            if needle in _TRUE_TEST_CROSS_CUTTING_NEEDLES or needle in alias_targets:
                kept.append(a)
                continue
            if skill_keys is not None and needle not in skill_keys:
                meta["warnings"].append(
                    f"assert:{q2.get('id') or '?'} contains `{needle}` "
                    f"not in {skill or 'skill'}.output_schema"
                )
            kept.append(a)
        q2["asserts"] = kept
        out.append(q2)

    if meta["blocking"]:
        meta["ok"] = False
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
        qs3, gmeta = strengthen_true_test_guardrail_asserts(qs2)
        if gmeta.get("strengthened") or gmeta.get("warnings") or gmeta.get("improvements"):
            meta["guardrail_asserts"] = gmeta
        return qs3

    def _apply_field_aliases(qs: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """把测例里 PRD 叙事字段改成 Skill schema（与 AGENT 别名同一张表）。"""
        qs2, ameta = rewrite_true_test_field_aliases(qs)
        if ameta.get("rewritten"):
            meta["field_aliases"] = ameta
        return qs2

    def _apply_agent_as_skill(qs: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """出生门禁：target_skill/invoke.skill 禁止写 Agent 名（对称 ui_bindings）。"""
        if agent_out_mode != "agent_true_test":
            return qs
        qs2, ameta = normalize_test_case_agent_as_skill_targets(
            qs,
            agent_app_src=agent_app_src if agent_app_src is not None else routing,
            routing_src=routing,
        )
        if ameta.get("rewritten"):
            meta["agent_as_skill"] = ameta
        return qs2

    def _apply_assert_schema(qs: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        if agent_out_mode != "agent_true_test":
            return qs
        qs2, smeta = enforce_true_test_assert_schema(
            qs, agent_app_src=agent_app_src if agent_app_src is not None else routing
        )
        if smeta.get("blocking") or smeta.get("checked"):
            meta["assert_schema"] = smeta
        if smeta.get("blocking"):
            meta["ok"] = False
            meta["contract_blocking"] = list(
                dict.fromkeys(
                    list(meta.get("contract_blocking") or [])
                    + list(smeta.get("blocking") or [])
                )
            )
        return qs2

    def _apply_skill_test_contracts(qs: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """§B.1：按 Skill test_contract 裁剪断言针（warn）。"""
        if agent_out_mode != "agent_true_test":
            return qs
        try:
            from core.harness.maintenance.asset_admit import (
                enrich_true_test_asserts_from_skill_contracts,
            )

            raw_aa = ""
            src = agent_app_src if agent_app_src is not None else routing
            if isinstance(src, dict):
                raw_aa = str(src.get("raw_output") or "")
            elif isinstance(src, str):
                raw_aa = src
            qs2, cmeta = enrich_true_test_asserts_from_skill_contracts(
                qs, agent_app_raw=raw_aa
            )
            if cmeta.get("dropped") or cmeta.get("warnings") or cmeta.get("checked"):
                meta["skill_test_contracts"] = cmeta
            return qs2
        except Exception:
            logging.getLogger(__name__).debug(
                "skill test_contract enrich skipped", exc_info=True
            )
            return qs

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
                cur = _apply_agent_as_skill(cur)
                cur = _apply_wizard_smoke(cur)
                cur = _apply_field_aliases(cur)
                cur = _apply_suite_quality(cur)
                cur = _apply_assert_schema(cur)
                obj["test_questions"] = _apply_skill_test_contracts(cur)
            meta["mode"] = str(obj.get("mode") or agent_out_mode)
            return json.dumps(obj, ensure_ascii=False, indent=2), meta
        meta["mode"] = agent_out_mode
        return json.dumps(obj, ensure_ascii=False, indent=2), meta

    if force_agent and (looks_pytest or not has_questions):
        qs = _questions_from_structured_requirements(req, routing)
        if agent_out_mode == "agent_true_test":
            qs, emeta = enrich_media_true_test_questions(qs, routing_src=routing)
            meta["media_invoke_enrich"] = emeta
            qs = _apply_agent_as_skill(qs)
            qs = _apply_wizard_smoke(qs)
            qs = _apply_field_aliases(qs)
            qs = _apply_suite_quality(qs)
            qs = _apply_assert_schema(qs)
            qs = _apply_skill_test_contracts(qs)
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


def find_structured_requirements(state: Dict[str, Any], stage: Any = None) -> Any:
    """从 stage 配置或 state 扫描定位结构化需求/PRD blob。

    Args:
        state: pipeline state。
        stage: 可选阶段（读 ``quality_gate.requirements_artifact`` / ``input_artifacts``）。
            缺省时按产物形态扫描，禁止硬编码产物键。
    """
    if not isinstance(state, dict):
        return None
    if stage is not None:
        gate = getattr(stage, "quality_gate", None) or {}
        key = gate.get("requirements_artifact") or gate.get("prd_artifact")
        if key and state.get(key) is not None:
            return state.get(key)
        for blob in collect_upstream_blobs(state, stage):
            if isinstance(blob, dict) and blob.get("functional_requirements"):
                return blob
        # 配置键可解析时按键取；仍无则回落扫描
        pk = resolve_prd_artifact_key(stage, state)
        if pk and state.get(pk) is not None:
            return state.get(pk)
    for _k, blob in state.items():
        if isinstance(blob, dict) and blob.get("functional_requirements"):
            return blob
        raw = ""
        if isinstance(blob, dict):
            raw = str(blob.get("raw_output") or "")
        elif isinstance(blob, str):
            raw = blob
        if raw and (
            "functional_requirements" in raw
            or "PRD_READY" in raw
            or re.search(r"\bFR-\d+", raw)
        ):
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


def resolve_prd_artifact_key(
    stage: Any, state: Optional[Dict[str, Any]] = None
) -> str:
    """解析 PRD 产物在 state 中的键（配置驱动，禁止 ``state.get(\"prd\")``）。

    Args:
        stage: 当前 stage（读 ``quality_gate.prd_artifact`` / ``requirements_artifact`` /
            ``input_artifacts``）。
        state: 可选；用于确认哪个键已有 PRD 形态内容。

    Returns:
        可读写的 artifact key；无法解析时返回空串。
    """
    gate = getattr(stage, "quality_gate", None) or {}
    for field in ("prd_artifact", "requirements_artifact"):
        key = str(gate.get(field) or "").strip()
        if key:
            return key
    inputs = getattr(stage, "input_artifacts", None) or []
    if not isinstance(inputs, (list, tuple)) or not isinstance(state, dict):
        return ""
    for k in inputs:
        kk = str(k or "").strip()
        if not kk or state.get(kk) is None:
            continue
        blob = state.get(kk)
        if isinstance(blob, dict):
            if blob.get("functional_requirements") is not None:
                return kk
            raw = str(blob.get("raw_output") or "")
        else:
            raw = str(blob or "")
        # PRD 常见特征：功能需求 / PRD_READY / FR- 编号
        if (
            "functional_requirements" in raw
            or "PRD_READY" in raw
            or re.search(r"\bFR-\d+", raw)
        ):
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


def finalize_upstream_test_cases_invoke_gate(
    state: Dict[str, Any],
    *,
    stage: Any = None,
) -> Dict[str, Any]:
    """测执入口：对上游 ``test_cases`` 再跑 invoke 角色写回（warn，不失败）。

    Args:
        state: pipeline state（原地写回 test_cases）。
        stage: 可选阶段（读 quality_gate.routing_artifact）。

    Returns:
        meta：``changed`` / ``invoke_skill_realign`` / ``wrote``。
    """
    meta: Dict[str, Any] = {"ok": True, "changed": False}
    if not isinstance(state, dict):
        return {**meta, "ok": False, "reason": "no_state"}
    tc_key = ""
    for cand in ("test_cases", "test_questions"):
        if state.get(cand) is not None:
            tc_key = cand
            break
    if not tc_key:
        return {**meta, "ok": False, "reason": "no_test_cases"}
    blob = state.get(tc_key)
    raw = ""
    if isinstance(blob, dict):
        raw = str(blob.get("raw_output") or "")
        if not raw and isinstance(blob.get("test_questions"), list):
            raw = json.dumps(blob, ensure_ascii=False)
    elif isinstance(blob, str):
        raw = blob
    else:
        return {**meta, "ok": False, "reason": "bad_blob"}
    if not raw.strip():
        return {**meta, "ok": False, "reason": "empty"}

    fixed, tmeta = sanitize_test_cases_artifact(
        raw,
        architecture_mode="agent",
        test_execution_mode="agent_true_test",
        routing_src=pick_routing_blob(state, stage) if stage is not None else state.get("agent_app"),
        agent_app_src=state.get("agent_app"),
        frontend_pages_src=state.get("frontend_pages"),
        requirements_src=find_structured_requirements(state, stage),
    )
    realigns = list(
        ((tmeta.get("guardrail_asserts") or {}).get("invoke_skill_realign"))
        or (tmeta.get("invoke_skill_realign") or [])
    )
    # strengthen 把 realign 放在 strengthened；也读 warnings
    if not realigns:
        g = tmeta.get("guardrail_asserts") if isinstance(tmeta.get("guardrail_asserts"), dict) else {}
        for note in list(g.get("invoke_skill_realign") or []) + list(g.get("warnings") or []):
            if "invoke_realign:" in str(note) or "→" in str(note):
                realigns.append(str(note))
    changed = fixed != raw or bool(realigns)
    if not changed:
        return meta
    elapsed = 0.0
    if isinstance(blob, dict):
        try:
            elapsed = float(blob.get("elapsed_sec") or 0.0)
        except (TypeError, ValueError):
            elapsed = 0.0
        state[tc_key] = {
            **dict(blob),
            "raw_output": fixed,
            "elapsed_sec": elapsed,
            "sanitize_finalize": tmeta,
        }
    else:
        state[tc_key] = {"raw_output": fixed, "elapsed_sec": 0.0, "sanitize_finalize": tmeta}
    meta["changed"] = True
    meta["invoke_skill_realign"] = realigns[:40]
    # 同步落盘，避免测执读到旧用例
    out_dir = str(state.get("output_dir") or "").strip()
    if out_dir:
        try:
            import os as _os

            _os.makedirs(out_dir, exist_ok=True)
            _p = _os.path.join(out_dir, f"{tc_key}.json")
            with open(_p, "w", encoding="utf-8") as _f:
                _f.write(fixed if fixed.endswith("\n") else fixed + "\n")
            meta["wrote"] = _p
        except Exception:
            logging.getLogger("aiplat.factory_sanitize").debug(
                "finalize test_cases write skipped", exc_info=True
            )
    return meta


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
    gate = dict(getattr(stage, "quality_gate", None) or {})
    # §B.2：团队 YAML 可用通用名；内部仍走原 sanitize 实现（兼容旧键）
    if gate.get("ensure_asset_consistency") is not None and (
        "normalize_media_skill_names" not in gate
        or gate.get("normalize_media_skill_names") in (None, "", [], {})
    ):
        gate["normalize_media_skill_names"] = gate.get("ensure_asset_consistency")
    if gate.get("ensure_skill_contracts") is not None and (
        "ensure_platform_media_skill_contracts" not in gate
        or gate.get("ensure_platform_media_skill_contracts") in (None, "", [], {})
    ):
        gate["ensure_platform_media_skill_contracts"] = gate.get(
            "ensure_skill_contracts"
        )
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

    # §A.2：测执入口再跑 invoke 写回（warn+写回；不阶段失败）
    if gate.get("finalize_upstream_test_cases") and isinstance(state, dict):
        try:
            _fmeta = finalize_upstream_test_cases_invoke_gate(state, stage=stage)
            if _fmeta.get("changed") or _fmeta.get("invoke_skill_realign"):
                meta["finalize_upstream_test_cases"] = _fmeta
        except Exception:
            logging.getLogger("aiplat.factory_sanitize").debug(
                "finalize_upstream_test_cases skipped", exc_info=True
            )

    if gate.get("sanitize_architecture"):
        fixed, ameta = sanitize_architecture_artifact(
            out, architecture_mode=arch_mode or stage_arch
        )
        meta["architecture"] = ameta
        if fixed != out:
            out = fixed
            art = {"raw_output": out, "elapsed_sec": elapsed_sec, "sanitize": ameta}
        elif ameta.get("contract_blocking"):
            art = (
                dict(art)
                if isinstance(art, dict)
                else {"raw_output": out, "elapsed_sec": elapsed_sec}
            )
            art["sanitize"] = ameta
        # 架构 BOM 多 Agent 开单违约：写入 contract_blocking（默认开启）
        if ameta.get("contract_blocking") and gate.get(
            "fail_on_architecture_contract", True
        ):
            meta["contract_blocking"] = list(
                dict.fromkeys(
                    list(meta.get("contract_blocking") or [])
                    + list(ameta.get("contract_blocking") or [])
                )
            )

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

    # chat_panel 不得绑报告/入库；有问答承诺则注入 Path0 role=qa（默认开）
    _want_qa = bool(gate.get("ensure_qa_chat_panel_consistency", True))
    if _want_qa and ("agent_manifest" in str(out or "") or gate.get("ensure_result_dashboard_skill")):
        _arch_src = None
        _prd_src = None
        if isinstance(state, dict):
            try:
                _ak = resolve_architecture_artifact_key(stage, state)
                if _ak:
                    _arch_src = state.get(_ak)
            except Exception:
                logging.getLogger(__name__).debug(
                    "resolve_architecture_artifact_key skipped", exc_info=True
                )
            try:
                _pk = resolve_prd_artifact_key(stage, state)
                if _pk:
                    _prd_src = state.get(_pk)
            except Exception:
                logging.getLogger(__name__).debug(
                    "resolve_prd_artifact_key skipped", exc_info=True
                )
        fixed, qmeta = ensure_qa_chat_panel_consistency(
            out, architecture_src=_arch_src, prd_src=_prd_src
        )
        if (
            qmeta.get("chat_panel_fixed")
            or qmeta.get("chat_panel_removed")
            or qmeta.get("qa_skill_injected")
            or fixed != out
        ):
            out = fixed
            art = {"raw_output": out, "elapsed_sec": elapsed_sec, "sanitize": qmeta}
            meta["ensure_qa_chat_panel_consistency"] = qmeta
        if qmeta.get("blocking") and gate.get("fail_on_agent_app_contract", True):
            meta["contract_blocking"] = list(
                dict.fromkeys(
                    list(meta.get("contract_blocking") or [])
                    + list(qmeta.get("blocking") or [])
                )
            )

    if gate.get("normalize_media_skill_names"):
        fixed, nmeta = normalize_media_skill_names(out)
        if nmeta.get("remapped") or fixed != out:
            out = fixed
            art = {"raw_output": out, "elapsed_sec": elapsed_sec, "sanitize": nmeta}
            meta["normalize_media_skill_names"] = nmeta

    # 扁平 AGENT.md → agents/{name}/；单 Agent 名对齐 BOM（须在 skill/admit 之前）
    _want_layout = bool(gate.get("normalize_agent_app_layout"))
    if not _want_layout and (
        gate.get("ensure_agent_app_cross_artifact_consistency")
        or gate.get("ensure_agent_app_skill_consistency")
        or gate.get("admit_agent_app_receipt")
        or gate.get("normalize_media_skill_names")
    ):
        _want_layout = "## FILE:" in str(out or "") or '"type":"done"' in str(out or "")
    if _want_layout:
        _arch_for_layout = None
        if isinstance(state, dict):
            _ak_layout = resolve_architecture_artifact_key(stage, state)
            if _ak_layout:
                _arch_for_layout = state.get(_ak_layout)
        fixed, lmeta = normalize_agent_app_layout(out, architecture=_arch_for_layout)
        if (
            lmeta.get("flat_agent_paths_fixed")
            or lmeta.get("agent_renamed_to_bom")
            or fixed != out
        ):
            out = fixed
            art = {"raw_output": out, "elapsed_sec": elapsed_sec, "sanitize": lmeta}
            meta["normalize_agent_app_layout"] = lmeta

    _want_skill_consistency = bool(
        gate.get("ensure_agent_app_skill_consistency")
        or gate.get("normalize_media_skill_names")
        or meta.get("normalize_agent_app_layout")
        or gate.get("admit_agent_app_receipt")
    )
    if _want_skill_consistency and "## FILE:" in str(out or ""):
        fixed, cmeta = ensure_agent_app_skill_consistency(out)
        if (
            cmeta.get("renamed")
            or cmeta.get("frontmatter_fixed")
            or cmeta.get("deduped_stems")
            or cmeta.get("routing_aligned")
            or cmeta.get("merged_speech")
            or cmeta.get("dropped_lifecycle_skills")
            or cmeta.get("skills_injected_from_sanitize")
            or fixed != out
        ):
            out = fixed
            art = {"raw_output": out, "elapsed_sec": elapsed_sec, "sanitize": cmeta}
            meta["ensure_agent_app_skill_consistency"] = cmeta

    if (
        gate.get("ensure_platform_media_skill_contracts")
        or gate.get("normalize_media_skill_names")
        or gate.get("ensure_agent_app_skill_consistency")
        or meta.get("normalize_agent_app_layout")
    ):
        fixed, pmeta = ensure_platform_media_skill_contracts(out)
        if (
            pmeta.get("rewritten")
            or pmeta.get("blocked")
            or pmeta.get("contract_blocking")
            or fixed != out
        ):
            out = fixed
            art = {"raw_output": out, "elapsed_sec": elapsed_sec, "sanitize": pmeta}
            meta["ensure_platform_media_skill_contracts"] = pmeta
            if pmeta.get("contract_blocking"):
                meta["contract_blocking"] = list(
                    dict.fromkeys(
                        list(meta.get("contract_blocking") or [])
                        + list(pmeta.get("contract_blocking") or [])
                    )
                )
                meta["ok"] = False

    if (
        gate.get("ensure_agent_app_cross_artifact_consistency")
        or gate.get("ensure_platform_media_skill_contracts")
        or gate.get("normalize_media_skill_names")
        or gate.get("ensure_agent_app_skill_consistency")
        or meta.get("normalize_agent_app_layout")
        or gate.get("admit_agent_app_receipt")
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
            # 为什么：优先带 name 的明细码，避免 UI 只见裸 bom_product_mismatch
            _admit_blocking: List[str] = []
            for _mm in _batch.get("bom_mismatches") or []:
                if not isinstance(_mm, dict) or not _mm.get("fail_code"):
                    continue
                _fc = str(_mm["fail_code"]).strip()
                _nm = str(_mm.get("name") or "").strip()
                _admit_blocking.append(f"{_fc}:{_nm}" if _nm else _fc)
            if not _admit_blocking and _batch.get("fail_code"):
                _admit_blocking.append(str(_batch.get("fail_code")))
            if (
                _batch.get("bom_ok") is False
                and not _admit_blocking
            ):
                _admit_blocking.append("bom_product_mismatch")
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
            out, aa or {}, find_structured_requirements(state or {}, stage)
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
                    "stage_show_when",
                    "next_when",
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
        _aa_src = None
        if isinstance(state, dict):
            _aa_src = state.get("agent_app")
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
            agent_app_src=_aa_src,
            frontend_pages_src=(state or {}).get("frontend_pages"),
        )
        if (
            fixed != out
            or tmeta.get("coerced_from_pytest")
            or tmeta.get("field_aliases")
            or tmeta.get("assert_schema")
            or tmeta.get("contract_blocking")
            or tmeta.get("guardrail_asserts")
        ):
            out = fixed
            art = {"raw_output": out, "elapsed_sec": elapsed_sec, "sanitize": tmeta}
            meta["test_cases"] = tmeta
        if tmeta.get("contract_blocking") and gate.get(
            "fail_on_test_cases_contract", True
        ):
            meta["contract_blocking"] = list(
                dict.fromkeys(
                    list(meta.get("contract_blocking") or [])
                    + list(tmeta.get("contract_blocking") or [])
                )
            )

    if not meta:
        art = {"raw_output": out, "elapsed_sec": elapsed_sec}
    return out, art, meta
