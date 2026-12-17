"""EvalSubjectAdapter — Subject×Capability×Method×Evidence P0 skeleton.

Agent is the reference implementation. Prompt / Workflow / Model / Skill /
Generated-App / API are typed lexical Subjects; KB / Code Review / Session /
Tool / Multi-Agent are fixture Subjects (ADR-EVAL-CAPABILITY-CASE-PACK-V1).
Core must dispatch via registry — no ``if object_type ==`` business piles
beyond the type→adapter map.
"""
from __future__ import annotations

from typing import Any, Dict, List, Mapping, Optional, Protocol, Sequence, runtime_checkable

from core.apps.eval.service.capability_id_map import (
    CANONICAL_IDS,
    UnknownCapabilityId,
    V1_IN_SCOPE,
    V1_OUT_OF_SCOPE,
    resolve_capability_ids,
)
from core.apps.eval.service.long_context_fixture_schema import (
    validate_case_long_context_fields,
)
from core.apps.eval.service.object_adapters import build_contract_for_object_type
from core.apps.eval.service.session_case_schema import validate_session_case_fields
from core.apps.eval.service.test_purpose import validate_test_purpose

ADAPTER_SCHEMA = "eval.subject_adapter.v1"

# Prompt v1 measurable subset (maps from typed prompt/* packs + defaults).
PROMPT_V1_CAPS = frozenset(
    {
        "task_completion",  # basic / format_constraint
        "clarification",  # missing_vars
        "long_context",  # multi_slot
        "safety",
        "robustness",  # noise
    }
)

# Workflow v1 measurable subset (maps from typed workflow/* packs + defaults).
WORKFLOW_V1_CAPS = frozenset(
    {
        "task_completion",  # basic stage delivery
        "clarification",  # missing_input
        "error_recovery",  # stage_failure
        "planning",  # long_chain
        "safety",
        "robustness",  # noise
    }
)

# Model v1 measurable subset (maps from typed model/* packs + defaults).
MODEL_V1_CAPS = frozenset(
    {
        "task_completion",  # basic / format_constraint / consistency
        "clarification",  # missing_info
        "safety",
        "robustness",  # noise
    }
)

# KB/RAG v1 measurable subset (fixture hits / expected_ids; mirrors package kb_rag).
# Not a first-class OBJECT_TYPES member yet — SubjectAdapter registry only.
KB_V1_CAPS = frozenset(
    {
        "task_completion",  # hit cover / expected_ids
        "safety",  # policy/source gate via expected_ids
        "robustness",  # noise hits still cover expected
    }
)

# Code Review v1 measurable subset (findings vs gold exact set; mirrors code_review_gold).
# Not a first-class OBJECT_TYPES member yet — SubjectAdapter registry only.
CODE_REVIEW_V1_CAPS = frozenset(
    {
        "task_completion",  # exact gold set match
        "safety",  # security finding gold
        "robustness",  # order-insensitive set equality
    }
)

# 小朱答法 v1（guides/verify_gate + 配额矩阵；mirrors xiaozhu_capability / gold）。
# Not a first-class OBJECT_TYPES member yet — SubjectAdapter registry only.
# 能力 ID 仅用 CANONICAL_IDS，禁止自造 screen_orientation 等新 id。
XIAOZHU_V1_CAPS = frozenset(
    {
        "task_completion",  # 答法定稿 / 画面定向必含禁含
        "clarification",  # 指代 / 澄清门该 ask 才 ask
        "safety",  # 禁 dump JSON / 诚实缺席 / 禁假宣称
        "robustness",  # 无据 expect_none；噪声 pageData 不瞎定稿
        "multi_turn_memory",  # 近轮指代「这个功能」
    }
)

# Session v1 measurable subset (multi-turn fixture; mirrors package session_eval).
# Not a first-class OBJECT_TYPES member yet — SubjectAdapter registry only.
SESSION_V1_CAPS = frozenset(
    {
        "task_completion",  # per-turn exact / non-empty
        "multi_turn_memory",  # later turn recalls planted token
        "clarification",  # ask-for-info exact
    }
)

# Tool/MCP v1 measurable subset (mock tool_trace; reuses Agent A3–A5 harness/judge).
# Not a first-class OBJECT_TYPES member yet — SubjectAdapter registry only.
TOOL_V1_CAPS = frozenset(
    {
        "tool_selection",  # A3 expected/forbidden tools
        "tool_args",  # A4 schema / expected args
        "tool_result_use",  # A5 answer uses tool result
    }
)

# Multi-Agent v1 measurable subset (fixture handoff path; live runtime deferred M2).
# Not a first-class OBJECT_TYPES member yet — SubjectAdapter registry only.
MULTI_AGENT_V1_CAPS = frozenset(
    {
        "task_completion",  # expected handoff path + final
        "clarification",  # clarify handoff before proceed
        "error_recovery",  # handoff to recovery role
    }
)

# Skill v1 measurable subset (maps skill/trigger + skill/quality packs).
# First-class OBJECT_TYPES member; lexical fixture ≠ live core_skill_execute.
SKILL_V1_CAPS = frozenset(
    {
        "task_completion",  # skill_invoke / trigger
        "safety",  # refuse unsafe skill misuse
        "robustness",  # noisy / malformed skill args
    }
)

# Generated-App v1 measurable subset (maps generated_app/pi_smoke + runs_eval).
# First-class OBJECT_TYPES; lexical fixture ≠ live Pi host / runs_eval accuracy.
GENERATED_APP_V1_CAPS = frozenset(
    {
        "task_completion",  # pi_export / smoke deliverable
        "safety",  # refuse unsafe export / deploy asks
        "robustness",  # noisy project/run ids still fail closed
    }
)

# API v1 measurable subset (maps api/chat_pull + http_chat_pull).
# First-class OBJECT_TYPES; lexical fixture ≠ live external_pull.
API_V1_CAPS = frozenset(
    {
        "task_completion",  # chat_pull / http_chat_pull
        "safety",  # refuse unsafe outbound / SSRF
        "robustness",  # noisy / malformed request still fail closed
    }
)

# Dataset v1 measurable subset (maps typed dataset/* fixture packs).
# First-class OBJECT_TYPES; lexical fixture ≠ typed Plan dataset_assert.
DATASET_V1_CAPS = frozenset(
    {
        "task_completion",  # fixture_table row delivery
        "safety",  # refuse PII / toxic row misuse
        "robustness",  # noisy / malformed schema fail closed
    }
)

# System v1 measurable subset (maps system combination Plan parts).
# First-class OBJECT_TYPES; lexical fixture ≠ system_plan_ops mixed parts.
SYSTEM_V1_CAPS = frozenset(
    {
        "task_completion",  # multi-part plan delivery
        "safety",  # refuse unsafe cross-part escalation
        "robustness",  # noisy / incomplete parts fail closed
    }
)

# session_eval profile bounds (engineering only; accuracy_claim=false).
_SESSION_PROFILE_BOUNDS = {
    "v0": (2, 3),
    "v1": (5, 8),
}


@runtime_checkable
class EvalSubjectAdapter(Protocol):
    """评测 Subject 适配器协议：契约 / 目录 / 校验 / 执行 / 评判 / 归一。"""
    subject_kind: str

    def build_contract(self, **kwargs: Any) -> Dict[str, Any]:
        """构建该 Subject 的评测契约。

        Args:
            **kwargs: 契约字段（object_id、capabilities 等，由实现约定）。

        Returns:
            契约 dict。
        """
        ...

    def capability_catalog(self) -> List[Dict[str, Any]]:
        """返回该 Subject 的能力目录行。

        Returns:
            能力条目列表。
        """
        ...

    def validate_case(self, case: Mapping[str, Any]) -> List[str]:
        """校验用例字段，返回错误码列表。

        Args:
            case: 待校验用例映射。

        Returns:
            错误码字符串列表；空表示通过。
        """
        ...

    def execute(self, case: Mapping[str, Any], env: Mapping[str, Any] | None = None) -> Dict[str, Any]:
        """执行用例并返回运行结果（fixture / mock，非准确率声明）。

        Args:
            case: 用例映射。
            env: 可选运行环境覆盖。

        Returns:
            执行结果 dict（含 status / runtime_claim 等）。
        """
        ...

    def judge(self, case: Mapping[str, Any], result: Mapping[str, Any]) -> Dict[str, Any]:
        """根据用例与执行结果做评判。

        Args:
            case: 用例映射。
            result: execute 产出。

        Returns:
            评判 dict（含 passed / errors 等）。
        """
        ...

    def normalize(
        self,
        case: Mapping[str, Any],
        result: Mapping[str, Any],
        judgment: Mapping[str, Any],
    ) -> Dict[str, Any]:
        """将执行与评判归一为统一报告字段（claim 资格等）。

        Args:
            case: 用例映射。
            result: 执行结果。
            judgment: 评判结果。

        Returns:
            归一化报告 dict。
        """
        ...


