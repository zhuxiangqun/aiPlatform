#!/usr/bin/env python3
"""
CAPABILITIES.md 统计表一致性 / 生成物新鲜度（Phase C）

源码为真：章节表格行是产品能力声明计数来源（正文 + 附录回执）。
口径：人工确认 = ✅ 且说明整格非「自动同步」；自动回执 = 状态「回执」或说明整格「自动同步」
（≠接线认证）；待确认 = ⚠️。统计表块是**纯生成物**，须与章节实算全文一致。

用法:
  python3 scripts/verify_capability_consistency.py           # 新鲜度检查，exit 0/1
  python3 scripts/verify_capability_consistency.py --fix    # 重写 AUTO-STATS 块 + frontmatter
  python3 scripts/generate_capability_stats.py               # 同上 --fix 的薄入口

退出码: 0=一致, 1=不一致/过期
"""
from __future__ import annotations

import re
import sys
import tempfile
from pathlib import Path
from typing import Dict, List, Optional, Tuple

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from capabilities_ledger import (  # noqa: E402
    AUTO_RECEIPT_NOTE as LEDGER_AUTO_NOTE,
    check_receipts_export_ok,
    iter_capability_row_issues,
    load_capabilities_text,
    parse_cap_cells,
)

CAPABILITIES = ROOT / "AIPLAT_CAPABILITIES.md"

STATS_BEGIN = "<!-- AUTO-STATS:BEGIN -->"
STATS_END = "<!-- AUTO-STATS:END -->"
# Legacy single-line marker (migrated on --fix / first render)
STATS_LEGACY = "<!-- AUTO-STATS -->"

# ── 章节 → 统计表维度映射（顺序 = 生成表行序）──
CHAPTER_MAP: dict[str, str] = {
    "一、Harness 执行引擎": "Harness 执行引擎",
    "二、记忆子系统": "记忆子系统",
    "三、知识引擎（本体）": "知识引擎（本体）",
    "四、RAG 检索": "RAG 检索",
    "四附、知识基础设施": "知识基础设施",
    "五、Agent 系统": "Agent 系统",
    "六、Skill 系统": "Skill 系统",
    "七、安全与治理": "安全与治理",
    "八、可观测性": "可观测性",
    "九、模型基础设施": "模型基础设施",
    "十、部署与运维": "部署与运维",
    "十一、扩展与学习": "扩展与学习",
    "十二、Gate 系统": "Gate 系统",
    "十三、评估系统": "评估系统",
    "十四、MCP 协议": "MCP 协议",
    "十四附、A2A 协议": "A2A 协议",
    "十五、文档智能": "文档智能",
    "十六、工具生态": "工具生态",
    "十七、微调系统": "微调系统",
    "十八、部署与灰度": "部署与灰度",
    "十九、运行时干预": "运行时干预",
    "二十、Arena & 调度": "Arena & 调度",
    "二十一、平台治理": "平台治理",
    "二十二、Infra 基础设施": "Infra 基础设施",
    "二十三、核心API统一入口": "核心API统一入口",
    "二十四、编排系统": "编排系统",
    "二十五、管理 & 质量": "管理 & 质量",
    "二十六、编排层 (Orchestration)": "编排层",
    "二十七、L6 自主能力": "L6 自主能力",
    "二十八、记忆系统白盒化": "记忆系统白盒化",
    "二十九、记忆运行时过滤": "记忆运行时过滤",
    "三十、MoA 多模型推理": "MoA多模型推理",
    "三十一、AI知识层增强": "AI知识层增强",
    "三十二、Hermes压缩对标": "Hermes压缩对标",
    "三十三、Scenario Simulation": "Scenario Simulation",
    "三十四、Decision Lineage": "Decision Lineage",
    "三十五、Security 3D": "Security 3D 增强",
    "三十六、Global Branching": "Global Branching",
    "三十七、EvoX 蜂群协作": "EvoX 蜂群协作",
    "三十八、闭环执行层": "闭环执行层",
    "三十九、知识编译与OKF": "知识编译与OKF",
    "四十、对话→Wiki 自动管线": "对话→Wiki 自动管线",
    "四十一、Skill 目录标准化": "Skill 目录标准化",
    "四十一、Web 工具归并": "Web 工具归并",
    "四十一、E2E端到端验证": "E2E 端到端验证",
}


