"""Compat shim — prefer ``core.apps.document.doc_quality_monitor`` (F2-113)."""

from core.apps.document import doc_quality_monitor as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
