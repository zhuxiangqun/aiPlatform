"""单位成功账单样例（Dashboard / API 薄入口）。

职责：从 ``packages/aiplat-evaluation`` 拉取固定样例回执（fail-closed 单价门）。
非目标：经营核算、替换 Factory token 账单、宣称 accuracy。
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any, Dict


def _ensure_eval_pkg() -> None:
    """把 aiplat-evaluation 包根加入 sys.path（与其它 eval service 一致）。"""
    root = Path(__file__).resolve().parents[5]  # …/aiPlatform
    pkg = root / "packages" / "aiplat-evaluation"
    if pkg.is_dir() and str(pkg) not in sys.path:
        sys.path.insert(0, str(pkg))


def sample_unit_success_bill() -> Dict[str, Any]:
    """返回固定样例单位成功账单（须已配置正单价）。

    Returns:
        ``build_unit_success_bill`` 回执（含 ``cost_per_success``）。

    Raises:
        ValueError: 单价未配置或非正（fail-closed）。
        ImportError: evaluation 包不可导入。
    """
    _ensure_eval_pkg()
    from app.scoring.unit_success_bill import (  # noqa: WPS433
        build_unit_success_bill,
        demo_audits_with_retry,
        demo_success_flags,
    )

    return build_unit_success_bill(
        demo_audits_with_retry(),
        success_flags=demo_success_flags(),
        require_gate=True,
    )
