"""Compat shim — prefer ``core.apps.multimodal`` (F2-11)."""

from core.harness.shim_deprecation import emit_shim_deprecation

emit_shim_deprecation(
    "harness.multimodal",
    canonical="core.apps.multimodal",
    retire_by="2027-06-20",
)

from core.apps.multimodal import *  # noqa: E402,F401,F403
from core.apps.multimodal import __all__  # noqa: E402,F401
