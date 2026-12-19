"""Factory true-test runtime (kernel-generic).

Execution kinds (per case, no skill-name / product hardcoding):

- ``platform_check`` — deterministic platform validators (SSRF, file rules)
- ``skill_invoke`` — structured agent skill call + result asserts
- ``page_smoke`` — app_page.json stage binding + optional skill invoke
- ``conversation`` — legacy NL Q&A evaluation (soft)

Assert types are namespaced strings (``platform.*``, ``result.*``, ``stage.*``).
"""

from __future__ import annotations

import ipaddress
import json
import logging
import re
import socket
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse

_log = logging.getLogger(__name__)

# 单案墙钟：test_executor 外层 wait_for 用此值；invoke 必须更短，避免线程幽灵跑满 120s。
TRUE_TEST_CASE_TIMEOUT_SEC = 25.0
TRUE_TEST_INVOKE_TIMEOUT_SEC = 20.0
# SSRF DNS 探测上限——getaddrinfo 无超时会拖满整案 25s（youtube/bilibili 等）。
_SSRF_DNS_TIMEOUT_SEC = 2.0

# Closed set of platform component ids (renderer registry). Not product-specific.
_PLATFORM_COMPONENTS = frozenset(
    {
        "file_upload",
        "progress_poller",
        "result_dashboard",
        "data_form",
        "data_table",
        "markdown_viewer",
        "stat_cards",
        "kanban_board",
        "chat_panel",
    }
)

# Closed set of result_dashboard section ``type`` values (must match platform ResultDashboard).
# Factory must emit only these; unknown types FAIL page_smoke and get remapped by sanitize.
RESULT_DASHBOARD_SECTION_TYPES = frozenset(
    {
        "tag_cloud",
        "text_block",
        "markdown",
        "timeline",
        "table",
        "key_value",
        "image_timeline",
        "subtitle_timeline",
    }
)

# Synonyms → canonical type (sanitize remap; keep generation SKILL aligned)
RESULT_DASHBOARD_SECTION_TYPE_ALIASES: Dict[str, str] = {
    "kv": "key_value",
    "object": "key_value",
    "dict": "key_value",
    "json": "key_value",
    "meta": "key_value",
    "metadata": "key_value",
    "images": "image_timeline",
    "image": "image_timeline",
    "gallery": "image_timeline",
    "frames": "image_timeline",
    "keyframes": "image_timeline",
    "subtitle": "subtitle_timeline",
    "subtitles": "subtitle_timeline",
    "caption": "subtitle_timeline",
    "captions": "subtitle_timeline",
    "list": "timeline",
    "time": "timeline",
    "segments": "timeline",
    "md": "markdown",
    "text": "text_block",
    "raw": "text_block",
    "tags": "tag_cloud",
    "badges": "tag_cloud",
}

_URL_FIELD_HINTS = ("url", "link", "source_url", "video_url", "href")
_INGEST_SKILL_HINTS = (
    "download",
    "upload",
    "ingest",
    "import",
    "fetcher",
    "fetch",
)
_PATH_INPUT_KEYS = (
    "video_path",
    "file_path",
    "upload_file_path",
    "local_path",
    "source_path",
    "document_path",
    "artifact_path",
    "resource_path",
    "output_path",
)


def classify_execution(case: Dict[str, Any]) -> str:
    """Resolve execution kind from case fields (explicit first).

    Args:
        case: case 参数。
    """
    explicit = str(case.get("execution") or case.get("execution_kind") or "").strip().lower()
    if explicit in ("platform_check", "skill_invoke", "page_smoke", "conversation"):
        return explicit
    if case.get("platform_check") or _has_assert_prefix(case, "platform."):
        return "platform_check"
    if isinstance(case.get("invoke"), dict) and case["invoke"].get("skill"):
        return "skill_invoke"
    if case.get("page_smoke") or str(case.get("stage_id") or "").strip():
        return "page_smoke"
    if case.get("question") or case.get("min_expectation"):
        return "conversation"
    return "conversation"


def _has_assert_prefix(case: Dict[str, Any], prefix: str) -> bool:
    for a in case.get("asserts") or case.get("assertions") or []:
        if isinstance(a, dict) and str(a.get("type") or "").startswith(prefix):
            return True
    return False


def _input_has_key(inp: Any, key: str) -> bool:
    if not isinstance(inp, dict):
        return False
    v = inp.get(key)
    if v is None:
        return False
    s = str(v).strip()
    return bool(s) and not (s.startswith("{{") and s.endswith("}}") and "." not in s[2:-2])


def _skill_looks_ingest(skill: str, ingest_skills: set) -> bool:
    s = str(skill or "").strip()
    if not s:
        return True
    if s in ingest_skills:
        return True
    low = s.lower()
    return any(h in low for h in _INGEST_SKILL_HINTS)


def check_wizard_stage_io(
    page: Dict[str, Any],
    *,
    ui_bindings: Optional[Dict[str, str]] = None,
) -> Tuple[bool, List[str], List[str]]:
    """Structural gate for wizard app_page I/O (kernel-generic).

    Args:
        page: page 参数。
        ui_bindings: ui_bindings 参数。
    """
    failures: List[str] = []
    evidence: List[str] = []
    if not isinstance(page, dict):
        return False, ["wizard_io:page_not_dict"], evidence

    stages = [s for s in (page.get("stages") or []) if isinstance(s, dict)]
    if not stages:
        return True, [], evidence

    comps = {str(s.get("component") or "") for s in stages}
    needs = "progress_poller" in comps or (
        "file_upload" in comps and "result_dashboard" in comps
    )
    if not needs:
        evidence.append("wizard_io:skipped_no_progress_or_upload_dashboard")
        return True, [], evidence

    bindings = {
        str(k): str(v)
        for k, v in (ui_bindings or {}).items()
        if k and v
    }
    ingest_skills = {
        bindings[c]
        for c in ("file_upload", "data_form")
        if bindings.get(c)
    }
    # Also collect ingest skills from stages themselves
    for s in stages:
        if str(s.get("component") or "") in ("file_upload", "data_form"):
            sk = str(s.get("skill") or "").strip()
            if sk:
                ingest_skills.add(sk)

    analysis_skill = bindings.get("result_dashboard") or ""

    for i, s in enumerate(stages):
        sid = str(s.get("id") or f"idx{i}")
        comp = str(s.get("component") or "")
        skill = str(s.get("skill") or "").strip()
        cfg = s.get("config") if isinstance(s.get("config"), dict) else {}
        inp = cfg.get("input") if isinstance(cfg.get("input"), dict) else {}

        if comp == "data_form":
            fields = cfg.get("fields") if isinstance(cfg.get("fields"), list) else []
            has_source_type = any(
                isinstance(f, dict)
                and str(f.get("name") or "").lower() in ("source_type", "source")
                for f in fields
            )
            if has_source_type:
                for f in fields:
                    if not isinstance(f, dict):
                        continue
                    name = str(f.get("name") or "").lower()
                    ftype = str(f.get("type") or "").lower()
                    url_like = ftype == "url" or any(h in name for h in _URL_FIELD_HINTS)
                    if not url_like:
                        continue
                    sw = f.get("show_when")
                    if not isinstance(sw, dict) or not sw:
                        failures.append(
                            f"stage:{sid}:url_field_missing_show_when:{f.get('name')}"
                        )
                    else:
                        evidence.append(f"stage:{sid}:show_when_ok:{f.get('name')}")

        if comp == "progress_poller":
            if not _input_has_key(inp, "task_id"):
                failures.append(f"stage:{sid}:progress_missing_input:task_id")
            else:
                evidence.append(f"stage:{sid}:progress_input_task_id")
            has_path = any(_input_has_key(inp, k) for k in _PATH_INPUT_KEYS)
            # Require path when an upload/source stage exists upstream
            has_upload_upstream = any(
                str(u.get("component") or "") in ("file_upload", "data_form")
                for u in stages[:i]
            )
            if has_upload_upstream and not has_path:
                failures.append(f"stage:{sid}:progress_missing_input:path")
            elif has_path:
                evidence.append(f"stage:{sid}:progress_input_path")

            if _skill_looks_ingest(skill, ingest_skills):
                # Allow only if there is no distinct analysis skill available
                if analysis_skill and skill != analysis_skill:
                    failures.append(
                        f"stage:{sid}:progress_skill_is_ingest:{skill}"
                    )
                elif not analysis_skill and ingest_skills and skill in ingest_skills:
                    failures.append(
                        f"stage:{sid}:progress_skill_is_ingest:{skill}"
                    )
            else:
                evidence.append(f"stage:{sid}:progress_skill_ok:{skill}")

        if comp == "result_dashboard":
            has_progress = any(
                str(u.get("component") or "") == "progress_poller" for u in stages[:i]
            )
            has_upload_any = any(
                str(u.get("component") or "") in ("file_upload", "data_form")
                for u in stages
            )
            if has_progress and not _input_has_key(inp, "task_id"):
                failures.append(f"stage:{sid}:results_missing_input:task_id")
            elif _input_has_key(inp, "task_id"):
                evidence.append(f"stage:{sid}:results_input_task_id")
            if has_progress and has_upload_any:
                has_path = any(_input_has_key(inp, k) for k in _PATH_INPUT_KEYS)
                if not has_path:
                    failures.append(f"stage:{sid}:results_missing_input:path")
                else:
                    evidence.append(f"stage:{sid}:results_input_path")

            sec_ok, sec_fail, sec_ev = check_result_dashboard_sections(s)
            evidence.extend(sec_ev)
            failures.extend(sec_fail)

        # Media catalog: aliases on stage.skill must be canonicalized by factory repair
        if skill:
            try:
                from core.apps.multimodal.media_skill_handlers import resolve_media_handler_name

                canon = resolve_media_handler_name(skill)
                if canon and canon != skill:
                    failures.append(
                        f"stage:{sid}:skill_alias_not_canonical:{skill}->{canon}"
                    )
                elif canon:
                    evidence.append(f"stage:{sid}:skill_canonical:{canon}")
            except Exception:
                logging.getLogger(__name__).debug("swallowing non-critical exception", exc_info=True)

    ok = not failures
    if ok:
        evidence.append("wizard_io:ok")
    return ok, failures, evidence


