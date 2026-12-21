"""Compat shim — prefer ``core.apps.document`` (F2-10)."""

from core.harness.shim_deprecation import emit_shim_deprecation

emit_shim_deprecation(
    "harness.document",
    canonical="core.apps.document",
    retire_by="2027-06-20",
)

from core.apps.document import *  # noqa: E402,F401,F403
from core.apps.document import __all__  # noqa: E402,F401
