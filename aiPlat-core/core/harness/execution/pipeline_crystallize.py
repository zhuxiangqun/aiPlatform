"""Pipeline skill 结晶（从 pipeline_engine 迁出，Phase 2）。

职责：成功 run → auto Skill YAML + TaskSkill 记忆 + ontology 链接。
非目标：编排主循环、stage 执行、HITL。
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from core.harness.execution.phase import PipelinePhase
from core.harness.knowledge.domain_router import DomainRouter
from core.utils.paths import get_aiplat_data_dir

logger = logging.getLogger("pipeline_engine")

# PipelineState TypedDict lives on pipeline_engine — avoid hard cycle at import.
PipelineState = Any  # runtime: Dict-like PipelineState from pipeline_engine


def _wiki_save(state: Any, config: Any) -> Any:
    """Late-bind wiki 持久化（定义在 pipeline_engine）。"""
    from . import pipeline_engine as pe
    return pe._save_pipeline_knowledge_to_wiki(state, config)


def _generalize(engine: Any, skill_id: str, state: Any) -> Any:
    """Late-bind skill 泛化（定义在 pipeline_engine）。"""
    from . import pipeline_engine as pe
    return pe._safe_generalize_skill(engine, skill_id, state)

def append_agent_learning(engine: Any, agent_id: str, lesson: str) -> None:
    """Append a learned lesson to the agent's AGENT.md prompt_extra.

    Args:
        engine: 保留与原方法签名兼容（当前未用）。
        agent_id: Agent 标识。
        lesson: 写入 prompt_extra 的经验句。
    """
    import os as _os
    agent_md = get_aiplat_data_dir(f"agents/{agent_id}/AGENT.md")
    if not _os.path.isfile(agent_md):
        return
    try:
        with open(agent_md, "r") as f:
            raw = f.read()
        # Append learning section if not present
        if "## lessons learned" not in raw:
            raw += "\n\n## lessons learned\n（from system auto-learning from history）\n"
        # Only add if not duplicate
        if lesson[:80] not in raw:
            raw += f"\n- {lesson}\n"
            with open(agent_md, "w") as f:
                f.write(raw)
    except Exception as e:
        logging.warning(str(e), exc_info=True)


async def crystallize_skill(engine: Any, state: PipelineState) -> Optional[str]:
    """Crystallize successful pipeline execution into a reusable Skill.

    Extracts agent_sequence, artifacts, pass_rate, and keywords from state,
    writes a Skill YAML to ~/.aiplat/skills/auto/, and saves L3 task skill
    memory via MemoryManager.

    Args:
        engine: PipelineEngine（读 stages / keywords / store / learning）。
        state: 当前 PipelineState。

    Returns:
        写入的 skill 路径，失败返回 None。
    """
    try:
        agent_sequence = [s.agent_id or s.id for s in engine._config.stages if s.agent_id or s.id]

        artifacts: List[str] = []
        artifact_keys: Dict[str, Any] = {}
        pass_rate = 0.0
        issues_total = 0
        for s in engine._config.stages:
            val = state.get(s.output_artifact)
            if isinstance(val, dict):
                artifacts.append(s.output_artifact)
                artifact_keys[s.output_artifact] = {
                    "size_chars": len(json.dumps(val, ensure_ascii=False, default=str)),
                    "file_count": len(val.get("files", []) if isinstance(val.get("files"), list) else []),
                }
            tests_data = val.get("test_results", {}) if isinstance(val, dict) else {}
            if isinstance(tests_data, dict):
                p = tests_data.get("passed", 0)
                f = tests_data.get("failed", 0)
                total = p + f
                if total > 0:
                    pass_rate = p / total
                issues_total += len(tests_data.get("issues", []) if isinstance(tests_data.get("issues"), list) else [])

        if pass_rate < 0.01 and issues_total > 0:
            total = sum(1 for s in engine._config.stages if s.generate_test_plan)
            runner_total = sum(
                (state.get(s.test_result_key, {}).get("test_results", {}).get("passed", 0) if isinstance(state.get(s.test_result_key, {}), dict) else 0) +
                (state.get(s.test_result_key, {}).get("test_results", {}).get("failed", 0) if isinstance(state.get(s.test_result_key, {}), dict) else 0)
                for s in engine._config.stages if s.generate_test_plan
            )
            if runner_total > 0:
                runner_passed = sum(
                    state.get(s.test_result_key, {}).get("test_results", {}).get("passed", 0) if isinstance(state.get(s.test_result_key, {}), dict) else 0
                    for s in engine._config.stages if s.generate_test_plan
                )
                pass_rate = runner_passed / runner_total

        # No test stages: estimate pass_rate from completed artifact stages
        if pass_rate < 0.01:
            total_stages = len(engine._config.stages)
            if total_stages > 0:
                completed = sum(1 for s in engine._config.stages if state.get(s.output_artifact))
                pass_rate = completed / total_stages

        description = str(state.get("description", ""))
        keywords = engine._extract_keywords(description)

        sid = state.get("session_id", "")
        skill_id = f"pipeline_{hashlib.md5(sid.encode()).hexdigest()[:8]}" if sid else f"pipeline_{hashlib.md5(json.dumps(agent_sequence).encode()).hexdigest()[:8]}"

        agent_label = " + ".join(agent_sequence[:4])
        name = f"Auto: {agent_label}" if agent_sequence else f"Auto: Pipeline {skill_id}"

        created_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

        skills_dir = get_aiplat_data_dir("skills/auto")
        os.makedirs(skills_dir, exist_ok=True)
        skill_path = os.path.join(skills_dir, f"{skill_id}.md")

        # Collect per-stage reflections for self-improvement loop
        stage_reflections = {}
        for s in engine._config.stages:
            ref = state.get(f"_reflection_{s.id}")
            if ref:
                stage_reflections[s.id] = {k: ref[k] for k in ("verdict", "strengths", "problems", "lesson", "timestamp") if k in ref}

        frontmatter = {
            "type": "rule",
            "category": "pipeline_crystal",
            "source_pipeline_id": sid,
            "agent_sequence": agent_sequence,
            "artifacts": artifacts,
            "pass_rate": round(pass_rate, 3),
            "prompt_keywords": keywords,
            "stage_reflections": json.dumps(stage_reflections, ensure_ascii=False) if stage_reflections else "",
            "created_at": created_at,
        }

        lines = ["---"]
        for k, v in frontmatter.items():
            lines.append(f"{k}: {v}")
        lines.append("---")
        lines.append("")
        lines.append(f"# {name}")
        lines.append("")
        lines.append("## Agent Sequence")
        for i, ag in enumerate(agent_sequence, 1):
            lines.append(f"{i}. {ag}")
        lines.append("")
        lines.append("## Artifacts Produced")
        for art in artifacts:
            info = artifact_keys.get(art, {})
            lines.append(f"- `{art}` ({info.get('file_count', 0)} files, {info.get('size_chars', 0)} chars)")
        lines.append("")
        lines.append(f"## Quality: {pass_rate:.1%} pass rate | {issues_total} issues")
        lines.append("")
        lines.append("## Suggested Scenarios")
        if keywords:
            lines.append(f"Keywords: {', '.join(keywords)}")

        with open(skill_path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")

        try:
            from core.harness.memory.manager import get_memory_manager, TaskSkill
            from core.harness.execution.task_skill_crystal import (
                collect_worksurface_crystal,
                crystallize_enabled,
                merge_crystal_into_artifact_keys,
            )
            # P2: 附带 digest/handoff 晶体，供跨 run 复用
            _crystal = collect_worksurface_crystal(state, engine._config.stages)
            if _crystal.get("keywords") and not keywords:
                keywords = list(_crystal.get("keywords") or [])[:16]
            artifact_keys = merge_crystal_into_artifact_keys(artifact_keys, _crystal)
            mm = get_memory_manager(namespace=state.get("session_id") or DomainRouter.default_session())
            task_skill = TaskSkill(
                skill_id=skill_id,
                name=name,
                pipeline_id=sid,
                agent_sequence=agent_sequence,
                artifacts=artifacts,
                pass_rate=round(pass_rate, 3),
                keywords=keywords,
                artifacts_keys=artifact_keys,
                created_at=created_at,
            )
            await mm.save_task_skill(task_skill)
            if not crystallize_enabled(pass_rate):
                logging.getLogger("pipeline_engine").info(
                    "task_skill_crystal below registry threshold pass_rate=%.3f",
                    pass_rate,
                )
            try:
                from core.harness.memory.team_brain import publish_task_skill_solution
                publish_task_skill_solution(
                    task_skill,
                    source_agent=(agent_sequence[0] if agent_sequence else ""),
                    source_session=str(state.get("session_id") or sid or ""),
                )
            except Exception:
                logging.getLogger("pipeline_engine").debug("team_brain publish skipped", exc_info=True)
        except Exception:
            logging.getLogger("pipeline_engine").warning("best-effort skipped", exc_info=True)
        # ── Save pipeline knowledge to Wiki (cross-project reuse) ──
        if state.get("phase") == PipelinePhase.DONE:
            try:
                await _wiki_save(state, engine._config)
            except Exception:
                logging.getLogger(__name__).debug("swallowing non-critical exception", exc_info=True)
        # Phase 4: establish TaskSkill ↔ WikiPage bilateral links in ontology
        try:
            from core.harness.knowledge.knowledge_ontology import OntologyTriple, _safe_uri, get_ontology
            from core.harness.knowledge.knowledge_action import AI
            onto = get_ontology()
            task_skill_uri = f"{AI}TaskSkill_{skill_id}"
            used = state.get("_ontology_entities_used", [])
            produced = state.get("_ontology_entities_produced", [])
            for page_uri in used:
                if page_uri:
                    onto.triples.append(OntologyTriple(task_skill_uri, f"{AI}usesKnowledge", page_uri))
            for page_uri in produced:
                if page_uri:
                    onto.triples.append(OntologyTriple(page_uri, f"{AI}producedBy", task_skill_uri))
                    onto.triples.append(OntologyTriple(task_skill_uri, f"{AI}producesKnowledge", page_uri))
            if used or produced:
                logger.info("TaskSkill %s linked: %d used + %d produced ontology entities",
                            skill_id, len(used), len(produced))
        except Exception as e:
            logging.warning(str(e), exc_info=True)

        # Self-improvement: cross-run learning from stage reflections
        if stage_reflections:
            try:
                failures = {s_id: ref for s_id, ref in stage_reflections.items() if ref.get("verdict") == "failed"}
                if failures:
                    similar = mm.find_similar_task_skills(keywords=keywords, limit=10)
                    fail_counts: Dict[str, int] = {}
                    for ts in (similar or []):
                        ts_refs = json.loads(getattr(ts, 'artifacts_keys', '{}').get('reflections', '{}') or '{}')
                        if isinstance(ts_refs, dict):
                            for s_id in ts_refs:
                                if isinstance(ts_refs[s_id], dict) and ts_refs[s_id].get("verdict") == "failed":
                                    fail_counts[s_id] = fail_counts.get(s_id, 0) + 1
                    for s_id, ref in failures.items():
                        if fail_counts.get(s_id, 0) >= 2:  # 3+ total including this run
                            agent_id = ref.get("agent_id", s_id)
                            lesson = ref.get("lesson", "auto-detected failure pattern")
                            append_agent_learning(engine, agent_id, lesson)
            except Exception as e:
                logging.warning(str(e), exc_info=True)

        # Store pipeline artifacts in ArtifactRegistry for versioned retrieval
        engine._store_artifacts(sid, state)

        # Fire-and-forget: generalize successful skill for cross-run learning
        try:
            import asyncio as _gen_async
            _gen_async.create_task(
                _safe_generalize_skill(self, skill_id, state))
        except Exception:
            logging.getLogger(__name__).debug("swallowing non-critical exception", exc_info=True)
        return skill_path
    except Exception as e:
        logging.getLogger("pipeline_engine").warning(
            "crystallize_skill failed for %s: %s", state.get("session_id", "unknown"), str(e)[:200])
        return None