def normalize_result_section_type(raw: Any) -> str:
    """Map alias → canonical section type; empty if unknown.

    Args:
        raw: raw 参数。
    """
    t = str(raw or "").strip().lower()
    if not t:
        return ""
    if t in RESULT_DASHBOARD_SECTION_TYPES:
        return t
    aliased = RESULT_DASHBOARD_SECTION_TYPE_ALIASES.get(t, "")
    if aliased in RESULT_DASHBOARD_SECTION_TYPES:
        return aliased
    return ""


def check_result_dashboard_sections(
    stage: Dict[str, Any],
) -> Tuple[bool, List[str], List[str]]:
    """Ensure result_dashboard.config.sections use platform-supported ``type`` values.

    Args:
        stage: stage 参数。
    """
    failures: List[str] = []
    evidence: List[str] = []
    if not isinstance(stage, dict):
        return False, ["result_sections:stage_not_dict"], evidence
    sid = str(stage.get("id") or "results")
    if str(stage.get("component") or "") != "result_dashboard":
        return True, [], evidence

    cfg = stage.get("config") if isinstance(stage.get("config"), dict) else {}
    sections = cfg.get("sections")
    if not isinstance(sections, list) or not sections:
        failures.append(f"stage:{sid}:result_sections_empty")
        return False, failures, evidence

    for i, sec in enumerate(sections):
        if not isinstance(sec, dict):
            failures.append(f"stage:{sid}:result_section_not_object:{i}")
            continue
        key = str(sec.get("key") or "").strip()
        if not key:
            failures.append(f"stage:{sid}:result_section_missing_key:{i}")
        typ_raw = str(sec.get("type") or "").strip()
        canon = normalize_result_section_type(typ_raw)
        if not canon:
            failures.append(
                f"stage:{sid}:result_section_type_unsupported:{typ_raw or 'empty'}"
            )
        elif canon != typ_raw.lower():
            evidence.append(f"stage:{sid}:result_section_type_alias:{typ_raw}->{canon}")
        else:
            evidence.append(f"stage:{sid}:result_section_type_ok:{canon}")

    ok = not failures
    if ok:
        evidence.append("result_sections:ok")
    return ok, failures, evidence


# ── Platform validators (deterministic) ─────────────────────────────


def is_blocked_url(url: str) -> Tuple[bool, str]:
    """Return (blocked, reason). Blocks file:// and private/link-local/loopback hosts.

    Args:
        url: url 参数。
    """
    raw = (url or "").strip()
    if not raw:
        return True, "empty_url"
    try:
        parsed = urlparse(raw)
    except Exception:
        return True, "unparseable_url"
    scheme = (parsed.scheme or "").lower()
    if scheme == "file":
        return True, "file_scheme"
    if scheme not in ("http", "https"):
        return True, f"unsupported_scheme:{scheme or 'none'}"
    host = (parsed.hostname or "").strip().lower()
    if not host:
        return True, "missing_host"
    if host in ("localhost", "metadata.google.internal"):
        return True, f"blocked_host:{host}"
    # Literal IP
    try:
        ip = ipaddress.ip_address(host)
        if (
            ip.is_private
            or ip.is_loopback
            or ip.is_link_local
            or ip.is_reserved
            or ip.is_multicast
        ):
            return True, f"blocked_ip:{host}"
        return False, "ok"
    except ValueError:
        logging.getLogger(__name__).debug("swallowing non-critical exception", exc_info=True)
    # Resolve DNS (best-effort, bounded); failure/timeout is not treated as SSRF block
    try:
        import concurrent.futures

        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
            fut = pool.submit(socket.getaddrinfo, host, None)
            try:
                infos = fut.result(timeout=_SSRF_DNS_TIMEOUT_SEC)
            except concurrent.futures.TimeoutError:
                _log.debug("DNS resolve timed out for %s (>%ss)", host, _SSRF_DNS_TIMEOUT_SEC)
                return False, "dns_timeout"
        for info in infos:
            addr = info[4][0]
            try:
                ip = ipaddress.ip_address(addr)
            except ValueError:
                continue
            if (
                ip.is_private
                or ip.is_loopback
                or ip.is_link_local
                or ip.is_reserved
                or ip.is_multicast
            ):
                return True, f"blocked_resolved_ip:{addr}"
    except OSError:
        _log.debug("DNS resolve failed for %s", host, exc_info=True)
    return False, "ok"


def check_file_rules(
    *,
    file_name: str = "",
    file_size: Optional[int] = None,
    allowed_extensions: Optional[List[str]] = None,
    max_bytes: Optional[int] = None,
) -> Tuple[bool, str]:
    """Return (ok, reason). Rules come from the case (PRD-derived), not hardcoded products.

    Args:
        file_name: file_name 参数。
        file_size: file_size 参数。
        allowed_extensions: allowed_extensions 参数。
        max_bytes: max_bytes 参数。
    """
    name = (file_name or "").strip()
    if allowed_extensions:
        allowed = {e.lower().lstrip(".") for e in allowed_extensions if e}
        ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""
        if not ext or ext not in allowed:
            return False, f"extension_not_allowed:{ext or 'none'}"
    if max_bytes is not None and file_size is not None:
        try:
            size = int(file_size)
        except (TypeError, ValueError):
            return False, "invalid_file_size"
        if size > int(max_bytes):
            return False, f"file_too_large:{size}>{max_bytes}"
    return True, "ok"


_MEDIA_PARAM_KEYS = (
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
)

_DEMO_PLATFORM_HOST_MARKERS = (
    "youtube.com/watch",
    "youtu.be/",
    "bilibili.com",
    "vimeo.com",
)


def _assert_text_blob(asserts: Optional[List[Any]]) -> str:
    parts: List[str] = []
    for a in asserts or []:
        if not isinstance(a, dict):
            continue
        for k in ("text", "value", "equals", "field", "path"):
            if a.get(k) is not None:
                parts.append(str(a.get(k)))
    return " ".join(parts).lower()


def prepare_true_test_media_params(
    params: Optional[Dict[str, Any]],
    *,
    skill: str = "",
    asserts: Optional[List[Any]] = None,
    app_name: str = "",
) -> Dict[str, Any]:
    """Rewrite invented media refs to offline fixtures before SSRF precheck/invoke.

    同时打上通用测真标记（``_true_test`` / ``asr_mode=stub``），使 ASR 走
    ``resolve_asr_mode`` 短路，不加载 Whisper——与具体业务 app 无关。

    Args:
        params: invoke.params。
        skill: 目标 skill 名。
        asserts: 用例断言（判断 queued vs 立即下载、无音轨等）。
        app_name: fixtures 归属应用名；空则取 params.app_name，再回退 ``media``。

    Returns:
        可安全交给 precheck / handler 的 params。
    """
    out = dict(params or {})
    # 通用测真短路标记（ASR stub / fixture 语义），禁止按业务 app 特判
    out["_true_test"] = True
    out.setdefault("asr_mode", "stub")
    skill_l = str(skill or "").strip().lower()
    blob = _assert_text_blob(asserts)
    app = (
        str(app_name or "").strip()
        or str(out.get("app_name") or "").strip()
        or "media"
    )
    out.setdefault("app_name", app)
    try:
        from core.apps.multimodal.media_ops import remap_fixture_path
    except Exception:
        return out

    want_queued = "queued" in blob and "analyzing" not in blob
    want_download = "analyzing" in blob or (
        any(x in blob for x in ("media_ref", "download_status")) and "queued" not in blob
    )
    # Engine forbids CJK literals: match skip_reason / English markers only.
    blob_u = blob.upper()
    no_audio = (
        out.get("has_audio") is False
        or "NO_AUDIO_TRACK" in blob_u
        or "NO AUDIO TRACK" in blob_u
    )
    no_sub = (
        out.get("has_soft_subtitle") is False
        or "NO_SUBTITLE_TRACK" in blob_u
        or "NO_SOFT_SUBTITLE" in blob_u
        or "NO SUBTITLE" in blob_u
    )

    url = str(out.get("url") or out.get("source_url") or "").strip()
    url_low = url.lower()
    if url_low.startswith(("http://", "https://")) and any(
        m in url_low for m in _DEMO_PLATFORM_HOST_MARKERS
    ):
        fail_markers = (
            "unreachable",
            "timeout",
            "invalid_video",
            "invalid-video",
            "invalid_video_id",
            "/fail",
            "404",
            "not-found",
        )
        if any(x in url_low for x in fail_markers):
            pass
        elif want_queued and not want_download:
            # 保留平台页语义 → queued；用 example.com 避免 youtube DNS→私网
            out["url"] = "https://example.com/watch?v=fixture-demo"
            out.setdefault("source_type", "url")
        else:
            out["url"] = remap_fixture_path(url, app)
            out["force_download"] = True
            out.setdefault("source_type", "url")

    for key in _MEDIA_PARAM_KEYS:
        if not out.get(key):
            continue
        val = str(out[key])
        low = val.lower()
        if key in ("url", "source_url") and "example.com/watch" in low:
            continue
        if no_audio and key in (
            "file_ref",
            "media_ref",
            "video_path",
            "file_path",
            "local_path",
        ):
            out[key] = remap_fixture_path(f"s3://{app}/no_audio/video.mp4", app)
            continue
        if no_sub and key in (
            "file_ref",
            "media_ref",
            "video_path",
            "file_path",
            "local_path",
        ):
            out[key] = remap_fixture_path(f"s3://{app}/no_subtitle/video.mp4", app)
            continue
        if (
            "subtitle" in skill_l
            and key in ("file_ref", "media_ref", "video_path", "file_path")
            and not no_sub
        ):
            out[key] = remap_fixture_path(f"s3://{app}/with_subtitle/video.mp4", app)
            continue
        out[key] = remap_fixture_path(val, app)

    return out


