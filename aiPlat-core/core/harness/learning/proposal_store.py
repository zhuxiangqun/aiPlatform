"""Compat shim — prefer ``core.apps.learning.proposal_store`` (F2-45)."""

from core.apps.learning import proposal_store as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
