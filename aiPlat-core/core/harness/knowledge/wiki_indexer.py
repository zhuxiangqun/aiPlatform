"""Compat shim — prefer ``core.apps.evaluation.wiki_indexer`` (F2-145)."""

from core.apps.evaluation import wiki_indexer as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
