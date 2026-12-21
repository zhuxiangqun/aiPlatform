"""ContentRouter — 按内容类型分流压缩（Headroom ContentRouter 同构）。

职责：识别 json / code / prose，生成可进 prompt 的压缩视图；原文经 CCR 外置可回。
非目标：替代五级 ContextCompression；不做 LLM 摘要；不引入外部 Headroom 进程。

读序：detect_content_kind → crush_* → route_and_externalize（写 compact_store）。
"""

from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

_log = logging.getLogger("aiplat.content_router")

ContentKind = str  # "json" | "code" | "prose"

_CODE_FENCE_RE = re.compile(r"^```[\w+-]*\s*$", re.MULTILINE)
_CODE_HINT_RE = re.compile(
    r"^\s*(def |class |import |from |function |const |let |var |package |fn |pub )"
    r"|[{};]\s*$|^\s*#include |^\s*@\w+",
    re.MULTILINE,
)


@dataclass
class CrushResult:
    """单次分型压缩结果。

    Args:
        kind: 内容类型。
        prompt_text: 进上下文的压缩视图（可含锚点）。
        ref_id: 外置原文 digest；未外置则为 None。
        original_chars: 原文长度。
        crushed_chars: 压缩视图长度。
        externalized: 是否写入 compact_store。
        meta: 附加观测字段。
    """

    kind: ContentKind
    prompt_text: str
    ref_id: Optional[str] = None
    original_chars: int = 0
    crushed_chars: int = 0
    externalized: bool = False
    meta: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """导出观测字典。"""
        return {
            "kind": self.kind,
            "original_chars": self.original_chars,
            "crushed_chars": self.crushed_chars,
            "externalized": self.externalized,
            "ref_id": (self.ref_id or "")[:16] or None,
            "meta": dict(self.meta),
        }


def detect_content_kind(text: str) -> ContentKind:
    """识别内容主类型：json → code → prose。

    Args:
        text: 原文。
    """
    s = str(text or "").strip()
    if not s:
        return "prose"
    # JSON object/array（允许前后空白）
    if (s.startswith("{") and s.endswith("}")) or (s.startswith("[") and s.endswith("]")):
        try:
            json.loads(s)
            return "json"
        except json.JSONDecodeError:
            # 为什么：花括号包裹但非法 JSON → 继续走 code/prose 启发
            _log.debug("detect_content_kind: brace-wrapped non-JSON", exc_info=True)
    # 代码围栏或强代码特征
    if "```" in s or _CODE_HINT_RE.search(s):
        # 避免把「带几行代码的长散文」误判为 code：代码行占比
        lines = [ln for ln in s.splitlines() if ln.strip()]
        if lines:
            codeish = sum(1 for ln in lines if _CODE_HINT_RE.search(ln) or ln.strip() in "{}[]();")
            if codeish / max(1, len(lines)) >= 0.25 or s.count("```") >= 2:
                return "code"
    return "prose"


def crush_json(text: str, *, max_chars: int = 1200) -> str:
    """JSON 分流：保结构键，长字符串截断，数组抽样。

    Args:
        text: JSON 原文。
        max_chars: 压缩视图上限。
    """
    try:
        data = json.loads(text)
    except Exception:
        return _head_tail(text, max_chars)

    def _walk(obj: Any, depth: int = 0) -> Any:
        if depth > 6:
            return "…"
        if isinstance(obj, dict):
            out: Dict[str, Any] = {}
            for i, (k, v) in enumerate(obj.items()):
                if i >= 40:
                    out["…"] = f"+{len(obj) - 40} keys"
                    break
                out[str(k)] = _walk(v, depth + 1)
            return out
        if isinstance(obj, list):
            if len(obj) <= 8:
                return [_walk(x, depth + 1) for x in obj]
            head = [_walk(x, depth + 1) for x in obj[:3]]
            tail = [_walk(x, depth + 1) for x in obj[-2:]]
            return head + [f"… +{len(obj) - 5} items …"] + tail
        if isinstance(obj, str):
            if len(obj) > 160:
                return obj[:120] + f"…({len(obj)} chars)"
            return obj
        return obj

    crushed = _walk(data)
    try:
        dumped = json.dumps(crushed, ensure_ascii=False, indent=1)
    except Exception:
        dumped = str(crushed)
    if len(dumped) > max_chars:
        return dumped[: max_chars - 20] + "\n…(json crushed)"
    return dumped


