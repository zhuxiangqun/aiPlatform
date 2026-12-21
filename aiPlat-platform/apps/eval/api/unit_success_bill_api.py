"""单位成功账单样例 API（Dashboard 展示入口）。"""

from __future__ import annotations

from typing import Any, Dict

from fastapi import APIRouter, Depends, HTTPException
from auth.deps import require_auth
from apps.common_schemas import ItemResponse
from core.api.core_facade import sample_unit_success_bill

router = APIRouter(tags=["eval-unit-success-bill"])


@router.get("/unit-success-bill-sample", response_model=ItemResponse)
async def get_unit_success_bill_sample(
    _auth: str = Depends(require_auth),
) -> Dict[str, Any]:
    """返回固定样例账单；未配置 ``AIPLAT_EVAL_LLM_COST_PER_1K`` 正单价时 422。

    Args:
        _auth: 鉴权注入。
    """
    try:
        bill = sample_unit_success_bill()
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    except ImportError as e:
        raise HTTPException(status_code=503, detail=f"eval_pkg_unavailable:{e}") from e
    return {"data": bill}
