"""
Canonical: ``core.apps.learning.skill_curator`` （F2-137；harness shim 已退役）。
Skill Curator — periodic skill lifecycle manager (Hermes Agent style).



Reviews all skills every 7 days:

  - 30 days no execution → stale (decayed_at)

  - 90 days no execution → archived (enabled=False)

  - Overlapping skills (>70% name similarity) → merge suggestions



callers: background scheduler (_scheduler_loop), GET /system/curate-skills

"""



from __future__ import annotations
from core.utils.paths import get_aiplat_home, get_aiplat_data_dir



import json

import logging

import os as _os

import time as _time_curator

from typing import Any, Dict, List, Optional



logger = logging.getLogger(__name__)



_CURATOR_STATE = get_aiplat_data_dir("curator_state.json")





def _should_curate() -> bool:

    """Check if 7 days have passed since last curation."""

    now = int(_time_curator.time())

    try:

        if _os.path.exists(_CURATOR_STATE):

            with open(_CURATOR_STATE) as f:

                last = json.load(f).get("last_curation_ts", 0)

            delta = now - last

            if delta < 7 * 86400:

                logger.debug("SkillCurator skipped: last run %d seconds ago", delta)

                return False

    except Exception:

        logging.getLogger(__name__).debug('_should_curate failed', exc_info=True)
    return True





def _save_curation_ts():

    try:

        _os.makedirs(_os.path.dirname(_CURATOR_STATE), exist_ok=True)

        with open(_CURATOR_STATE, "w") as f:

            json.dump({"last_curation_ts": int(_time_curator.time())}, f)

    except Exception:

        logging.getLogger(__name__).debug('_save_curation_ts failed', exc_info=True)




def _token_overlap(a: str, b: str) -> float:

    ta = set(a.lower().replace("_", " ").split())

    tb = set(b.lower().replace("_", " ").split())

    union = len(ta | tb)

    return len(ta & tb) / union if union > 0 else 0.0





def _common_prefix(a: str, b: str) -> str:

    parts_a = a.split("_")

    parts_b = b.split("_")

    common = [pa for pa, pb in zip(parts_a, parts_b) if pa == pb]

    return "_".join(common) + "_umbrella" if common else "merged_skill"





class SkillCurator:

    """Periodic skill lifecycle manager."""

    def __init__(self, skill_dir: Optional[Any] = None, config: Optional[Any] = None):
        """兼容旧 facade 形参（skill_dir/config 当前无状态依赖）。

        Args:
            skill_dir: 保留兼容；registry 路径 curator 不使用。
            config: 保留兼容。
        """
        self._skill_dir = skill_dir
        self._config = config




    STALE_DAYS = 30

    ARCHIVE_DAYS = 90

    MERGE_SIMILARITY = 0.7



    def curate(self) -> Dict[str, Any]:

        """curate。
        """
        if not _should_curate():

            return {"skipped": True, "reason": "Last curation < 7 days ago"}



        from core.api.core_facade import get_skill_registry



        sr = get_skill_registry()

        now = int(_time_curator.time())

        stale_cutoff = now - self.STALE_DAYS * 86400

        archive_cutoff = now - self.ARCHIVE_DAYS * 86400



        actions = {"stale": [], "archived": [], "merge_suggestions": [], "reviewed": 0}



        active_skills = [

            (name, stats) for name, stats in sr._binding_stats.items()

            if stats.total_executions > 0 and sr._enabled.get(name, True)

        ]



        # ── 1. Stale/Archive detection ──

        for name, stats in active_skills:

            actions["reviewed"] += 1

            last_ts = getattr(stats, 'last_executed_at', 0) or 0

            if last_ts == 0:

                continue

            if last_ts < archive_cutoff:

                sr._enabled[name] = False

                actions["archived"].append({

                    "skill": name, "last_executed": last_ts,

                    "reason": f"last activity {self.ARCHIVE_DAYS}+ days ago",

                })

            elif last_ts < stale_cutoff:

                stats.decayed_at = now

                actions["stale"].append({

                    "skill": name, "last_executed": last_ts,

                    "reason": f"last activity {self.STALE_DAYS}+ days ago",

                })



        # ── 2. Merge suggestions ──

        names = [name for name, _ in active_skills]

        for i, a in enumerate(names):

            for b in names[i + 1:]:

                overlap = _token_overlap(a, b)

                if overlap >= self.MERGE_SIMILARITY:

                    actions["merge_suggestions"].append({

                        "skill_a": a, "skill_b": b,

                        "overlap": round(overlap, 2),

                        "umbrella": _common_prefix(a, b),

                    })



        _save_curation_ts()

        logger.info(

            "SkillCurator: reviewed %d — %d stale, %d archived, %d merge",

            actions["reviewed"], len(actions["stale"]),

            len(actions["archived"]), len(actions["merge_suggestions"])

        )

        return actions


    def scan(self) -> Dict[str, Any]:
        """同步扫描：审查技能生命周期并返回报告。"""
        try:
            return self.curate()
        except Exception as e:
            logger.debug("curator scan failed: %s", e, exc_info=True)
            return {"error": str(e)[:200], "reviewed": 0}

    async def run_if_idle(self) -> Dict[str, Any]:
        """异步夜间路径；内置 7 天间隔控制。"""
        return self.curate()

    def record_call(self, skill_id: str) -> None:
        """记录技能调用（registry-state 实现经 binding stats 跟踪，此处 no-op）。

        Args:
            skill_id: Skill ID。
        """
        return None


def get_skill_curator(skill_dir: Optional[Any] = None) -> SkillCurator:
    """获取统一 Curator 门面。

    Args:
        skill_dir: 保留兼容参数。
    """
    return SkillCurator(skill_dir=skill_dir)
