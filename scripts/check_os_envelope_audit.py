#!/usr/bin/env python3
"""OS 信封缺口审计：矩阵宣称 vs sys_llm_generate / inference 真路径。

退出码 1 = 有 ERROR 级缺口。用法：
  python3 scripts/check_os_envelope_audit.py
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CORE = ROOT / "aiPlat-core" / "core"
LLM = CORE / "harness" / "syscalls" / "llm.py"
INF = CORE / "harness" / "execution" / "loop" / "inference.py"
ENV = CORE / "harness" / "assembly" / "envelope.py"
MATRIX = CORE / "harness" / "assembly" / "envelope_matrix.yaml"

# family_id → (file, required substrings) for always/gated hot-path probes
_PROBES = {
    "session_binding": (LLM, ["resolve_envelope_session_id"]),
    "model_routing": (LLM, ["_resolve_llm_purpose"]),
    "prompt_assembly": (LLM, ["PromptAssembler"]),
    "safety_gates": (LLM, ["crisis"]),  # crisis path present
    "observability_baseline": (LLM, ["trace_syscall_entry", "note_envelope_hit"]),
    "memory_compression": (LLM, ["build_context", "retrieval_budget_for_profile"]),
    "context_bus": (LLM, ["build_context_bus_overlay"]),
    "circuit_breaker": (LLM, ["_llm_cb"]),
    "memory_on_react": (INF, ["build_context", "session_id", "retrieval_budget"]),
}


def main() -> int:
    """审计信封矩阵 vs llm/inference 真路径并返回退出码。"""
    errors: list[str] = []
    warns: list[str] = []

    if not MATRIX.is_file():
        errors.append(f"missing matrix {MATRIX.relative_to(ROOT)}")
    if not ENV.is_file():
        errors.append(f"missing envelope module {ENV.relative_to(ROOT)}")
    if not LLM.is_file():
        errors.append(f"missing {LLM.relative_to(ROOT)}")
    if not INF.is_file():
        errors.append(f"missing {INF.relative_to(ROOT)}")

    if errors:
        _print(errors, warns)
        return 1

    llm_src = LLM.read_text(encoding="utf-8")
    inf_src = INF.read_text(encoding="utf-8")
    env_src = ENV.read_text(encoding="utf-8")

    for fam, (path, needles) in _PROBES.items():
        text = llm_src if path == LLM else inf_src if path == INF else ""
        if path == ENV:
            text = env_src
        for n in needles:
            if n not in text:
                # inference retrieval_budget may come from envelope helper
                if fam == "memory_on_react" and n == "retrieval_budget":
                    if "retrieval_budget_for_profile" in text or "retrieval_budget" in text:
                        continue
                errors.append(
                    f"{fam}: {path.relative_to(ROOT)} missing probe {n!r}"
                )

    # matrix families must include always plane ids used above
    try:
        import yaml

        matrix = yaml.safe_load(MATRIX.read_text(encoding="utf-8")) or {}
        ids = {
            str(f.get("id"))
            for f in (matrix.get("families") or [])
            if isinstance(f, dict)
        }
        for required in (
            "session_binding",
            "prompt_assembly",
            "memory_compression",
            "context_bus",
            "prompt_optimizer",
        ):
            if required not in ids:
                errors.append(f"matrix missing family id {required}")
    except Exception as e:
        errors.append(f"matrix parse failed: {e}")

    # soft: gate_mode minimal should remain available
    if 'gate_mode: str = "full"' not in llm_src and "gate_mode" not in llm_src:
        warns.append("sys_llm_generate gate_mode not found")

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
