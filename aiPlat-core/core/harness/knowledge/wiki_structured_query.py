"""Compat shim — prefer ``core.apps.evaluation.wiki_structured_query`` (F2-160)."""

from core.apps.evaluation import wiki_structured_query as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
