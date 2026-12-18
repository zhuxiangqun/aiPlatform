#!/usr/bin/env python3
"""守卫：禁平行 Memory/组装栈；旁路 LLM 须 session_id 或 minimal+理由。

范围：``core/apps`` + ``core/engine/skills``；minimal 理由另扫 ``core/harness``。

退出码 1 = 新违规（不在基线内）。用法：
  python3 scripts/check_os_envelope_bypass.py
  python3 scripts/check_os_envelope_bypass.py --rebuild-baseline
"""
from __future__ import annotations

import argparse
import ast
import re
import sys
from pathlib import Path
from typing import Iterable, List, Set, Tuple

ROOT = Path(__file__).resolve().parents[1]
APPS = ROOT / "aiPlat-core" / "core" / "apps"
SKILLS = ROOT / "aiPlat-core" / "core" / "engine" / "skills"
HARNESS = ROOT / "aiPlat-core" / "core" / "harness"
BASELINE = ROOT / "scripts" / "baselines" / "os_envelope_session_baseline.txt"

_FORBIDDEN_CALLS = (
    (re.compile(r"\bassemble_agent_context\s*\("), "assemble_agent_context — use OS Envelope overlay"),
    (re.compile(r"\bPromptAssembler\s*\("), "PromptAssembler — OS Envelope / sys_llm_generate only"),
    (re.compile(r"\bMessageFormatter\s*\("), "MessageFormatter — OS Envelope only"),
    (re.compile(r"\bTokenBudgetManager\s*\("), "TokenBudgetManager — harness loop only"),
    # MemoryManager.build_context 平行注入（禁；信封已做）
    (re.compile(r"\.build_context\s*\("), "MemoryManager.build_context — pass session_id to sys_llm_generate"),
)

_CTX_OK = APPS / "digital_human" / "service" / "consultant_context.py"

_MINIMAL = re.compile(r"""gate_mode\s*=\s*['"]minimal['"]""")
_REASON = re.compile(
    r"(#\s*(why|理由|minimal-ok|envelope-minimal|gate_mode minimal)|"
    r"为什么[:：]|minimal.?only|skip assembly|security.?only)",
    re.IGNORECASE,
)

_SYS_LLM = re.compile(r"\bsys_llm_generate\s*\(")


def _iter_py(root: Path) -> Iterable[Path]:
    if not root.is_dir():
        return
    for p in sorted(root.rglob("*.py")):
        parts = set(p.parts)
        if "tests" in parts or "__pycache__" in parts:
            continue
        yield p


def _rel(p: Path) -> str:
    return str(p.resolve().relative_to(ROOT))


def _load_baseline() -> Set[str]:
    if not BASELINE.is_file():
        return set()
    out: Set[str] = set()
    for line in BASELINE.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if s and not s.startswith("#"):
            out.add(s)
    return out


def _write_baseline(entries: List[str]) -> None:
    BASELINE.parent.mkdir(parents=True, exist_ok=True)
    body = (
        "# OS Envelope：旁路 sys_llm_generate 缺 session_id / minimal 的存量基线\n"
        "# 新增调用不得进入本文件；修一处删一行。重建：--rebuild-baseline\n"
    )
    BASELINE.write_text(body + "\n".join(sorted(entries)) + "\n", encoding="utf-8")


def _call_kwargs_text(src: str, call: ast.Call) -> str:
    """Rough source slice covering keyword args of a Call."""
    try:
        segment = ast.get_source_segment(src, call) or ""
    except Exception:
        segment = ""
    return segment


def _find_sys_llm_gaps(path: Path, src: str) -> List[Tuple[int, str]]:
    """Return (lineno, fingerprint) for sys_llm_generate lacking session_id and minimal."""
    gaps: List[Tuple[int, str]] = []
    try:
        tree = ast.parse(src)
    except SyntaxError:
        return gaps

    lines = src.splitlines()
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        name = ""
        if isinstance(node.func, ast.Name):
            name = node.func.id
        elif isinstance(node.func, ast.Attribute):
            name = node.func.attr
        if name != "sys_llm_generate":
            continue
        seg = _call_kwargs_text(src, node)
        has_session = "session_id" in seg
        has_minimal = bool(_MINIMAL.search(seg))
        if has_session or has_minimal:
            continue
        lineno = getattr(node, "lineno", 1) or 1
        # nearby reason alone does not satisfy — need session or minimal
        fp = f"{_rel(path)}:{lineno}:sys_llm_generate_missing_session_or_minimal"
        gaps.append((lineno, fp))
        # also check window for documentation only
        _ = lines
    return gaps