AUTO_RECEIPT_NOTE = LEDGER_AUTO_NOTE
# 弱确认：仅空壳/占位说明（软指标）。短中文产品说明不算弱（勿用字数误伤）。
WEAK_SHELL_NOTES = frozenset(
    {
        "",
        "已合入",
        "本批",
        "—",
        "-",
        "N/A",
        "n/a",
        "x",
        "X",
        "人工",
        "ok",
        "OK",
        "TODO",
        "TBD",
        "待补",
        "见代码",
    }
)


def classify_cap_row(status: str, note: str) -> str:
    """能力表一行：certified / auto / pending / skip。

    Args:
        status: 状态列（✅ / ⚠️ / 回执）。
        note: 说明列；仅整格为「自动同步」才算自动回执（禁止子串误伤）。
    """
    note = (note or "").strip()
    status = (status or "").strip()
    if status == "回执" or note == AUTO_RECEIPT_NOTE:
        return "auto"
    if status.startswith("✅"):
        return "certified"
    if status.startswith("⚠"):
        return "pending"
    return "skip"


def _count_rows(lines: List[str]) -> Tuple[int, int, int]:
    """(人工确认, 自动回执, 待确认)。"""
    certified = auto = pending = 0
    for line in lines:
        if line.startswith("|---") or line.startswith("| ---") or line.startswith("|:--"):
            continue
        if not line.startswith("| "):
            continue
        cells = parse_cap_cells(line)
        if not cells:
            continue
        kind = classify_cap_row(cells[2], cells[3] if len(cells) > 3 else "")
        if kind == "certified":
            certified += 1
        elif kind == "auto":
            auto += 1
        elif kind == "pending":
            pending += 1
    return certified, auto, pending


def _is_h2(line: str) -> bool:
    return line.startswith("## ") and not line.startswith("### ")


def _is_h3(line: str) -> bool:
    return line.startswith("### ")


def _chunk_after_heading(
    lines: List[str], pattern: str, *, stop_h2: bool = True, stop_h3: bool = False
) -> List[str]:
    """从匹配 heading 的下一行起截取到下一同级/上级标题。

    Args:
        lines: 全文行。
        pattern: ``^## …`` / ``^### …``。
        stop_h2: 遇 ``## ``（非 ###）停止。
        stop_h3: 遇 ``### `` 停止。
    """
    start = -1
    for i, line in enumerate(lines):
        if re.match(pattern, line):
            start = i + 1
            break
    if start == -1:
        return []
    chunk: List[str] = []
    for line in lines[start:]:
        if stop_h3 and _is_h3(line):
            break
        if stop_h2 and _is_h2(line):
            break
        chunk.append(line)
    return chunk


def count_checks_in_section(content: str, section_title: str) -> Tuple[int, int, int]:
    """按章统计三档（正文 ``##`` + 附录 ``###`` 同名小节）。

    Args:
        content: CAPABILITIES 全文。
        section_title: 不含 ``## `` 的章节标题。
    """
    lines = content.split("\n")
    body = _chunk_after_heading(
        lines, rf"^## {re.escape(section_title)}", stop_h2=True, stop_h3=False
    )
    appendix_rows: List[str] = []
    in_appendix = False
    for i, line in enumerate(lines):
        if _is_h2(line) and "附录" in line and "自动回执" in line:
            in_appendix = True
            continue
        if in_appendix and _is_h2(line):
            break
        if in_appendix and re.match(rf"^### {re.escape(section_title)}", line):
            appendix_rows = _chunk_after_heading(
                lines[i:],
                rf"^### {re.escape(section_title)}",
                stop_h2=True,
                stop_h3=True,
            )
            break
    c1, a1, p1 = _count_rows(body)
    c2, a2, p2 = _count_rows(appendix_rows)
    return c1 + c2, a1 + a2, p1 + p2


