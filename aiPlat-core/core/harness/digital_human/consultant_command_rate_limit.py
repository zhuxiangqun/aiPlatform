"""兼容 re-export：实现已迁至 core.apps.digital_human.service（Phase E）。

将本模块替换为 apps 实现（含测试私有符号）；禁止在此再写业务。
"""
from __future__ import annotations

import sys

import core.apps.digital_human.service.consultant_command_rate_limit as _impl

sys.modules[__name__] = _impl
