"""Darwin Arena 评测竞技场（F2-16 canonical；原 ``core.harness.arena``）。

Harness ``core.harness.arena`` 保留薄 re-export shim。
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