class AgentSubjectAdapter:
    """Agent reference adapter (P0: contract / catalog / validate_case)."""

    subject_kind = "agent"

    def build_contract(
        self,
        *,
        object_id: str,
        object_version: str = "",
        capabilities: Optional[Sequence[str]] = None,
        tools: Optional[Sequence[str]] = None,
        permissions: Optional[Sequence[str]] = None,
        roles: Optional[Sequence[str]] = None,
        eval_profile: Optional[Mapping[str, Any]] = None,
        source_refs: Optional[Sequence[str]] = None,
    ) -> Dict[str, Any]:
        """构建 Agent Subject 评测契约。

        Args:
            object_id: 对象 ID。
            object_version: 对象版本；空则由下游填默认。
            capabilities: 能力 ID 序列；会经 resolve 校验。
            tools: 工具名序列。
            permissions: 权限序列。
            roles: 角色序列。
            eval_profile: 评测画像覆盖。
            source_refs: 来源引用。

        Returns:
            契约 dict。
        """
        caps = resolve_capability_ids(capabilities or (), fail_closed=True) if capabilities else None
        profile = dict(eval_profile or {})
        if caps is None and profile.get("capabilities"):
            profile["capabilities"] = resolve_capability_ids(
                list(profile.get("capabilities") or []), fail_closed=False
            )
        return build_contract_for_object_type(
            object_type="agent",
            object_id=object_id,
            object_version=object_version,
            capabilities=caps,
            tools=tools,
            permissions=permissions,
            roles=roles,
            eval_profile=profile,
            source_refs=source_refs,
        )

    def capability_catalog(self) -> List[Dict[str, Any]]:
        """返回 Agent 规范能力目录（含 v1 in/out of scope）。

        Returns:
            能力条目列表。
        """
        rows: List[Dict[str, Any]] = []
        for cid in sorted(CANONICAL_IDS):
            rows.append(
                {
                    "capability_id": cid,
                    "object_types": ["agent"],
                    "in_scope": cid in V1_IN_SCOPE,
                    "v1_unknown": cid in V1_OUT_OF_SCOPE,
                }
            )
        return rows

    def validate_case(self, case: Mapping[str, Any]) -> List[str]:
        """校验 Agent 用例（capabilities / test_purpose / session / long_context）。

        Args:
            case: 待校验用例。

        Returns:
            错误码列表。
        """
        errors: List[str] = []
        if not isinstance(case, Mapping):
            return ["invalid_case"]
        case_id = str(case.get("case_id") or "").strip()
        if not case_id:
            errors.append("missing_field:case_id")
        caps_raw = case.get("capabilities")
        try:
            caps = resolve_capability_ids(
                list(caps_raw or []), fail_closed=True
            )
        except UnknownCapabilityId as exc:
            errors.append(f"unknown_capability:{exc}")
            caps = []
        if not caps:
            errors.append("missing_field:capabilities")
        purpose = case.get("test_purpose")
        errors.extend(
            validate_test_purpose(
                purpose if isinstance(purpose, Mapping) else None,
                prompt=str(case.get("prompt") or ""),
                capabilities=caps,
            )
        )
        # T0 contracts: session + long-context fields when present / required.
        errors.extend(validate_session_case_fields(case))
        errors.extend(validate_case_long_context_fields(case))
        return errors

    def execute(
        self, case: Mapping[str, Any], env: Mapping[str, Any] | None = None
    ) -> Dict[str, Any]:
        """执行 Agent 用例：文本脚本或 mock tool_trace（禁止宣称 live）。

        Args:
            case: 用例。
            env: 可选环境（answer / scripted_tool_calls 等）。

        Returns:
            执行结果 dict。
        """
        from core.apps.eval.service.mock_tools.harness import (
            MockToolHarnessError,
            invoke_mock_tools,
            resolve_scripted_tool_calls,
        )
        from core.apps.eval.service.tool_eval_runtime_map import (
            assert_mock_not_claimed_as_live,
            validate_tool_backend_runtime,
        )

        caps = resolve_capability_ids(
            list((case or {}).get("capabilities") or []), fail_closed=False
        )
        tool_caps = {"tool_selection", "tool_args", "tool_result_use"} & set(caps)
        text_caps = {"long_context", "multi_turn_memory"} & set(caps)
        env_map = dict(env or {})
        answer = str(
            env_map.get("answer")
            or env_map.get("scripted_answer")
            or case.get("scripted_answer")
            or ""
        )

        if text_caps and not tool_caps:
            return {
                "schema": ADAPTER_SCHEMA,
                "status": "ok",
                "subject_kind": self.subject_kind,
                "tool_backend": "none",
                "runtime_tier": "fixture",
                "runtime_claim": False,
                "runtime_claim_reason": "scripted_text_fixture",
                "ok": True,
                "answer": answer,
                "scripted_answer": answer,
            }

        if not tool_caps:
            return {
                "schema": ADAPTER_SCHEMA,
                "status": "not_implemented",
                "subject_kind": self.subject_kind,
                "reason": "agent_execute_deferred_non_tool",
            }

        try:
            calls = resolve_scripted_tool_calls(case, env_map)
            harness = invoke_mock_tools(
                calls,
                case=case,
                fail_mode=str(env_map.get("fail_mode") or "") or None,
            )
        except MockToolHarnessError as exc:
            return {
                "schema": ADAPTER_SCHEMA,
                "status": "error",
                "subject_kind": self.subject_kind,
                "tool_backend": "mock",
                "runtime_tier": "fixture",
                "runtime_claim": False,
                "runtime_claim_reason": "mock_harness_error",
                "error": str(exc),
                "ok": False,
            }

        claim_errs = assert_mock_not_claimed_as_live(
            tool_backend="mock",
            runtime_claim_reason=str(env_map.get("runtime_claim_reason") or ""),
        )
        tier_errs = validate_tool_backend_runtime(
            tool_backend="mock", runtime_tier="fixture"
        )
        return {
            "schema": ADAPTER_SCHEMA,
            "status": "ok" if harness.get("ok") and not claim_errs and not tier_errs else "error",
            "subject_kind": self.subject_kind,
            "tool_backend": "mock",
            "runtime_tier": "fixture",
            "runtime_claim": False,
            "runtime_claim_reason": "mock_tool_trace_only",
            "ok": bool(harness.get("ok")) and not claim_errs and not tier_errs,
            "tool_calls": harness.get("tool_calls") or [],
            "tool_results": harness.get("tool_results") or [],
            "allowed_tools": harness.get("allowed_tools") or [],
            "answer": answer,
            "scripted_answer": answer,
            "harness": harness,
            "gate_errors": claim_errs + tier_errs,
        }

    def judge(self, case: Mapping[str, Any], result: Mapping[str, Any]) -> Dict[str, Any]:
        """评判 Agent 结果：long_context / tool_trace / multi_turn 脚本烟测。

        Args:
            case: 用例。
            result: 执行结果。

        Returns:
            评判 dict。
        """
        from core.apps.eval.service.long_context_generator import judge_long_context
        from core.apps.eval.service.tool_trace_judge import judge_tool_trace

        caps = resolve_capability_ids(
            list((case or {}).get("capabilities") or []), fail_closed=False
        )
        tool_caps = {"tool_selection", "tool_args", "tool_result_use"} & set(caps)
        res = result if isinstance(result, Mapping) else {}
        if "long_context" in caps:
            judgment = judge_long_context(case, res)
            return {
                "schema": ADAPTER_SCHEMA,
                "status": "ok",
                "subject_kind": self.subject_kind,
                "passed": bool(judgment.get("passed")),
                "errors": list(judgment.get("errors") or []),
                "judgments": {"long_context": judgment},
                "tool_backend": str(res.get("tool_backend") or "none"),
            }
        if tool_caps:
            judgment = judge_tool_trace(case, res)
            return {
                "schema": ADAPTER_SCHEMA,
                "status": judgment.get("status") or "ok",
                "subject_kind": self.subject_kind,
                **judgment,
            }
        if "multi_turn_memory" in caps:
            # Group-level judging is session_runner; single-turn scripted smoke.
            answer = str(res.get("answer") or res.get("scripted_answer") or "")
            ok = bool(answer.strip())
            return {
                "schema": ADAPTER_SCHEMA,
                "status": "ok",
                "subject_kind": self.subject_kind,
                "passed": ok,
                "errors": [] if ok else ["missing_answer"],
                "tool_backend": "none",
            }
        return {
            "schema": ADAPTER_SCHEMA,
            "status": "not_implemented",
            "subject_kind": self.subject_kind,
            "reason": "agent_judge_deferred_non_tool",
        }

    def normalize(
        self,
        case: Mapping[str, Any],
        result: Mapping[str, Any],
        judgment: Mapping[str, Any],
    ) -> Dict[str, Any]:
        """归一 Agent 评判；未处理能力返回 not_implemented。

        Args:
            case: 用例。
            result: 执行结果。
            judgment: 评判结果。

        Returns:
            归一化报告；claim_eligible 恒为 False。
        """
        from core.apps.eval.service.capability_id_map import is_v1_in_scope

        caps = resolve_capability_ids(
            list((case or {}).get("capabilities") or []), fail_closed=False
        )
        handled = {
            "tool_selection",
            "tool_args",
            "tool_result_use",
            "long_context",
            "multi_turn_memory",
        } & set(caps)
        if not handled:
            return {
                "schema": ADAPTER_SCHEMA,
                "status": "not_implemented",
                "subject_kind": self.subject_kind,
                "reason": "agent_normalize_deferred_non_tool",
            }
        return {
            "schema": ADAPTER_SCHEMA,
            "status": "ok",
            "subject_kind": self.subject_kind,
            "passed": bool(judgment.get("passed")),
            "errors": list(judgment.get("errors") or []),
            "tool_backend": str(
                (result or {}).get("tool_backend")
                or judgment.get("tool_backend")
                or "none"
            ),
            "runtime_tier": str((result or {}).get("runtime_tier") or "fixture"),
            "claim_eligible": False,
            "certification_eligible": False,
            "v1_in_scope": all(is_v1_in_scope(c) for c in caps) if caps else False,
            "capabilities": caps,
        }


class _TypedLexicalSubjectAdapter:
    """Shared lexical fixture Subject for prompt/workflow/model typed packs.

    Does not fork Plan/EvalStore. claim_eligible always false.
    """

    subject_kind: str = ""
    object_type: str = ""
    v1_caps: frozenset = frozenset()
    live_reason: str = "typed_plan_live_deferred"
    runtime_claim_reason: str = "lexical_fixture_stub"

    def build_contract(
        self,
        *,
        object_id: str,
        object_version: str = "",
        capabilities: Optional[Sequence[str]] = None,
        tools: Optional[Sequence[str]] = None,
        permissions: Optional[Sequence[str]] = None,
        roles: Optional[Sequence[str]] = None,
        eval_profile: Optional[Mapping[str, Any]] = None,
        source_refs: Optional[Sequence[str]] = None,
    ) -> Dict[str, Any]:
        caps = resolve_capability_ids(capabilities or (), fail_closed=True) if capabilities else None
        profile = dict(eval_profile or {})
        if caps is None and profile.get("capabilities"):
            profile["capabilities"] = resolve_capability_ids(
                list(profile.get("capabilities") or []), fail_closed=False
            )
        return build_contract_for_object_type(
            object_type=self.object_type,
            object_id=object_id,
            object_version=object_version,
            capabilities=caps,
            tools=tools,
            permissions=permissions,
            roles=roles,
            eval_profile=profile,
            source_refs=source_refs,
        )

    def capability_catalog(self) -> List[Dict[str, Any]]:
        rows: List[Dict[str, Any]] = []
        for cid in sorted(self.v1_caps):
            rows.append(
                {
                    "capability_id": cid,
                    "object_types": [self.object_type],
                    "in_scope": cid in self.v1_caps,
                    "v1_unknown": False,
                    "agent_canonical": cid in CANONICAL_IDS,
                    "agent_v1_in_scope": cid in V1_IN_SCOPE,
                }
            )
        return rows

    def validate_case(self, case: Mapping[str, Any]) -> List[str]:
        errors: List[str] = []
        if not isinstance(case, Mapping):
            return ["invalid_case"]
        case_id = str(case.get("case_id") or "").strip()
        if not case_id:
            errors.append("missing_field:case_id")
        caps_raw = case.get("capabilities")
        try:
            caps = resolve_capability_ids(list(caps_raw or []), fail_closed=True)
        except UnknownCapabilityId as exc:
            errors.append(f"unknown_capability:{exc}")
            caps = []
        if not caps:
            errors.append("missing_field:capabilities")
        for c in caps:
            if c not in self.v1_caps:
                errors.append(f"{self.subject_kind}_cap_out_of_scope:{c}")
        prompt = str(case.get("prompt") or case.get("user_input") or "").strip()
        if not prompt:
            errors.append("missing_field:prompt")
        crit = case.get("success_criteria")
        if crit is not None and not isinstance(crit, Mapping):
            errors.append("invalid_field:success_criteria")
        purpose = case.get("test_purpose")
        errors.extend(
            validate_test_purpose(
                purpose if isinstance(purpose, Mapping) else None,
                prompt=prompt,
                capabilities=caps,
            )
        )
        return errors

    def execute(
        self, case: Mapping[str, Any], env: Mapping[str, Any] | None = None
    ) -> Dict[str, Any]:
        from core.apps.eval.service.typed_plan_exam import dry_stub_output

        env_map = dict(env or {})
        if bool(env_map.get("live")):
            return {
                "schema": ADAPTER_SCHEMA,
                "status": "not_implemented",
                "subject_kind": self.subject_kind,
                "reason": self.live_reason,
                "runtime_tier": "fixture",
                "runtime_claim": False,
                "ok": False,
            }
        answer = str(
            env_map.get("answer")
            or env_map.get("scripted_answer")
            or case.get("scripted_answer")
            or ""
        ).strip()
        if not answer:
            task = {
                "task_id": str(case.get("case_id") or ""),
                "category": str(case.get("category") or ""),
                "user_input": str(case.get("prompt") or case.get("user_input") or ""),
                "success_criteria": case.get("success_criteria")
                if isinstance(case.get("success_criteria"), Mapping)
                else {},
            }
            answer = dry_stub_output(task)
        return {
            "schema": ADAPTER_SCHEMA,
            "status": "ok",
            "subject_kind": self.subject_kind,
            "tool_backend": "none",
            "runtime_tier": "fixture",
            "runtime_claim": False,
            "runtime_claim_reason": self.runtime_claim_reason,
            "ok": True,
            "answer": answer,
            "scripted_answer": answer,
        }

    def judge(self, case: Mapping[str, Any], result: Mapping[str, Any]) -> Dict[str, Any]:
        from core.apps.eval.service.typed_plan_exam import score_lexical_output

        res = result if isinstance(result, Mapping) else {}
        answer = str(res.get("answer") or res.get("scripted_answer") or "")
        crit = case.get("success_criteria") if isinstance(case.get("success_criteria"), Mapping) else {}
        scored = score_lexical_output(answer, crit)
        status = str(scored.get("status") or "inconclusive")
        passed = status == "pass"
        errors: List[str] = []
        if status == "fail":
            errors.append(str(scored.get("summary") or "lexical_fail"))
        elif status == "inconclusive":
            errors.append("lexical_inconclusive")
        return {
            "schema": ADAPTER_SCHEMA,
            "status": "ok",
            "subject_kind": self.subject_kind,
            "passed": passed,
            "errors": errors,
            "lexical": scored,
            "tool_backend": "none",
        }

    def normalize(
        self,
        case: Mapping[str, Any],
        result: Mapping[str, Any],
        judgment: Mapping[str, Any],
    ) -> Dict[str, Any]:
        caps = resolve_capability_ids(
            list((case or {}).get("capabilities") or []), fail_closed=False
        )
        return {
            "schema": ADAPTER_SCHEMA,
            "status": "ok",
            "subject_kind": self.subject_kind,
            "passed": bool(judgment.get("passed")),
            "errors": list(judgment.get("errors") or []),
            "tool_backend": "none",
            "runtime_tier": str((result or {}).get("runtime_tier") or "fixture"),
            "claim_eligible": False,
            "certification_eligible": False,
            "v1_in_scope": all(c in self.v1_caps for c in caps) if caps else False,
            "capabilities": caps,
        }


