"""Compat shim — prefer ``core.apps.evaluation.wiki_health_rules`` (F2-109)."""

from core.apps.evaluation import wiki_health_rules as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
