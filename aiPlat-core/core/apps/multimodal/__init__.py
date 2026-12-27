"""Multimodal bridge — audio/browser/video → Agent decision loop (F2-11 canonical).

Canonical media surface（原 ``core.harness.multimodal`` shim 已于 2026-12-27 退役删除）。

G-axis L2→L3: transforms standalone multimodal modules into Agent-aware context providers.
"""
from core.apps.multimodal.integrator import MultimodalIntegrator, get_multimodal_integrator

__all__ = ["MultimodalIntegrator", "get_multimodal_integrator"]