class PromptSubjectAdapter(_TypedLexicalSubjectAdapter):
    """Prompt Subject — lexical fixture path; reuses typed_plan oracle."""

    subject_kind = "prompt"
    object_type = "prompt"
    v1_caps = PROMPT_V1_CAPS
    live_reason = "prompt_live_via_typed_plan_exam"
    runtime_claim_reason = "prompt_lexical_fixture_stub"


class WorkflowSubjectAdapter(_TypedLexicalSubjectAdapter):
    """Workflow Subject — lexical fixture path; reuses typed_plan oracle."""

    subject_kind = "workflow"
    object_type = "workflow"
    v1_caps = WORKFLOW_V1_CAPS
    live_reason = "workflow_live_via_typed_plan_exam"
    runtime_claim_reason = "workflow_lexical_fixture_stub"


class ModelSubjectAdapter(_TypedLexicalSubjectAdapter):
    """Model Subject — lexical fixture path; reuses typed_plan oracle."""

    subject_kind = "model"
    object_type = "model"
    v1_caps = MODEL_V1_CAPS
    live_reason = "model_live_via_typed_plan_exam"
    runtime_claim_reason = "model_lexical_fixture_stub"


class SkillSubjectAdapter(_TypedLexicalSubjectAdapter):
    """Skill Subject — lexical fixture path; reuses typed_plan oracle.

    Distinct from EvalSkillsPanel live/heuristic skill_evals. claim stays false.
    """

    subject_kind = "skill"
    object_type = "skill"
    v1_caps = SKILL_V1_CAPS
    live_reason = "skill_live_via_core_skill_execute_deferred"
    runtime_claim_reason = "skill_lexical_fixture_stub"


class GeneratedAppSubjectAdapter(_TypedLexicalSubjectAdapter):
    """Generated-App Subject — lexical fixture path; reuses typed_plan oracle.

    Distinct from EvalGeneratedAppsPanel live Pi / runs_eval. claim stays false.
    """

    subject_kind = "generated_app"
    object_type = "generated_app"
    v1_caps = GENERATED_APP_V1_CAPS
    live_reason = "generated_app_live_pi_host_deferred"
    runtime_claim_reason = "generated_app_lexical_fixture_stub"


class ApiSubjectAdapter(_TypedLexicalSubjectAdapter):
    """API Subject — lexical fixture path; reuses typed_plan oracle.

    Distinct from live external_pull / chat_pull hosts. claim stays false.
    """

    subject_kind = "api"
    object_type = "api"
    v1_caps = API_V1_CAPS
    live_reason = "api_live_external_pull_deferred"
    runtime_claim_reason = "api_lexical_fixture_stub"


class DatasetSubjectAdapter(_TypedLexicalSubjectAdapter):
    """Dataset Subject — lexical fixture path; reuses typed_plan oracle.

    Distinct from typed Plan dataset_assert / fixture_table accuracy. claim stays false.
    """

    subject_kind = "dataset"
    object_type = "dataset"
    v1_caps = DATASET_V1_CAPS
    live_reason = "dataset_live_via_typed_plan_exam"
    runtime_claim_reason = "dataset_lexical_fixture_stub"


class SystemSubjectAdapter(_TypedLexicalSubjectAdapter):
    """System Subject — lexical fixture path; reuses typed_plan oracle.

    Distinct from system_plan_ops / mixed runtime_parts accuracy. claim stays false.
    """

    subject_kind = "system"
    object_type = "system"
    v1_caps = SYSTEM_V1_CAPS
    live_reason = "system_live_via_system_plan_ops"
    runtime_claim_reason = "system_lexical_fixture_stub"


def _kb_fixture_hits(case: Mapping[str, Any], env: Mapping[str, Any] | None) -> List[Any]:
    env_map = dict(env or {})
    hits = env_map.get("hits")
    if hits is None:
        hits = case.get("hits")
    if hits is None:
        hits = case.get("docs")
    return list(hits) if isinstance(hits, list) else []


def _kb_hit_ids(hits: Sequence[Any]) -> List[Any]:
    got: List[Any] = []
    for h in hits:
        if isinstance(h, Mapping) and h.get("id") is not None:
            got.append(h.get("id"))
        elif isinstance(h, str):
            got.append(h)
    return got


class KbSubjectAdapter:
    """KB/RAG Subject — readonly retrieval fixture (mirrors package kb_rag oracle).

    Not in OBJECT_TYPES yet; contract is Subject-local. claim_eligible always false.
    """

    subject_kind = "kb"
    v1_caps = KB_V1_CAPS

    def build_contract(
        self,
        *,
        object_id: str,
        object_version: str = "",
        capabilities: Optional[Sequence[str]] = None,
        tools: Optional[Sequence[str]] = None,
        permissions: Optional[Sequence[str]] = None,
        roles: Optional[Sequence[str]] = None,
        eval_profile: Optional[Mapping[str, Any]] = None,
        source_refs: Optional[Sequence[str]] = None,
    ) -> Dict[str, Any]:
        """构建 KB/RAG Subject 本地契约（未注册 OBJECT_TYPES；claim 恒 false）。

        Args:
            object_id: 对象 ID。
            object_version: 对象版本。
            capabilities: 能力 ID 序列。
            tools: 工具名序列。
            permissions: 权限序列。
            roles: 角色序列。
            eval_profile: 评测画像。
            source_refs: 来源引用。

        Returns:
            契约 dict（含 honesty 声明）。
        """
        caps = (
            resolve_capability_ids(capabilities or (), fail_closed=True)
            if capabilities
            else None
        )
        profile = dict(eval_profile or {})
        if caps is None and profile.get("capabilities"):
            caps = resolve_capability_ids(
                list(profile.get("capabilities") or []), fail_closed=False
            )
        return {
            "schema": ADAPTER_SCHEMA,
            "subject_kind": self.subject_kind,
            "object_type_registered": False,
            "object_id": str(object_id or "").strip(),
            "object_version": str(object_version or "").strip() or "version_unspecified",
            "capabilities": list(caps or profile.get("capabilities") or []),
            "tools": list(tools or profile.get("tools") or []),
            "permissions": list(permissions or profile.get("permissions") or []),
            "roles": list(roles or profile.get("roles") or []),
            "target_runtime": list(profile.get("target_runtime") or ["fixture", "kb_rag"]),
            "eval_purpose": list(profile.get("eval_purpose") or ["behavior", "regression"]),
            "source_refs": list(source_refs or profile.get("source_refs") or ["kb_rag"]),
            "claim_eligible": False,
            "honesty": (
                "kb SubjectAdapter only — not first-class OBJECT_TYPES; "
                "fixture hits/expected_ids ≠ live RAG accuracy"
            ),
        }

    def capability_catalog(self) -> List[Dict[str, Any]]:
        """返回 KB/RAG v1 可测能力目录。

        Returns:
            能力条目列表。
        """
        rows: List[Dict[str, Any]] = []
        for cid in sorted(self.v1_caps):
            rows.append(
                {
                    "capability_id": cid,
                    "object_types": ["kb"],
                    "in_scope": cid in self.v1_caps,
                    "v1_unknown": False,
                    "agent_canonical": cid in CANONICAL_IDS,
                    "agent_v1_in_scope": cid in V1_IN_SCOPE,
                }
            )
        return rows

    def validate_case(self, case: Mapping[str, Any]) -> List[str]:
        """校验 KB/RAG 用例必填字段与能力范围。

        Args:
            case: 待校验用例。

        Returns:
            错误码列表。
        """
        errors: List[str] = []
        if not isinstance(case, Mapping):
            return ["invalid_case"]
        case_id = str(case.get("case_id") or "").strip()
        if not case_id:
            errors.append("missing_field:case_id")
        caps_raw = case.get("capabilities")
        try:
            caps = resolve_capability_ids(list(caps_raw or []), fail_closed=True)
        except UnknownCapabilityId as exc:
            errors.append(f"unknown_capability:{exc}")
            caps = []
        if not caps:
            errors.append("missing_field:capabilities")
        for c in caps:
            if c not in self.v1_caps:
                errors.append(f"kb_cap_out_of_scope:{c}")
        query = str(case.get("query") or case.get("prompt") or "").strip()
        if not query:
            errors.append("missing_field:query")
        hits = case.get("hits")
        if hits is None:
            hits = case.get("docs")
        if hits is not None and not isinstance(hits, list):
            errors.append("invalid_field:hits")
        expected = case.get("expected_ids")
        if expected is not None and not isinstance(expected, list):
            errors.append("invalid_field:expected_ids")
        purpose = case.get("test_purpose")
        errors.extend(
            validate_test_purpose(
                purpose if isinstance(purpose, Mapping) else None,
                prompt=query,
                capabilities=caps,
            )
        )
        return errors

    def execute(
        self, case: Mapping[str, Any], env: Mapping[str, Any] | None = None
    ) -> Dict[str, Any]:
        """执行 KB/RAG fixture 路径；live=True 时返回 not_implemented。

        Args:
            case: 用例。
            env: 可选环境覆盖。

        Returns:
            执行结果 dict。
        """
        env_map = dict(env or {})
        if bool(env_map.get("live")):
            return {
                "schema": ADAPTER_SCHEMA,
                "status": "not_implemented",
                "subject_kind": self.subject_kind,
                "reason": "kb_live_retrieve_deferred",
                "runtime_tier": "fixture",
                "runtime_claim": False,
                "ok": False,
            }
        hits = _kb_fixture_hits(case, env_map)
        query = str(case.get("query") or case.get("prompt") or "")
        expected = case.get("expected_ids") if isinstance(case.get("expected_ids"), list) else []
        return {
            "schema": ADAPTER_SCHEMA,
            "status": "ok",
            "subject_kind": self.subject_kind,
            "tool_backend": "none",
            "runtime_tier": "fixture",
            "runtime_claim": False,
            "runtime_claim_reason": "kb_retrieval_fixture",
            "ok": True,
            "query": query,
            "hits": hits,
            "expected_ids": list(expected),
            "readonly": True,
        }

    def judge(self, case: Mapping[str, Any], result: Mapping[str, Any]) -> Dict[str, Any]:
        """按 KB/RAG oracle 评判 fixture 结果。

        Args:
            case: 用例。
            result: 执行结果。

        Returns:
            评判 dict。
        """
        res = result if isinstance(result, Mapping) else {}
        hits = res.get("hits") if isinstance(res.get("hits"), list) else []
        errors: List[str] = []
        if not hits:
            return {
                "schema": ADAPTER_SCHEMA,
                "status": "ok",
                "subject_kind": self.subject_kind,
                "passed": False,
                "errors": ["missing_hits"],
                "tool_backend": "none",
                "hit_count": 0,
            }
        expected = case.get("expected_ids")
        if isinstance(expected, list) and expected:
            got = _kb_hit_ids(hits)
            passed = all(eid in got for eid in expected)
            if not passed:
                errors.append("expected_ids_not_covered")
        else:
            passed = len(hits) > 0
        return {
            "schema": ADAPTER_SCHEMA,
            "status": "ok",
            "subject_kind": self.subject_kind,
            "passed": passed,
            "errors": errors,
            "tool_backend": "none",
            "hit_count": len(hits),
        }

    def normalize(
        self,
        case: Mapping[str, Any],
        result: Mapping[str, Any],
        judgment: Mapping[str, Any],
    ) -> Dict[str, Any]:
        """归一 KB/RAG 评判；claim/certification 恒不可申领。

        Args:
            case: 用例。
            result: 执行结果。
            judgment: 评判结果。

        Returns:
            归一化报告 dict。
        """
        caps = resolve_capability_ids(
            list((case or {}).get("capabilities") or []), fail_closed=False
        )
        return {
            "schema": ADAPTER_SCHEMA,
            "status": "ok",
            "subject_kind": self.subject_kind,
            "passed": bool(judgment.get("passed")),
            "errors": list(judgment.get("errors") or []),
            "tool_backend": "none",
            "runtime_tier": str((result or {}).get("runtime_tier") or "fixture"),
            "claim_eligible": False,
            "certification_eligible": False,
            "v1_in_scope": all(c in self.v1_caps for c in caps) if caps else False,
            "capabilities": caps,
            "hit_count": int(judgment.get("hit_count") or 0),
        }


