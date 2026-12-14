"""CAPABILITIES.md 能力表插入与分隔行（禁止写进叙事表）。

非目标：不证明接线/认证。存量「自动同步」只改状态列为「回执」，不删行。
P0：单元格内 ``|`` → 全角 ``｜``，避免拆列。
P5：回执行迁入「附录、自动回执」，正文只留人工确认/待确认。
P1：附录可外置到 ``AIPLAT_CAPABILITIES_RECEIPTS.md``，主文件只留桩。
入口：``ensure_capability_separators`` / ``insert_capability_row`` /
``relabel_auto_receipt_status`` / ``sanitize_capability_pipes`` /
``move_receipts_to_appendix`` / ``export_receipts_file`` /
``load_capabilities_text`` / ``check_receipts_export_ok`` /
``fix_swapped_note_impl`` / ``rewrite_basename_paths`` /
``iter_capability_row_issues`` / CLI。
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from typing import Dict, Iterator, List, Optional, Sequence, Tuple

CAP_HEADER_MARKERS = ("| 能力 |", "位置", "状态")
CAP_SEP = "| :--- | :--- | :--- | :--- | :--- |\n"
CAP_HEADER = "| 能力 | 位置 | 状态 | 说明 | 实施状态 |\n"
RECEIPTS_FILENAME = "AIPLAT_CAPABILITIES_RECEIPTS.md"
NARRATIVE_HEADINGS = frozenset(
    {
        "# aiPlat — 三层知识系统",
        "## 系统架构：三层 + 三循环",
        "### 三层结构",
        "### 三个持续循环",
        "### 核心原则",
        "## 更新规则",
        "## 统计",
    }
)
PENDING_STATUS = "⚠️"
PENDING_NOTE = "自动登记·待确认章节与接线（非已认证）"
PENDING_IMPL = "待确认"
AUTO_RECEIPT_STATUS = "回执"
AUTO_RECEIPT_NOTE = "自动同步"
# 为什么：GFM/split('|') 会把单元格内竖线拆成假列；全角竖线视觉接近且不拆列
PIPE_SAFE = "｜"
VALID_STATUSES = frozenset({"✅", "⚠️", "回执", "⚠"})
APPENDIX_HEADING = "## 附录、自动回执（≠接线认证）"
APPENDIX_INTRO = (
    "> 本附录为机器自动回执清单（状态「回执」或说明整格「自动同步」），"
    "**≠接线认证**。人工确认与待确认仍在各章正文表。\n"
    ">\n"
    "> 维护：`python3 scripts/capabilities_ledger.py move-receipts "
    "--file AIPLAT_CAPABILITIES.md`；"
    "外置：`export-receipts` → `AIPLAT_CAPABILITIES_RECEIPTS.md`。\n"
)
APPENDIX_STUB = (
    f"{APPENDIX_HEADING}\n"
    "\n"
    f"> 完整自动回执清单见 [`{RECEIPTS_FILENAME}`](./{RECEIPTS_FILENAME})"
    "（状态「回执」/说明「自动同步」，**≠接线认证**）。\n"
    ">\n"
    "> 维护：`python3 scripts/capabilities_ledger.py export-receipts "
    "--file AIPLAT_CAPABILITIES.md`（先 `move-receipts` 再外置）。\n"
    ">\n"
    "> 统计门禁经 `load_capabilities_text` 合并主文件+回执文件。\n"
)


def receipts_path_for(main: Path) -> Path:
    """回执外置文件路径（与主清单同目录）。

    Args:
        main: ``AIPLAT_CAPABILITIES.md`` 路径。
    """
    return main.parent / RECEIPTS_FILENAME


def _is_cap_header(line: str) -> bool:
    s = line.strip()
    return s.startswith("| 能力 |") and "位置" in s and "状态" in s


def _is_sep(line: str) -> bool:
    s = line.replace(" ", "")
    return s.startswith("|:--") or s.startswith("|---") or s.startswith("|:-")


def _is_heading(line: str) -> bool:
    return line.lstrip().startswith("## ")


def escape_table_cell(text: str) -> str:
    """把单元格内 ASCII ``|``（含 ``\\|``）换成全角竖线。

    Args:
        text: 单元格原文。
    """
    s = (text or "").replace("\\|", PIPE_SAFE).replace("|", PIPE_SAFE)
    return s


def _looks_like_status(cell: str) -> bool:
    """状态列启发式：排除路径/代码片段里夹带的 ⚠。"""
    s = (cell or "").strip()
    if not s:
        return False
    # 为什么：位置列偶发写成「⚠️ deprecated path.py」，不能当状态列
    if "/" in s or ".py" in s or "`" in s:
        return False
    if s in ("✅", "回执", "⚠️", "⚠"):
        return True
    if s.startswith("✅"):
        return True
    if s.startswith("⚠"):
        return len(s) <= 24
    return False


def _looks_like_impl(cell: str) -> bool:
    s = (cell or "").strip()
    if not s:
        return False
    keys = ("已合入", "本批", "待确认", "deprecated", "Deprecated", "已废弃")
    return any(k in s for k in keys) or s in ("—", "-", "N/A")


def parse_cap_cells(line: str) -> Optional[List[str]]:
    """解析能力表数据行为 5 格；含未转义 ``|`` 时按状态/实施列启发式重建。

    Args:
        line: 表行（含两侧 ``|``）。

    Returns:
        ``[能力, 位置, 状态, 说明, 实施状态]``；非数据行返回 None。
    """
    body = line.rstrip("\r\n").strip()
    if not body.startswith("|"):
        return None
    if _is_cap_header(body) or _is_sep(body):
        return None
    raw = [c.strip() for c in body.strip("|").split("|")]
    if len(raw) == 5:
        return raw
    if len(raw) < 5:
        return None
    # 多列：找状态列与实施列，中间拼回说明/路径
    status_idx = None
    for i, c in enumerate(raw):
        if _looks_like_status(c):
            status_idx = i
            break
    if status_idx is None or status_idx < 2:
        return None
    impl_idx = len(raw) - 1
    if not _looks_like_impl(raw[impl_idx]) and status_idx + 1 < len(raw):
        # 实施列偶发缺失时，仍取最后一格
        impl_idx = len(raw) - 1
    name = raw[0]
    path = PIPE_SAFE.join(raw[1:status_idx]).strip()
    status = raw[status_idx].strip()
    note = PIPE_SAFE.join(raw[status_idx + 1 : impl_idx]).strip()
    impl = raw[impl_idx].strip()
    return [name, path, status, note, impl]


def format_cap_row(cells: Sequence[str]) -> str:
    """格式化为 5 列能力表行（单元格内竖线已转义）。

    Args:
        cells: 五元组。
    """
    esc = [escape_table_cell(c.strip()) for c in cells]
    while len(esc) < 5:
        esc.append("")
    return "| " + " | ".join(esc[:5]) + " |"


def appendix_has_data_rows(text: str) -> bool:
    """主文件附录区内是否仍含能力表数据行。

    Args:
        text: 主清单全文。
    """
    m = re.search(
        r"## 附录、自动回执.*?(?=\n## 统计|\Z)",
        text,
        flags=re.DOTALL,
    )
    if not m:
        return False
    chunk = m.group(0)
    for line in chunk.splitlines():
        if not line.startswith("| "):
            continue
        if _is_cap_header(line) or _is_sep(line):
            continue
        if parse_cap_cells(line):
            return True
    return False


def count_receipt_rows(text: str) -> int:
    """能力表数据行计数（任意文件/片段）。

    Args:
        text: Markdown 全文。
    """
    n = 0
    in_table = False
    for line in text.splitlines():
        if _is_cap_header(line):
            in_table = True
            continue
        if not in_table:
            continue
        stripped = line.strip()
        if stripped.startswith("## ") or stripped.startswith("# "):
            in_table = False
            continue
        if not stripped.startswith("|"):
            if stripped == "":
                continue
            in_table = False
            continue
        if _is_sep(line):
            continue
        if parse_cap_cells(line):
            n += 1
    return n


def check_receipts_export_ok(main: Path) -> List[str]:
    """附录已外置为桩时，回执文件必须存在且非空。

    Args:
        main: 主清单路径。

    Returns:
        错误字符串列表（空=通过）。
    """
    text = main.read_text(encoding="utf-8")
    errs: List[str] = []
    if RECEIPTS_FILENAME not in text:
        return errs
    if not re.search(r"## 附录、自动回执", text):
        return errs
    # 主附录仍内嵌表 → 允许暂无外置文件
    if appendix_has_data_rows(text):
        return errs
    rpath = receipts_path_for(main)
    if not rpath.is_file():
        errs.append(
            f"附录已是外置桩，但缺少 {RECEIPTS_FILENAME}；"
            "Fix: python3 scripts/capabilities_ledger.py export-receipts "
            f"--file {main.name}"
        )
        return errs
    n = count_receipt_rows(rpath.read_text(encoding="utf-8"))
    if n == 0:
        errs.append(f"{RECEIPTS_FILENAME} 无能力表数据行（外置回执为空）")
    return errs


def load_capabilities_text(main: Path) -> str:
    """主清单 + 外置回执合并视图（供统计/查重/路径审计）。

    主文件附录若仍内嵌表则不重复注入。

    Args:
        main: ``AIPLAT_CAPABILITIES.md``。
    """
    text = main.read_text(encoding="utf-8")
    rpath = receipts_path_for(main)
    if not rpath.is_file() or appendix_has_data_rows(text):
        return text
    body = rpath.read_text(encoding="utf-8")
    lines = []
    for line in body.splitlines(True):
        if line.startswith("# ") and not line.startswith("## "):
            continue
        lines.append(line)
    injectable = (
        f"{APPENDIX_HEADING}\n\n"
        + APPENDIX_INTRO
        + "\n"
        + "".join(lines).lstrip()
    )
    if not injectable.endswith("\n"):
        injectable += "\n"
    if re.search(r"## 附录、自动回执", text):
        return re.sub(
            r"## 附录、自动回执.*?(?=\n## 统计)",
            injectable.rstrip() + "\n\n",
            text,
            count=1,
            flags=re.DOTALL,
        )
    return text.replace("## 统计\n", injectable + "\n## 统计\n", 1)


def ensure_capability_separators(text: str) -> Tuple[str, int]:
    """在「能力|位置|状态」表头下补 GFM 分隔行。不改叙事表。

    Args:
        text: 全文。

    Returns:
        (新全文, 补了几处)。
    """
    lines = text.splitlines(True)
    out: List[str] = []
    added = 0
    i = 0
    while i < len(lines):
        line = lines[i]
        out.append(line)
        if _is_cap_header(line):
            nxt = lines[i + 1] if i + 1 < len(lines) else ""
            if not _is_sep(nxt):
                out.append(CAP_SEP)
                added += 1
        i += 1
    return "".join(out), added


def insert_capability_row(
    text: str,
    *,
    heading: str,
    name: str,
    path: str,
    status: str = PENDING_STATUS,
    note: str = PENDING_NOTE,
    impl: str = PENDING_IMPL,
) -> Tuple[str, str]:
    """把一行插进指定 ``##`` 章的能力表（表头+分隔之后）。

    找不到该章或该章没有能力表 → 不插入（避免写进三层结构叙事表）。
    不插入附录章（自动回执应走 move-receipts / 正文确认）。

    Args:
        text: 全文。
        heading: 完整章节标题，如 ``## 一、Harness 执行引擎``。
        name: 能力名/符号。
        path: 代码位置（可带反引号或裸路径）。
        status: 状态列。
        note: 说明。
        impl: 实施状态。

    Returns:
        (新全文, inserted|exists|no_heading|no_table|empty_heading)。
    """
    h = (heading or "").strip()
    name = (name or "").strip()
    if not h or not name:
        return text, "empty_heading"
    if h in NARRATIVE_HEADINGS or h.startswith("# aiPlat") or h.startswith("### "):
        return text, "no_heading"
    if h.startswith(APPENDIX_HEADING) or "附录、自动回执" in h:
        return text, "no_heading"
    if capability_table_has_name(text, name):
        return text, "exists"

    loc = path.strip()
    if loc and not loc.startswith("`"):
        loc = f"`{loc}`"
    row = format_cap_row([name, loc, status, note, impl]) + "\n"

    lines = text.splitlines(True)
    in_section = False
    header_at: Optional[int] = None
    for i, line in enumerate(lines):
        stripped = line.strip()
        if stripped.startswith("## "):
            if in_section:
                break
            in_section = stripped == h
            continue
        if not in_section:
            continue
        if _is_cap_header(line):
            header_at = i
            break
    if header_at is None:
        return text, "no_table"

    insert_at = header_at + 1
    if insert_at < len(lines) and _is_sep(lines[insert_at]):
        insert_at += 1
    else:
        lines.insert(insert_at, CAP_SEP)
        insert_at += 1
    lines.insert(insert_at, row)
    return "".join(lines), "inserted"


def capability_table_has_name(text: str, name: str) -> bool:
    """能力表「能力」列是否已有该名（精确单元格，不是全文子串）。

    Args:
        text: CAPABILITIES 全文。
        name: 符号/模块名。
    """
    name = (name or "").strip()
    if not name:
        return False
    in_table = False
    for line in text.splitlines():
        if _is_cap_header(line):
            in_table = True
            continue
        if not in_table:
            continue
        stripped = line.strip()
        if not stripped.startswith("|"):
            in_table = False
            continue
        if _is_sep(line):
            continue
        cells = parse_cap_cells(line)
        if cells and cells[0] == name:
            return True
    return False


def relabel_auto_receipt_status(text: str) -> Tuple[str, int]:
    """能力表：说明整格为「自动同步」且状态 ✅ → 状态改为「回执」。

    不改叙事表、不改说明列、不删行。已是「回执」的行跳过。

    Args:
        text: CAPABILITIES 全文。

    Returns:
        (新全文, 改了几行)。
    """
    out: List[str] = []
    n = 0
    in_table = False
    for line in text.splitlines(True):
        raw = line
        nl = "\n" if line.endswith("\n") else ""
        if line.endswith("\r\n"):
            nl = "\r\n"
        body = line.rstrip("\r\n")
        if _is_cap_header(body):
            in_table = True
            out.append(raw)
            continue
        if in_table:
            stripped = body.strip()
            if stripped.startswith("## ") or stripped.startswith("# "):
                in_table = False
                out.append(raw)
                continue
            if not stripped.startswith("|"):
                if stripped == "":
                    out.append(raw)
                    continue
                in_table = False
                out.append(raw)
                continue
            if _is_sep(body):
                out.append(raw)
                continue
            cells = parse_cap_cells(body)
            # 为什么：说明整格 ==「自动同步」才改；子串匹配会误伤「…自动同步…」真实说明
            if (
                cells
                and len(cells) >= 4
                and cells[2].startswith("✅")
                and cells[3] == AUTO_RECEIPT_NOTE
            ):
                cells[2] = AUTO_RECEIPT_STATUS
                out.append(format_cap_row(cells) + nl)
                n += 1
                continue
        out.append(raw)
    return "".join(out), n


def sanitize_capability_pipes(text: str) -> Tuple[str, int]:
    """能力表数据行：重建 5 列并把单元格内 ``|`` 换成全角。

    Args:
        text: 全文。

    Returns:
        (新全文, 改写行数)。
    """
    out: List[str] = []
    n = 0
    in_table = False
    for line in text.splitlines(True):
        nl = "\n" if line.endswith("\n") else ""
        if line.endswith("\r\n"):
            nl = "\r\n"
        body = line.rstrip("\r\n")
        if _is_cap_header(body):
            in_table = True
            out.append(line)
            continue
        if in_table:
            stripped = body.strip()
            if stripped.startswith("## ") or stripped.startswith("# "):
                in_table = False
                out.append(line)
                continue
            if not stripped.startswith("|"):
                if stripped == "":
                    out.append(line)
                    continue
                in_table = False
                out.append(line)
                continue
            if _is_sep(body):
                out.append(line)
                continue
            cells = parse_cap_cells(body)
            if cells is None:
                out.append(line)
                continue
            forced = format_cap_row(cells)
            if forced != stripped:
                n += 1
                out.append(forced + nl)
                continue
            out.append(line)
            continue
        out.append(line)
    return "".join(out), n


def iter_capability_row_issues(text: str) -> Iterator[Tuple[int, str, str]]:
    """扫描能力表结构问题。

    Args:
        text: 全文。

    Yields:
        (1-based line, code, detail)：``bad_columns`` / ``bad_status`` / ``unparsed``。
    """
    in_table = False
    for i, line in enumerate(text.splitlines(), 1):
        body = line.rstrip("\r\n")
        if _is_cap_header(body):
            in_table = True
            continue
        if not in_table:
            continue
        stripped = body.strip()
        if stripped.startswith("## ") or stripped.startswith("# "):
            in_table = False
            continue
        if not stripped.startswith("|"):
            if stripped == "":
                continue
            in_table = False
            continue
        if _is_sep(body):
            continue
        raw_n = len(stripped.strip("|").split("|"))
        cells = parse_cap_cells(body)
        if cells is None:
            yield i, "unparsed", stripped[:100]
            continue
        if raw_n != 5:
            yield i, "bad_columns", f"cols={raw_n} name={cells[0][:40]}"
        status = cells[2].strip()
        ok = (
            status.startswith("✅")
            or status.startswith("⚠")
            or status == AUTO_RECEIPT_STATUS
        )
        if not ok:
            yield i, "bad_status", f"status={status!r} name={cells[0][:40]}"


def _is_receipt_cells(cells: Sequence[str]) -> bool:
    if len(cells) < 4:
        return False
    status = cells[2].strip()
    note = cells[3].strip()
    return status == AUTO_RECEIPT_STATUS or note == AUTO_RECEIPT_NOTE


def _extract_appendix_rows(
    lines: Sequence[str], start: int, end: int
) -> Dict[str, List[str]]:
    """从附录区解析 ``### 章 → 行``。

    Args:
        lines: 全文行（含换行）。
        start: 附录 heading 下标。
        end: 统计章下标或 len。
    """
    by_chap: Dict[str, List[str]] = {}
    chap = "未分组"
    in_t = False
    for line in lines[start:end]:
        s = line.strip()
        if s.startswith("### "):
            chap = s[4:].strip()
            in_t = False
            continue
        if _is_cap_header(line):
            in_t = True
            continue
        if not in_t:
            continue
        if s.startswith("### ") or (s.startswith("## ") and not s.startswith("### ")):
            in_t = False
            continue
        if not s.startswith("|"):
            if s == "":
                continue
            in_t = False
            continue
        if _is_sep(line):
            continue
        cells = parse_cap_cells(line)
        if not cells:
            continue
        row = format_cap_row(cells) + "\n"
        bucket = by_chap.setdefault(chap, [])
        names = {parse_cap_cells(r)[0] for r in bucket if parse_cap_cells(r)}
        if cells[0] not in names:
            bucket.append(row)
    return by_chap


def _merge_receipt_maps(
    *maps: Dict[str, List[str]],
) -> Dict[str, List[str]]:
    """按能力名去重合并多份 ``章 → 行``。"""
    merged: Dict[str, List[str]] = {}
    for d in maps:
        for chap, rows in d.items():
            bucket = merged.setdefault(chap, [])
            seen = {c[0] for r in bucket if (c := parse_cap_cells(r))}
            for r in rows:
                c = parse_cap_cells(r)
                if c and c[0] not in seen:
                    bucket.append(r if r.endswith("\n") else r + "\n")
                    seen.add(c[0])
    return merged


def move_receipts_to_appendix(text: str) -> Tuple[str, int]:
    """正文能力表中的回执行迁到附录（按原章 ``###`` 分组）；幂等。

    Args:
        text: 全文。

    Returns:
        (新全文, 新迁入附录的行数)。
    """
    lines = text.splitlines(True)
    stats_at = None
    appendix_at = None
    for i, line in enumerate(lines):
        s = line.strip()
        if s.startswith("## 统计"):
            stats_at = i
        if s.startswith(APPENDIX_HEADING) or s.startswith("## 附录、自动回执"):
            appendix_at = i

    end_app = stats_at if stats_at is not None else len(lines)
    old_appendix = (
        _extract_appendix_rows(lines, appendix_at, end_app)
        if appendix_at is not None
        else {}
    )
    existing_names = {
        c[0]
        for rows in old_appendix.values()
        for r in rows
        if (c := parse_cap_cells(r))
    }

    receipts_by_chapter: Dict[str, List[str]] = {}
    current_h: Optional[str] = None
    in_table = False
    out: List[str] = []
    moved = 0

    i = 0
    while i < len(lines):
        line = lines[i]
        stripped = line.strip()

        if stripped.startswith(APPENDIX_HEADING) or stripped.startswith(
            "## 附录、自动回执"
        ):
            while i < len(lines) and not lines[i].strip().startswith("## 统计"):
                i += 1
            continue

        if stripped.startswith("## ") and not stripped.startswith("###"):
            current_h = stripped[3:].strip()
            in_table = False
            if (
                current_h.startswith("统计")
                or current_h.startswith("更新规则")
                or current_h.startswith("系统架构")
            ):
                current_h = None
            out.append(line)
            i += 1
            continue

        if current_h and _is_cap_header(line):
            in_table = True
            out.append(line)
            i += 1
            continue

        if current_h and in_table:
            if not stripped.startswith("|"):
                if stripped == "":
                    out.append(line)
                    i += 1
                    continue
                in_table = False
                out.append(line)
                i += 1
                continue
            if _is_sep(line):
                out.append(line)
                i += 1
                continue
            cells = parse_cap_cells(line)
            if cells and _is_receipt_cells(cells):
                name = cells[0]
                if name not in existing_names:
                    nl = "\n" if line.endswith("\n") else ""
                    receipts_by_chapter.setdefault(current_h, []).append(
                        format_cap_row(cells) + nl
                    )
                    existing_names.add(name)
                    moved += 1
                i += 1
                continue
            if cells:
                nl = "\n" if line.endswith("\n") else ""
                if line.endswith("\r\n"):
                    nl = "\r\n"
                forced = format_cap_row(cells) + nl
                out.append(forced)
                i += 1
                continue
            out.append(line)
            i += 1
            continue

        out.append(line)
        i += 1

    merged = _merge_receipt_maps(old_appendix, receipts_by_chapter)
    if not merged and moved == 0 and appendix_at is None:
        return "".join(out), 0

    app_lines: List[str] = [
        APPENDIX_HEADING + "\n",
        "\n",
        APPENDIX_INTRO + "\n",
    ]
    order: List[str] = []
    for line in out:
        s = line.strip()
        if s.startswith("## ") and not s.startswith("###"):
            title = s[3:].strip()
            if title in merged and title not in order:
                order.append(title)
    for chap in merged:
        if chap not in order:
            order.append(chap)

    for chap in order:
        rows = merged.get(chap) or []
        if not rows:
            continue
        app_lines.append(f"### {chap}\n")
        app_lines.append("\n")
        app_lines.append(CAP_HEADER)
        app_lines.append(CAP_SEP)
        app_lines.extend(rows)
        app_lines.append("\n")

    app_lines.append("---\n")
    app_lines.append("\n")

    final: List[str] = []
    inserted_app = False
    for line in out:
        if line.strip().startswith("## 统计") and not inserted_app:
            final.extend(app_lines)
            inserted_app = True
        final.append(line)
    if not inserted_app:
        final.extend(app_lines)

    return "".join(final), moved


# 全文可重复匹配：历史叠写会在中间再塞一整段 frontmatter+标题
_RECEIPTS_WRAPPER_RE = re.compile(
    r"---\n"
    r"doc_type:\s*capability_receipts\n"
    r"(?:.*?\n)*?"
    r"---\n"
    r"\s*"
    r"#\s*自动回执清单[^\n]*\n"
    r"\s*"
    r"(?:>[^\n]*\n\s*)*",
    flags=re.DOTALL,
)


def _strip_receipts_wrapper(text: str) -> str:
    """去掉外置回执文件的 frontmatter / 标题 / 引导引用，只留章节表。

    Args:
        text: 回执文件全文（可能已包过多层）。
    """
    blob = (text or "").strip()
    if not blob:
        return ""
    # 为什么：幂等 export 会读已有外置文件再包一层；叠头必须全文剥净
    blob = _RECEIPTS_WRAPPER_RE.sub("\n", blob)
    blob = re.sub(r"\n{3,}", "\n\n", blob).strip()
    idx = blob.find("### ")
    if idx >= 0:
        blob = blob[idx:]
    return blob.strip() + ("\n" if blob.strip() else "")


def _wrap_receipts_doc(body: str) -> str:
    """给回执表体加唯一一层 frontmatter + 标题。

    Args:
        body: 已去壳的章节表正文。
    """
    return (
        "---\n"
        "doc_type: capability_receipts\n"
        "parent: AIPLAT_CAPABILITIES.md\n"
        "note: 自动回执≠接线认证；由 capabilities_ledger export-receipts 维护\n"
        "---\n"
        "\n"
        "# 自动回执清单（≠接线认证）\n"
        "\n"
        "> 主清单：[`AIPLAT_CAPABILITIES.md`](./AIPLAT_CAPABILITIES.md)。"
        "本文件仅机器回执；人工确认/待确认在主文件各章正文。\n"
        "\n"
        + (body or "").lstrip()
    )


def export_receipts_file(main: Path) -> Tuple[str, str, int]:
    """把主文件内嵌附录外置到 ``AIPLAT_CAPABILITIES_RECEIPTS.md``，主文件改桩。

    若附录已是桩且外置文件存在：合并正文残留回执后再写回（幂等）。

    Args:
        main: 主清单路径。

    Returns:
        (新主全文, 回执全文, 回执行数)。
    """
    # 先确保正文回执进附录（可能仍内嵌）
    raw = main.read_text(encoding="utf-8")
    with_app, _moved = move_receipts_to_appendix(raw)

    m = re.search(
        r"(## 附录、自动回执.*?)(?=\n## 统计)",
        with_app,
        flags=re.DOTALL,
    )
    if not m:
        # 无附录：若已有外置文件则只保主文
        rpath = receipts_path_for(main)
        existing = rpath.read_text(encoding="utf-8") if rpath.is_file() else ""
        return with_app, existing, 0

    appendix_chunk = m.group(1)
    # 从附录抽 ### 块（去掉 ## 标题与 intro）
    parts: List[str] = []
    n_rows = 0
    for line in appendix_chunk.splitlines(True):
        s = line.strip()
        if s.startswith(APPENDIX_HEADING) or s.startswith("## 附录、自动回执"):
            continue
        if s.startswith(">"):
            continue
        if s == "---":
            continue
        if parse_cap_cells(line) and not _is_cap_header(line) and not _is_sep(line):
            n_rows += 1
        parts.append(line)

    receipts_body = "".join(parts).strip() + "\n"
    # 若主附录已是桩（无表），合并已有外置文件
    rpath = receipts_path_for(main)
    if n_rows == 0 and rpath.is_file():
        # 为什么：已有外置文件含 frontmatter；再包一层会叠标题
        receipts_body = _strip_receipts_wrapper(rpath.read_text(encoding="utf-8"))
        n_rows = count_receipt_rows(receipts_body)

    receipts_doc = _wrap_receipts_doc(receipts_body)

    new_main = re.sub(
        r"## 附录、自动回执.*?(?=\n## 统计)",
        APPENDIX_STUB.rstrip() + "\n\n",
        with_app,
        count=1,
        flags=re.DOTALL,
    )
    return new_main, receipts_doc, n_rows


def pending_row(name: str, path: str) -> str:
    """自动登记行（⚠️，不是 ✅）。

    Args:
        name: 符号。
        path: 路径。
    """
    loc = path.strip()
    if loc and not loc.startswith("`"):
        loc = f"`{loc}`"
    return format_cap_row([name, loc, PENDING_STATUS, PENDING_NOTE, PENDING_IMPL])


_SHELL_NOTES = frozenset(
    {"", "本批", "已合入", "—", "-", "N/A", "n/a", "x", "X", "TODO", "TBD", "待补"}
)


def fix_swapped_note_impl(text: str) -> Tuple[str, int]:
    """说明列为空壳且实施状态像真实说明时，对调两列。

    Args:
        text: CAPABILITIES 全文。

    Returns:
        (新全文, 改写行数)。
    """
    out: List[str] = []
    n = 0
    in_table = False
    for line in text.splitlines(True):
        nl = "\n" if line.endswith("\n") else ""
        if line.endswith("\r\n"):
            nl = "\r\n"
        body = line.rstrip("\r\n")
        if _is_cap_header(body):
            in_table = True
            out.append(line)
            continue
        if in_table:
            stripped = body.strip()
            if stripped.startswith("## ") or stripped.startswith("# "):
                in_table = False
                out.append(line)
                continue
            if not stripped.startswith("|"):
                if stripped == "":
                    out.append(line)
                    continue
                in_table = False
                out.append(line)
                continue
            if _is_sep(body):
                out.append(line)
                continue
            cells = parse_cap_cells(body)
            if (
                cells
                and cells[3].strip() in _SHELL_NOTES
                and cells[4].strip() not in _SHELL_NOTES
                and len(cells[4].strip()) >= 4
            ):
                note, impl = cells[4].strip(), cells[3].strip() or "本批"
                cells[3], cells[4] = note, impl
                out.append(format_cap_row(cells) + nl)
                n += 1
                continue
        out.append(line)
    return "".join(out), n


def rewrite_basename_paths(
    text: str, mapping: Sequence[Tuple[str, str, str]]
) -> Tuple[str, int]:
    """按 (能力名, 短路径, 显式仓库路径) 改写位置列。

    Args:
        text: 能力表全文。
        mapping: ``(name, raw_path, resolved_path)``；name 精确匹配能力列。

    Returns:
        (新全文, 改写行数)。
    """
    by_name: Dict[str, List[Tuple[str, str]]] = {}
    for name, raw, resolved in mapping:
        by_name.setdefault(name, []).append((raw, resolved))

    out: List[str] = []
    n = 0
    in_table = False
    for line in text.splitlines(True):
        nl = "\n" if line.endswith("\n") else ""
        if line.endswith("\r\n"):
            nl = "\r\n"
        body = line.rstrip("\r\n")
        if _is_cap_header(body):
            in_table = True
            out.append(line)
            continue
        if in_table:
            stripped = body.strip()
            if stripped.startswith("## ") or stripped.startswith("# "):
                in_table = False
                out.append(line)
                continue
            if not stripped.startswith("|"):
                if stripped == "":
                    out.append(line)
                    continue
                in_table = False
                out.append(line)
                continue
            if _is_sep(body):
                out.append(line)
                continue
            cells = parse_cap_cells(body)
            if cells and cells[0] in by_name:
                loc = cells[1]
                clean = loc.replace("`", "")
                changed = False
                new_cells = list(cells)
                for raw, resolved in by_name[cells[0]]:
                    if resolved in clean or clean.endswith(resolved):
                        break
                    if raw in loc or clean.endswith(raw) or clean == raw:
                        new_cells[1] = f"`{resolved}`"
                        changed = True
                        break
                if changed:
                    out.append(format_cap_row(new_cells) + nl)
                    n += 1
                else:
                    out.append(line)
                continue
        out.append(line)
    return "".join(out), n


def main(argv: Optional[Sequence[str]] = None) -> int:
    """CLI。

    Args:
        argv: 参数。
    """
    p = argparse.ArgumentParser(description="CAPABILITIES 能力表插入/分隔")
    sub = p.add_subparsers(dest="cmd", required=True)
    p_ens = sub.add_parser("ensure-seps", help="补能力表 GFM 分隔行")
    p_ens.add_argument("--file", type=Path, required=True)
    p_ins = sub.add_parser("insert", help="插入一行到指定 ## 章")
    p_ins.add_argument("--file", type=Path, required=True)
    p_ins.add_argument("--heading", required=True)
    p_ins.add_argument("--name", required=True)
    p_ins.add_argument("--path", required=True)
    p_has = sub.add_parser("has-name", help="能力表是否已有该名（exit 0=有）")
    p_has.add_argument("--file", type=Path, required=True)
    p_has.add_argument("--name", required=True)
    p_miss = sub.add_parser("missing-stdin", help="stdin 每行 name|path，只打印能力表没有的")
    p_miss.add_argument("--file", type=Path, required=True)
    p_rel = sub.add_parser("relabel-auto-status", help="自动同步行 ✅→回执")
    p_rel.add_argument("--file", type=Path, required=True)
    p_san = sub.add_parser("sanitize-pipes", help="能力表单元格 | → 全角")
    p_san.add_argument("--file", type=Path, required=True)
    p_mov = sub.add_parser("move-receipts", help="回执行迁入附录")
    p_mov.add_argument("--file", type=Path, required=True)
    p_exp = sub.add_parser("export-receipts", help="附录外置到 RECEIPTS.md，主文件改桩")
    p_exp.add_argument("--file", type=Path, required=True)
    p_chk = sub.add_parser("check-structure", help="行结构检查（exit 1=有问题）")
    p_chk.add_argument("--file", type=Path, required=True)
    p_swap = sub.add_parser(
        "fix-swapped-notes", help="说明/实施状态对调（说明为空壳时）"
    )
    p_swap.add_argument("--file", type=Path, required=True)
    p_base = sub.add_parser(
        "rewrite-basename-paths",
        help="把 basename_unique 软警告路径改写为显式仓库路径",
    )
    p_base.add_argument("--file", type=Path, required=True)
    args = p.parse_args(list(argv if argv is not None else sys.argv[1:]))
    path: Path = args.file
    raw = path.read_text(encoding="utf-8")
    if args.cmd == "has-name":
        bundle = load_capabilities_text(path)
        return 0 if capability_table_has_name(bundle, args.name) else 1
    if args.cmd == "missing-stdin":
        bundle = load_capabilities_text(path)
        for line in sys.stdin:
            entry = line.strip()
            if not entry:
                continue
            name = entry.split("|", 1)[0].strip()
            if not capability_table_has_name(bundle, name):
                print(entry)
        return 0
    if args.cmd == "check-structure":
        bundle = load_capabilities_text(path)
        issues = list(iter_capability_row_issues(bundle))
        for ln, code, detail in issues[:30]:
            print(f"L{ln} {code}: {detail}")
        if len(issues) > 30:
            print(f"... +{len(issues) - 30} more")
        print(f"check-structure: issues={len(issues)}")
        return 1 if issues else 0
    if args.cmd == "relabel-auto-status":
        new, n = relabel_auto_receipt_status(raw)
        if new != raw:
            path.write_text(new, encoding="utf-8")
        print(f"relabel-auto-status: {n}")
        return 0
    if args.cmd == "sanitize-pipes":
        new, n = sanitize_capability_pipes(raw)
        # 外置回执一并清洗
        rpath = receipts_path_for(path)
        if rpath.is_file():
            rraw = rpath.read_text(encoding="utf-8")
            rnew, rn = sanitize_capability_pipes(rraw)
            if rnew != rraw:
                rpath.write_text(rnew, encoding="utf-8")
            n += rn
        if new != raw:
            path.write_text(new, encoding="utf-8")
        print(f"sanitize-pipes: {n}")
        return 0
    if args.cmd == "move-receipts":
        new, n = move_receipts_to_appendix(raw)
        if new != raw:
            path.write_text(new, encoding="utf-8")
        print(f"move-receipts: {n}")
        return 0
    if args.cmd == "export-receipts":
        new_main, receipts_doc, n = export_receipts_file(path)
        rpath = receipts_path_for(path)
        rpath.write_text(receipts_doc, encoding="utf-8")
        if new_main != raw:
            path.write_text(new_main, encoding="utf-8")
        print(f"export-receipts: rows={n} → {rpath.name}")
        return 0
    if args.cmd == "ensure-seps":
        new, n = ensure_capability_separators(raw)
        if new != raw:
            path.write_text(new, encoding="utf-8")
        print(f"ensure-seps: added={n}")
        return 0
    if args.cmd == "fix-swapped-notes":
        new, n = fix_swapped_note_impl(raw)
        if new != raw:
            path.write_text(new, encoding="utf-8")
        print(f"fix-swapped-notes: {n}")
        return 0
    if args.cmd == "rewrite-basename-paths":
        # 延迟导入：避免 ledger↔doc 循环
        import verify_capability_doc as vdoc  # noqa: WPS433

        audit = vdoc.audit(path)
        mapping: List[Tuple[str, str, str]] = []
        seen: set[Tuple[str, str, str]] = set()
        for rec in audit.get("records") or []:
            name = (rec.get("name") or "").strip()
            raw_p = (rec.get("raw_path") or "").strip()
            resolved = (rec.get("resolved_path") or "").strip()
            if not (name and raw_p and resolved):
                continue
            if rec.get("status") != "ok":
                continue
            # basename_unique 软警告，或「无斜杠 basename」已解析到仓库相对路径
            is_soft = rec.get("soft_warning") == "basename_unique"
            is_short = (
                "/" not in raw_p
                and "\\" not in raw_p
                and not resolved.startswith("/")
                and (
                    resolved.startswith("aiPlat-")
                    or resolved.startswith("scripts/")
                    or resolved.startswith("docs/")
                )
            )
            if not (is_soft or is_short):
                continue
            key = (name, raw_p, resolved)
            if key in seen:
                continue
            seen.add(key)
            mapping.append((name, raw_p, resolved))
        new, n = rewrite_basename_paths(raw, mapping)
        rn = 0
        rpath = receipts_path_for(path)
        if rpath.is_file():
            rraw = rpath.read_text(encoding="utf-8")
            rnew, rn = rewrite_basename_paths(rraw, mapping)
            if rnew != rraw:
                rpath.write_text(rnew, encoding="utf-8")
        if new != raw:
            path.write_text(new, encoding="utf-8")
        print(f"rewrite-basename-paths: main={n} receipts={rn} mapped={len(mapping)}")
        return 0
    new, status = insert_capability_row(
        raw, heading=args.heading, name=args.name, path=args.path
    )
    if status == "inserted":
        path.write_text(new, encoding="utf-8")
    print(f"insert: {status}")
    return 0 if status in ("inserted", "exists") else 1


if __name__ == "__main__":
    sys.exit(main())
