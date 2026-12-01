"""Compat shim — prefer ``core.apps.evaluation.wiki_rebuild`` (F2-63)."""

from core.apps.evaluation import wiki_rebuild as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
