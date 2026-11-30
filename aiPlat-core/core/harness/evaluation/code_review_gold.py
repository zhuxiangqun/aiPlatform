"""Compat shim — prefer ``core.apps.evaluation.code_review_gold`` (F2-25)."""

from core.apps.evaluation import code_review_gold as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