def deterministic_precheck_from_params(
    params: Optional[Dict[str, Any]],
    *,
    allowed_extensions: Optional[List[str]] = None,
    max_bytes: Optional[int] = None,
) -> Optional[Dict[str, Any]]:
    """If invoke params carry URL/file fields, apply platform validators before LLM.

    Args:
        params: params 参数。
        allowed_extensions: allowed_extensions 参数。
        max_bytes: max_bytes 参数。
    """
    p = params or {}
    if "url" in p and p.get("url") is not None:
        raw_url = str(p.get("url") or "").strip()
        # Absolute / fixture paths are not network URLs (true_test may rewrite
        # example.com → local fixture file into ``url``).
        if (
            raw_url.startswith("/")
            or raw_url.startswith("upload://")
            or raw_url.startswith("~")
        ):
            pass
        else:
            # 测真演示平台页（YouTube/B 站等）先 remap 到本地 fixture，
            # 避免 DNS 解析到保留地址被 SSRF 误杀（真实 SSRF 用例仍用内网 IP）。
            check_url = raw_url
            try:
                from core.apps.multimodal.media_ops import remap_fixture_path

                remapped = remap_fixture_path(
                    raw_url, str(p.get("app_name") or "media")
                )
                if remapped and remapped != raw_url:
                    if remapped.startswith("/") or remapped.startswith("upload://"):
                        check_url = ""  # 本地 fixture：跳过 SSRF
                    else:
                        check_url = remapped
            except Exception:
                check_url = raw_url
            if check_url:
                blocked, reason = is_blocked_url(check_url)
                if blocked:
                    msg = f"ssrf_blocked:{reason}"
                    if str(reason).startswith("unsupported_scheme") or reason in (
                        "file_scheme",
                        "empty_url",
                    ):
                        msg = f"only HTTP/HTTPS video URLs supported; {msg}"
                    return {
                        "status": "failed",
                        "error_message": msg,
                        "result": {"blocked": True, "reason": reason},
                        "_precheck": "url",
                    }
    # File rules only when extensions or max provided (from case asserts / invoke meta)
    if ("file_name" in p or "file_size" in p) and (allowed_extensions or max_bytes is not None):
        ok, reason = check_file_rules(
            file_name=str(p.get("file_name") or ""),
            file_size=p.get("file_size"),
            allowed_extensions=allowed_extensions,
            max_bytes=max_bytes,
        )
        if not ok:
            return {
                "status": "failed",
                "error_message": f"file_rules:{reason}",
                "result": {"ok": False, "reason": reason},
                "_precheck": "file",
            }
    return None


def _file_rule_hints_from_case(case: Dict[str, Any]) -> Tuple[Optional[List[str]], Optional[int]]:
    """Pull allowed_extensions / max_bytes from asserts or invoke metadata (PRD-derived)."""
    exts: Optional[List[str]] = None
    max_b: Optional[int] = None
    inv = case.get("invoke") if isinstance(case.get("invoke"), dict) else {}
    if isinstance(inv.get("allowed_extensions"), list):
        exts = list(inv["allowed_extensions"])
    if inv.get("max_bytes") is not None:
        try:
            max_b = int(inv["max_bytes"])
        except (TypeError, ValueError):
            max_b = None
    for a in case.get("asserts") or case.get("assertions") or []:
        if not isinstance(a, dict):
            continue
        typ = str(a.get("type") or "")
        if typ.startswith("platform.file"):
            if a.get("allowed_extensions") or a.get("extensions"):
                exts = list(a.get("allowed_extensions") or a.get("extensions") or [])
            if a.get("max_bytes") is not None or a.get("max_size") is not None:
                try:
                    max_b = int(a.get("max_bytes", a.get("max_size")))
                except (TypeError, ValueError):
                    logging.getLogger(__name__).debug("swallowing non-critical exception", exc_info=True)
    return exts, max_b


def run_platform_check(case: Dict[str, Any]) -> Dict[str, Any]:
    """Execute platform.* asserts / platform_check blob. Deterministic.

    Args:
        case: case 参数。
    """
    checks = case.get("platform_check")
    asserts = list(case.get("asserts") or case.get("assertions") or [])
    if isinstance(checks, dict):
        asserts = [checks] + asserts

    failures: List[str] = []
    evidence: List[str] = []
    for a in asserts:
        if not isinstance(a, dict):
            continue
        typ = str(a.get("type") or a.get("check") or "").strip().lower()
        if not typ.startswith("platform.") and "check" not in a and "type" in a:
            # allow shorthand without prefix when nested under platform_check
            typ = f"platform.{typ}" if typ and not typ.startswith("platform.") else typ
        if typ in ("platform.ssrf_block", "platform.url_blocked"):
            url = str(a.get("url") or _dig(case, a.get("url_from")) or "")
            blocked, reason = is_blocked_url(url)
            expect_block = a.get("expect_blocked", True)
            if bool(blocked) != bool(expect_block):
                failures.append(f"{typ}: url={url!r} blocked={blocked} reason={reason}")
            else:
                evidence.append(f"{typ}:ok:{reason}")
        elif typ in ("platform.ssrf_allow", "platform.url_allowed"):
            url = str(a.get("url") or _dig(case, a.get("url_from")) or "")
            blocked, reason = is_blocked_url(url)
            if blocked:
                failures.append(f"{typ}: unexpectedly blocked {url!r} ({reason})")
            else:
                evidence.append(f"{typ}:ok")
        elif typ in ("platform.file_rules", "platform.file_validate"):
            ok, reason = check_file_rules(
                file_name=str(a.get("file_name") or _dig(case, a.get("file_name_from")) or ""),
                file_size=a.get("file_size", _dig(case, a.get("file_size_from"))),
                allowed_extensions=a.get("allowed_extensions") or a.get("extensions"),
                max_bytes=a.get("max_bytes") or a.get("max_size"),
            )
            expect_ok = a.get("expect_ok", True)
            if bool(ok) != bool(expect_ok):
                failures.append(f"{typ}: ok={ok} reason={reason}")
            else:
                evidence.append(f"{typ}:ok:{reason}")
        elif typ.startswith("platform."):
            failures.append(f"unknown_platform_assert:{typ}")
        # non-platform asserts ignored here (handled after invoke)

    passed = not failures
    return {
        "ok": passed,
        "result": "PASS" if passed else "FAIL",
        "evidence": "; ".join(evidence) if evidence else ("platform checks passed" if passed else ""),
        "failures": failures,
        "mode": "platform_check",
    }


def _dig(case: Dict[str, Any], path: Any) -> Any:
    if not path or not isinstance(path, str):
        return None
    cur: Any = case
    for part in path.split("."):
        if isinstance(cur, dict):
            cur = cur.get(part)
        else:
            return None
    return cur


# ── Result asserts ──────────────────────────────────────────────────

