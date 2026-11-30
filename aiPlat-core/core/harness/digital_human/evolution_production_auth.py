"""兼容 re-export：实现在 core.apps.digital_human.service（Phase F）。

仅供 harness/evo_compute 等内核路径过渡引用；业务请直导 apps。
"""
from __future__ import annotations

import sys

import core.apps.digital_human.service.evolution_production_auth as _impl

sys.modules[__name__] = _impl
