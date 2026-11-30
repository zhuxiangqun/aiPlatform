"""Compat shim — prefer ``core.apps.evaluation.tag_assertions`` (F2-37)."""

from core.apps.evaluation import tag_assertions as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