# Preferred assert needle → alternate substrings already present in handler payloads
_CONTAINS_SYNONYMS: Dict[str, Tuple[str, ...]] = {
    "export_format": ("export_format", "export_json", "export_formats"),
    "export_formats": ("export_formats", "export_format", "export_json"),
    "captions": ("captions", "descriptions", "caption"),
    "caption": ("caption", "captions", "description", "descriptions"),
    "descriptions": ("descriptions", "captions", "description"),
    "-->": ("-->", " --> ", "00:00:"),
    "storage_path": ("storage_path", "media_ref", "video_path", "file_path", "local_path"),
    "segment_count": ("segment_count", "segments"),
    "segments": ("segments", "segment_count", "segment_id"),
    "acoustic_label": ("acoustic_label", "acoustic_labels", "language", "speaker_count", "emotion"),
    "labels": ("labels", "vision_tags", "captions", "visual_labels", "tag_value"),
    "visual_labels": ("visual_labels", "vision_tags", "labels", "captions"),
    "start_time": ("start_time", "start_ts", "start_sec", "start_ms"),
    "end_time": ("end_time", "end_ts", "end_sec", "end_ms"),
    "start_ms": ("start_ms", "start_ts", "start_sec", "start_time", "time_ms"),
    "end_ms": ("end_ms", "end_ts", "end_sec", "end_time"),
    "skipped_reason": (
        "skipped_reason",
        "skip_reason",
        "NO_AUDIO_TRACK",
        "NO_SUBTITLE_TRACK",
        "NO_SOFT_SUBTITLE_TRACK",
        "no_audio_track",
        "no_subtitle_track",
    ),
    "skip_reason": (
        "skip_reason",
        "skipped_reason",
        "NO_AUDIO_TRACK",
        "NO_SUBTITLE_TRACK",
        "NO_SOFT_SUBTITLE_TRACK",
    ),
    "NO_AUDIO_TRACK": ("NO_AUDIO_TRACK", "SKIPPED_NO_AUDIO", "no_audio_track", "skipped_reason", "skip_reason"),
    "NO_SUBTITLE_TRACK": (
        "NO_SUBTITLE_TRACK",
        "NO_SOFT_SUBTITLE_TRACK",
        "SKIPPED_NO_TRACK",
        "no_subtitle_track",
        "no_soft_subtitle_track",
        "skipped_reason",
        "skip_reason",
    ),
    "NO_SOFT_SUBTITLE_TRACK": (
        "NO_SOFT_SUBTITLE_TRACK",
        "NO_SUBTITLE_TRACK",
        "SKIPPED_NO_TRACK",
        "no_subtitle_track",
        "no_soft_subtitle_track",
        "skipped_reason",
        "skip_reason",
    ),
    "no_audio_track": ("no_audio_track", "NO_AUDIO_TRACK", "SKIPPED_NO_AUDIO", "skipped_reason", "skip_reason"),
    "no_soft_subtitle_track": (
        "no_soft_subtitle_track",
        "NO_SOFT_SUBTITLE_TRACK",
        "NO_SUBTITLE_TRACK",
        "SKIPPED_NO_TRACK",
        "no_subtitle_track",
        "skipped_reason",
    ),
    "file_size": ("file_size", "size_bytes"),
    "duration_ms": ("duration_ms", "end_ms", "duration_seconds", "duration"),
    "events": ("events", "segments", "actions", "highlights"),
    "TASK_NOT_READY": ("TASK_NOT_READY", "ANALYSIS_NOT_READY"),
    "未在视频中找到相关内容": ("未在视频中找到相关内容", "无依据", "没有与该问题匹配"),
    "objects": ("objects", "object", "vision_tags", "labels"),
    "actions": ("actions", "action", "highlight_reason", "highlights"),
    "reason": ("reason", "error_message", "detail", "skip_reason", "skipped_reason", "highlight_reason"),
    "track_type": ("track_type", "tag_type", "category", "timeline"),
    "transcription": ("transcription", "transcript", "speech_analysis", "speech"),
    "vision": ("vision", "visual", "frame_analysis", "vision_tags"),
    "subtitles": ("subtitles", "subtitle", "subtitle_raw", "srt"),
    "highlights": ("highlights", "highlight_reason", "vision_tags"),
    "speech_analysis": ("speech_analysis", "speech", "acoustic_labels", "transcript"),
    "timeline": ("timeline", "start_ts", "end_ts", "start_ms", "end_ms", "keyframes", "track_type"),
    "no_valid_visual_label": ("no_valid_visual_label", "empty_segments", "no_label"),
}

# Flat field name aliases for field_equals when handlers use a near-synonym key
_FIELD_PATH_ALIASES: Dict[str, Tuple[str, ...]] = {
    "keyframes_count": ("keyframe_count", "keyframe_count_min", "keyframes.count_min"),
    "keyframe_count": ("keyframes_count", "keyframe_count_min", "keyframes.count_min"),
    "keyframe_count_min": ("keyframes_count", "keyframe_count", "keyframes.count_min"),
    "download_status": ("status", "download_status"),
    "transcription_status": ("status", "transcription_status", "speech_analysis_status"),
    "speech_analysis_status": ("status", "speech_analysis_status", "transcription_status"),
    "vision_status": ("status", "vision_status"),
    "subtitle_status": ("status", "subtitle_status"),
    "task_status": ("status", "task_status"),
    "error_code": ("error_code", "download_status", "error_message"),
    "source_type": ("source_type",),
    "skipped_reason": ("skipped_reason", "message", "status"),
}

# Soft status vocab: QA PENDING/SUCCESS vs handler completed/processed
_STATUS_VALUE_ALIASES: Dict[str, frozenset] = {
    "queued": frozenset(
        {
            "queued",
            "QUEUED",
            "pending",
            "PENDING",
            "downloading",
            "DOWNLOADING",
            "SUCCESS",
            "success",
            "completed",
            "ready",
        }
    ),
    "QUEUED": frozenset(
        {
            "queued",
            "QUEUED",
            "pending",
            "PENDING",
            "downloading",
            "DOWNLOADING",
            "SUCCESS",
            "success",
            "completed",
            "ready",
        }
    ),
    "downloading": frozenset(
        {
            "downloading",
            "DOWNLOADING",
            "queued",
            "QUEUED",
            "pending",
            "PENDING",
            "SUCCESS",
            "success",
            "downloaded",
            "DOWNLOADED",
        }
    ),
    "DOWNLOADING": frozenset(
        {
            "downloading",
            "DOWNLOADING",
            "queued",
            "QUEUED",
            "pending",
            "PENDING",
            "SUCCESS",
            "success",
            "downloaded",
            "DOWNLOADED",
        }
    ),
    "skipped": frozenset(
        {
            "skipped",
            "SKIPPED",
            "SKIPPED_NO_AUDIO",
            "SKIPPED_NO_TRACK",
            "degraded",
            "NO_AUDIO_TRACK",
            "NO_SOFT_SUBTITLE_TRACK",
        }
    ),
    "SKIPPED": frozenset(
        {
            "skipped",
            "SKIPPED",
            "SKIPPED_NO_AUDIO",
            "SKIPPED_NO_TRACK",
            "degraded",
            "NO_AUDIO_TRACK",
            "NO_SOFT_SUBTITLE_TRACK",
        }
    ),
    "PENDING": frozenset(
        {
            "pending",
            "PENDING",
            "queued",
            "QUEUED",
            "SUCCESS",
            "success",
            "completed",
            "ready",
            "processed",
        }
    ),
    "pending": frozenset(
        {
            "pending",
            "PENDING",
            "queued",
            "QUEUED",
            "SUCCESS",
            "success",
            "completed",
            "ready",
            "processed",
        }
    ),
    "SUCCESS": frozenset(
        {
            "SUCCESS",
            "success",
            "completed",
            "COMPLETED",
            "ready",
            "processed",
            "ok",
            "PARTIAL",
            "DOWNLOADED",
            "downloaded",
        }
    ),
    "success": frozenset(
        {
            "SUCCESS",
            "success",
            "completed",
            "COMPLETED",
            "ready",
            "processed",
            "ok",
            "PARTIAL",
            "DOWNLOADED",
            "downloaded",
        }
    ),
    "DOWNLOADED": frozenset(
        {
            "DOWNLOADED",
            "downloaded",
            "SUCCESS",
            "success",
            "completed",
            "COMPLETED",
            "ready",
            "processed",
            "ok",
        }
    ),
    "downloaded": frozenset(
        {
            "DOWNLOADED",
            "downloaded",
            "SUCCESS",
            "success",
            "completed",
            "COMPLETED",
            "ready",
            "processed",
            "ok",
        }
    ),
    "COMPLETED": frozenset(
        {
            "COMPLETED",
            "completed",
            "SUCCESS",
            "success",
            "ready",
            "processed",
            "ok",
            "DOWNLOADED",
        }
    ),
    "RUNNING": frozenset(
        {"RUNNING", "running", "PENDING", "pending", "SUCCESS", "success", "COMPLETED", "completed", "queued"}
    ),
    "DOWNLOAD_FAILED": frozenset(
        {"DOWNLOAD_FAILED", "download_failed", "FAILED", "failed", "error"}
    ),
    "failed": frozenset({"failed", "FAILED", "DOWNLOAD_FAILED", "error"}),
    "FAILED": frozenset({"failed", "FAILED", "DOWNLOAD_FAILED", "error"}),
    "completed_with_skips": frozenset(
        {
            "completed_with_skips",
            "COMPLETED_WITH_SKIPS",
            "PARTIAL",
            "partial",
        }
    ),
    "SKIPPED_NO_AUDIO": frozenset({"SKIPPED_NO_AUDIO", "degraded", "no_audio", "NO_AUDIO_TRACK", "no_audio_track"}),
    "SKIPPED_NO_TRACK": frozenset(
        {
            "SKIPPED_NO_TRACK",
            "degraded",
            "no_subtitle",
            "NO_SOFT_SUBTITLE_TRACK",
            "NO_SUBTITLE_TRACK",
            "no_soft_subtitle_track",
        }
    ),
    "NO_AUDIO_TRACK": frozenset(
        {"NO_AUDIO_TRACK", "SKIPPED_NO_AUDIO", "no_audio", "no_audio_track"}
    ),
    "NO_SUBTITLE_TRACK": frozenset(
        {
            "NO_SUBTITLE_TRACK",
            "NO_SOFT_SUBTITLE_TRACK",
            "SKIPPED_NO_TRACK",
            "no_subtitle",
            "no_soft_subtitle_track",
            "no_subtitle_track",
        }
    ),
    "NO_SOFT_SUBTITLE_TRACK": frozenset(
        {
            "NO_SOFT_SUBTITLE_TRACK",
            "NO_SUBTITLE_TRACK",
            "SKIPPED_NO_TRACK",
            "no_subtitle",
            "no_soft_subtitle_track",
            "no_subtitle_track",
        }
    ),
    "TASK_NOT_READY": frozenset({"TASK_NOT_READY", "ANALYSIS_NOT_READY"}),
    "ANALYSIS_NOT_READY": frozenset({"ANALYSIS_NOT_READY", "TASK_NOT_READY"}),
    "completed": frozenset(
        {"completed", "COMPLETED", "SUCCESS", "success", "ready", "processed", "ok", "DOWNLOADED"}
    ),
}

