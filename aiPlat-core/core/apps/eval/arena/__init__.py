"""Darwin Arena 评测竞技场（F2-16 canonical；原 ``core.harness.arena``）。

``core.harness.arena`` shim 已于 2026-12-27 退役删除。
归属 ``apps/eval`` 产品面（apps.yaml `eval`）。
"""

from .arena import (
    ArenaMatch,
    ArenaResult,
    ChampionPipeline,
    ChampionResult,
    DarwinArena,
    EloScorer,
)
from .regression import (
    BenchmarkTask,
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
