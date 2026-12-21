"""
ReAct Execution Loop — package for SRP-split from monolithic loop.py.

Public API (backward-compatible):
  from core.harness.execution.loop import (
      ReActLoop, BaseLoop, LoopState, LoopConfig, LoopResult
  )

Internal sub-modules:
  - base.py          — BaseLoop infrastructure
  - inference.py     — LLM reasoning engine
  - state_mgr.py     — RunState persistence/restore
  - compressor.py    — Context compaction pipeline
  - graph_injector.py — Knowledge graph injection
  - _facade.py            — ReActLoop facade (coordination)
  - plan_execute_loop.py  — PlanExecuteLoop（Phase 2 自 _facade 迁出）
  - react_routing.py      — ReActRoutingMixin（routing 观测 emit）
  - react_dispatch.py     — ReActDispatchMixin（skill/tool dispatch + finalize）
  - react_acceptance.py   — ReActAcceptanceMixin（acceptance / done_verify）
  - react_learning.py     — ReActLearningMixin（交互落库 / AutoLearner / 事实抽取）
  - react_step.py         — ReActStepMixin（step / act / observe / self-correct）
  - react_catalog.py      — ReActCatalogMixin（tools/skills 预算化清单）
"""
from ...interfaces.loop import LoopState, LoopStateEnum, LoopConfig, LoopResult, ILoop
from ._facade import ReActLoop, PlanExecuteLoop, create_loop
from .base import BaseLoop, _infer_task_type, _extract_deny

__all__ = [
    "ReActLoop",
    "PlanExecuteLoop",
    "BaseLoop",
    "create_loop",
    "LoopState",
    "LoopStateEnum",
    "LoopConfig",
    "LoopResult",
    "ILoop",
    "_infer_task_type",
    "_extract_deny",
]
