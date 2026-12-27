"""JSON extraction utilities — pure functions with no internal dependencies."""
from __future__ import annotations
import os
import re
from typing import Any, Dict, Optional


def extract_json_safe(text: str) -> Optional[str]:
    """Extract JSON substring with bracket-balanced truncation handling.

    Args:
        text: text 参数。
    """
    if not text:
        return None
    stripped = text.strip()
    # 0) Whole-text already valid JSON (common for structured skill/tool calls)
    if stripped[:1] in "{[":
        try:
            import json as _json

            _json.loads(stripped)
            return stripped
        except Exception:
            pass  # noqa: cleanup-best-effort — fall through to fence / balanced
    # 1) Prefer explicit ```json fence (not bare ```ts / ```python)
    m = re.search(r"```json\s*([\s\S]*?)\s*```", text, re.IGNORECASE)
    if m:
        candidate = m.group(1).strip()
    elif stripped[:1] in "{[":
        # Already looks like an object/array; do not peel inner ``` fences
        candidate = stripped
    else:
        m = re.search(r"```\s*([\s\S]*?)\s*```", text)
        candidate = m.group(1).strip() if m else text
    # 2. Find first { or [ at outermost level
    def _balanced(src: str, open_ch: str, close_ch: str) -> Optional[str]:
        i = src.find(open_ch)
        if i < 0:
            return None
        depth, in_str, esc = 0, False, False
        for j in range(i, len(src)):
            ch = src[j]
            if in_str:
                if esc: esc = False
                elif ch == '\\': esc = True
                elif ch == '"': in_str = False
            else:
                if ch == '"': in_str = True
                elif ch == open_ch: depth += 1
                elif ch == close_ch:
                    depth -= 1
                    if depth == 0:
                        return src[i:j + 1]
        return None
    return _balanced(candidate, '{', '}') or _balanced(candidate, '[', ']')


def _escape_bare_quotes_in_json_strings(text: str) -> str:
    """转义 JSON 字符串值内部未转义的 ASCII ``"``（中文 LLM 常写 ``违背"如实"``）。

    状态机：仅在 string 内、且后继不是合法结束符 ``, } ] :`` 时把 ``"`` 写成 ``\\"``。

    Args:
        text: 疑似 JSON 文本。
    """
    s = text or ""
    if not s:
        return s
    out: list = []
    i = 0
    n = len(s)
    in_str = False
    while i < n:
        ch = s[i]
        if not in_str:
            out.append(ch)
            if ch == '"':
                in_str = True
            i += 1
            continue
        if ch == "\\":
            out.append(ch)
            if i + 1 < n:
                out.append(s[i + 1])
                i += 2
            else:
                i += 1
            continue
        if ch == '"':
            j = i + 1
            while j < n and s[j] in " \t\r\n":
                j += 1
            # 值/键结束：后接 , } ] : 或 EOF
            if j >= n or s[j] in ",}]:":
                out.append(ch)
                in_str = False
                i += 1
                continue
            out.append('\\"')
            i += 1
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def _apply_llm_json_fixes(text: str) -> str:
    """Deterministic fixes for common LLM JSON mistakes (no model call)."""
    t = text or ""
    t = re.sub(r",\s*}", "}", t)
    t = re.sub(r",\s*]", "]", t)
    t = t.replace(": True", ": true").replace(": False", ": false").replace(": None", ": null")
    t = re.sub(r":\s*'([^']*)'", r': "\1"', t)
    # 弯引号 → 直角，避免与 ASCII " 混淆
    t = t.replace("\u201c", "「").replace("\u201d", "」")
    t = t.replace("\u2018", "'").replace("\u2019", "'")
    return t


def parse_json(raw: str) -> Optional[Dict[str, Any]]:
    """Extract and parse JSON from LLM output. Returns parsed dict or None.

    Args:
        raw: raw 参数。
    """
    import json

    json_str = extract_json_safe(raw or "")
    if not json_str:
        return None
    candidates = [
        json_str,
        _apply_llm_json_fixes(json_str),
        _escape_bare_quotes_in_json_strings(json_str),
        _escape_bare_quotes_in_json_strings(_apply_llm_json_fixes(json_str)),
    ]
    seen: set = set()
    for candidate in candidates:
        if not candidate or candidate in seen:
            continue
        seen.add(candidate)
        try:
            return json.loads(candidate)
        except json.JSONDecodeError:
            continue
    return None


def extract_json(text: str) -> str:
    """Extract JSON block from text (markdown-fenced or bare braces).

    Args:
        text: text 参数。
    """
    m = re.search(r'```(?:json)?\s*([\s\S]*?)```', text)
    if m:
        return m.group(1).strip()
    m = re.search(r'\{[\s\S]*\}', text)
    if m:
        return m.group(0).strip()
    return ""


_SCHEMA_META = frozenset(
    {
        "$schema",
        "$id",
        "title",
        "description",
        "examples",
        "default",
        "x-display-profile",
        "x-ui",
        "additionalProperties",
    }
)


def build_llm_response_format(
    schema: Any,
    *,
    name: str = "output",
    force_json_object: bool = False,
) -> Optional[Dict[str, Any]]:
    """Build OpenAI-compatible ``response_format`` from a JSON-Schema-like dict.

    Args:
        schema: schema 参数。
        name: name 参数。
        force_json_object: force_json_object 参数。
    """
    flag = (os.environ.get("AIPLAT_LLM_RESPONSE_FORMAT") or "1").strip().lower()
    if flag in ("0", "false", "no", "off"):
        return None
    if force_json_object:
        return {"type": "json_object"}
    if not isinstance(schema, dict) or not schema:
        return None

    # Already a full JSON Schema object
    if (
        schema.get("type") in ("object", "array")
        or isinstance(schema.get("properties"), dict)
        or schema.get("$ref")
        or schema.get("items")
    ):
        clean = {k: v for k, v in schema.items() if not str(k).startswith("x-")}
        if "type" not in clean and isinstance(clean.get("properties"), dict):
            clean = {**clean, "type": "object"}
        return {
            "type": "json_schema",
            "json_schema": {
                "name": (name or "output")[:64] or "output",
                "schema": clean,
                "strict": False,
            },
        }

    # Legacy: top-level keys are payload fields (not JSON Schema keywords)
    props: Dict[str, Any] = {}
    for k, v in schema.items():
        sk = str(k)
        if sk in _SCHEMA_META or sk.startswith("x-") or sk.startswith("$"):
            continue
        if isinstance(v, dict) and ("type" in v or "properties" in v):
            props[sk] = v
        else:
            props[sk] = {"type": "string"} if v is None or isinstance(v, str) else {"type": "object"}
    if not props:
        return {"type": "json_object"}
    return {
        "type": "json_schema",
        "json_schema": {
            "name": (name or "output")[:64] or "output",
            "schema": {"type": "object", "properties": props},
            "strict": False,
        },
    }

