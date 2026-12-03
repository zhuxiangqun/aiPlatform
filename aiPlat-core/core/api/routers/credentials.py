"""
Credentials API — CRUD for API keys / tokens bound to tools.

Storage: ~/.aiplat/credentials.json
Security: keys are stored as-is in the JSON file. The API returns masked keys
          (first 4 + last 4 chars, middle masked) unless the full-key endpoint
          is called with explicit confirmation.
"""

from __future__ import annotations
from core.utils.paths import get_aiplat_home, get_aiplat_data_dir

import json
import logging
import os
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

router = APIRouter()


class CredentialCreate(BaseModel):
    """CredentialCreate。"""
    name: str
    key: str
    provider: str = ""
    tool_name: str = ""


class CredentialUpdate(BaseModel):
    """CredentialUpdate。"""
    name: Optional[str] = None
    key: Optional[str] = None
    provider: Optional[str] = None
    tool_name: Optional[str] = None


def _storage_path() -> Path:
    home = get_aiplat_home()
    return Path(home) / "credentials.json"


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


def _mask_key(key: str) -> str:
    if len(key) <= 8:
        return "*" * len(key)
    return key[:4] + "*" * (len(key) - 8) + key[-4:]


def _mask_item(item: Dict[str, Any]) -> Dict[str, Any]:
    """Return a copy with the key masked."""
    masked = dict(item)
    masked["key"] = _mask_key(item.get("key", ""))
    return masked


@router.get("/credentials", response_model=Dict[str, Any])
async def list_credentials():
    """列出 credentials。
    """
    items = _load()
    return {"credentials": [_mask_item(i) for i in items], "total": len(items)}


@router.post("/credentials", response_model=Dict[str, Any])
async def create_credential(body: CredentialCreate):
    """创建 credential。

    Args:
        body: 请求体 dict。
    """
    items = _load()
    for c in items:
        if c["name"] == body.name:
            raise HTTPException(status_code=409, detail=f"Credential '{body.name}' already exists")
    new_cred = {
        "id": f"cred_{int(time.time() * 1000)}",
        "name": body.name,
        "key": body.key,
        "provider": body.provider,
        "tool_name": body.tool_name,
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
    }
    items.append(new_cred)
    _save(items)
    # 为什么：默认路径 — credential create 登记 Session（不写入密钥）
    try:
        import logging

        from core.api.core_facade import note_external_resume

        sid = str(new_cred["id"])
        note_external_resume(
            sid,
            source="credentials.create",
            run_id=sid,
            extra={"name": str(body.name), "provider": str(body.provider or "")},
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on credentials.create",
            exc_info=True,
        )
    return _mask_item(new_cred)


@router.get("/credentials/{credential_id}", response_model=Dict[str, Any])
async def get_credential(credential_id: str, reveal: bool = Query(False)):
    """获取 credential。

    Args:
        credential_id: credential 标识。
        reveal: reveal 参数。
    """
    for c in _load():
        if c["id"] == credential_id:
            if reveal:
                return c  # full key
            return _mask_item(c)
    raise HTTPException(status_code=404, detail="Credential not found")


@router.put("/credentials/{credential_id}", response_model=Dict[str, Any])
async def update_credential(credential_id: str, body: CredentialUpdate):
    """update_credential。

    Args:
        credential_id: credential 标识。
        body: 请求体 dict。
    """
    items = _load()
    for i, c in enumerate(items):
        if c["id"] == credential_id:
            if body.name is not None:
                c["name"] = body.name
            if body.key is not None:
                c["key"] = body.key
            if body.provider is not None:
                c["provider"] = body.provider
            if body.tool_name is not None:
                c["tool_name"] = body.tool_name
            c["updated_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
            _save(items)
            # 为什么：默认路径 — credentials update 登记 Session（不含密钥）
            try:
                from core.api.core_facade import note_external_resume

                sid = str(credential_id)
                note_external_resume(
                    sid,
                    source="credentials.update",
                    run_id=sid,
                )
            except Exception:
                logging.getLogger(__name__).debug(
                    "note_external_resume failed on credentials.update",
                    exc_info=True,
                )
            return _mask_item(c)
    raise HTTPException(status_code=404, detail="Credential not found")


@router.delete("/credentials/{credential_id}", response_model=Dict[str, Any])
async def delete_credential(credential_id: str):
    """删除 credential。

    Args:
        credential_id: credential 标识。
    """
    items = _load()
    filtered = [c for c in items if c["id"] != credential_id]
    if len(filtered) == len(items):
        raise HTTPException(status_code=404, detail="Credential not found")
    _save(filtered)
    # 为什么：默认路径 — credentials delete 登记 Session
    try:
        import logging

        from core.api.core_facade import note_external_resume

        sid = str(credential_id)
        note_external_resume(
            sid,
            source="credentials.delete",
            run_id=sid,
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on credentials.delete",
            exc_info=True,
        )
    return {"status": "deleted"}
