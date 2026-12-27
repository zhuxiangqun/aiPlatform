"""
learning application module — service layer.

Per app-module-layout.md:
- api/     → aiPlat-platform/apps/learning/api/ (REST endpoints)
- service/ → aiPlat-core/core/apps/learning/ (this directory)

F2-42..46: skill/experience/feedback/drift/network 簇迁自此目录；
``core.harness.learning`` shim 已于 2026-12-27 退役删除（含 AutoLearner）。
"""

from core.apps.learning.auto_learner import AutoLearner, SkillDraft, get_auto_learner

__all__ = ["AutoLearner", "SkillDraft", "get_auto_learner"]