def compute_section_counts(content: str) -> Dict[str, Tuple[int, int, int]]:
    """{维度: (人工确认, 自动回执, 待确认)}。

    Args:
        content: CAPABILITIES 全文。
    """
    out: Dict[str, Tuple[int, int, int]] = {}
    for section_title, stat_dim in CHAPTER_MAP.items():
        out[stat_dim] = count_checks_in_section(content, section_title)
    return out


def count_weak_certified(content: str) -> int:
    """人工确认行中说明过短/空壳的数量（软指标）。

    Args:
        content: 合并后的 CAPABILITIES 全文（通常只关心正文，含附录也不伤）。
    """
    n = 0
    in_table = False
    for line in content.splitlines():
        if line.startswith("| 能力 |") and "位置" in line and "状态" in line:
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
        if stripped.startswith("|:") or stripped.startswith("| ---") or stripped.startswith("|---"):
            continue
        cells = parse_cap_cells(line)
        if not cells:
            continue
        if classify_cap_row(cells[2], cells[3]) != "certified":
            continue
        note = (cells[3] or "").strip()
        if note in WEAK_SHELL_NOTES or len(note) <= 1:
            n += 1
    return n


def render_stats_block(content: str) -> str:
    """Render AUTO-STATS inner markdown (no BEGIN/END markers) from chapter counts.

    Args:
        content: CAPABILITIES 全文。
    """
    counts = compute_section_counts(content)
    lines: List[str] = [
        "> 口径：人工确认 = 状态✅ 且说明整格非「自动同步」；状态「回执」或说明整格「自动同步」= 自动回执（≠认证）；待确认 = ⚠️。",
        "> 正文能力表仅保留人工确认/待确认；自动回执见 "
        "`AIPLAT_CAPABILITIES_RECEIPTS.md`（或主文件附录桩）。",
        "",
        "| 维度 | 人工确认 | 自动回执 | 待确认 | 合计 |",
        "|------|:---:|:---:|:---:|:---:|",
    ]
    total_c = total_a = total_p = 0
    seen = set()
    for _section, dim in CHAPTER_MAP.items():
        if dim in seen:
            continue
        seen.add(dim)
        cert, auto, pend = counts.get(dim, (0, 0, 0))
        total_c += cert
        total_a += auto
        total_p += pend
        lines.append(
            f"| {dim} | {cert} | {auto} | {pend} | {cert + auto + pend} |"
        )
    tot = total_c + total_a + total_p
    lines.append(
        f"| **总计** | **{total_c}** | **{total_a}** | **{total_p}** | **{tot}** |"
    )
    pct = (100.0 * total_c / tot) if tot else 0.0
    weak = count_weak_certified(content)
    lines.append("")
    lines.append(
        f"> 人工确认占比：**{total_c}/{tot} = {pct:.1f}%**"
        f"（回执 {total_a} + 待确认 {total_p} 不计认证）。"
    )
    lines.append(
        f"> 弱确认软指标（说明为空壳/占位如「本批」「已合入」）："
        f"**{weak}/{total_c}** 人工确认行（不阻断；优先补真实接线说明）。"
    )
    return "\n".join(lines) + "\n"


def extract_stats_block(content: str) -> Optional[str]:
    """Return current AUTO-STATS inner body, or None if markers missing.

    Args:
        content: content 参数。
    """
    if STATS_BEGIN in content and STATS_END in content:
        m = re.search(
            re.escape(STATS_BEGIN) + r"\n(.*)" + re.escape(STATS_END),
            content,
            re.DOTALL,
        )
        return m.group(1) if m else None
    # Legacy: from <!-- AUTO-STATS --> through the **总计** row
    if STATS_LEGACY in content:
        m = re.search(
            re.escape(STATS_LEGACY) + r"\n(.*?\|\s*\*\*总计\*\*.*?\n)",
            content,
            re.DOTALL,
        )
        return m.group(1) if m else None
    return None