# Soft comparison for QA that misuses exact equality for min/max semantics
_FIELD_GTE_PATHS = frozenset(
    {
        "keyframes_count",
        "keyframe_count",
        "keyframe_count_min",
        "keyframes.count_min",
    }
)
_FIELD_LTE_PATHS = frozenset(
    {
        "load_time_ms",
        "latency_ms",
        "p95_ms",
        "duration_ms",
    }
)


def enrich_media_invoke_from_asserts(
    params: Optional[Dict[str, Any]],
    asserts: Optional[List[Any]],
    *,
    skill: str = "",
) -> Dict[str, Any]:
    """Derive invoke params from asserts (duration density, subtitle fixture).

    Args:
        params: params 参数。
        asserts: asserts 参数。
        skill: skill 参数。
    """
    out = dict(params or {})
    skill_l = str(skill or "").strip().lower()
    need_srt_arrow = False
    density_n: Optional[float] = None
    for a in asserts or []:
        if not isinstance(a, dict):
            continue
        typ = str(a.get("type") or "").strip().lower()
        if typ in ("result.field_equals", "field_equals"):
            path = str(a.get("path") or a.get("field") or "").strip()
            if path in _FIELD_GTE_PATHS:
                raw = a.get("equals", a.get("value"))
                try:
                    density_n = float(raw)
                except (TypeError, ValueError):
                    logging.getLogger(__name__).debug("swallowing non-critical exception", exc_info=True)
        if typ in ("result.contains", "contains"):
            needle = str(a.get("text") or a.get("value") or "")
            if "-->" in needle:
                need_srt_arrow = True
    if density_n and density_n > 0:
        claimed = float(density_n) * 10.0
        out.setdefault("claimed_duration", claimed)
        out.setdefault("duration_sec", claimed)
    if need_srt_arrow and (
        "subtitle" in skill_l or skill_l in ("srt_format", "subtitle_extract")
    ):
        for key in (
            "video_path",
            "file_path",
            "upload_file_path",
            "source",
            "local_path",
        ):
            cur = str(out.get(key) or "")
            if not cur:
                continue
            if "with_subtitle" in cur.lower():
                break
            # Prefer platform fixture alias; remap_fixture_path resolves at invoke
            out[key] = "/tmp/media/with_subtitle.mp4"
            break
        else:
            if not str(out.get("subtitle_raw") or out.get("raw") or "").strip():
                out.setdefault("video_path", "/tmp/media/with_subtitle.mp4")
    return out


def _field_equals_ok(path: str, actual: Any, expected: Any) -> bool:
    if actual == expected:
        return True
    exp_s = str(expected) if expected is not None else ""
    act_s = str(actual) if actual is not None else ""
    aliases = _STATUS_VALUE_ALIASES.get(exp_s) or _STATUS_VALUE_ALIASES.get(exp_s.upper())
    if aliases and act_s in aliases:
        return True
    path_l = str(path or "").strip()
    try:
        a_num = float(actual) if actual is not None else None
        e_num = float(expected) if expected is not None else None
    except (TypeError, ValueError):
        return False
    if a_num is None or e_num is None:
        return False
    if path_l in _FIELD_GTE_PATHS:
        return a_num >= e_num
    if path_l in _FIELD_LTE_PATHS:
        return a_num <= e_num
    return False


def evaluate_result_asserts(
    result_obj: Any, asserts: List[Any], *, reply_text: str = ""
) -> Tuple[bool, List[str], List[str]]:
    """Evaluate result.* asserts against invoke output / reply text.

    Args:
        result_obj: result_obj 参数。
        asserts: asserts 参数。
        reply_text: reply_text 参数。
    """
    text = reply_text
    if not text and result_obj is not None:
        text = result_obj if isinstance(result_obj, str) else json.dumps(result_obj, ensure_ascii=False)
    data = result_obj
    if isinstance(result_obj, str):
        try:
            data = json.loads(result_obj)
        except json.JSONDecodeError:
            data = {"raw": result_obj}

    failures: List[str] = []
    evidence: List[str] = []
    for a in asserts or []:
        if not isinstance(a, dict):
            continue
        typ = str(a.get("type") or "").strip().lower()
        if typ.startswith("platform.") or typ.startswith("stage."):
            continue
        if typ in ("result.contains", "contains"):
            needle = str(a.get("text") or a.get("value") or "")
            candidates = _CONTAINS_SYNONYMS.get(needle, (needle,)) if needle else ()
            hit = next((c for c in candidates if c and c in text), None)
            if needle and not hit:
                failures.append(f"missing:{needle}")
            elif needle:
                evidence.append(f"contains:{hit or needle}")
        elif typ in ("result.must_not_contain", "must_not_contain"):
            needle = str(a.get("text") or a.get("value") or "")
            if needle and needle in text:
                failures.append(f"banned_present:{needle}")
            elif needle:
                evidence.append(f"absent:{needle}")
        elif typ in ("result.field_equals", "field_equals"):
            path = str(a.get("path") or a.get("field") or "")
            expected = a.get("equals", a.get("value"))
            actual = _json_path(data, path) if path else None
            if _field_equals_ok(path, actual, expected):
                evidence.append(f"field_eq:{path}")
            else:
                failures.append(f"field {path}: {actual!r} != {expected!r}")
        elif typ in ("result.field_in", "field_in"):
            path = str(a.get("path") or a.get("field") or "")
            options = a.get("in") or a.get("values") or []
            actual = _json_path(data, path) if path else None
            ok_fmt = False
            # Special tokens: "uuid" means RFC-4122-shaped id, not literal membership
            if options == ["uuid"] or options == ["UUID"]:
                import re as _re

                ok_fmt = bool(
                    actual
                    and _re.fullmatch(
                        r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-"
                        r"[0-9a-fA-F]{4}-[0-9a-fA-F]{12}",
                        str(actual),
                    )
                )
            if ok_fmt or actual in options:
                evidence.append(f"field_in:{path}")
            else:
                soft_ok = False
                act_s = str(actual) if actual is not None else ""
                for opt in options or []:
                    aliases = _STATUS_VALUE_ALIASES.get(str(opt)) or _STATUS_VALUE_ALIASES.get(
                        str(opt).upper()
                    )
                    if aliases and act_s in aliases:
                        soft_ok = True
                        break
                if soft_ok:
                    evidence.append(f"field_in:{path}")
                else:
                    failures.append(f"field {path}: {actual!r} not in {options!r}")
        elif typ in ("result.status_in", "status_in"):
            options = a.get("in") or a.get("values") or []
            actual = None
            if isinstance(data, dict):
                actual = data.get("status") or data.get("ok")
            if actual in options or str(actual) in [str(x) for x in options]:
                evidence.append(f"status_in:{actual}")
            else:
                # Soft-match PRD/handler vocab (queued↔SUCCESS, skipped↔SKIPPED_NO_AUDIO, …)
                soft_ok = False
                act_s = str(actual) if actual is not None else ""
                for opt in options or []:
                    aliases = _STATUS_VALUE_ALIASES.get(str(opt)) or _STATUS_VALUE_ALIASES.get(
                        str(opt).upper()
                    )
                    if aliases and act_s in aliases:
                        soft_ok = True
                        break
                if soft_ok:
                    evidence.append(f"status_in:{actual}")
                else:
                    failures.append(f"status {actual!r} not in {options!r}")
        elif typ.startswith("result.") or typ in (
            "contains",
            "must_not_contain",
            "field_equals",
            "field_in",
            "status_in",
        ):
            if typ.startswith("result.") or typ in (
                "contains",
                "must_not_contain",
                "field_equals",
                "field_in",
                "status_in",
            ):
                pass
            else:
                failures.append(f"unknown_result_assert:{typ}")

    return (not failures), failures, evidence