def crush_code(text: str, *, max_chars: int = 1400) -> str:
    """代码分流：保留文件头/签名行 + 首尾，中间用省略。

    Args:
        text: 代码或围栏文本。
        max_chars: 压缩视图上限。
    """
    lines = str(text or "").splitlines()
    if not lines:
        return ""
    if len(text) <= max_chars:
        return text

    keep_idx = set()
    for i, ln in enumerate(lines):
        if i < 12 or i >= len(lines) - 8:
            keep_idx.add(i)
        elif _CODE_HINT_RE.search(ln) or ln.strip().startswith(("## ", "# ", "//", "/*", "*/")):
            keep_idx.add(i)
        elif _CODE_FENCE_RE.match(ln.strip()):
            keep_idx.add(i)

    out_lines: List[str] = []
    prev = -2
    for i in sorted(keep_idx):
        if i - prev > 1:
            out_lines.append(f"# … omitted lines {prev + 2}-{i} …")
        out_lines.append(lines[i])
        prev = i
    body = "\n".join(out_lines)
    if len(body) > max_chars:
        return _head_tail(body, max_chars)
    return body


def crush_prose(text: str, *, max_chars: int = 1000) -> str:
    """自然语言分流：首尾保留，中间省略。

    Args:
        text: 正文。
        max_chars: 压缩视图上限。
    """
    return _head_tail(text, max_chars)


def crush_by_kind(text: str, kind: Optional[ContentKind] = None, *, max_chars: int = 0) -> Tuple[str, ContentKind]:
    """按类型压缩，返回 (压缩文本, kind)。

    Args:
        text: 原文。
        kind: 预判类型；空则自动检测。
        max_chars: 各类型上限；0 用类型默认。
    """
    k = kind or detect_content_kind(text)
    if k == "json":
        cap = max_chars or 1200
        return crush_json(text, max_chars=cap), k
    if k == "code":
        cap = max_chars or 1400
        return crush_code(text, max_chars=cap), k
    cap = max_chars or 1000
    return crush_prose(text, max_chars=cap), k


def route_and_externalize(
    content: str,
    *,
    threshold: int = 2000,
    session_id: str = "",
    force_externalize: bool = False,
) -> CrushResult:
    """主入口：分型压缩 + 超阈值 CCR 外置。

    策略：
    - 低于阈值：仅在 json/code 且显著可缩时做就地 crush（不外置）。
    - 达到阈值或 force：原文落盘，prompt 放「分型视图 + 锚点」。

    Args:
        content: 原文。
        threshold: 外置字符阈值；≤0 禁用外置。
        session_id: CCR sidecar。
        force_externalize: 强制外置（装窗重试路径）。
    """
    from core.harness.execution.traceable_compact import (
        is_compact_anchor,
        make_compact_anchor,
        store_compact_blob,
    )

    text = str(content or "")
    kind = detect_content_kind(text)
    n = len(text)
    if not text or is_compact_anchor(text):
        return CrushResult(
            kind=kind,
            prompt_text=text,
            original_chars=n,
            crushed_chars=n,
        )

    thr = int(threshold or 0)
    crushed, kind = crush_by_kind(text, kind)
    # 就地 crush：未超阈值但分型后明显更短（≥30% 且 ≥200 字）
    if thr > 0 and n <= thr and not force_externalize:
        if kind in ("json", "code") and len(crushed) <= int(n * 0.7) and (n - len(crushed)) >= 200:
            return CrushResult(
                kind=kind,
                prompt_text=crushed,
                original_chars=n,
                crushed_chars=len(crushed),
                externalized=False,
                meta={"inplace": True},
            )
        return CrushResult(
            kind=kind,
            prompt_text=text,
            original_chars=n,
            crushed_chars=n,
        )

    if thr <= 0 and not force_externalize:
        return CrushResult(
            kind=kind,
            prompt_text=text,
            original_chars=n,
            crushed_chars=n,
        )

    try:
        rid = store_compact_blob(text, session_id=session_id)
        # prompt：分型压缩视图 + 可回锚点（模型可 tool=retrieve_compacted）
        preview = crushed if len(crushed) <= 900 else crushed[:860] + "…"
        anchor = make_compact_anchor(
            rid, preview=preview[:120], chars=n, kind=kind, crushed_view=preview
        )
        return CrushResult(
            kind=kind,
            prompt_text=anchor,
            ref_id=rid,
            original_chars=n,
            crushed_chars=len(anchor),
            externalized=True,
            meta={"crush_ratio": round(len(crushed) / max(1, n), 4)},
        )
    except Exception:
        _log.warning("route_and_externalize failed — keeping original", exc_info=True)
        return CrushResult(
            kind=kind,
            prompt_text=text,
            original_chars=n,
            crushed_chars=n,
            meta={"error": "externalize_failed"},
        )


def _head_tail(text: str, max_chars: int) -> str:
    """首尾拼接省略。"""
    s = str(text or "")
    if max_chars <= 0 or len(s) <= max_chars:
        return s
    head = max(64, int(max_chars * 0.55))
    tail = max(32, max_chars - head - 40)
    return s[:head] + f"\n…({len(s)} chars omitted)…\n" + s[-tail:]
