"""Compat shim — prefer ``core.apps.document.reparse_queue`` (F2-114)."""

from core.apps.document import reparse_queue as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