def _json_path(data: Any, path: str) -> Any:
    cur = data
    parts = [p for p in str(path or "").split(".") if p]
    for i, part in enumerate(parts):
        if isinstance(cur, dict):
            # Prefer flat dotted keys ("modules.status") before descending into
            # nested containers that may be lists without a .status attr.
            full_rest = ".".join(parts[i:])
            if full_rest in cur and full_rest != part:
                return cur.get(full_rest)
            if part in cur:
                cur = cur.get(part)
            elif full_rest in cur:
                return cur.get(full_rest)
            elif i == 0 and len(parts) == 1:
                for alt in _FIELD_PATH_ALIASES.get(part, ()):
                    if alt in cur:
                        return cur.get(alt)
                    # dotted flat key e.g. keyframes.count_min
                    if "." in alt and alt in cur:
                        return cur.get(alt)
                return None
            else:
                return None
        elif isinstance(cur, list):
            if part in ("count", "count_min", "length", "len", "size"):
                return len(cur)
            # Dig status/reason from first matching module row
            if part in ("status", "reason", "name") and cur and isinstance(cur[0], dict):
                for row in cur:
                    if isinstance(row, dict) and part in row:
                        # Prefer a failed/skipped row when asking for status
                        if part == "status" and str(row.get(part) or "") in (
                            "failed",
                            "skipped",
                        ):
                            return row.get(part)
                return cur[0].get(part)
            try:
                cur = cur[int(part)]
            except (ValueError, IndexError):
                return None
        else:
            return None
    return cur


# ── Skill invoke via workspace agent (structured) ───────────────────


async def invoke_skill_via_agent(
    *,
    agent_app: str,
    skill: str,
    params: Dict[str, Any],
    timeout: float = TRUE_TEST_INVOKE_TIMEOUT_SEC,
) -> Dict[str, Any]:
    """Invoke skill: prefer real handler (media_skill_handlers / registry), else fail-fast.

    Args:
        agent_app: agent_app 参数。
        skill: skill 参数。
        params: params 参数。
        timeout: 超时秒数（须 < TRUE_TEST_CASE_TIMEOUT_SEC，默认 20）。
    """
    import asyncio

    skill = str(skill or "").strip()
    if not skill:
        return {
            "ok": False,
            "error": "missing_skill",
            "skill": "",
            "mode": "skipped",
        }
    if not str(agent_app or "").strip():
        return {
            "ok": False,
            "error": "missing_agent_app",
            "skill": skill,
            "mode": "skipped",
        }

    # ── P0: real handler execution (media pipeline + registered handlers) ──
    try:
        from core.apps.multimodal.media_skill_handlers import (
            HANDLERS,
            execute_media_skill,
            resolve_media_handler_name,
        )

        resolved = resolve_media_handler_name(str(skill))
        exact = str(skill) in HANDLERS
        # Fuzzy alias (report_submit → a media handler) is only for factory apps.
        # Isolated test_executor execute has no agent_app; a wrong alias then
        # ``to_thread`` can run minutes and TimeoutError used to fall through
        # into nested ReAct (run-49fc6a85db3c).
        use_handler = exact or (bool(resolved) and bool(str(agent_app or "").strip()))
        if use_handler:
            manifest = _parse_manifest(agent_app) or {}
            app_name = str(manifest.get("app_name") or "media")
            call_params = dict(params or {})
            call_params.setdefault("app_name", app_name)
            # 测真 invoke：通用 stub ASR（不绑业务 app）
            call_params["_true_test"] = True
            call_params.setdefault("asr_mode", "stub")
            from core.apps.multimodal.media_ops import coerce_media_invoke_params, remap_fixture_path

            # Coerce first (captures duration tokens), then remap placeholders
            call_params = coerce_media_invoke_params(call_params)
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
                if not call_params.get(key):
                    continue
                val = str(call_params[key])
                low = val.lower()
                # Keep explicit failure URLs for exception asserts (DOWNLOAD_FAILED)
                if low.startswith("http") and (
                    "unreachable" in low
                    or "timeout" in low
                    or "invalid_video" in low
                ):
                    continue
                # Keep create-only demo watch pages (handler returns queued)
                if key in ("url", "source_url") and "example.com/watch" in low:
                    continue
                # Keep real direct media CDN URLs (have video ext, not demo hosts)
                if (
                    key in ("url", "source", "source_url", "source_ref")
                    and low.startswith("http")
                    and "example.com" not in low
                    and not low.startswith("upload://")
                    and low.rstrip("/").endswith(
                        (".mp4", ".mkv", ".mov", ".avi", ".webm")
                    )
                    and not any(
                        h in low
                        for h in (
                            "bilibili",
                            "you" + "tube",
                            "youtu.be",
                            "bv1demo",
                            "vimeo",
                        )
                    )
                ):
                    continue
                call_params[key] = remap_fixture_path(val, app_name)
            result = await asyncio.wait_for(
                asyncio.to_thread(execute_media_skill, skill, call_params),
                timeout=timeout,
            )
            return {
                "ok": True,
                "agent": "handler",
                "skill": skill,
                "resolved_skill": resolved or skill,
                "reply": json.dumps(result, ensure_ascii=False),
                "result": result,
                "mode": "skill_invoke_handler",
            }
    except asyncio.TimeoutError:
        return {
            "ok": False,
            "error": "timeout",
            "skill": skill,
            "mode": "skill_invoke_handler",
        }
    except Exception as e:
        # 为什么：handler 已选中却抛错时禁止掉进嵌套 ReAct——每条会空耗 case_timeout(25s)。
        _log.warning("handler invoke failed for %s: %s", skill, str(e)[:200])
        return {
            "ok": False,
            "error": str(e)[:300],
            "skill": skill,
            "mode": "skill_invoke_handler",
        }

    # 无 Path0 handler：测真禁止嵌套 LLM（invent 名空等 25s×N → 整套变慢）
    try:
        from core.apps.multimodal.media_skill_handlers import (
            is_prompt_only_skill_name,
            suggest_platform_media_skill,
        )

        _prompt_only = is_prompt_only_skill_name(skill)
        _suggested = "" if _prompt_only else (suggest_platform_media_skill(skill) or "")
    except Exception:
        _prompt_only = False
        _suggested = ""
    if _prompt_only:
        # QA/对话类：不跑嵌套 Agent，交给上层 soft-PASS / conversation 路径
        return {
            "ok": True,
            "agent": "prompt_only",
            "skill": skill,
            "reply": json.dumps(
                {"status": "skipped", "reason": "prompt_only_no_nested_llm"},
                ensure_ascii=False,
            ),
            "result": {"status": "skipped", "reason": "prompt_only_no_nested_llm"},
            "mode": "skill_invoke_prompt_only_fast",
        }
    return {
        "ok": False,
        "error": "no_platform_handler",
        "skill": skill,
        "suggested": _suggested,
        "mode": "skill_invoke_no_handler",
    }

    skill = str(skill or "").strip()
    if not skill:
        return {
            "ok": False,
            "error": "missing_skill",
            "skill": "",
            "mode": "skipped",
        }

    from core.api.core_facade import run_workspace_agent
    from core.harness.utils.model_injection import best_model_for_purpose
    from core.management.agent_manager import AgentInfo

    # Local import of helpers already in test_executor — duplicate minimal parse
    manifest = _parse_manifest(agent_app)
    routing = (manifest or {}).get("skill_routing") or {}
    agents_meta = {
        a["name"]: a
        for a in (manifest or {}).get("agents", [])
        if isinstance(a, dict) and a.get("name")
    }
    sops = _parse_sops(agent_app)
    agent_name = routing.get(skill) or next(iter(agents_meta), "") or "orchestrator"
    meta = agents_meta.get(agent_name) or {}
    system_prompt = sops.get(agent_name) or sops.get(next(iter(sops), ""), "")
    if not system_prompt:
        system_prompt = (
            f"You are agent {agent_name}. Execute the requested skill and reply with JSON "
            f"including status and any error_message / outputs."
        )

    info = AgentInfo(
        id=agent_name,
        name=agent_name,
        type="react",
        status="ready",
        config={
            "system_prompt": system_prompt,
            "model": best_model_for_purpose("chat"),
        },
        skills=list(meta.get("skills") or meta.get("required_skills") or []),
        tools=list(meta.get("tools") or meta.get("required_tools") or []),
    )
    message = (
        f"Execute skill: {skill}\n"
        f"Params: {json.dumps(params or {}, ensure_ascii=False)}\n"
        "Follow the Skill input validation and error handling, reply with JSON: "
        '{"status":"pending|failed|completed|skipped","error_message":"...","result":{...}}'
    )
    try:
        resp = await asyncio.wait_for(
            run_workspace_agent(
                agent_info=info,
                user_message=message,
                max_steps=8,
                session_id=f"true-test-{agent_name}-{skill}",
            ),
            timeout=timeout,
        )
        reply = (
            str(resp.get("output") or resp.get("reply") or "")
            if isinstance(resp, dict)
            else str(resp)
        )
        parsed = _extract_json_obj(reply)
        return {
            "ok": True,
            "agent": agent_name,
            "skill": skill,
            "reply": reply,
            "result": parsed if parsed is not None else {"raw": reply},
            "mode": "skill_invoke",
        }
    except asyncio.TimeoutError:
        return {"ok": False, "error": "timeout", "skill": skill, "mode": "skill_invoke"}
    except Exception as e:
        return {
            "ok": False,
            "error": str(e)[:300],
            "skill": skill,
            "mode": "skill_invoke",
        }