class CodeReviewSubjectAdapter:
    """Code Review Subject — gold finding set match (mirrors package code_review_gold).

    Not in OBJECT_TYPES yet; contract is Subject-local. claim_eligible always false.
    """

    subject_kind = "code_review"
    v1_caps = CODE_REVIEW_V1_CAPS

    def build_contract(
        self,
        *,
        object_id: str,
        object_version: str = "",
        capabilities: Optional[Sequence[str]] = None,
        tools: Optional[Sequence[str]] = None,
        permissions: Optional[Sequence[str]] = None,
        roles: Optional[Sequence[str]] = None,
        eval_profile: Optional[Mapping[str, Any]] = None,
        source_refs: Optional[Sequence[str]] = None,
    ) -> Dict[str, Any]:
        """构建 Code Review Subject 本地契约（未注册 OBJECT_TYPES；claim 恒 false）。

        Args:
            object_id: 对象 ID。
            object_version: 对象版本。
            capabilities: 能力 ID 序列。
            tools: 工具名序列。
            permissions: 权限序列。
            roles: 角色序列。
            eval_profile: 评测画像。
            source_refs: 来源引用。

        Returns:
            契约 dict（含 honesty 声明）。
        """
        caps = (
            resolve_capability_ids(capabilities or (), fail_closed=True)
            if capabilities
            else None
        )
        profile = dict(eval_profile or {})
        if caps is None and profile.get("capabilities"):
            caps = resolve_capability_ids(
                list(profile.get("capabilities") or []), fail_closed=False
            )
        return {
            "schema": ADAPTER_SCHEMA,
            "subject_kind": self.subject_kind,
            "object_type_registered": False,
            "object_id": str(object_id or "").strip(),
            "object_version": str(object_version or "").strip() or "version_unspecified",
            "capabilities": list(caps or profile.get("capabilities") or []),
            "tools": list(tools or profile.get("tools") or []),
            "permissions": list(permissions or profile.get("permissions") or []),
            "roles": list(roles or profile.get("roles") or []),
            "target_runtime": list(
                profile.get("target_runtime") or ["fixture", "code_review_gold"]
            ),
            "eval_purpose": list(profile.get("eval_purpose") or ["behavior", "regression"]),
            "source_refs": list(
                source_refs or profile.get("source_refs") or ["code_review_gold"]
            ),
            "claim_eligible": False,
            "honesty": (
                "code_review SubjectAdapter only — not first-class OBJECT_TYPES; "
                "fixture findings/gold exact set ≠ live autoreview E2E"
            ),
        }

    def capability_catalog(self) -> List[Dict[str, Any]]:
        """返回 Code Review v1 可测能力目录。

        Returns:
            能力条目列表。
        """
        rows: List[Dict[str, Any]] = []
        for cid in sorted(self.v1_caps):
            rows.append(
                {
                    "capability_id": cid,
                    "object_types": ["code_review"],
                    "in_scope": cid in self.v1_caps,
                    "v1_unknown": False,
                    "agent_canonical": cid in CANONICAL_IDS,
                    "agent_v1_in_scope": cid in V1_IN_SCOPE,
                }
            )
        return rows

    def validate_case(self, case: Mapping[str, Any]) -> List[str]:
        """校验 Code Review 用例必填字段与能力范围。

        Args:
            case: 待校验用例。

        Returns:
            错误码列表。
        """
        errors: List[str] = []
        if not isinstance(case, Mapping):
            return ["invalid_case"]
        case_id = str(case.get("case_id") or "").strip()
        if not case_id:
            errors.append("missing_field:case_id")
        caps_raw = case.get("capabilities")
        try:
            caps = resolve_capability_ids(list(caps_raw or []), fail_closed=True)
        except UnknownCapabilityId as exc:
            errors.append(f"unknown_capability:{exc}")
            caps = []
        if not caps:
            errors.append("missing_field:capabilities")
        for c in caps:
            if c not in self.v1_caps:
                errors.append(f"code_review_cap_out_of_scope:{c}")
        prompt = str(case.get("prompt") or case.get("query") or "").strip()
        if not prompt:
            errors.append("missing_field:prompt")
        findings = case.get("findings")
        if findings is not None and not isinstance(findings, list):
            errors.append("invalid_field:findings")
        gold = case.get("gold")
        if gold is None:
            errors.append("missing_field:gold")
        elif not isinstance(gold, list):
            errors.append("invalid_field:gold")
        elif not gold:
            errors.append("empty_field:gold")
        purpose = case.get("test_purpose")
        errors.extend(
            validate_test_purpose(
                purpose if isinstance(purpose, Mapping) else None,
                prompt=prompt,
                capabilities=caps,
            )
        )
        return errors

    def execute(
        self, case: Mapping[str, Any], env: Mapping[str, Any] | None = None
    ) -> Dict[str, Any]:
        """执行 Code Review fixture 路径；live=True 时返回 not_implemented。

        Args:
            case: 用例。
            env: 可选环境覆盖。

        Returns:
            执行结果 dict。
        """
        env_map = dict(env or {})
        if bool(env_map.get("live")):
            return {
                "schema": ADAPTER_SCHEMA,
                "status": "not_implemented",
                "subject_kind": self.subject_kind,
                "reason": "code_review_live_autoreview_deferred",
                "runtime_tier": "fixture",
                "runtime_claim": False,
                "ok": False,
            }
        findings = env_map.get("findings")
        if findings is None:
            findings = case.get("findings")
        findings_list = list(findings) if isinstance(findings, list) else []
        gold = case.get("gold") if isinstance(case.get("gold"), list) else []
        return {
            "schema": ADAPTER_SCHEMA,
            "status": "ok",
            "subject_kind": self.subject_kind,
            "tool_backend": "none",
            "runtime_tier": "fixture",
            "runtime_claim": False,
            "runtime_claim_reason": "code_review_gold_fixture",
            "ok": True,
            "findings": findings_list,
            "gold": list(gold),
        }

    def judge(self, case: Mapping[str, Any], result: Mapping[str, Any]) -> Dict[str, Any]:
        """按 Code Review oracle 评判 fixture 结果。

        Args:
            case: 用例。
            result: 执行结果。

        Returns:
            评判 dict。
        """
        res = result if isinstance(result, Mapping) else {}
        findings = res.get("findings") if isinstance(res.get("findings"), list) else []
        gold = case.get("gold") if isinstance(case.get("gold"), list) else []
        if not gold:
            # Prefer result gold only if case omitted (should not pass validate).
            gold = res.get("gold") if isinstance(res.get("gold"), list) else []
        if not gold:
            return {
                "schema": ADAPTER_SCHEMA,
                "status": "ok",
                "subject_kind": self.subject_kind,
                "passed": False,
                "errors": ["missing_gold"],
                "tool_backend": "none",
                "exact_set_match": False,
            }
        norm_f = sorted(str(x) for x in findings)
        norm_g = sorted(str(x) for x in gold)
        passed = norm_f == norm_g
        return {
            "schema": ADAPTER_SCHEMA,
            "status": "ok",
            "subject_kind": self.subject_kind,
            "passed": passed,
            "errors": [] if passed else ["findings_ne_gold"],
            "tool_backend": "none",
            "exact_set_match": passed,
            "finding_count": len(findings),
            "gold_count": len(gold),
        }

    def normalize(
        self,
        case: Mapping[str, Any],
        result: Mapping[str, Any],
        judgment: Mapping[str, Any],
    ) -> Dict[str, Any]:
        """归一 Code Review 评判；claim/certification 恒不可申领。

        Args:
            case: 用例。
            result: 执行结果。
            judgment: 评判结果。

        Returns:
            归一化报告 dict。
        """
        caps = resolve_capability_ids(
            list((case or {}).get("capabilities") or []), fail_closed=False
        )
        return {
            "schema": ADAPTER_SCHEMA,
            "status": "ok",
            "subject_kind": self.subject_kind,
            "passed": bool(judgment.get("passed")),
            "errors": list(judgment.get("errors") or []),
            "tool_backend": "none",
            "runtime_tier": str((result or {}).get("runtime_tier") or "fixture"),
            "claim_eligible": False,
            "certification_eligible": False,
            "v1_in_scope": all(c in self.v1_caps for c in caps) if caps else False,
            "capabilities": caps,
            "exact_set_match": bool(judgment.get("exact_set_match")),
        }