def apply_stats(
    content: str, *, bundle: Optional[str] = None
) -> Tuple[str, int, int, int]:
    """Replace AUTO-STATS block + sync frontmatter total_capabilities（清单合计）。

    Args:
        content: 主清单全文（写入目标；附录可为桩）。
        bundle: 主+外置回执合并视图；默认等于 content。
    """
    source = bundle if bundle is not None else content
    block = render_stats_block(source)
    counts = compute_section_counts(source)
    total_c = sum(c[0] for c in counts.values())
    total_a = sum(c[1] for c in counts.values())
    total_p = sum(c[2] for c in counts.values())
    fm_total = total_c + total_a + total_p

    wrapped = f"{STATS_BEGIN}\n{block}{STATS_END}"

    if STATS_BEGIN in content and STATS_END in content:
        new = re.sub(
            re.escape(STATS_BEGIN) + r"\n.*?" + re.escape(STATS_END),
            wrapped,
            content,
            count=1,
            flags=re.DOTALL,
        )
    elif STATS_LEGACY in content:
        # Replace legacy marker + table through **总计** row
        new = re.sub(
            re.escape(STATS_LEGACY) + r"\n.*?\|\s*\*\*总计\*\*.*?\n",
            wrapped + "\n",
            content,
            count=1,
            flags=re.DOTALL,
        )
    else:
        # Insert after ## 统计
        if "## 统计" not in content:
            raise ValueError("AIPLAT_CAPABILITIES.md missing ## 统计 section")
        new = content.replace(
            "## 统计\n",
            f"## 统计\n\n{wrapped}\n",
            1,
        )

    new = re.sub(
        r"^total_capabilities:\s*\d+",
        f"total_capabilities: {fm_total}",
        new,
        count=1,
        flags=re.MULTILINE,
    )
    return new, total_c, total_a, total_p


def count_certified_auto_sync_lie(content: str) -> int:
    """能力表仍标 ✅ 且说明整格为「自动同步」的行数（视觉假认证）。

    Args:
        content: CAPABILITIES 全文。
    """
    n = 0
    for ln in content.splitlines():
        if not ln.startswith("| "):
            continue
        cells = parse_cap_cells(ln)
        if (
            cells
            and cells[2].startswith("✅")
            and cells[3] == AUTO_RECEIPT_NOTE
        ):
            n += 1
    return n


def check_capability_table_structure(content: str) -> int:
    """能力表列数/状态合法性；有问题返回数量。

    Args:
        content: CAPABILITIES 全文。
    """
    return sum(1 for _ in iter_capability_row_issues(content))


