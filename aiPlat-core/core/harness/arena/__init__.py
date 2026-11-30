"""Compat shim — prefer ``core.apps.eval.arena`` (F2-16)."""

from core.apps.eval.arena import (  # noqa: F401
    ArenaMatch,
    ArenaResult,
    BenchmarkTask,
    ChampionPipeline,
    ChampionResult,
    DarwinArena,
    EloScorer,
    RegressionReport,
    RegressionRunner,
    TaskResult,
)

__all__ = [
    "ArenaMatch",
    "ArenaResult",
    "BenchmarkTask",
    "ChampionPipeline",
    "ChampionResult",
    "DarwinArena",
    "EloScorer",
    "RegressionReport",
    "RegressionRunner",
    "TaskResult",
]
