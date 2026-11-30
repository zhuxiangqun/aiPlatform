"""Multimodal bridge — audio/browser/video → Agent decision loop (F2-11 canonical).

Harness ``core.harness.multimodal`` remains a thin re-export shim.

G-axis L2→L3: transforms standalone multimodal modules into Agent-aware context providers.
"""
from core.apps.multimodal.integrator import MultimodalIntegrator, get_multimodal_integrator

__all__ = ["MultimodalIntegrator", "get_multimodal_integrator"]