def _scan_forbidden(path: Path, text: str, errors: List[str]) -> None:
    rel = _rel(path)
    for rx, msg in _FORBIDDEN_CALLS:
        for i, line in enumerate(text.splitlines(), 1):
            s = line.strip()
            if s.startswith("#"):
                continue
            if not rx.search(line):
                continue
            # code_graph.build_context / local helpers named differently already filtered
            if ".build_context" in msg and "code_graph" in text and "from core.harness.knowledge.code_graph import" in text:
                # only allow bare build_context from code_graph, not .build_context
                if re.search(r"(?<!\.)\bbuild_context\s*\(", line) and ".build_context" not in line:
                    continue
            if ".build_context" in msg and ".build_context" not in line:
                continue
            errors.append(f"{rel}:{i}: {msg}")


def _scan_minimal_reason(path: Path, text: str, errors: List[str]) -> None:
    rel = _rel(path)
    lines = text.splitlines()
    for i, line in enumerate(lines):
        if not _MINIMAL.search(line):
            continue
        window = "\n".join(lines[max(0, i - 8) : i + 1])
        if not _REASON.search(window):
            errors.append(
                f"{rel}:{i + 1}: gate_mode=minimal needs nearby reason "
                f"(# why / 理由 / minimal-ok: …)"
            )


def main() -> int:
    """扫描平行组装旁路与 session/minimal ratchet，返回退出码。"""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--rebuild-baseline",
        action="store_true",
        help="rebuild session/minimal gap baseline from current tree",
    )
    args = parser.parse_args()

    errors: List[str] = []
    session_gaps: List[str] = []

    # ── parallel stack + consultant thin entry ──
    for root in (APPS, SKILLS):
        for py in _iter_py(root):
            text = py.read_text(encoding="utf-8")
            _scan_forbidden(py, text, errors)
            if py.resolve() == _CTX_OK.resolve():
                if "build_context_bus_overlay" not in text:
                    errors.append(f"{_rel(py)}: must delegate via build_context_bus_overlay")
                if "assemble_agent_context(" in text:
                    errors.append(
                        f"{_rel(py)}: must not call assemble_agent_context "
                        f"(OS Envelope owns ContextBus)"
                    )

    # ── minimal reason (apps + skills + harness) ──
    for root in (APPS, SKILLS, HARNESS):
        for py in _iter_py(root):
            _scan_minimal_reason(py, py.read_text(encoding="utf-8"), errors)

    # ── session_id OR minimal on sys_llm_generate ──
    for root in (APPS, SKILLS):
        for py in _iter_py(root):
            src = py.read_text(encoding="utf-8")
            if "sys_llm_generate" not in src:
                continue
            for _lineno, fp in _find_sys_llm_gaps(py, src):
                session_gaps.append(fp)

    baseline = _load_baseline()
    if args.rebuild_baseline:
        _write_baseline(session_gaps)
        print(f"Rebuilt baseline ({len(session_gaps)} entries) → {BASELINE.relative_to(ROOT)}")
        if errors:
            print("NOTE: hard errors remain (not baselined):", file=sys.stderr)
            for e in errors:
                print(f"  - {e}", file=sys.stderr)
            return 1
        return 0

    new_gaps = [g for g in session_gaps if g not in baseline]
    stale = sorted(baseline - set(session_gaps))
    for g in new_gaps:
        errors.append(
            f"{g} — new bypass: pass session_id= or gate_mode='minimal'+reason "
            f"(or remove from call; do not grow baseline)"
        )
    if stale:
        # soft: warn only — cleaned entries should be dropped from baseline next rebuild
        print(
            f"WARN os envelope bypass: {len(stale)} baseline entries stale "
            f"(run --rebuild-baseline after cleanup)",
            file=sys.stderr,
        )

    if errors:
        print("FAIL os envelope bypass:", file=sys.stderr)
        for e in errors:
            print(f"  - {e}", file=sys.stderr)
        return 1
    print(
        f"OK os envelope bypass "
        f"(session baseline {len(baseline)} / live gaps {len(session_gaps)})"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