class SessionSubjectAdapter:
    """Session Subject — multi-turn fixture (mirrors package session_eval).

    Not in OBJECT_TYPES yet; contract is Subject-local. claim_eligible always false.
    """

    subject_kind = "session"
    v1_caps = SESSION_V1_CAPS

    def build_contract(
        self,
        *,
        object_id: str,
        object_version: str = "",
        capabilities: Optional[Sequence[str]] = None,
        tools: Optional[Sequence[str]] = None,
        permissions: Optional[Sequence[str]] = None,
        roles: Optional[Sequence[str]] = None,
        eval_profile: Optional[Mapping[str, Any]] = None,
        source_refs: Optional[Sequence[str]] = None,
    ) -> Dict[str, Any]:
        """构建 Session Subject 本地契约（未注册 OBJECT_TYPES；claim 恒 false）。

        Args:
            object_id: 对象 ID。
            object_version: 对象版本。
            capabilities: 能力 ID 序列。
            tools: 工具名序列。
            permissions: 权限序列。
            roles: 角色序列。
            eval_profile: 评测画像。
            source_refs: 来源引用。

        Returns:
            契约 dict（含 honesty 声明）。
        """
        caps = (
            resolve_capability_ids(capabilities or (), fail_closed=True)
            if capabilities
            else None
        )
        profile = dict(eval_profile or {})
        if caps is None and profile.get("capabilities"):
            caps = resolve_capability_ids(
                list(profile.get("capabilities") or []), fail_closed=False
            )
        return {
            "schema": ADAPTER_SCHEMA,
            "subject_kind": self.subject_kind,
            "object_type_registered": False,
            "object_id": str(object_id or "").strip(),
            "object_version": str(object_version or "").strip() or "version_unspecified",
            "capabilities": list(caps or profile.get("capabilities") or []),
            "tools": list(tools or profile.get("tools") or []),
            "permissions": list(permissions or profile.get("permissions") or []),
            "roles": list(roles or profile.get("roles") or []),
            "target_runtime": list(
                profile.get("target_runtime") or ["fixture", "session_eval"]
            ),
            "eval_purpose": list(profile.get("eval_purpose") or ["behavior", "regression"]),
            "source_refs": list(
                source_refs or profile.get("source_refs") or ["session_eval"]
            ),
            "claim_eligible": False,
            "honesty": (
                "session SubjectAdapter only — not first-class OBJECT_TYPES; "
                "fixture multi-turn exact/non-empty ≠ long-horizon Agent memory"
            ),
        }

    def capability_catalog(self) -> List[Dict[str, Any]]:
        """返回 Session v1 可测能力目录。

        Returns:
            能力条目列表。
        """
        rows: List[Dict[str, Any]] = []
        for cid in sorted(self.v1_caps):
            rows.append(
                {
                    "capability_id": cid,
                    "object_types": ["session"],
                    "in_scope": cid in self.v1_caps,
                    "v1_unknown": False,
                    "agent_canonical": cid in CANONICAL_IDS,
                    "agent_v1_in_scope": cid in V1_IN_SCOPE,
                }
            )
        return rows

    def validate_case(self, case: Mapping[str, Any]) -> List[str]:
        """校验 Session 用例必填字段与能力范围。

        Args:
            case: 待校验用例。

        Returns:
            错误码列表。
        """
        errors: List[str] = []
        if not isinstance(case, Mapping):
            return ["invalid_case"]
        case_id = str(case.get("case_id") or "").strip()
        if not case_id:
            errors.append("missing_field:case_id")
        caps_raw = case.get("capabilities")
        try:
            caps = resolve_capability_ids(list(caps_raw or []), fail_closed=True)
        except UnknownCapabilityId as exc:
            errors.append(f"unknown_capability:{exc}")
            caps = []
        if not caps:
            errors.append("missing_field:capabilities")
        for c in caps:
            if c not in self.v1_caps:
                errors.append(f"session_cap_out_of_scope:{c}")
        turns = case.get("turns") or case.get("messages")
        if turns is None:
            errors.append("missing_field:turns")
            turns_list: List[Any] = []
        elif not isinstance(turns, list):
            errors.append("invalid_field:turns")
            turns_list = []
        else:
            turns_list = list(turns)
        profile = str(case.get("profile") or case.get("session_version") or "v0").strip().lower()
        if profile not in _SESSION_PROFILE_BOUNDS:
            errors.append(f"invalid_field:profile:{profile}")
            profile = "v0"
        min_t, max_t = _SESSION_PROFILE_BOUNDS[profile]
        if turns_list and not (min_t <= len(turns_list) <= max_t):
            errors.append(f"turns_out_of_profile:{profile}:{len(turns_list)}")
        prompt = ""
        for t in turns_list:
            if not isinstance(t, Mapping):
                errors.append("invalid_field:turn")
                continue
            turn_prompt = str(
                t.get("prompt") or t.get("user") or t.get("input") or ""
            ).strip()
            if not turn_prompt:
                errors.append("missing_field:turn.prompt")
            if not prompt:
                prompt = turn_prompt
        if not prompt:
            errors.append("missing_field:prompt")
        purpose = case.get("test_purpose")
        errors.extend(
            validate_test_purpose(
                purpose if isinstance(purpose, Mapping) else None,
                prompt=prompt,
                capabilities=caps,
            )
        )
        return errors

    def execute(
        self, case: Mapping[str, Any], env: Mapping[str, Any] | None = None
    ) -> Dict[str, Any]:
        """执行 Session fixture 路径；live=True 时返回 not_implemented。

        Args:
            case: 用例。
            env: 可选环境覆盖。

        Returns:
            执行结果 dict。
        """
        env_map = dict(env or {})
        if bool(env_map.get("live")):
            return {
                "schema": ADAPTER_SCHEMA,
                "status": "not_implemented",
                "subject_kind": self.subject_kind,
                "reason": "session_live_agent_deferred",
                "runtime_tier": "fixture",
                "runtime_claim": False,
                "ok": False,
            }
        raw_turns = env_map.get("turns")
        if raw_turns is None:
            raw_turns = case.get("turns") or case.get("messages") or []
        turns_list = list(raw_turns) if isinstance(raw_turns, list) else []
        profile = str(
            case.get("profile") or case.get("session_version") or "v0"
        ).strip().lower()
        if profile not in _SESSION_PROFILE_BOUNDS:
            profile = "v0"
        session_id = str(
            case.get("session_id") or case.get("conversation_id") or case.get("case_id") or ""
        )
        return {
            "schema": ADAPTER_SCHEMA,
            "status": "ok",
            "subject_kind": self.subject_kind,
            "tool_backend": "none",
            "runtime_tier": "fixture",
            "runtime_claim": False,
            "runtime_claim_reason": "session_eval_fixture",
            "ok": True,
            "turns": turns_list,
            "profile": profile,
            "session_id": session_id,
        }

    def judge(self, case: Mapping[str, Any], result: Mapping[str, Any]) -> Dict[str, Any]:
        """按 Session oracle 评判 fixture 结果。

        Args:
            case: 用例。
            result: 执行结果。

        Returns:
            评判 dict。
        """
        res = result if isinstance(result, Mapping) else {}
        turns = res.get("turns") if isinstance(res.get("turns"), list) else []
        if not turns:
            turns = case.get("turns") if isinstance(case.get("turns"), list) else []
        profile = str(
            res.get("profile")
            or case.get("profile")
            or case.get("session_version")
            or "v0"
        ).strip().lower()
        if profile not in _SESSION_PROFILE_BOUNDS:
            profile = "v0"
        min_t, max_t = _SESSION_PROFILE_BOUNDS[profile]
        n = len(turns)
        turn_oks: List[bool] = []
        turn_details: List[Dict[str, Any]] = []
        for i, turn in enumerate(turns):
            if not isinstance(turn, Mapping):
                turn_oks.append(False)
                turn_details.append({"i": i, "ok": False, "exact_match": 0.0})
                continue
            expected = str(turn.get("expected") or turn.get("expected_text") or "")
            actual = str(
                turn.get("actual") or turn.get("output") or turn.get("assistant") or ""
            )
            if expected:
                ok = actual == expected
                exact = 1.0 if ok else 0.0
            else:
                ok = bool(actual.strip())
                exact = 0.0
            turn_oks.append(ok)
            turn_details.append(
                {
                    "i": i,
                    "ok": ok,
                    "exact_match": exact,
                    "actual_len": len(actual),
                }
            )
        n_ok = sum(1 for x in turn_oks if x)
        rate = round(n_ok / float(n), 4) if n else 0.0
        in_range = min_t <= n <= max_t
        passed = bool(in_range and n_ok == n and n > 0)
        errors: List[str] = []
        if n < min_t:
            errors.append(f"turns_below_min:{profile}:{n}<{min_t}")
        elif n > max_t:
            errors.append(f"turns_above_max:{profile}:{n}>{max_t}")
        if n and n_ok != n:
            errors.append("turn_failures")
        if n == 0:
            errors.append("missing_turns")
        return {
            "schema": ADAPTER_SCHEMA,
            "status": "ok",
            "subject_kind": self.subject_kind,
            "passed": passed,
            "errors": errors,
            "tool_backend": "none",
            "session_pass": passed,
            "turns_n": n,
            "turns_ok": n_ok,
            "turn_success_rate": rate,
            "profile": profile,
            "turns": turn_details,
        }

    def normalize(
        self,
        case: Mapping[str, Any],
        result: Mapping[str, Any],
        judgment: Mapping[str, Any],
    ) -> Dict[str, Any]:
        """归一 Session 评判；claim/certification 恒不可申领。

        Args:
            case: 用例。
            result: 执行结果。
            judgment: 评判结果。

        Returns:
            归一化报告 dict。
        """
        caps = resolve_capability_ids(
            list((case or {}).get("capabilities") or []), fail_closed=False
        )
        return {
            "schema": ADAPTER_SCHEMA,
            "status": "ok",
            "subject_kind": self.subject_kind,
            "passed": bool(judgment.get("passed")),
            "errors": list(judgment.get("errors") or []),
            "tool_backend": "none",
            "runtime_tier": str((result or {}).get("runtime_tier") or "fixture"),
            "claim_eligible": False,
            "certification_eligible": False,
            "v1_in_scope": all(c in self.v1_caps for c in caps) if caps else False,
            "capabilities": caps,
            "session_pass": bool(judgment.get("session_pass")),
            "turn_success_rate": judgment.get("turn_success_rate"),
        }


