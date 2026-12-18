#!/usr/bin/env python3
"""守卫：digital_human service 不得内嵌 LLM 角色正文；须走 prompts/ + ContextBus slim。

退出码 1 = 违规。用法：
  python3 scripts/check_digital_human_prompt_wiring.py
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DH = ROOT / "aiPlat-core" / "core" / "apps" / "digital_human"
SERVICE = DH / "service"
PROMPTS = DH / "prompts" / "__init__.py"
VOICE = SERVICE / "voice_pipeline.py"
CTX = SERVICE / "consultant_context.py"

# service 内出现「你是…」且像角色 prompt 的行 → 违规（允许 prompts/ 与测试）
_ROLE_PROMPT = re.compile(r'你是(?:管理端|独立|aiPlat|用户)')
_REQUIRED_TEMPLATE_IDS = (
    "dh-consult-turn-plan",
    "dh-consult-clarify",
    "dh-lookup-plan",
    "dh-answer-chain-ask",
    "dh-answer-audit-judge",
    "dh-answer-verify-retry",
)
_REQUIRED_RESOLVE_FILES = {
    "consult_turn_plan.py": ("dh-consult-turn-plan",),
    "consult_clarify.py": ("dh-consult-clarify",),
    "lookup_plan.py": ("dh-lookup-plan",),
    "answer_chain.py": ("dh-answer-chain-ask", "dh-answer-verify-retry"),
    "answer_audit.py": ("dh-answer-audit-judge",),
}
# 旁路 LLM 须传 session_id，才能进 MemoryManager / PromptAssembler 标准链
_SESSION_ID_LLM_FILES = (
    "consult_turn_plan.py",
    "consult_clarify.py",
    "lookup_plan.py",
    "answer_audit.py",
)


def main() -> int:
    """扫描小朱 service/prompts 接线并返回退出码。"""
    errors: list[str] = []

    if not PROMPTS.is_file():
        errors.append(f"missing {PROMPTS.relative_to(ROOT)}")
    else:
        prompt_src = PROMPTS.read_text(encoding="utf-8")
        for tid in _REQUIRED_TEMPLATE_IDS:
            if f'"{tid}"' not in prompt_src and f"'{tid}'" not in prompt_src:
                errors.append(f"prompts/ missing template id {tid}")

    if not SERVICE.is_dir():
        errors.append(f"missing {SERVICE.relative_to(ROOT)}")
        _print(errors)
        return 1

    for py in sorted(SERVICE.glob("*.py")):
        text = py.read_text(encoding="utf-8")
        for i, line in enumerate(text.splitlines(), 1):
            stripped = line.strip()
            if stripped.startswith("#") or stripped.startswith('"""') or stripped.startswith("'''"):
                continue
            if _ROLE_PROMPT.search(line):
                errors.append(
                    f"{py.relative_to(ROOT)}:{i}: inline role prompt — move to prompts/ + _sync_resolve"
                )

        for req in _REQUIRED_RESOLVE_FILES.get(py.name, ()):
            if f'"{req}"' not in text and f"'{req}'" not in text:
                errors.append(f"{py.relative_to(ROOT)}: must _sync_resolve({req!r})")

        if py.name in _SESSION_ID_LLM_FILES and "sys_llm_generate" in text:
            if "session_id=" not in text:
                errors.append(
                    f"{py.relative_to(ROOT)}: sys_llm_generate must pass session_id="
                )

    if not CTX.is_file():
        errors.append(f"missing {CTX.relative_to(ROOT)}")
    else:
        ctx = CTX.read_text(encoding="utf-8")
        # 去旁路：委托 OS Envelope，禁止应用层平行 assemble_agent_context
        if "build_context_bus_overlay" not in ctx:
            errors.append(
                f"{CTX.relative_to(ROOT)}: must delegate via build_context_bus_overlay"
            )
        if "assemble_agent_context(" in ctx:
            errors.append(
                f"{CTX.relative_to(ROOT)}: must not call assemble_agent_context "
                f"(OS Envelope owns ContextBus)"
            )

    if VOICE.is_file():
        vp = VOICE.read_text(encoding="utf-8")
        # 热路径 domain_context 留空：ContextBus 由 sys_llm_generate 信封注入
        if 'domain_context=""' not in vp and "domain_context=''" not in vp:
            errors.append(
                f"{VOICE.relative_to(ROOT)}: hot path must leave domain_context='' "
                f"(OS Envelope injects ContextBus)"
            )
        if "OS Envelope" not in vp:
            errors.append(
                f"{VOICE.relative_to(ROOT)}: document OS Envelope ContextBus ownership"
            )
        if "_payload_dialogue_for_session" not in vp:
            errors.append(
                f"{VOICE.relative_to(ROOT)}: must dedupe dialogue via _payload_dialogue_for_session"
            )
    else:
        errors.append(f"missing {VOICE.relative_to(ROOT)}")

    traj = SERVICE / "trajectory_collector.py"
    if traj.is_file():
        tt = traj.read_text(encoding="utf-8")
        if "_mirror_turn_to_working_memory" not in tt:
            errors.append(
                f"{traj.relative_to(ROOT)}: collect_turn must mirror Working memory"
            )
    else:
        errors.append(f"missing {traj.relative_to(ROOT)}")

    inference = (
        ROOT
        / "aiPlat-core"
        / "core"
        / "harness"
        / "execution"
        / "loop"
        / "inference.py"
    )
    if inference.is_file():
        inf = inference.read_text(encoding="utf-8")
        if "session_id=state.context.get(\"session_id\")" not in inf and \
           "session_id=state.context.get('session_id')" not in inf:
            # 允许换行写法：build_context 块内含 session_id=...session_id
            if not re.search(
                r"build_context\([\s\S]{0,400}?session_id\s*=\s*state\.context\.get\(\s*[\"']session_id[\"']",
                inf,
            ):
                errors.append(
                    f"{inference.relative_to(ROOT)}: build_context must pass session_id"
                )
    else:
        errors.append(f"missing {inference.relative_to(ROOT)}")

    _print(errors)
    return 1 if errors else 0


def _print(errors: list[str]) -> None:
    if not errors:
        print("OK digital_human prompt/context wiring")
        return
    print("FAIL digital_human prompt/context wiring:", file=sys.stderr)
    for e in errors:
        print(f"  - {e}", file=sys.stderr)


if __name__ == "__main__":
    sys.exit(main())
