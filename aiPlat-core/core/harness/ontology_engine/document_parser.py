"""Compat shim — prefer ``core.apps.evaluation.document_parser`` (F2-98)."""

from core.apps.evaluation import document_parser as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
