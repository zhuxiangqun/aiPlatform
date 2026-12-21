#!/usr/bin/env python3
"""OS 信封缺口审计：矩阵宣称 vs sys_llm_generate / inference 真路径。

对 envelope_matrix.yaml 每一族的 verify 探针，在声明 entry 对应源文件中求并集命中。
退出码 1 = 有 ERROR 级缺口。用法：
  python3 scripts/check_os_envelope_audit.py
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Dict, Iterable, List, Set

ROOT = Path(__file__).resolve().parents[1]
CORE = ROOT / "aiPlat-core" / "core"
LLM = CORE / "harness" / "syscalls" / "llm.py"
INF = CORE / "harness" / "execution" / "loop" / "inference.py"
FACADE = CORE / "harness" / "execution" / "loop" / "_facade.py"
LOOP_BASE = CORE / "harness" / "execution" / "loop" / "base.py"
PIPE = CORE / "harness" / "execution" / "pipeline_engine.py"
DIGEST = CORE / "harness" / "execution" / "artifact_digest.py"
GENPROTO = CORE / "harness" / "execution" / "generation_protocol.py"
TRACEABLE = CORE / "harness" / "execution" / "traceable_compact.py"
CONTENT_ROUTER = CORE / "harness" / "execution" / "content_router.py"
MEMORY_ADMISSION = CORE / "harness" / "memory" / "admission.py"
CRYSTAL = CORE / "harness" / "execution" / "task_skill_crystal.py"
BUDGET = CORE / "harness" / "assembly" / "budget_ledger.py"
CACHE_ALIGN = CORE / "harness" / "assembly" / "cache_aligner.py"
TOOL = CORE / "harness" / "syscalls" / "tool.py"
SKILL = CORE / "harness" / "syscalls" / "skill.py"
SECI = CORE / "harness" / "knowledge" / "seci_engine.py"
ENV = CORE / "harness" / "assembly" / "envelope.py"
MATRIX = CORE / "harness" / "assembly" / "envelope_matrix.yaml"

# entry id → 探针文件（信封装配辅助算进热路径）
_ENTRY_FILES: Dict[str, List[Path]] = {
    "sys_llm_generate": [LLM, ENV, BUDGET, CACHE_ALIGN, CONTENT_ROUTER, MEMORY_ADMISSION],
    "agent_execute": [INF, FACADE, LOOP_BASE, ENV, TRACEABLE, CONTENT_ROUTER, MEMORY_ADMISSION],
    "pipeline_stage": [PIPE, DIGEST, BUDGET, GENPROTO, CRYSTAL, CONTENT_ROUTER, MEMORY_ADMISSION],
    "tool_skill": [TOOL, SKILL],
    "post_loop": [LOOP_BASE, SECI],
    "offline": [ENV, CORE / "harness", CORE / "apps"],
}

_REQUIRED_FAMILY_IDS = (
    "session_binding",
    "prompt_assembly",
    "memory_compression",
    "context_bus",
    "quality_bus",
    "prompt_optimizer",
)


def _iter_py(root: Path) -> Iterable[Path]:
    if root.is_file():
        yield root
        return
    if not root.is_dir():
        return
    for p in root.rglob("*.py"):
        parts = set(p.parts)
        if "tests" in parts or "__pycache__" in parts:
            continue
        yield p


def _read_blob(paths: List[Path], cache: Dict[Path, str]) -> str:
    chunks: List[str] = []
    seen: Set[Path] = set()
    for path in paths:
        key = path.resolve()
        if key in seen:
            continue
        seen.add(key)
        if key in cache:
            chunks.append(cache[key])
            continue
        text_parts: List[str] = []
        for py in _iter_py(path):
            try:
                text_parts.append(py.read_text(encoding="utf-8"))
            except OSError:
                continue
        blob = "\n".join(text_parts)
        cache[key] = blob
        chunks.append(blob)
    return "\n".join(chunks)


def main() -> int:
    """审计信封矩阵 vs llm/inference 真路径并返回退出码。"""
    errors: list[str] = []
    warns: list[str] = []

    for label, path in (
        ("matrix", MATRIX),
        ("envelope", ENV),
        ("llm", LLM),
        ("inference", INF),
    ):
        if not path.is_file():
            errors.append(f"missing {label} {path.relative_to(ROOT)}")

    if errors:
        _print(errors, warns)
        return 1

    llm_src = LLM.read_text(encoding="utf-8")
    cache: Dict[Path, str] = {}

    try:
        import yaml

        matrix = yaml.safe_load(MATRIX.read_text(encoding="utf-8")) or {}
    except Exception as e:
        errors.append(f"matrix parse failed: {e}")
        _print(errors, warns)
        return 1

    fams = matrix.get("families") or []
    ids = {
        str(f.get("id"))
        for f in fams
        if isinstance(f, dict)
    }
    for required in _REQUIRED_FAMILY_IDS:
        if required not in ids:
            errors.append(f"matrix missing family id {required}")

    for fam in fams:
        if not isinstance(fam, dict):
            continue
        fid = str(fam.get("id") or "").strip()
        if not fid:
            errors.append("matrix family missing id")
            continue
        needles = [str(n) for n in (fam.get("verify") or []) if str(n).strip()]
        if not needles:
            errors.append(f"{fid}: empty verify")
            continue
        entries = [str(e) for e in (fam.get("entry") or []) if str(e).strip()]
        if not entries:
            errors.append(f"{fid}: empty entry")
            continue
        paths: List[Path] = []
        for ent in entries:
            mapped = _ENTRY_FILES.get(ent)
            if not mapped:
                errors.append(f"{fid}: unknown entry {ent!r}")
                continue
            paths.extend(mapped)
        blob = _read_blob(paths, cache)
        for n in needles:
            if n not in blob:
                errors.append(f"{fid}: missing probe {n!r} in entries {entries}")

    if 'gate_mode: str = "full"' not in llm_src and "gate_mode" not in llm_src:
        warns.append("sys_llm_generate gate_mode not found")
    if "_os_envelope_generate_kwargs" not in INF.read_text(encoding="utf-8"):
        errors.append("inference: ReAct must pass envelope session via _os_envelope_generate_kwargs")

    _print(errors, warns)
    return 1 if errors else 0


def _print(errors: list[str], warns: list[str]) -> None:
    if not errors and not warns:
        print("OK os envelope audit")
        return
    if errors:
        print("FAIL os envelope audit:", file=sys.stderr)
        for e in errors:
            print(f"  ERROR: {e}", file=sys.stderr)
    for w in warns:
        print(f"  WARN: {w}", file=sys.stderr)


if __name__ == "__main__":
    sys.exit(main())