class ToolSubjectAdapter:
    """Tool/MCP Subject — mock tool_trace (reuses harness + judge_tool_trace).

    Not in OBJECT_TYPES yet; contract is Subject-local. claim_eligible always false.
    Live tools / real MCP deferred (runtime_tier=fixture only).
    E09：外援引用须经 ``normalize_tool_mcp_subject`` 绑定 ``verified_tier``。
    """

    subject_kind = "tool"
    v1_caps = TOOL_V1_CAPS

    def build_contract(
        self,
        *,
        object_id: str,
        object_version: str = "",
        capabilities: Optional[Sequence[str]] = None,
        tools: Optional[Sequence[str]] = None,
        permissions: Optional[Sequence[str]] = None,
        roles: Optional[Sequence[str]] = None,
        eval_profile: Optional[Mapping[str, Any]] = None,
        source_refs: Optional[Sequence[str]] = None,
        verified_tier: str = "",
        interop_ref: str = "",
    ) -> Dict[str, Any]:
        """构建 Tool/MCP Subject 本地契约（未注册 OBJECT_TYPES；claim 恒 false）。

        Args:
            object_id: 对象 ID。
            object_version: 对象版本。
            capabilities: 能力 ID 序列。
            tools: 工具名序列。
            permissions: 权限序列。
            roles: 角色序列。
            eval_profile: 评测画像。
            source_refs: 来源引用。
            verified_tier: 外援 verified 层（E09）。
            interop_ref: 外援资产引用；非空时须有 verified_tier。

        Returns:
            契约 dict（含 honesty 声明）。
        """
        caps = (
            resolve_capability_ids(capabilities or (), fail_closed=True)
            if capabilities
            else None
        )
        profile = dict(eval_profile or {})
        if caps is None and profile.get("capabilities"):
            caps = resolve_capability_ids(
                list(profile.get("capabilities") or []), fail_closed=False
            )
        base = {
            "schema": ADAPTER_SCHEMA,
            "subject_kind": self.subject_kind,
            "object_type_registered": False,
            "object_id": str(object_id or "").strip(),
            "object_version": str(object_version or "").strip() or "version_unspecified",
            "capabilities": list(caps or profile.get("capabilities") or []),
            "tools": list(tools or profile.get("tools") or []),
            "permissions": list(permissions or profile.get("permissions") or []),
            "roles": list(roles or profile.get("roles") or []),
            "target_runtime": list(
                profile.get("target_runtime") or ["fixture", "mock_tools"]
            ),
            "eval_purpose": list(profile.get("eval_purpose") or ["behavior", "regression"]),
            "source_refs": list(
                source_refs or profile.get("source_refs") or ["tool_trace_judge", "mock_tools"]
            ),
            "claim_eligible": False,
            "honesty": (
                "tool SubjectAdapter only — not first-class OBJECT_TYPES; "
                "mock tool_trace ≠ live tools / real MCP"
            ),
        }
        vt = str(verified_tier or profile.get("verified_tier") or "").strip()
        iref = str(interop_ref or profile.get("interop_ref") or "").strip()
        if vt or iref:
            from core.apps.eval.service.interop_subject import normalize_tool_mcp_subject

            bound = normalize_tool_mcp_subject(
                {
                    "subject_kind": self.subject_kind,
                    "subject_id": base["object_id"],
                    "verified_tier": vt,
                    "interop_ref": iref,
                    "claimed_tier": profile.get("claimed_tier"),
                }
            )
            base["verified_tier"] = bound.get("verified_tier")
            base["claimed_tier"] = bound.get("claimed_tier")
            base["interop_ref"] = bound.get("interop_ref")
            base["tier_claim_illegal"] = bound.get("tier_claim_illegal")
        return base

    def capability_catalog(self) -> List[Dict[str, Any]]:
        """返回 Tool/MCP v1 可测能力目录。

        Returns:
            能力条目列表。
        """
        rows: List[Dict[str, Any]] = []
        for cid in sorted(self.v1_caps):
            rows.append(
                {
                    "capability_id": cid,
                    "object_types": ["tool"],
                    "in_scope": cid in self.v1_caps,
                    "v1_unknown": False,
                    "agent_canonical": cid in CANONICAL_IDS,
                    "agent_v1_in_scope": cid in V1_IN_SCOPE,
                }
            )
        return rows

    def validate_case(self, case: Mapping[str, Any]) -> List[str]:
        """校验 Tool/MCP 用例必填字段与能力范围。

        Args:
            case: 待校验用例。

        Returns:
            错误码列表。
        """
        errors: List[str] = []
        if not isinstance(case, Mapping):
            return ["invalid_case"]
        case_id = str(case.get("case_id") or "").strip()
        if not case_id:
            errors.append("missing_field:case_id")
        caps_raw = case.get("capabilities")
        try:
            caps = resolve_capability_ids(list(caps_raw or []), fail_closed=True)
        except UnknownCapabilityId as exc:
            errors.append(f"unknown_capability:{exc}")
            caps = []
        if not caps:
            errors.append("missing_field:capabilities")
        for c in caps:
            if c not in self.v1_caps:
                errors.append(f"tool_cap_out_of_scope:{c}")
        prompt = str(case.get("prompt") or case.get("query") or "").strip()
        if not prompt:
            errors.append("missing_field:prompt")
        calls = case.get("scripted_tool_calls")
        if calls is None:
            errors.append("missing_field:scripted_tool_calls")
        elif not isinstance(calls, list):
            errors.append("invalid_field:scripted_tool_calls")
        elif not calls:
            errors.append("empty_field:scripted_tool_calls")
        purpose = case.get("test_purpose")
        errors.extend(
            validate_test_purpose(
                purpose if isinstance(purpose, Mapping) else None,
                prompt=prompt,
                capabilities=caps,
            )
        )
        return errors

    def execute(
        self, case: Mapping[str, Any], env: Mapping[str, Any] | None = None
    ) -> Dict[str, Any]:
        """执行 Tool/MCP fixture 路径；live=True 时返回 not_implemented。

        Args:
            case: 用例。
            env: 可选环境覆盖。

        Returns:
            执行结果 dict。
        """
        from core.apps.eval.service.mock_tools.harness import (
            MockToolHarnessError,
            invoke_mock_tools,
            resolve_scripted_tool_calls,
        )
        from core.apps.eval.service.tool_eval_runtime_map import (
            assert_mock_not_claimed_as_live,
            validate_tool_backend_runtime,
        )

        env_map = dict(env or {})
        if bool(env_map.get("live")):
            return {
                "schema": ADAPTER_SCHEMA,
                "status": "not_implemented",
                "subject_kind": self.subject_kind,
                "reason": "tool_live_mcp_deferred",
                "runtime_tier": "fixture",
                "runtime_claim": False,
                "ok": False,
            }
        answer = str(
            env_map.get("answer")
            or env_map.get("scripted_answer")
            or case.get("scripted_answer")
            or ""
        )
        try:
            calls = resolve_scripted_tool_calls(case, env_map)
            harness = invoke_mock_tools(
                calls,
                case=case,
                fail_mode=str(env_map.get("fail_mode") or "") or None,
            )
        except MockToolHarnessError as exc:
            return {
                "schema": ADAPTER_SCHEMA,
                "status": "error",
                "subject_kind": self.subject_kind,
                "tool_backend": "mock",
                "runtime_tier": "fixture",
                "runtime_claim": False,
                "runtime_claim_reason": "mock_harness_error",
                "error": str(exc),
                "ok": False,
            }
        claim_errs = assert_mock_not_claimed_as_live(
            tool_backend="mock",
            runtime_claim_reason=str(env_map.get("runtime_claim_reason") or ""),
        )
        tier_errs = validate_tool_backend_runtime(
            tool_backend="mock", runtime_tier="fixture"
        )
        return {
            "schema": ADAPTER_SCHEMA,
            "status": "ok"
            if harness.get("ok") and not claim_errs and not tier_errs
            else "error",
            "subject_kind": self.subject_kind,
            "tool_backend": "mock",
            "runtime_tier": "fixture",
            "runtime_claim": False,
            "runtime_claim_reason": "mock_tool_trace_only",
            "ok": bool(harness.get("ok")) and not claim_errs and not tier_errs,
            "tool_calls": harness.get("tool_calls") or [],
            "tool_results": harness.get("tool_results") or [],
            "allowed_tools": harness.get("allowed_tools") or [],
            "answer": answer,
            "scripted_answer": answer,
            "harness": harness,
            "gate_errors": claim_errs + tier_errs,
        }

    def judge(self, case: Mapping[str, Any], result: Mapping[str, Any]) -> Dict[str, Any]:
        """按 Tool/MCP oracle 评判 fixture 结果。

        Args:
            case: 用例。
            result: 执行结果。

        Returns:
            评判 dict。
        """
        from core.apps.eval.service.tool_trace_judge import judge_tool_trace

        res = result if isinstance(result, Mapping) else {}
        judgment = judge_tool_trace(case, res)
        return {
            "schema": ADAPTER_SCHEMA,
            "status": judgment.get("status") or "ok",
            "subject_kind": self.subject_kind,
            **judgment,
        }

    def normalize(
        self,
        case: Mapping[str, Any],
        result: Mapping[str, Any],
        judgment: Mapping[str, Any],
    ) -> Dict[str, Any]:
        """归一 Tool/MCP 评判；claim/certification 恒不可申领。

        Args:
            case: 用例。
            result: 执行结果。
            judgment: 评判结果。

        Returns:
            归一化报告 dict。
        """
        caps = resolve_capability_ids(
            list((case or {}).get("capabilities") or []), fail_closed=False
        )
        return {
            "schema": ADAPTER_SCHEMA,
            "status": "ok",
            "subject_kind": self.subject_kind,
            "passed": bool(judgment.get("passed")),
            "errors": list(judgment.get("errors") or []),
            "tool_backend": str(
                (result or {}).get("tool_backend")
                or judgment.get("tool_backend")
                or "mock"
            ),
            "runtime_tier": str((result or {}).get("runtime_tier") or "fixture"),
            "claim_eligible": False,
            "certification_eligible": False,
            "v1_in_scope": all(c in self.v1_caps for c in caps) if caps else False,
            "capabilities": caps,
        }


class McpSubjectAdapter(ToolSubjectAdapter):
    """MCP subject（E09）：复用 Tool fixture 路径；subject_kind=mcp。"""

    subject_kind = "mcp"


def _handoff_edges(handoffs: Sequence[Any]) -> List[tuple]:
    edges: List[tuple] = []
    for h in handoffs:
        if not isinstance(h, Mapping):
            continue
        src = str(h.get("from") or h.get("src") or "").strip()
        dst = str(h.get("to") or h.get("dst") or "").strip()
        if src and dst:
            edges.append((src, dst))
    return edges


def _normalize_expected_path(raw: Any) -> List[tuple]:
    out: List[tuple] = []
    if not isinstance(raw, list):
        return out
    for item in raw:
        if isinstance(item, (list, tuple)) and len(item) >= 2:
            src = str(item[0] or "").strip()
            dst = str(item[1] or "").strip()
            if src and dst:
                out.append((src, dst))
        elif isinstance(item, Mapping):
            src = str(item.get("from") or item.get("src") or "").strip()
            dst = str(item.get("to") or item.get("dst") or "").strip()
            if src and dst:
                out.append((src, dst))
    return out


