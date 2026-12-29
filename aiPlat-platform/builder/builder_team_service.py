"""
Builder team service — team CRUD + file persistence + execution via CoreFacade PipelineSession.
"""

from __future__ import annotations
from core.utils.paths import get_aiplat_home, get_aiplat_data_dir
import logging

import json
import os
import time
import uuid
from typing import Any, Dict, List, Optional

from core.schemas_builder import (
    BuilderSessionPhase,
    PipelineStageConfig,
    TeamConfig,
    TeamAssembleRequest,
)
from core.api.core_facade import create_pipeline_session  # changed from create_pipeline_engine

_TEAMS_FILE = os.path.join(
    get_aiplat_home(),
    "teams.json",
)


class BuilderTeamService:

    """BuilderTeamService。"""
    def __init__(self, model: Any = None):
        """初始化。

        Args:
            model: 模型名。
        """
        self._model = model
        self._teams: Dict[str, TeamConfig] = {}
        self._sessions: Dict[str, Any] = {}
        self._runs: Dict[str, Dict[str, Any]] = {}
        self._load_teams()

    # ── Persistence ──────────────────────────────────────────────────

    @staticmethod
    def _auto_wire_stages(stages: Any) -> List[Any]:
        """任意团队：落盘前按 Agent 契约 ∪ 前序产出重算接线。

        Args:
            stages: 阶段 dict / model 列表。
        """
        raw = [
            s.model_dump() if hasattr(s, "model_dump") else s for s in (stages or [])
        ]
        try:
            from core.api.core_facade import (
                apply_agent_mode_defaults_to_stage_list,
                auto_wire_team_stages,
            )

            wired = list(auto_wire_team_stages(raw))
            # 对话/落盘团队也要挂上游覆盖、BOM 等默认闸（按 output_artifact setdefault）
            return list(apply_agent_mode_defaults_to_stage_list(wired))
        except Exception:
            # 为什么：platform 禁止直导 core.harness；失败只经 CoreFacade，勿静默当成功
            logging.getLogger(__name__).error(
                "auto_wire_team_stages via CoreFacade failed; stages saved without rewire",
                exc_info=True,
            )
            try:
                from core.api.core_facade import apply_agent_mode_defaults_to_stage_list

                return list(apply_agent_mode_defaults_to_stage_list(raw))
            except Exception:
                logging.getLogger(__name__).debug(
                    "apply_agent_mode_defaults_to_stage_list fallback skipped",
                    exc_info=True,
                )
                return raw

    @staticmethod
    def _agent_fingerprint(stages: Any) -> tuple:
        """Ordered agent_id tuple used to detect duplicate default-team dumps."""
        out: List[str] = []
        for s in stages or []:
            if hasattr(s, "model_dump"):
                s = s.model_dump()
            if not isinstance(s, dict):
                continue
            aid = str(s.get("agent_id") or s.get("name") or "").strip()
            if aid:
                out.append(aid)
        return tuple(out)

    def _find_equivalent(self, name: str, stages: Any) -> Optional[TeamConfig]:
        want_name = (name or "").strip()
        want_fp = self._agent_fingerprint(stages)
        if not want_name or not want_fp:
            return None
        for team in self._teams.values():
            if (team.name or "").strip() != want_name:
                continue
            if self._agent_fingerprint(team.stages) == want_fp:
                return team
        return None

    def dedupe_teams(self) -> Dict[str, Any]:
        """Keep newest team per (name, agent fingerprint); drop the rest.

        Factory recommend-team used to always create_team() on LLM fallback,
        flooding teams.json with identical 默认开发团队 / Agent 研发团队 copies.
        """
        groups: Dict[tuple, List[TeamConfig]] = {}
        for team in self._teams.values():
            key = ((team.name or "").strip(), self._agent_fingerprint(team.stages))
            groups.setdefault(key, []).append(team)

        removed: List[str] = []
        kept = 0
        for _key, items in groups.items():
            if len(items) <= 1:
                kept += 1
                continue
            items.sort(
                key=lambda t: (t.updated_at or t.created_at or "", t.team_id),
                reverse=True,
            )
            kept += 1
            for dup in items[1:]:
                if dup.team_id in self._teams:
                    del self._teams[dup.team_id]
                    removed.append(dup.team_id)
        if removed:
            self._save_teams()
        return {
            "ok": True,
            "kept": kept,
            "removed": len(removed),
            "removed_ids": removed[:50],
            "remaining": len(self._teams),
        }

    def _load_teams(self) -> None:
        try:
            if os.path.exists(_TEAMS_FILE):
                with open(_TEAMS_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                loaded = 0
                skipped = 0
                for item in data.get("teams", []):
                    try:
                        team = TeamConfig(**item)
                    except Exception:
                        skipped += 1
                        _log = logging.getLogger(__name__)
                        _log.warning(
                            "skip invalid team in %s: id=%s name=%s",
                            _TEAMS_FILE,
                            (item or {}).get("team_id"),
                            (item or {}).get("name"),
                            exc_info=True,
                        )
                        continue
                    if not team.team_id:
                        continue
                    self._teams[team.team_id] = team
                    loaded += 1
                if skipped:
                    logging.getLogger(__name__).warning(
                        "teams load: loaded=%s skipped=%s file=%s",
                        loaded,
                        skipped,
                        _TEAMS_FILE,
                    )
        except Exception as e:
            logging.debug(str(e), exc_info=True)

    def _save_teams(self) -> None:
        try:
            os.makedirs(os.path.dirname(_TEAMS_FILE), exist_ok=True)
            data = {
                "teams": [t.model_dump() if hasattr(t, "model_dump") else t for t in self._teams.values()],
                "updated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
            }
            tmp = _TEAMS_FILE + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            os.replace(tmp, _TEAMS_FILE)
        except Exception as e:
            logging.debug(str(e), exc_info=True)

    # ── CRUD ─────────────────────────────────────────────────────────

    async def create_team(self, req: TeamAssembleRequest, *, reuse_equivalent: bool = False) -> TeamConfig:
        """Create a team. When ``reuse_equivalent``, return existing same name+agents.

        Args:
            req: req 参数。
            reuse_equivalent: reuse_equivalent 参数。
        """
        if reuse_equivalent:
            existing = self._find_equivalent(req.name, req.stages)
            if existing is not None:
                # Refresh description so newest reasoning is visible, without a new row.
                new_desc = (req.description or "").strip()
                if new_desc and new_desc != (existing.description or ""):
                    existing.description = new_desc
                    existing.updated_at = time.strftime("%Y-%m-%dT%H:%M:%S")
                    self._save_teams()
                return existing

        team_id = f"team_{uuid.uuid4().hex[:8]}"
        stages_raw = [s.model_dump() if hasattr(s, 'model_dump') else s for s in req.stages]
        stages_raw = self._auto_wire_stages(stages_raw)
        now = time.strftime("%Y-%m-%dT%H:%M:%S")
        team = TeamConfig(
            team_id=team_id,
            name=req.name or f"团队 {team_id}",
            description=req.description,
            stages=stages_raw,
            max_tokens_per_run=req.max_tokens_per_run,
            created_at=now,
            updated_at=now,
        )
        self._teams[team_id] = team
        self._save_teams()
        return team

    async def list_teams(self) -> List[TeamConfig]:
        """列出 teams。
        """
        return list(self._teams.values())

    def reload_teams(self) -> None:
        """Reload team configs from disk. Called when YAML configs change (e.g., new stages added to default.yaml)."""
        self._load_teams()

    async def get_team(self, team_id: str) -> Optional[TeamConfig]:
        """获取 team。

        Args:
            team_id: team 标识。
        """
        return self._teams.get(team_id)

    async def update_team(self, team_id: str, req: TeamAssembleRequest) -> Optional[TeamConfig]:
        """更新 team。

        Args:
            team_id: team 标识。
            req: req 参数。
        """
        if team_id not in self._teams:
            return None
        existing = self._teams[team_id]
        stages_raw = [
            s.model_dump() if hasattr(s, "model_dump") else s for s in (req.stages or [])
        ]
        stages_raw = self._auto_wire_stages(stages_raw)
        self._teams[team_id] = TeamConfig(
            team_id=team_id,
            name=req.name or existing.name,
            description=req.description or existing.description,
            stages=stages_raw,
            max_tokens_per_run=req.max_tokens_per_run or existing.max_tokens_per_run,
            created_at=existing.created_at,
            updated_at=time.strftime("%Y-%m-%dT%H:%M:%S"),
        )
        self._save_teams()
        return self._teams[team_id]

    async def delete_team(self, team_id: str) -> bool:
        """删除 team。

        Args:
            team_id: team 标识。
        """
        if team_id in self._teams:
            del self._teams[team_id]
            self._save_teams()
            return True
        return False

    async def run_team(self, team_id: str, description: str = "",
                       prd_data: Optional[Dict] = None) -> Dict[str, Any]:
        """run_team。

        Args:
            team_id: team 标识。
            description: description 参数。
            prd_data: prd_data 参数。
        """
        team = self._teams.get(team_id)
        if not team:
            raise ValueError(f"Team {team_id} not found")

        from core.schemas_builder import PipelineConfig
        config = PipelineConfig(
            stages=team.stages,
            max_iterations=team.max_iterations,
            max_tokens_per_run=team.max_tokens_per_run,
            max_stagnation=team.max_stagnation,
        )
        session = create_pipeline_session(config=config, model=self._model)
        self._sessions[team_id] = session

        state = await session.start(team_id, description, prd_data)
        self._runs[team_id] = state
        return {"team_id": team_id, "phase": state.get("phase"), "state": state}

    async def approve_stage(self, team_id: str) -> Dict[str, Any]:
        # P1-13 收敛（§10 防并行实现）：委托 BuilderProjectService.approve_stage
        # （v3.1 Core HTTP 唯一实现）——原本地 session.approve（PipelineSession 旧语义）
        # 与生产路径不一致。
        """approve_stage。

        Args:
            team_id: team 标识。
        """
        from builder.builder_project_service import _get_project_service
        result = await _get_project_service().approve_stage(team_id)
        state = result.get("state", {}) if isinstance(result, dict) else {}
        return {"team_id": team_id,
                "phase": result.get("phase", "executing") if isinstance(result, dict) else "executing",
                "state": state}

    async def reject_stage(self, team_id: str, feedback: str) -> Dict[str, Any]:
        # P1-13 收敛（§10 防并行实现）：委托 Core HTTP 唯一实现
        """reject_stage。

        Args:
            team_id: team 标识。
            feedback: feedback 参数。
        """
        from builder.builder_project_service import _get_project_service
        result = await _get_project_service().reject_stage(team_id, feedback)
        state = result.get("state", {}) if isinstance(result, dict) else {}
        return {"team_id": team_id,
                "phase": result.get("phase", "executing") if isinstance(result, dict) else "executing",
                "state": state}

    async def get_team_state(self, team_id: str) -> Dict[str, Any]:
        """获取 team_state。

        Args:
            team_id: team 标识。
        """
        return self._runs.get(team_id, {"team_id": team_id, "phase": "unknown"})
