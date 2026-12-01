"""Compat shim — prefer ``core.apps.learning.learn_nudge_hook`` (F2-43)."""

from core.apps.learning import learn_nudge_hook as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
