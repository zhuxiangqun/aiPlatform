"""审阅正文抽样（Step2 定向精读窗）。"""
from __future__ import annotations

from typing import List, Optional, Tuple

_REQ_SAMPLE_MAX = 28000
_REQ_SAMPLE_MAX_DEEP = 48000
_DEPTHS = ("standard", "deep")

_PRIORITY_WINDOWS_STANDARD: Tuple[Tuple[str, int], ...] = (
    ("功能需求", 2200),
    ("开放问题", 1600),
    ("附录 F", 1400),
    ("交付计划", 1400),
    ("里程碑", 1000),
    ("附录 C", 900),
    ("附录 D", 900),
    ("附录 E", 900),
    ("追溯矩阵", 800),
    ("成功标准", 800),
    ("验收", 700),
    ("对外表述", 600),
    ("竞品", 500),
    ("有效期", 400),
    ("FR-0", 900),
    ("FR-1", 900),
    ("FR-2", 900),
    ("合规", 700),
    ("非功能", 600),
    ("数据安全", 500),
    ("范围外", 500),
    ("诚实", 400),
    ("Q-1", 500),
    ("Q-2", 500),
)
_PRIORITY_WINDOWS_DEEP: Tuple[Tuple[str, int], ...] = (
    ("功能需求", 5500),
    ("## 6", 5500),
    ("第 6 章", 4000),
    ("开放问题", 3200),
    ("## 14", 2800),
    ("第 14 章", 2800),
    ("附录 F", 2800),
    ("交付计划与里程碑", 2800),
    ("交付计划", 2400),
    ("里程碑门禁", 2000),
    ("附录 C", 1600),
    ("附录 D", 1600),
    ("附录 E", 1600),
    ("追溯矩阵", 1200),
    ("成功标准", 1200),
    ("验收", 1000),
    ("对外表述", 800),
    ("竞品", 600),
    ("有效期", 500),
    ("FR-01", 1200),
    ("FR-24", 1200),
    ("合规", 900),
    ("范围外", 600),
    ("Q-1", 800),
)


def prepare_requirement_review_excerpt(
    text: str,
    max_chars: Optional[int] = None,
    *,
    depth: str = "standard",
) -> Tuple[str, List[dict]]:
    """为首+关键词窗+尾抽样；返回 (excerpt, windows_meta)。

    Args:
        text: 完整需求正文。
        max_chars: 送入 LLM 上限；默认随 depth。
        depth: ``standard`` | ``deep``。

    Returns:
        (抽样文本, 窗口元数据列表 id/label/char_count)。
    """
    depth_key = (depth or "standard").strip().lower()
    if depth_key not in _DEPTHS:
        depth_key = "standard"
    if max_chars is None:
        max_chars = _REQ_SAMPLE_MAX_DEEP if depth_key == "deep" else _REQ_SAMPLE_MAX

    raw = (text or "").strip()
    if len(raw) <= max_chars:
        return raw, [{"id": "full", "label": "全文", "char_count": len(raw)}]

    if depth_key == "deep":
        head_n = int(max_chars * 0.28)
        tail_n = int(max_chars * 0.18)
        windows = _PRIORITY_WINDOWS_DEEP
        max_chunks = 10
    else:
        head_n = int(max_chars * 0.40)
        tail_n = int(max_chars * 0.25)
        windows = _PRIORITY_WINDOWS_STANDARD
        max_chunks = 7

    mid_budget = max_chars - head_n - tail_n - 320
    head = raw[:head_n]
    tail = raw[-tail_n:]
    mid_chunks: List[str] = []
    used = 0
    lower = raw.lower()
    seen_spans: List[Tuple[int, int]] = []
    windows_meta: List[dict] = [
        {"id": "head", "label": "首段", "char_count": len(head)},
        {"id": "tail", "label": "尾段", "char_count": len(tail)},
    ]

    def _overlaps(a: int, b: int) -> bool:
        for s, e in seen_spans:
            if a < e and b > s:
                return True
        return False

    def _try_add(needle: str, win: int) -> bool:
        nonlocal used
        if len(mid_chunks) >= max_chunks:
            return False
        idx = raw.find(needle) if any(ord(c) > 127 for c in needle) else lower.find(needle.lower())
        if idx < 0:
            return False
        if idx < head_n or idx > len(raw) - tail_n:
            return False
        start = max(head_n, idx - 80)
        end = min(len(raw) - tail_n, idx + win)
        if end - start < 40 or _overlaps(start, end):
            return False
        chunk = raw[start:end].strip()
        if used + len(chunk) + 40 > mid_budget:
            remain = mid_budget - used - 40
            if remain < 200:
                return False
            chunk = raw[start : start + remain].strip()
            if len(chunk) < 40:
                return False
        mid_chunks.append(chunk)
        used += len(chunk) + 40
        seen_spans.append((start, start + len(chunk)))
        windows_meta.append(
            {
                "id": f"w{len(windows_meta)}",
                "label": needle[:40],
                "char_count": len(chunk),
            }
        )
        return True

    if depth_key == "deep":
        for needle, win in windows[:8]:
            _try_add(needle, min(win, 1800))
        for needle, win in windows:
            _try_add(needle, win)
    else:
        for needle, win in windows:
            _try_add(needle, win)

    omitted = len(raw) - head_n - tail_n - sum(len(c) for c in mid_chunks)
    mode_label = "全文重点章重评" if depth_key == "deep" else "标准抽样"
    marker = (
        f"\n\n…[审阅抽样·{mode_label}：原文 {len(raw)} 字，中间约省略 {max(0, omitted)} 字；"
        f"若未见某章，写「抽样未见」勿写「正文缺失/在 2.x 截断」；"
        f"抽样未见不等于缺失]…\n\n"
    )
    mid = ("\n\n—— 抽样片段 ——\n\n".join(mid_chunks) + "\n\n") if mid_chunks else ""
    return head + marker + mid + marker + tail, windows_meta