def check_stats_fresh(path: Optional[Path] = None) -> int:
    """Worktree AUTO-STATS block must ≡ chapter render. Return 0/1. Does not rewrite.

    Args:
        path: 路径。
    """
    path = path or CAPABILITIES
    main = path.read_text(encoding="utf-8")
    bundle = load_capabilities_text(path)
    expected = render_stats_block(bundle)
    actual = extract_stats_block(main)
    if actual is None:
        print("ERROR: missing AUTO-STATS markers in AIPLAT_CAPABILITIES.md")
        print(f"  expected markers: {STATS_BEGIN} … {STATS_END}")
        print("  Fix: python3 scripts/generate_capability_stats.py")
        return 1
    # 视觉谎言：状态 ✅ + 说明「自动同步」必须已改成「回执」
    lie = count_certified_auto_sync_lie(bundle)
    if lie:
        print(f"ERROR: {lie} 行仍是 ✅+自动同步（应改为状态「回执」）")
        print(
            "  Fix: python3 scripts/capabilities_ledger.py "
            "relabel-auto-status --file AIPLAT_CAPABILITIES.md"
        )
        return 1

    receipt_errs = check_receipts_export_ok(path)
    if receipt_errs:
        for e in receipt_errs:
            print(f"ERROR: {e}")
        return 1

    struct_n = check_capability_table_structure(bundle)
    if struct_n:
        print(f"ERROR: {struct_n} 行能力表结构异常（列数≠5 或非法状态）")
        print(
            "  Fix: python3 scripts/capabilities_ledger.py "
            "sanitize-pipes --file AIPLAT_CAPABILITIES.md"
        )
        print(
            "  详查: python3 scripts/capabilities_ledger.py "
            "check-structure --file AIPLAT_CAPABILITIES.md"
        )
        return 1

    # Normalize trailing newlines for compare
    if actual.rstrip("\n") + "\n" == expected:
        # Also require frontmatter sync
        counts = compute_section_counts(bundle)
        fm_total = sum(c[0] + c[1] + c[2] for c in counts.values())
        fm = re.search(r"^total_capabilities:\s*(\d+)", main, re.MULTILINE)
        if fm and int(fm.group(1)) != fm_total:
            print(
                f"ERROR: frontmatter total_capabilities={fm.group(1)} "
                f"!= stats render total={fm_total}"
            )
            print("  Fix: python3 scripts/generate_capability_stats.py")
            return 1
        print(f"OK: CAPABILITIES AUTO-STATS matches chapter render ({path.name})")
        return 0

    with tempfile.NamedTemporaryFile(
        "w", suffix=".md", delete=False, encoding="utf-8"
    ) as tf:
        tf.write(expected)
        tmp = tf.name
    print("ERROR: AIPLAT_CAPABILITIES.md AUTO-STATS stale vs chapter 三档计数")
    print(f"  regenerated: {tmp}")
    print(f"  worktree:    {path}")
    print("  Fix: python3 scripts/generate_capability_stats.py")
    a_lines = actual.rstrip("\n").splitlines()
    e_lines = expected.rstrip("\n").splitlines()
    diffs = 0
    for i, (a, e) in enumerate(zip(a_lines, e_lines)):
        if a != e:
            print(f"  line {i + 1}:")
            print(f"    - {a}")
            print(f"    + {e}")
            diffs += 1
            if diffs >= 8:
                break
    if len(a_lines) != len(e_lines):
        print(f"  length: worktree={len(a_lines)} expected={len(e_lines)}")
    return 1


def fix(path: Optional[Path] = None) -> None:
    """Rewrite AUTO-STATS block + frontmatter from chapter counts.

    Args:
        path: 路径。
    """
    path = path or CAPABILITIES
    main = path.read_text(encoding="utf-8")
    bundle = load_capabilities_text(path)
    new, total_c, total_a, total_p = apply_stats(main, bundle=bundle)
    path.write_text(new, encoding="utf-8")
    print(
        f"  ✅ AUTO-STATS + frontmatter recalculated: "
        f"人工确认 {total_c} + 自动回执 {total_a} + 待确认 {total_p} "
        f"= {total_c + total_a + total_p}"
    )


def parse_stats_table(content: str) -> Dict[str, Tuple[int, int, int, int]]:
    """{维度: (人工确认, 自动回执, 待确认, 合计)}。

    Args:
        content: CAPABILITIES 全文。
    """
    block = extract_stats_block(content) or ""
    stats: Dict[str, Tuple[int, int, int, int]] = {}
    for line in block.split("\n"):
        if "|" not in line:
            continue
        parts = [p.strip() for p in line.split("|") if p.strip()]
        if len(parts) < 5:
            continue
        dim = parts[0].replace("*", "")
        if dim in ("维度", "总计"):
            continue
        try:
            c = int(parts[1].replace("*", ""))
            a = int(parts[2].replace("*", ""))
            p = int(parts[3].replace("*", ""))
            tot = int(parts[4].replace("*", ""))
            stats[dim] = (c, a, p, tot)
        except (ValueError, IndexError):
            continue
    return stats


def main() -> int:
    """Freshness gate: AUTO-STATS ≡ chapter render (+ frontmatter)."""
    return check_stats_fresh(CAPABILITIES)


if __name__ == "__main__":
    if "--fix" in sys.argv:
        fix()
        sys.exit(0)
    sys.exit(main())