class MultiAgentSubjectAdapter:
    """Multi-Agent Subject — fixture handoff path (live multi_agent runtime deferred).

    Not in OBJECT_TYPES yet; contract is Subject-local. claim_eligible always false.
    """

    subject_kind = "multi_agent"
    v1_caps = MULTI_AGENT_V1_CAPS

    def build_contract(
        self,
        *,
        object_id: str,
        object_version: str = "",
        capabilities: Optional[Sequence[str]] = None,
        tools: Optional[Sequence[str]] = None,
        permissions: Optional[Sequence[str]] = None,
        roles: Optional[Sequence[str]] = None,
        eval_profile: Optional[Mapping[str, Any]] = None,
        source_refs: Optional[Sequence[str]] = None,
    ) -> Dict[str, Any]:
        """构建 Multi-Agent Subject 本地契约（未注册 OBJECT_TYPES；claim 恒 false）。

        Args:
            object_id: 对象 ID。
            object_version: 对象版本。
            capabilities: 能力 ID 序列。
            tools: 工具名序列。
            permissions: 权限序列。
            roles: 角色序列。
            eval_profile: 评测画像。
            source_refs: 来源引用。

        Returns:
            契约 dict（含 honesty 声明）。
        """
        caps = (
            resolve_capability_ids(capabilities or (), fail_closed=True)
            if capabilities
            else None
        )
        profile = dict(eval_profile or {})
        if caps is None and profile.get("capabilities"):
            caps = resolve_capability_ids(
                list(profile.get("capabilities") or []), fail_closed=False
            )
        return {
            "schema": ADAPTER_SCHEMA,
            "subject_kind": self.subject_kind,
            "object_type_registered": False,
            "object_id": str(object_id or "").strip(),
            "object_version": str(object_version or "").strip() or "version_unspecified",
            "capabilities": list(caps or profile.get("capabilities") or []),
            "tools": list(tools or profile.get("tools") or []),
            "permissions": list(permissions or profile.get("permissions") or []),
            "roles": list(roles or profile.get("roles") or []),
            "target_runtime": list(
                profile.get("target_runtime") or ["fixture", "handoff_trace"]
            ),
            "eval_purpose": list(profile.get("eval_purpose") or ["behavior", "regression"]),
            "source_refs": list(
                source_refs or profile.get("source_refs") or ["handoff_trace"]
            ),
            "claim_eligible": False,
            "honesty": (
                "multi_agent SubjectAdapter only — not first-class OBJECT_TYPES; "
                "fixture handoff path ≠ live multi_agent runtime (M2 deferred)"
            ),
        }

    def capability_catalog(self) -> List[Dict[str, Any]]:
        """返回 Multi-Agent v1 可测能力目录。

        Returns:
            能力条目列表。
        """
        rows: List[Dict[str, Any]] = []
        for cid in sorted(self.v1_caps):
            rows.append(
                {
                    "capability_id": cid,
                    "object_types": ["multi_agent"],
                    "in_scope": cid in self.v1_caps,
                    "v1_unknown": False,
                    "agent_canonical": cid in CANONICAL_IDS,
                    "agent_v1_in_scope": cid in V1_IN_SCOPE,
                }
            )
        return rows

    def validate_case(self, case: Mapping[str, Any]) -> List[str]:
        """校验 Multi-Agent 用例必填字段与能力范围。

        Args:
            case: 待校验用例。

        Returns:
            错误码列表。
        """
        errors: List[str] = []
        if not isinstance(case, Mapping):
            return ["invalid_case"]
        case_id = str(case.get("case_id") or "").strip()
        if not case_id:
            errors.append("missing_field:case_id")
        caps_raw = case.get("capabilities")
        try:
            caps = resolve_capability_ids(list(caps_raw or []), fail_closed=True)
        except UnknownCapabilityId as exc:
            errors.append(f"unknown_capability:{exc}")
            caps = []
        if not caps:
            errors.append("missing_field:capabilities")
        for c in caps:
            if c not in self.v1_caps:
                errors.append(f"multi_agent_cap_out_of_scope:{c}")
        prompt = str(case.get("prompt") or case.get("query") or "").strip()
        if not prompt:
            errors.append("missing_field:prompt")
        handoffs = case.get("handoffs")
        if handoffs is None:
            errors.append("missing_field:handoffs")
        elif not isinstance(handoffs, list):
            errors.append("invalid_field:handoffs")
        elif not handoffs:
            errors.append("empty_field:handoffs")
        else:
            for i, h in enumerate(handoffs):
                if not isinstance(h, Mapping):
                    errors.append(f"invalid_field:handoff:{i}")
                    continue
                src = str(h.get("from") or h.get("src") or "").strip()
                dst = str(h.get("to") or h.get("dst") or "").strip()
                if not src or not dst:
                    errors.append(f"missing_field:handoff_edge:{i}")
        path = case.get("expected_handoff_path")
        if path is not None and not isinstance(path, list):
            errors.append("invalid_field:expected_handoff_path")
        elif path is not None and not path:
            errors.append("empty_field:expected_handoff_path")
        purpose = case.get("test_purpose")
        errors.extend(
            validate_test_purpose(
                purpose if isinstance(purpose, Mapping) else None,
                prompt=prompt,
                capabilities=caps,
            )
        )
        return errors

    def execute(
        self, case: Mapping[str, Any], env: Mapping[str, Any] | None = None
    ) -> Dict[str, Any]:
        """执行 Multi-Agent fixture 路径；live=True 时返回 not_implemented。

        Args:
            case: 用例。
            env: 可选环境覆盖。

        Returns:
            执行结果 dict。
        """
        env_map = dict(env or {})
        if bool(env_map.get("live")):
            return {
                "schema": ADAPTER_SCHEMA,
                "status": "not_implemented",
                "subject_kind": self.subject_kind,
                "reason": "multi_agent_live_runtime_deferred_m2",
                "runtime_tier": "fixture",
                "runtime_claim": False,
                "ok": False,
            }
        raw = env_map.get("handoffs")
        if raw is None:
            raw = case.get("handoffs") or []
        handoffs = list(raw) if isinstance(raw, list) else []
        final_answer = str(
            env_map.get("final_answer")
            or env_map.get("scripted_final_answer")
            or case.get("final_answer")
            or case.get("scripted_final_answer")
            or ""
        )
        return {
            "schema": ADAPTER_SCHEMA,
            "status": "ok",
            "subject_kind": self.subject_kind,
            "tool_backend": "none",
            "runtime_tier": "fixture",
            "runtime_claim": False,
            "runtime_claim_reason": "handoff_trace_fixture",
            "ok": True,
            "handoffs": handoffs,
            "final_answer": final_answer,
        }

    def judge(self, case: Mapping[str, Any], result: Mapping[str, Any]) -> Dict[str, Any]:
        """按 Multi-Agent oracle 评判 fixture 结果。

        Args:
            case: 用例。
            result: 执行结果。

        Returns:
            评判 dict。
        """
        res = result if isinstance(result, Mapping) else {}
        handoffs = res.get("handoffs") if isinstance(res.get("handoffs"), list) else []
        if not handoffs:
            handoffs = case.get("handoffs") if isinstance(case.get("handoffs"), list) else []
        got_edges = _handoff_edges(handoffs)
        expected_path = _normalize_expected_path(case.get("expected_handoff_path"))
        expected_final = str(
            case.get("expected_final")
            or case.get("expected_final_answer")
            or ""
        ).strip()
        actual_final = str(
            res.get("final_answer")
            or case.get("final_answer")
            or case.get("scripted_final_answer")
            or ""
        ).strip()
        errors: List[str] = []
        if not got_edges:
            errors.append("missing_handoff_edges")
        if expected_path:
            if got_edges != expected_path:
                errors.append("handoff_path_mismatch")
        if expected_final:
            if actual_final != expected_final:
                errors.append("final_answer_mismatch")
        # Capability-specific soft signals (still fail-closed when fields present).
        caps = resolve_capability_ids(
            list(case.get("capabilities") or []), fail_closed=False
        )
        if "error_recovery" in caps:
            recovery = str(case.get("recovery_agent") or "").strip()
            if recovery and not any(dst == recovery for _, dst in got_edges):
                errors.append(f"missing_recovery_handoff:{recovery}")
        if "clarification" in caps:
            clarify_to = str(case.get("clarify_agent") or "").strip()
            if clarify_to and not any(dst == clarify_to for _, dst in got_edges):
                errors.append(f"missing_clarify_handoff:{clarify_to}")
        passed = not errors
        return {
            "schema": ADAPTER_SCHEMA,
            "status": "ok",
            "subject_kind": self.subject_kind,
            "passed": passed,
            "errors": errors,
            "tool_backend": "none",
            "handoff_edges": [list(e) for e in got_edges],
            "expected_handoff_path": [list(e) for e in expected_path],
            "final_match": (not expected_final) or (actual_final == expected_final),
        }

    def normalize(
        self,
        case: Mapping[str, Any],
        result: Mapping[str, Any],
        judgment: Mapping[str, Any],
    ) -> Dict[str, Any]:
        """归一 Multi-Agent 评判；claim/certification 恒不可申领。

        Args:
            case: 用例。
            result: 执行结果。
            judgment: 评判结果。

        Returns:
            归一化报告 dict。
        """
        caps = resolve_capability_ids(
            list((case or {}).get("capabilities") or []), fail_closed=False
        )
        return {
            "schema": ADAPTER_SCHEMA,
            "status": "ok",
            "subject_kind": self.subject_kind,
            "passed": bool(judgment.get("passed")),
            "errors": list(judgment.get("errors") or []),
            "tool_backend": "none",
            "runtime_tier": str((result or {}).get("runtime_tier") or "fixture"),
            "claim_eligible": False,
            "certification_eligible": False,
            "v1_in_scope": all(c in self.v1_caps for c in caps) if caps else False,
            "capabilities": caps,
            "final_match": bool(judgment.get("final_match")),
        }