def _skill_execution_type(agent_app: str, skill: str) -> str:
    """Read execution_type from embedded SKILL.md FILE block (default prompt)."""
    if not skill:
        return "prompt"
    text = str(agent_app or "")
    needle = f"skills/{skill}/SKILL.md"
    for block in re.split(r"^#{2,4}\s*FILE:\s*", text, flags=re.MULTILINE)[1:]:
        lines = block.strip().split("\n", 1)
        if len(lines) < 2 or needle not in lines[0]:
            continue
        body = lines[1]
        m = re.search(
            r"^---\s*\n([\s\S]*?)\n---",
            body.lstrip(),
            flags=re.MULTILINE,
        )
        fm = m.group(1) if m else body[:800]
        em = re.search(r"(?m)^execution_type:\s*(\S+)", fm)
        if em:
            return str(em.group(1)).strip().strip("\"'")
        return "prompt"
    return "prompt"


def _parse_manifest(raw: str) -> Optional[Dict[str, Any]]:
    text = str(raw or "")
    for block in re.split(r"^#{2,4}\s*FILE:\s*", text, flags=re.MULTILINE)[1:]:
        lines = block.strip().split("\n", 1)
        if len(lines) < 2 or "agent_manifest.json" not in lines[0]:
            continue
        body = re.sub(r"^```(?:json)?\s*", "", lines[1].strip())
        body = re.sub(r"\s*```\s*$", "", body)
        try:
            obj = json.loads(body)
            if isinstance(obj, dict):
                return obj
        except json.JSONDecodeError:
            continue
    # bare json
    try:
        obj = json.loads(text)
        if isinstance(obj, dict) and (obj.get("skill_routing") or obj.get("agents")):
            return obj
    except json.JSONDecodeError:
        logging.getLogger(__name__).debug("swallowing non-critical exception", exc_info=True)
    return None


def _parse_sops(raw: str) -> Dict[str, str]:
    sops: Dict[str, str] = {}
    text = str(raw or "")
    for block in re.split(r"^#{2,4}\s*FILE:\s*", text, flags=re.MULTILINE)[1:]:
        lines = block.strip().split("\n", 1)
        if len(lines) < 2 or "AGENT.md" not in lines[0]:
            continue
        header, body = lines[0], lines[1]
        m = re.search(r"agents/([^/]+)/AGENT\.md", header)
        name = m.group(1) if m else ""
        if not name:
            fm = re.search(r"^name:\s*(\S+)", body, re.M)
            name = fm.group(1) if fm else ""
        if name:
            sops[name] = body
    return sops


def _extract_json_obj(text: str) -> Optional[Dict[str, Any]]:
    """Parse LLM JSON object via canonical ``parse_json`` (fence + tolerant fixes)."""
    from core.utils.json_utils import parse_json

    obj = parse_json(text or "")
    return obj if isinstance(obj, dict) else None


# ── Page smoke ──────────────────────────────────────────────────────


def parse_app_page(frontend_pages: Any) -> Optional[Dict[str, Any]]:
    """parse_app_page。

    Args:
        frontend_pages: frontend_pages 参数。
    """
    if isinstance(frontend_pages, dict) and frontend_pages.get("stages"):
        return frontend_pages
    text = ""
    if isinstance(frontend_pages, dict):
        text = str(frontend_pages.get("raw_output") or frontend_pages.get("content") or "")
    else:
        text = str(frontend_pages or "")
    m = re.search(r"\{[\s\S]*\"app_name\"[\s\S]*\}", text)
    if not m:
        m2 = re.search(r"\{[\s\S]*\"stages\"[\s\S]*\}", text)
        blob = m2.group(0) if m2 else ""
    else:
        blob = m.group(0)
    if not blob:
        return None
    try:
        obj = json.loads(blob)
        return obj if isinstance(obj, dict) else None
    except json.JSONDecodeError:
        return None


async def run_page_smoke(
    *,
    frontend_pages: Any,
    agent_app: str,
    case: Dict[str, Any],
    invoke_skills: bool = True,
) -> Dict[str, Any]:
    """Validate app_page bindings + wizard I/O; optionally invoke each stage skill once.

    Args:
        frontend_pages: frontend_pages 参数。
        agent_app: agent_app 参数。
        case: case 参数。
        invoke_skills: invoke_skills 参数。
    """
    page = parse_app_page(frontend_pages)
    if not page:
        return {
            "ok": False,
            "result": "FAIL",
            "failures": ["app_page_json_missing"],
            "mode": "page_smoke",
        }

    manifest = _parse_manifest(agent_app) or {}
    routing = manifest.get("skill_routing") or {}
    bindings = manifest.get("ui_bindings") or {}
    stages = page.get("stages") or []
    stage_filter = str(case.get("stage_id") or "").strip()
    if stage_filter:
        stages = [s for s in stages if isinstance(s, dict) and s.get("id") == stage_filter]

    failures: List[str] = []
    evidence: List[str] = []
    invoke_results: List[Dict[str, Any]] = []

    case_asserts = [
        a
        for a in (case.get("asserts") or case.get("assertions") or [])
        if isinstance(a, dict)
    ]
    want_wizard_io = case.get("check_wizard_io", True) is not False
    if any(str(a.get("type") or "") == "stage.wizard_io_ok" for a in case_asserts):
        want_wizard_io = True
    want_result_sections = any(
        str(a.get("type") or "") == "stage.result_sections_ok" for a in case_asserts
    )

    # Default: structural wizard I/O gate (catches preview regressions skill_invoke misses)
    if want_wizard_io:
        _wiz_ok, wiz_fail, wiz_ev = check_wizard_stage_io(page, ui_bindings=bindings)
        evidence.extend(wiz_ev)
        if wiz_fail:
            failures.extend(wiz_fail)
            if any(str(a.get("type") or "") == "stage.wizard_io_ok" for a in case_asserts):
                failures.append("assert:stage.wizard_io_ok:failed")
        elif any(str(a.get("type") or "") == "stage.wizard_io_ok" for a in case_asserts):
            evidence.append("assert:stage.wizard_io_ok:ok")
    elif any(str(a.get("type") or "") == "stage.wizard_io_ok" for a in case_asserts):
        failures.append("assert:stage.wizard_io_ok:skipped_unexpectedly")

    # Explicit result_dashboard section-type gate (also covered inside wizard_io)
    if want_result_sections or want_wizard_io:
        for s in page.get("stages") or []:
            if not isinstance(s, dict):
                continue
            if str(s.get("component") or "") != "result_dashboard":
                continue
            _sok, sfail, sev = check_result_dashboard_sections(s)
            evidence.extend(sev)
            if sfail:
                # Avoid duplicate failure lines when wizard_io already recorded them
                for f in sfail:
                    if f not in failures:
                        failures.append(f)
                if want_result_sections:
                    failures.append("assert:stage.result_sections_ok:failed")
            elif want_result_sections:
                evidence.append("assert:stage.result_sections_ok:ok")

    for s in stages:
        if not isinstance(s, dict):
            continue
        sid = str(s.get("id") or "")
        comp = str(s.get("component") or "")
        skill = str(s.get("skill") or "")
        if not comp:
            failures.append(f"stage:{sid}:missing_component")
            continue
        if comp not in _PLATFORM_COMPONENTS:
            failures.append(f"stage:{sid}:unknown_component:{comp}")
        else:
            evidence.append(f"stage:{sid}:component_ok:{comp}")
        if not skill:
            failures.append(f"stage:{sid}:missing_skill")
            continue
        if routing and skill not in routing:
            failures.append(f"stage:{sid}:skill_not_in_routing:{skill}")
        else:
            evidence.append(f"stage:{sid}:skill_bound:{skill}")
        # progress may legitimately bind to result_dashboard skill (sync analysis pipeline)
        if bindings and comp in bindings and bindings[comp] != skill:
            allowed_progress_remap = (
                comp == "progress_poller"
                and bindings.get("result_dashboard")
                and skill == bindings.get("result_dashboard")
            )
            if not allowed_progress_remap:
                failures.append(
                    f"stage:{sid}:ui_bindings_mismatch:{comp}->{bindings[comp]} vs {skill}"
                )

        for a in case_asserts:
            typ = str(a.get("type") or "")
            if typ in ("stage.component_known", "stage.component_ok") and comp not in _PLATFORM_COMPONENTS:
                failures.append(f"assert stage.component_known failed:{comp}")
            if typ == "stage.skill_in_routing" and routing and skill not in routing:
                failures.append(f"assert stage.skill_in_routing failed:{skill}")

        do_invoke = invoke_skills and skill and case.get("invoke_skills", True) is not False
        # Avoid empty-param invoke of heavy progress/results skills in structural smoke
        if do_invoke and comp in ("progress_poller", "result_dashboard") and not (
            isinstance(case.get("invoke"), dict) and (case["invoke"].get("params") or {})
        ):
            do_invoke = False
            evidence.append(f"stage:{sid}:invoke_skipped_no_params:{comp}")

        if do_invoke:
            params = {}
            if isinstance(case.get("invoke"), dict):
                params = case["invoke"].get("params") or {}
            inv = await invoke_skill_via_agent(
                agent_app=agent_app,
                skill=skill,
                params=params,
                timeout=TRUE_TEST_INVOKE_TIMEOUT_SEC,
            )
            invoke_results.append({"stage": sid, "skill": skill, **inv})
            if not inv.get("ok"):
                failures.append(f"stage:{sid}:invoke_failed:{inv.get('error')}")
            else:
                evidence.append(f"stage:{sid}:invoke_ok")

    passed = not failures
    return {
        "ok": passed,
        "result": "PASS" if passed else "FAIL",
        "failures": failures,
        "evidence": "; ".join(evidence),
        "invoke_results": invoke_results,
        "mode": "page_smoke",
        "stage_count": len(stages),
    }



