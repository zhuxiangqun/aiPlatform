"""Compat shim — prefer ``core.apps.evaluation.query_abstain_citations`` (F2-55)."""

from core.apps.evaluation import query_abstain_citations as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
