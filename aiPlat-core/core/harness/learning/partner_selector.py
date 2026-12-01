"""Compat shim — prefer ``core.apps.learning.partner_selector`` (F2-45)."""

from core.apps.learning import partner_selector as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
