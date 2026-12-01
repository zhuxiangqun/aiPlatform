"""Compat shim — prefer ``core.apps.evaluation.nli_engine`` (F2-40)."""

from core.apps.evaluation import nli_engine as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
