"""
Variables API — CRUD for template variables (global + workflow scope).

Storage: ~/.aiplat/variables.json
"""

from __future__ import annotations
from core.utils.paths import get_aiplat_home, get_aiplat_data_dir

import json
import logging
import os
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

router = APIRouter()


class VariableCreate(BaseModel):
    """VariableCreate。"""
    name: str
    value: str = ""
    scope: str = "global"  # "global" | "workflow"
    description: str = ""


class VariableUpdate(BaseModel):
    """VariableUpdate。"""
    name: Optional[str] = None
    value: Optional[str] = None
    scope: Optional[str] = None
    description: Optional[str] = None


def _storage_path() -> Path:
    home = get_aiplat_home()
    return Path(home) / "variables.json"


def _load() -> List[Dict[str, Any]]:
    p = _storage_path()
    if not p.exists():
        return []
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return []


def _save(data: List[Dict[str, Any]]) -> None:
    p = _storage_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


@router.get("/variables", response_model=Dict[str, Any])
async def list_variables(scope: Optional[str] = None):
    """列出 variables。

    Args:
        scope: scope 参数。
    """
    items = _load()
    if scope:
        items = [v for v in items if v.get("scope") == scope]
    return {"variables": items, "total": len(items)}


@router.post("/variables", response_model=Dict[str, Any])
async def create_variable(body: VariableCreate):
    """创建 variable。

    Args:
        body: 请求体 dict。
    """
    items = _load()
    for v in items:
        if v["name"] == body.name:
            raise HTTPException(status_code=409, detail=f"Variable '{body.name}' already exists")
    new_var = {
        "id": f"var_{int(time.time() * 1000)}",
        "name": body.name,
        "value": body.value,
        "scope": body.scope,
        "description": body.description,
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
    }
    items.append(new_var)
    _save(items)
    # 为什么：默认路径 — variable create 登记 Session
    try:
        import logging

        from core.api.core_facade import note_external_resume

        sid = str(new_var["id"])
        note_external_resume(
            sid,
            source="variables.create",
            run_id=sid,
            extra={"name": str(body.name), "scope": str(body.scope or "")},
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on variables.create",
            exc_info=True,
        )
    return new_var


@router.get("/variables/{variable_id}", response_model=Dict[str, Any])
async def get_variable(variable_id: str):
    """获取 variable。

    Args:
        variable_id: variable 标识。
    """
    for v in _load():
        if v["id"] == variable_id:
            return v
    raise HTTPException(status_code=404, detail="Variable not found")


@router.put("/variables/{variable_id}", response_model=Dict[str, Any])
async def update_variable(variable_id: str, body: VariableUpdate):
    """update_variable。

    Args:
        variable_id: variable 标识。
        body: 请求体 dict。
    """
    items = _load()
    for i, v in enumerate(items):
        if v["id"] == variable_id:
            if body.name is not None:
                v["name"] = body.name
            if body.value is not None:
                v["value"] = body.value
            if body.scope is not None:
                v["scope"] = body.scope
            if body.description is not None:
                v["description"] = body.description
            v["updated_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
            _save(items)
            # 为什么：默认路径 — variables update 登记 Session
            try:
                from core.api.core_facade import note_external_resume

                sid = str(variable_id)
                note_external_resume(
                    sid,
                    source="variables.update",
                    run_id=sid,
                )
            except Exception:
                logging.getLogger(__name__).debug(
                    "note_external_resume failed on variables.update",
                    exc_info=True,
                )
            return v
    raise HTTPException(status_code=404, detail="Variable not found")


@router.delete("/variables/{variable_id}", response_model=Dict[str, Any])
async def delete_variable(variable_id: str):
    """删除 variable。

    Args:
        variable_id: variable 标识。
    """
    items = _load()
    filtered = [v for v in items if v["id"] != variable_id]
    if len(filtered) == len(items):
        raise HTTPException(status_code=404, detail="Variable not found")
    _save(filtered)
    # 为什么：默认路径 — variables delete 登记 Session
    try:
        import logging

        from core.api.core_facade import note_external_resume

        sid = str(variable_id)
        note_external_resume(
            sid,
            source="variables.delete",
            run_id=sid,
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on variables.delete",
            exc_info=True,
        )
    return {"status": "deleted"}
