"""Compat shim — prefer ``core.apps.document`` (F2-10)."""

from core.apps.document import *  # noqa: F401,F403
from core.apps.document import __all__  # noqa: F401
