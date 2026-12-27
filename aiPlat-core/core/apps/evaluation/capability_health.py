"""
Canonical: ``core.apps.evaluation.capability_health`` （F2-116；harness shim 已退役）。
Capability Health — analysis consumer of the capability graph.

Reads CapabilityGraphResult (pure nodes + edges) and produces:
  - Health score (0-100) with grade
  - Unused / orphan / unresolved detection
  - Top hubs by degree
  - Impact blast radius per node

Graph/Analysis separation: this module NEVER modifies the graph.

Extensibility: checks are CapRule subclasses in cap_health_rules.py.
Add a new check: add a CapRule class → auto-discovered.
"""

from __future__ import annotations

from typing import Any, Dict


def capability_health_report(graph_result) -> Dict[str, Any]:
    """Produce a health report from a CapabilityGraphResult.

    Args:
        graph_result: graph_result 参数。
    """
    from core.apps.evaluation.cap_health_rules import get_cap_registry
    return get_cap_registry().run(graph_result).to_dict()