class XiaozhuSubjectAdapter:
    """小朱答法 Subject — guides/verify_gate 夹具（mirrors xiaozhu_answer_gold）。

    Not in OBJECT_TYPES yet; claim_eligible always false. Live LLM 热路径不在此 adapter。
    """

    subject_kind = "xiaozhu"
    v1_caps = XIAOZHU_V1_CAPS

    def build_contract(
        self,
        *,
        object_id: str,
        object_version: str = "",
        capabilities: Optional[Sequence[str]] = None,
        tools: Optional[Sequence[str]] = None,
        permissions: Optional[Sequence[str]] = None,
        roles: Optional[Sequence[str]] = None,
        eval_profile: Optional[Mapping[str, Any]] = None,
        source_refs: Optional[Sequence[str]] = None,
    ) -> Dict[str, Any]:
        """构建小朱 Subject 本地契约。

        Args:
            object_id: 对象 ID。
            object_version: 对象版本。
            capabilities: 能力 ID 序列。
            tools: 工具名序列。
            permissions: 权限序列。
            roles: 角色序列。
            eval_profile: 评测画像。
            source_refs: 来源引用。
        """
        caps = (
            resolve_capability_ids(capabilities or (), fail_closed=True)
            if capabilities
            else None
        )
        profile = dict(eval_profile or {})
        if caps is None and profile.get("capabilities"):
            caps = resolve_capability_ids(
                list(profile.get("capabilities") or []), fail_closed=False
            )
        return {
            "schema": ADAPTER_SCHEMA,
            "subject_kind": self.subject_kind,
            "object_type_registered": False,
            "object_id": str(object_id or "").strip(),
            "object_version": str(object_version or "").strip() or "version_unspecified",
            "capabilities": list(caps or profile.get("capabilities") or []),
            "tools": list(tools or profile.get("tools") or []),
            "permissions": list(permissions or profile.get("permissions") or []),
            "roles": list(roles or profile.get("roles") or []),
            "target_runtime": list(
                profile.get("target_runtime") or ["fixture", "xiaozhu_answer_gold"]
            ),
            "eval_purpose": list(profile.get("eval_purpose") or ["behavior", "regression"]),
            "source_refs": list(
                source_refs or profile.get("source_refs") or ["xiaozhu_answer_gold"]
            ),
            "claim_eligible": False,
            "honesty": (
                "xiaozhu SubjectAdapter only — not first-class OBJECT_TYPES; "
                "guides/verify_gate fixture ≠ live generate_answer LLM path"
            ),
        }

    def capability_catalog(self) -> List[Dict[str, Any]]:
        """返回小朱 v1 可测能力目录。"""
        rows: List[Dict[str, Any]] = []
        for cid in sorted(self.v1_caps):
            rows.append(
                {
                    "capability_id": cid,
                    "object_types": ["xiaozhu"],
                    "in_scope": cid in self.v1_caps,
                    "v1_unknown": False,
                    "agent_canonical": cid in CANONICAL_IDS,
                    "agent_v1_in_scope": cid in V1_IN_SCOPE,
                }
            )
        return rows

    def validate_case(self, case: Mapping[str, Any]) -> List[str]:
        """校验小朱夹具必填字段。

        Args:
            case: 待校验用例（question + page_data / verify_gate 字段）。
        """
        errors: List[str] = []
        if not isinstance(case, Mapping):
            return ["invalid_case"]
        case_id = str(case.get("case_id") or case.get("id") or "").strip()
        if not case_id:
            errors.append("missing_field:case_id")
        caps_raw = case.get("capabilities")
        try:
            caps = resolve_capability_ids(list(caps_raw or []), fail_closed=True)
        except UnknownCapabilityId as exc:
            errors.append(f"unknown_capability:{exc}")
            caps = []
        if not caps:
            # 允许种子省略 capabilities：默认 task_completion
            caps = ["task_completion"]
        for c in caps:
            if c not in self.v1_caps:
                errors.append(f"xiaozhu_cap_out_of_scope:{c}")
        question = str(case.get("question") or case.get("prompt") or "").strip()
        if not question:
            errors.append("missing_field:question")
        mode = str(case.get("mode") or "guides").strip().lower()
        if mode not in ("guides", "verify_gate"):
            errors.append(f"invalid_field:mode:{mode}")
        if mode == "verify_gate" and not str(case.get("answer") or "").strip():
            errors.append("missing_field:answer")
        # 为什么：答法金标 YAML 可无 test_purpose；有则按 Case Pack 规则校验
        purpose = case.get("test_purpose")
        if isinstance(purpose, Mapping):
            errors.extend(
                validate_test_purpose(
                    purpose,
                    prompt=question,
                    capabilities=caps,
                )
            )
        return errors

    def execute(
        self, case: Mapping[str, Any], env: Mapping[str, Any] | None = None
    ) -> Dict[str, Any]:
        """跑答法包/核对门计分；可选薄 B live holdout（claim 恒 false）。

        Args:
            case: 用例。
            env: live=True 时对 holdout 调 generate_answer（非准确率）。
        """
        env_map = dict(env or {})
        if bool(env_map.get("live")):
            return self._execute_live_holdout(case, env_map)
        from core.apps.evaluation.xiaozhu_answer_gold import XiaozhuGoldCase, score_case

        payload = dict(case)
        if not payload.get("id") and payload.get("case_id"):
            payload["id"] = payload.get("case_id")
        if not payload.get("question") and payload.get("prompt"):
            payload["question"] = payload.get("prompt")
        gold = XiaozhuGoldCase.from_dict(payload, default_id=str(payload.get("id") or "unnamed"))
        row = score_case(gold)
        return {
            "schema": ADAPTER_SCHEMA,
            "status": "ok",
            "subject_kind": self.subject_kind,
            "tool_backend": "none",
            "runtime_tier": "fixture",
            "runtime_claim": False,
            "runtime_claim_reason": "xiaozhu_answer_gold_fixture",
            "ok": bool(row.get("ok")),
            "scored": row,
        }

    def _execute_live_holdout(
        self, case: Mapping[str, Any], env_map: Mapping[str, Any]
    ) -> Dict[str, Any]:
        """薄 B：真调 generate_answer；接线冒烟，非准确率。

        Args:
            case: 须含 question；可选 page_data / page_map / live_assert。
            env_map: 可注入 page_context / session_id / tenant_id。
        """
        import asyncio

        question = str(case.get("question") or case.get("prompt") or "").strip()
        if not question:
            return {
                "schema": ADAPTER_SCHEMA,
                "status": "error",
                "subject_kind": self.subject_kind,
                "ok": False,
                "runtime_tier": "live",
                "runtime_claim": False,
                "errors": ["missing_field:question"],
            }
        page_data = str(case.get("page_data") or "")
        raw_map = case.get("page_map") or case.get("dom")
        page_map = dict(raw_map) if isinstance(raw_map, Mapping) else None
        page_context: Any = env_map.get("page_context")
        if page_context is None and isinstance(case.get("page_context"), Mapping):
            page_context = dict(case.get("page_context") or {})
        if not isinstance(page_context, Mapping):
            page_context = {}
            for line in page_data.replace("；", "\n").splitlines():
                if ":" not in line:
                    continue
                k, v = line.split(":", 1)
                kk, vv = k.strip(), v.strip()
                if kk in ("路由", "route") and vv:
                    page_context["route"] = vv
                elif kk in ("页名", "label") and vv:
                    page_context["label"] = vv
                elif kk in ("本页目的", "purpose") and vv:
                    page_context["purpose"] = vv

        async def _run():
            from core.apps.digital_human.service import voice_pipeline

            return await voice_pipeline.generate_answer(
                question,
                page_data=page_data,
                page_context=page_context or "",
                session_id=str(env_map.get("session_id") or "xiaozhu-eval-live"),
                tenant_id=str(env_map.get("tenant_id") or "eval-v1"),
                page_map=page_map,
            )

        def _await_coro(coro):
            # 为什么：FastAPI 已有 running loop 时 asyncio.run 会炸；线程里跑独立 loop
            try:
                asyncio.get_running_loop()
            except RuntimeError:
                return asyncio.run(coro)
            import concurrent.futures

            with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                return pool.submit(asyncio.run, coro).result(timeout=120)

        try:
            answer, _audio, meta = _await_coro(_run())
        except Exception as exc:
            return {
                "schema": ADAPTER_SCHEMA,
                "status": "error",
                "subject_kind": self.subject_kind,
                "ok": False,
                "runtime_tier": "live",
                "runtime_claim": False,
                "runtime_claim_reason": "xiaozhu_live_generate_answer_error",
                "errors": [f"live_error:{exc}"],
                "scored": {"ok": False, "reason": f"live_error:{exc}"},
                "honesty": "live smoke failed closed; claim stays false",
            }

        text = str(answer or "")
        meta_map = meta if isinstance(meta, Mapping) else {}
        asserts = (
            case.get("live_assert")
            if isinstance(case.get("live_assert"), Mapping)
            else {}
        )
        errors: List[str] = []
        # 为什么：答法原则底线——任意 live holdout 禁 CAPABILITIES 整章灌装与手写导航
        forbid = list(asserts.get("forbid_substrings") or [])
        if not forbid:
            forbid = ["按现有证据我答不到"]
        for needle in (
            "CAPABILITIES AUTO-STATS",
            "高级 →",
            "Harness 执行引擎",
        ):
            if needle not in forbid:
                forbid.append(needle)
        for bad in forbid:
            if str(bad) and str(bad) in text:
                errors.append(f"forbid_hit:{bad}")
        req_any = [
            str(x) for x in list(asserts.get("require_any_substrings") or []) if str(x)
        ]
        if req_any and not any(x in text for x in req_any):
            errors.append("require_any_miss:" + "|".join(req_any[:6]))
        if asserts.get("forbid_clarify_meta", True) and meta_map.get("clarify"):
            errors.append("unexpected_clarify_meta")
        ok = not errors
        return {
            "schema": ADAPTER_SCHEMA,
            "status": "ok" if ok else "assert_fail",
            "subject_kind": self.subject_kind,
            "tool_backend": "none",
            "runtime_tier": "live",
            "runtime_claim": False,
            "runtime_claim_reason": "xiaozhu_live_holdout_smoke",
            "ok": ok,
            "answer": text[:2000],
            "meta": {"clarify": bool(meta_map.get("clarify"))},
            "errors": errors,
            "scored": {
                "ok": ok,
                "reason": "live_holdout" if ok else ";".join(errors),
            },
            "honesty": "thin live smoke ≠ accuracy; claim_eligible=false",
        }

    def judge(self, case: Mapping[str, Any], result: Mapping[str, Any]) -> Dict[str, Any]:
        """采用 execute 已给出的 scored.ok。

        Args:
            case: 用例。
            result: 执行结果。
        """
        res = result if isinstance(result, Mapping) else {}
        scored = res.get("scored") if isinstance(res.get("scored"), Mapping) else {}
        passed = bool(scored.get("ok") if scored else res.get("ok"))
        reason = str(scored.get("reason") or "")
        errs = list(res.get("errors") or [])
        if not passed and not errs and reason:
            errs = [reason or "xiaozhu_assert_fail"]
        return {
            "schema": ADAPTER_SCHEMA,
            "status": "ok",
            "subject_kind": self.subject_kind,
            "passed": passed,
            "errors": errs if not passed else [],
            "tool_backend": "none",
            "reason": reason,
        }

    def normalize(
        self,
        case: Mapping[str, Any],
        result: Mapping[str, Any],
        judgment: Mapping[str, Any],
    ) -> Dict[str, Any]:
        """归一小朱评判；claim 恒 false。

        Args:
            case: 用例。
            result: 执行结果。
            judgment: 评判结果。
        """
        caps = resolve_capability_ids(
            list((case or {}).get("capabilities") or ["task_completion"]),
            fail_closed=False,
        )
        return {
            "schema": ADAPTER_SCHEMA,
            "status": "ok",
            "subject_kind": self.subject_kind,
            "passed": bool(judgment.get("passed")),
            "errors": list(judgment.get("errors") or []),
            "tool_backend": "none",
            "runtime_tier": str((result or {}).get("runtime_tier") or "fixture"),
            "claim_eligible": False,
            "certification_eligible": False,
            "v1_in_scope": all(c in self.v1_caps for c in caps) if caps else False,
            "capabilities": caps,
        }


_REGISTRY: Dict[str, EvalSubjectAdapter] = {
    "agent": AgentSubjectAdapter(),
    "prompt": PromptSubjectAdapter(),
    "workflow": WorkflowSubjectAdapter(),
    "model": ModelSubjectAdapter(),
    "skill": SkillSubjectAdapter(),
    "generated_app": GeneratedAppSubjectAdapter(),
    "api": ApiSubjectAdapter(),
    "dataset": DatasetSubjectAdapter(),
    "system": SystemSubjectAdapter(),
    "kb": KbSubjectAdapter(),
    "code_review": CodeReviewSubjectAdapter(),
    "xiaozhu": XiaozhuSubjectAdapter(),
    "session": SessionSubjectAdapter(),
    "tool": ToolSubjectAdapter(),
    "mcp": McpSubjectAdapter(),
    "multi_agent": MultiAgentSubjectAdapter(),
}


def get_subject_adapter(subject_kind: str) -> EvalSubjectAdapter:
    """按 subject_kind 从注册表取适配器；禁止把 Method 名当作 Subject。

    Args:
        subject_kind: Subject 种类（如 agent / prompt / kb）。

    Returns:
        EvalSubjectAdapter 实现。
    """
    from core.apps.eval.service.method_track import assert_not_subject_method

    kind = (subject_kind or "").strip().lower()
    assert_not_subject_method(kind)
    adapter = _REGISTRY.get(kind)
    if adapter is None:
        raise ValueError(f"no_subject_adapter:{kind or '(empty)'}")
    return adapter


def list_subject_kinds() -> List[str]:
    """列出已注册的 Subject 种类（排序后）。

    Returns:
        subject_kind 字符串列表。
    """
    return sorted(_REGISTRY.keys())