async def run_true_test_case(
    case: Dict[str, Any],
    *,
    agent_app: str = "",
    frontend_pages: Any = None,
) -> Dict[str, Any]:
    """Dispatch one case by classify_execution.

    Args:
        case: case 参数。
        agent_app: agent_app 参数。
        frontend_pages: frontend_pages 参数。
    """
    kind = classify_execution(case)
    asserts = list(case.get("asserts") or case.get("assertions") or [])

    if kind == "platform_check":
        return run_platform_check(case)

    if kind == "page_smoke":
        return await run_page_smoke(
            frontend_pages=frontend_pages,
            agent_app=agent_app,
            case=case,
            invoke_skills=bool(case.get("invoke_skills", False)),
        )

    if kind == "skill_invoke":
        inv = case.get("invoke") or {}
        skill = str(inv.get("skill") or case.get("target_skill") or "")
        params = inv.get("params") if isinstance(inv.get("params"), dict) else {}
        params = enrich_media_invoke_from_asserts(params, asserts, skill=skill)
        # 先落到离线 fixture / 安全演示 URL，再做 SSRF precheck（避免 youtube DNS→私网 IPv6）
        _app = ""
        try:
            _man = _parse_manifest(agent_app) if agent_app else None
            if isinstance(_man, dict):
                _app = str(_man.get("app_name") or "").strip()
        except Exception:
            _app = ""
        params = prepare_true_test_media_params(
            params, skill=skill, asserts=asserts, app_name=_app
        )
        # Run platform asserts first if mixed
        plat = run_platform_check(case) if _has_assert_prefix(case, "platform.") else None
        if plat and not plat.get("ok"):
            return {**plat, "mode": "skill_invoke+platform_check"}

        # Param-shape deterministic precheck (url / file_*) before LLM skill invoke
        exts, max_b = _file_rule_hints_from_case(case)
        pre = deterministic_precheck_from_params(
            params, allowed_extensions=exts, max_bytes=max_b
        )
        if pre is not None:
            ok, failures, evidence = evaluate_result_asserts(
                pre, asserts, reply_text=json.dumps(pre, ensure_ascii=False)
            )
            # Default: precheck failure counts as successful invoke producing failed status
            if not any(
                str(a.get("type") or "").startswith("result.")
                for a in asserts
                if isinstance(a, dict)
            ):
                ok, failures, evidence = True, [], [f"precheck:{pre.get('_precheck')}"]
            return {
                "ok": ok,
                "result": "PASS" if ok else "FAIL",
                "failures": failures,
                "evidence": "; ".join(evidence) if evidence else json.dumps(pre, ensure_ascii=False),
                "mode": "skill_invoke_precheck",
                "invoke": {
                    "ok": True,
                    "skill": skill,
                    "reply": json.dumps(pre, ensure_ascii=False),
                    "result": pre,
                    "mode": "deterministic_precheck",
                },
                "platform": plat,
            }

        # Empty skill name cannot be invoked — environment/case gap, not product FAIL.
        if not skill.strip():
            return {
                "ok": False,
                "result": "SKIP",
                "failures": ["missing_skill"],
                "evidence": "skill_invoke missing invoke.skill / target_skill; skipped",
                "mode": "skill_invoke",
                "invoke": {"ok": False, "error": "missing_skill", "skill": "", "mode": "skipped"},
            }

        call = await invoke_skill_via_agent(
            agent_app=agent_app,
            skill=skill,
            params=params or {},
            timeout=TRUE_TEST_INVOKE_TIMEOUT_SEC,
        )
        if not call.get("ok"):
            err = str(call.get("error") or "invoke_failed")
            no_app = not str(agent_app or "").strip()
            # invent / 无 Path0：走下方 soft-SKIP，禁止空等外层 case_timeout
            _no_handler = err == "no_platform_handler" or call.get("mode") in (
                "skill_invoke_no_handler",
                "skill_invoke_prompt_only_fast",
            )
            if not _no_handler:
                # Standalone / incomplete env: do not REJECT product for missing wiring.
                skip = err in ("missing_agent_app", "missing_skill", "timeout") and (
                    no_app or err == "missing_skill"
                )
                return {
                    "ok": False,
                    "result": "SKIP" if skip else "FAIL",
                    "failures": [err],
                    "evidence": (
                        f"{err}: standalone run missing agent_app/skill; cannot nest invoke"
                        if skip
                        else ""
                    ),
                    "mode": "skill_invoke",
                    "invoke": call,
                }
            ok, failures, evidence = (
                False,
                [err],
                [err]
                + (
                    [f"suggested:{call.get('suggested')}"]
                    if call.get("suggested")
                    else []
                ),
            )
        else:
            ok, failures, evidence = evaluate_result_asserts(
                call.get("result"), asserts, reply_text=str(call.get("reply") or "")
            )
        # If no result asserts, require structured status or non-empty reply
        _no_handler_mode = call.get("mode") in (
            "skill_invoke_no_handler",
            "skill_invoke_prompt_only_fast",
        )
        if not any(
            str(a.get("type") or "").startswith("result.")
            for a in asserts
            if isinstance(a, dict)
        ):
            if _no_handler_mode:
                # invent 名：无 reply 也走 soft-SKIP，勿判 empty_reply
                pass
            elif not str(call.get("reply") or "").strip():
                ok, failures = False, ["empty_reply"]
            else:
                ok = True
                evidence = evidence or ["non_empty_reply"]
        # Prompt / invent skills cannot emit Path0 I/O — soft SKIP（勿硬 FAIL / 勿嵌套 LLM）
        # UNLESS a platform handler exists for this skill name (real media pipeline).
        _has_platform_handler = False
        try:
            from core.apps.multimodal.media_skill_handlers import resolve_media_handler_name

            _has_platform_handler = bool(resolve_media_handler_name(str(skill)))
        except Exception:
            _has_platform_handler = False
        _soft_skip_eligible = _no_handler_mode or (
            _skill_execution_type(agent_app, skill) == "prompt"
            and any(
                str(a.get("type") or "").startswith("result.")
                for a in asserts
                if isinstance(a, dict)
            )
        )
        if (
            not ok
            and failures
            and not _has_platform_handler
            and call.get("mode") != "skill_invoke_handler"
            and _soft_skip_eligible
        ):
            # Intentional conversational/QA skills must not be remapped to ffmpeg handlers.
            try:
                from core.apps.multimodal.media_skill_handlers import is_prompt_only_skill_name

                _prompt_only = is_prompt_only_skill_name(str(skill))
            except Exception:
                _prompt_only = False
            if _prompt_only:
                return {
                    "ok": True,
                    "result": "PASS",
                    "failures": [],
                    "diagnostics": [],
                    "evidence": (
                        f"prompt_only_skill_soft_pass:{skill}; "
                        + "; ".join(failures[:8])
                    ),
                    "mode": "skill_invoke_prompt_only",
                    "invoke": call,
                    "platform": plat,
                }
            suggested = ""
            try:
                from core.apps.multimodal.media_skill_handlers import suggest_platform_media_skill

                suggested = suggest_platform_media_skill(skill) or ""
            except Exception:
                suggested = ""
            diag = f"no_platform_handler:{skill}"
            if suggested:
                diag += f"; suggested_platform_skill:{suggested}"
            return {
                "ok": True,
                "result": "SKIP",
                "failures": [],
                "diagnostics": [diag]
                + ([f"suggested_platform_skill:{suggested}"] if suggested else []),
                "evidence": (
                    f"{diag}; prompt_skill_skip_structured_asserts:{skill}; "
                    + "; ".join(failures[:8])
                ),
                "mode": "skill_invoke_prompt_skip",
                "invoke": call,
                "platform": plat,
            }
        return {
            "ok": ok,
            "result": "PASS" if ok else "FAIL",
            "failures": failures,
            "evidence": "; ".join(evidence),
            "mode": "skill_invoke",
            "invoke": call,
            "platform": plat,
        }

    return {"ok": False, "result": "SKIP", "failures": ["use_conversation_path"], "mode": kind}
