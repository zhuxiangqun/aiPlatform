"""Compat shim — prefer ``core.apps.evaluation.wiki_quality_monitor`` (F2-110)."""

from core.apps.evaluation import wiki_quality_monitor as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
