"""PipelineQualityMixin — ontology / quality signal / session notes（Phase 2）。

自 pipeline_engine 迁出：artifact→ontology、stage quality signal、assess、
session notes、stage reward。纯结构搬迁，语义不变。
"""
from __future__ import annotations

import json
import logging
import os
from typing import Any, Dict, List, Optional
# 为什么：harness→apps 禁止直导；经 CoreFacade（NORM-LAYER / F2）
from core.api.core_facade import RepositoryMap

from core.harness.execution.phase import PipelinePhase
from core.schemas_builder import PipelineStageConfig

logger = logging.getLogger("pipeline_engine")


class PipelineQualityMixin:
    """PipelineEngine 的质量 / ontology / session-notes mixin。"""

    async def _register_artifact_to_ontology(
        self, stage: PipelineStageConfig, state: Dict[str, Any]
    ) -> None:
        u"""Auto-register pipeline stage output as an ontology entity via OntologyAction.

        Only fires when stage.ontology_class is non-empty and stage finished without error.
        """
        artifact = state.get(stage.output_artifact)
        if artifact is None:
            return

        try:
            from core.harness.knowledge.knowledge_action import (
                AI, OntologyAction, ActionVerb, EntityLifecycleState,
                execute_action, new_action_id,
            )
            from core.harness.knowledge.knowledge_ontology import get_ontology, _safe_uri

            onto = get_ontology()

            if isinstance(artifact, dict):
                body = artifact.get("raw_output", json.dumps(artifact, ensure_ascii=False)[:50000])
                summary = artifact.get("summary", str(artifact.get("raw_output", ""))[:200])
            else:
                body = str(artifact)[:50000]
                summary = str(artifact)[:200]

            title = f"[{stage.agent_id}] {stage.id}"
            entity_uri = f"{AI}{_safe_uri(title)}_{new_action_id()[:8]}"

            category_map = {
                "ConceptPage": "entities",
                "TopicPage": "topics",
                "SourcePage": "entities",
                "KnowledgeAtom": "atoms",
            }
            category = category_map.get(stage.ontology_class, "entities")

            source_articles = []
            related = []
            for rel in (getattr(stage, 'ontology_relations', None) or []):
                if not isinstance(rel, dict):
                    continue
                if rel.get("target_kb_doc"):
                    source_articles.append(rel["target_kb_doc"])
                if rel.get("target_artifact") and state.get(rel["target_artifact"]):
                    target_title = state.get(rel["target_artifact"], {}).get("title", rel["target_artifact"])
                    if isinstance(target_title, str) and target_title.strip():
                        related.append(target_title)

            verb = ActionVerb.CREATE
            verb_str = getattr(stage, 'ontology_action_verb', '')
            if verb_str in {v.value for v in ActionVerb}:
                verb = ActionVerb(verb_str)

            target_state = getattr(stage, 'ontology_target_state', EntityLifecycleState.PROPOSED.value)
            if target_state not in {s.value for s in EntityLifecycleState}:
                target_state = EntityLifecycleState.PROPOSED.value

            action = OntologyAction(
                action_id=new_action_id(),
                verb=verb,
                target_entity_uri=entity_uri,
                actor=stage.agent_id,
                payload={
                    "title": title,
                    "body": body,
                    "summary": summary,
                    "category": category,
                    "lifecycle_state": target_state,
                    "source_articles": source_articles,
                    "related": related,
                    "tags": [stage.agent_id, f"pipeline:{state.get('session_id', '')[:8]}"],
                    "_generated_by": {
                        "pipeline_stage": stage.id,
                        "agent_id": stage.agent_id,
                        "session_id": str(state.get("session_id", "")),
                    },
                },
                trace_id=state.get("_trace_id", ""),
                pipeline_stage_id=stage.id,
                session_id=str(state.get("session_id", "")),
                preconditions=list(getattr(stage, 'ontology_preconditions', []) or []),
                postconditions=[f"entity {entity_uri} must pass schema validation"],
                required_scopes=["kb:write"],
            )

            result = execute_action(action, onto, collection_id=DomainRouter.default_collection())

            if result.success:
                logging.getLogger("pipeline_engine").info(
                    "Ontology register OK: %s %s (%d triples, state=%s)",
                    verb.value, entity_uri.replace(AI, ""), result.triples_added, target_state,
                )
                state.setdefault("_ontology_entities_produced", []).append(entity_uri)
            else:
                logging.getLogger("pipeline_engine").warning(
                    "Ontology register FAIL: %s — %s", entity_uri, result.error,
                )

        except Exception as e:
            logging.getLogger("pipeline_engine").warning(
                "Ontology registration failed for stage %s: %s", stage.id, str(e)[:200],
            )

    async def _record_quality_signal_for_stage(
        self, stage: PipelineStageConfig, state: Dict[str, Any]
    ) -> None:
        u"""Record a quality signal from pipeline stage output back to ontology.

        Captures quality assessment signals from the pipeline stage and stores
        them for the ontology health tracking system.
        """
        artifact = state.get(stage.output_artifact)
        if artifact is None:
            return

        try:
            from core.harness.knowledge.knowledge_action import AI as _AI
            from core.harness.knowledge.knowledge_ontology import _safe_uri
            # 为什么：harness→apps 禁止直导；经 CoreFacade（NORM-LAYER / F2）
            from core.api.core_facade import record_quality_signal

            # Determine entity URI from stage config + session
            title = f"[{stage.agent_id}] {stage.id}"
            entity_uri = f"{_AI}{_safe_uri(title)}"

            # Build quality assessment from stage output + behavior verification
            quality = "good"
            issues: List[str] = []

            if state.get("error"):
                quality = "failed"
                issues.append(str(state.get("error", ""))[:200])

            bv = state.get(f"_behavior_verify_{stage.id}")
            if isinstance(bv, dict) and not bv.get("verified", True):
                quality = "adequate"
                issues.append("behavior_verification_failed")

            quick_checks = state.get("_quick_check_issues", [])
            if quick_checks:
                quality = "adequate" if quality == "good" else quality
                issues.extend([str(q)[:100] for q in quick_checks[:3]])

            reflection = state.get(f"_reflection_{stage.id}")
            if isinstance(reflection, dict):
                verdict = reflection.get("verdict", "")
                if verdict in ("poor", "failed"):
                    quality = "poor"
                elif verdict in ("needs_improvement",):
                    quality = "adequate"

            signal_value = {
                "quality": quality,
                "issues": issues[:5],
                "stage_id": stage.id,
                "agent_id": stage.agent_id,
                "artifact_size": len(str(artifact)) if artifact else 0,
            }
            if isinstance(reflection, dict):
                _hr = reflection.get("harness_recursion")
                if isinstance(_hr, dict):
                    _composed = _hr.get("composed") if isinstance(_hr.get("composed"), dict) else {}
                    _lib = _hr.get("library") if isinstance(_hr.get("library"), dict) else {}
                    signal_value["harness_recursion"] = {
                        "decision": _composed.get("decision"),
                        "written": _lib.get("written"),
                        "reason": _lib.get("reason"),
                        "components": len(_composed.get("components") or []),
                    }

            record_quality_signal(
                entity_uri=entity_uri,
                signal_type="pipeline_reflection",
                signal_value=signal_value,
                source=f"pipeline:{stage.id}",
                severity="error" if quality == "failed" else ("warning" if quality == "poor" else "info"),
            )

        except Exception as e:
            logging.getLogger("pipeline_engine").debug(
                "Quality signal recording skipped for stage %s: %s", stage.id, str(e)[:100],
            )

    async def _assess_stage_output(
        self, stage: PipelineStageConfig, state: Dict[str, Any]
    ) -> None:
        u"""Run independent assessment (AssessAgent) + replay for algorithm stages.

        Key design difference from old _verify_stage_output:
          - AssessAgent is read-only — it NEVER modifies state or attempts fixes
          - On FAIL → escalates to HITL (paused), not auto-retry
          - Assessment report is stored in state for audit
        """
        artifact = state.get(stage.output_artifact)
        if artifact is None:
            return

        try:
            from core.harness.execution.assess_agent import AssessAgent
            from core.harness.execution.verification import (
                record_replay_snapshot, verify_replay,
            )

            rubric_path = getattr(stage, 'rubric_path', '') or ''
            rubric = list(getattr(stage, 'expected_outcomes', None) or [])

            # Load external rubric file if provided
            if rubric_path:
                try:
                    rubric = _load_rubric_file(rubric_path)  # noqa: F821
                except Exception as e:
                    logging.warning(str(e), exc_info=True)

            # Algorithm replay snapshot (existing logic)
            node_type = getattr(stage, 'node_type', '') or ''
            if node_type == 'algorithm':
                input_hash = state.get(f"_input_hash_{stage.id}", "")
                if not input_hash:
                    import hashlib
                    input_hash = hashlib.sha256(str(artifact)[:500].encode()).hexdigest()[:16]
                algo_result = None
                if isinstance(artifact, str):
                    try:
                        import json as _json
                        algo_result = _json.loads(artifact)
                    except Exception as e:
                        logging.warning(str(e), exc_info=True)
                record_replay_snapshot(
                    str(state.get("session_id", "")),
                    stage.id, input_hash, str(artifact)[:2000],
                    algorithm_result=algo_result,
                )

            # Independent assessment (AssessAgent)
            if rubric:
                agent = AssessAgent()
                report = await agent.assess(
                    rubric=rubric, artifact=artifact, stage_id=stage.id,
                )
                state[f"_assess_{stage.id}"] = report.to_dict()

                if report.overall == "FAIL":
                    state["_stage_assess_failed"] = True
                    # Escalate to HITL — agent must not auto-fix
                    state["phase"] = PipelinePhase.PAUSED
                    state["_hitl_phase_name"] = f"assess_failed:{stage.id}"
                    state["error"] = (
                        f"AssessAgent FAIL: {report.failed_count}/{report.passed_count + report.failed_count} "
                        f"criteria failed. Requires human review."
                    )
                    logger.warning(
                        "AssessAgent FAIL for %s: %s", stage.id, report.summary,
                    )

        except Exception as e:
            logging.getLogger("pipeline_engine").debug(
                "Assessment skipped for stage %s: %s", stage.id, str(e)[:100],
            )

    @staticmethod
    def _build_repo_map_text(output_dir: str) -> str:
        """Build a compact repository structure summary for prompt injection."""
        try:
            rmap = RepositoryMap()
            result = rmap.scan(output_dir)
            return rmap.to_prompt(result, max_tokens=500)
        except Exception:
            return ""

    @staticmethod
    def _git_rollback_to_last_good(state: Dict[str, Any]) -> None:
        """Rollback git working tree to last deploy-* tag on test failure."""
        if os.getenv("AIPLAT_GIT_ENABLED", "false").lower() not in ("true", "1", "yes", "y"):
            return
        import subprocess as _sp
        output_dir = state.get("output_dir", "")
        if not output_dir or not os.path.isdir(output_dir):
            return
        try:
            r = _sp.run(["git", "-C", output_dir, "tag", "-l", "deploy-*"],
                       capture_output=True, text=True, check=False)
            tags = sorted([t.strip() for t in r.stdout.splitlines() if t.strip()], reverse=True)
            if tags:
                _sp.run(["git", "-C", output_dir, "checkout", tags[0]], capture_output=True, check=False)
                state["_git_rollback_tag"] = tags[0]
        except Exception as e:
            logging.warning(str(e), exc_info=True)

    @staticmethod
    def _load_rubric_file(rubric_path: str) -> List[Dict[str, Any]]:
        u"""Load an external .rubric.yaml or .rubric.json file."""
        import os as _os, json as _json
        path = _os.path.expanduser(rubric_path)
        if not _os.path.exists(path):
            return []

        try:
            if path.endswith(('.yaml', '.yml')):
                import yaml
                with open(path, 'r') as f:
                    data = yaml.safe_load(f)
                if isinstance(data, dict):
                    return data.get('criteria', data.get('expected_outcomes', []))
                return data if isinstance(data, list) else []
            else:
                with open(path, 'r') as fh:
                    data = _json.load(fh)
                if isinstance(data, dict):
                    return data.get('criteria', data.get('expected_outcomes', []))
                return data if isinstance(data, list) else []
        except Exception:
            logging.getLogger("pipeline_engine").debug(
                "Failed to load rubric file: %s", rubric_path,
            )
            return []

    @staticmethod
    def _generate_session_notes(state: Dict[str, Any], output_dir: str = "") -> str:
        u"""Generate human-readable SESSION_NOTES after pipeline completion.

        Records: what was done, what remains, key decisions, and why.
        """
        import os as _os, json as _json
        from datetime import datetime, timezone

        base = output_dir or state.get("output_dir", "")
        if not base:
            return ""

        _os.makedirs(base, exist_ok=True)
        path = _os.path.join(base, "SESSION_NOTES.md")

        lines = [f"# Session Notes — {state.get('session_id', 'unknown')}"]
        lines.append(f"Generated: {datetime.now(timezone.utc).isoformat()}")
        lines.append("")

        # What was done
        lines.append("## What Was Done")
        for s in state.get("_shared_state_board", []):
            lines.append(f"- **{s.get('stage_id', '?')}** ({s.get('agent_id', '?')})")
            lines.append(f"  - Output keys: {s.get('output_keys', [])}")
            if s.get("output_preview"):
                lines.append(f"  - Preview: {str(s.get('output_preview'))[:200]}")

        # What remains
        lines.append("")
        lines.append("## What Remains / Known Issues")
        unfinished = []
        for s in state.get("_shared_state_board", []):
            if not s.get("done"):
                unfinished.append(f"- Stage **{s.get('stage_id', '?')}** did not complete")
        if state.get("error"):
            unfinished.append(f"- Error: {str(state.get('error'))[:200]}")
        if unfinished:
            lines.extend(unfinished)
        else:
            lines.append("- All stages completed.")

        # Key decisions
        lines.append("")
        lines.append("## Key Decisions")
        lines.append(f"- Token usage: {state.get('tokens_used', 0)} / {state.get('tokens_budget', 0)}")
        lines.append(f"- Iterations: {state.get('iteration', 0)}")
        lines.append(f"- Phase: {state.get('phase', 'unknown')}")
        if state.get("_last_action_reason"):
            lines.append(f"- Last action: {state.get('_last_action_reason')}")

        # Assessment results
        assess_keys = [k for k in state if k.startswith("_assess_")]
        if assess_keys:
            lines.append("")
            lines.append("## Assessment Results")
            for k in assess_keys:
                report = state.get(k, {})
                if isinstance(report, dict):
                    lines.append(f"- **{report.get('stage_id', k)}**: {report.get('overall', '?')} "
                                 f"({report.get('passed_count', 0)}/{report.get('passed_count', 0) + report.get('failed_count', 0)})")

        with open(path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")

        return path

    def _compute_stage_reward(self, stage, state: Dict[str, Any]) -> None:
        """Compute fine-grained per-stage reward (UnityMAS-O inspired).

        Five dimensions weighted by stage.scoring_weights:
          output_quality: SchemaGate validation score
          token_efficiency: output_tokens / input_tokens
          latency_score: expected_latency / actual_latency
          downstream_impact: whether next stage successfully consumed output
          review_pass: review_gate pass/fail
        """
        try:
            weights = getattr(stage, "scoring_weights", None) or {
                "output_quality": 0.40, "token_efficiency": 0.15,
                "latency_score": 0.10, "downstream_impact": 0.25, "review_pass": 0.10,
            }

            scores = {}
            # output_quality: SchemaGate pass/fail
            schema_err = state.get(f"_stage_{stage.id}_schema_error", "")
            scores["output_quality"] = 0.0 if schema_err else 1.0

            # token_efficiency
            tokens_in = max(1, state.get(f"_stage_{stage.id}_tokens_in", 0) or 0)
            tokens_out = max(0, state.get(f"_stage_{stage.id}_tokens_out", 0) or 0)
            scores["token_efficiency"] = min(1.0, tokens_out / tokens_in) if tokens_in > 0 else 0.5

            # latency_score
            latency = max(1, state.get(f"_stage_{stage.id}_latency_ms", 1000) or 1000)
            expected = getattr(stage, "stage_timeout_seconds", 600) * 1000
            scores["latency_score"] = min(1.0, expected / latency) if latency > 0 else 1.0

            # downstream_impact: default 0.5 (unknown until next stage)
            scores["downstream_impact"] = state.get(f"_stage_{stage.id}_downstream_impact", 0.5)

            # review_pass
            review_result = state.get(f"_stage_{stage.id}_review_result", "none")
            scores["review_pass"] = 1.0 if review_result == "pass" else (0.5 if review_result == "warn" else 0.0)

            # Weighted total
            total = sum(weights.get(k, 0.1) * scores.get(k, 0) for k in weights)
            total = round(total * 100, 1)

            # Store
            rewards = state.get("_stage_rewards", {}) or {}
            rewards[stage.id] = {"total": total, "dimensions": {k: round(v * 100, 1) for k, v in scores.items()}}
            state["_stage_rewards"] = rewards

            # Emit event
            import time as _time
            get_event_bus().emit(state.get("project_id", ""), "stage_reward", {
                "stage_id": stage.id, "reward": total,
                "dimensions": rewards[stage.id]["dimensions"],
                "timestamp": _time.time(),
                "state": dict(state),
            })

            # Three-track lineage (OntoGraph-inspired: WHY / HOW MUCH / WHAT)
            prev_rewards = state.get("_stage_prev_rewards", {}) or {}
            prev_score = prev_rewards.get(stage.id, {}).get("total", 0) if isinstance(prev_rewards, dict) else 0
            lineage = {
                "why": {
                    "stage_id": stage.id,
                    "input_artifacts": list(getattr(stage, "input_artifacts", []) or []),
                    "rules_applied": [k for k, v in scores.items() if v > 0],
                    "weights_used": {k: round(v, 2) for k, v in weights.items() if k in scores},
                },
                "how_much": {
                    "score": total,
                    "previous_score": prev_score,
                    "delta": round(total - prev_score, 1),
                },
                "what": {
                    "timestamp": _time.time(),
                    "artifact_key": getattr(stage, "output_artifact", ""),
                    "artifact_size": len(str(state.get(getattr(stage, "output_artifact", ""), ""))),
                },
            }
            state["_stage_lineage"] = state.get("_stage_lineage", {}) or {}
            state["_stage_lineage"][stage.id] = lineage
            state["_stage_prev_rewards"] = dict(rewards)

        except Exception as e:
            logging.warning(str(e), exc_info=True)

