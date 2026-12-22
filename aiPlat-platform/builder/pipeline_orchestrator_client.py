"""
PipelineOrchestratorClient — Platform → Core HTTP client.

Encapsulates HTTP call details, retry, and timeout for pipeline
operations. BuilderProjectService depends on this interface only,
decoupled from Core's internal implementation.

Usage:
    client = PipelineOrchestratorClient()
    result = await client.trigger_run("prj_abc", config={...})
    state = await client.get_state("prj_abc")
"""

from __future__ import annotations

import logging
import os
from typing import Any, Dict, List, Optional

import httpx

_log = logging.getLogger("aiplat.pipeline.client")

_CORE_URL = os.getenv("AIPLAT_CORE_URL", "http://127.0.0.1:8002").rstrip("/")
_REQUEST_TIMEOUT = 60.0  # trigger/cancel: generous timeout (core startup is slow)
# Why: stage-operation is fire-and-forget (accepted + background run). Reconstruct
# used to block HTTP for 10s+; keep a short accept window, treat timeout as soft ok.
_STAGE_OP_TIMEOUT = float(os.getenv("AIPLAT_STAGE_OP_TIMEOUT", "30") or 30)
_POLL_TIMEOUT = 15.0  # state poll: slightly longer

class PipelineOrchestratorClient:
    """Platform-side client for Core pipeline API."""

    def __init__(self, base_url: str = _CORE_URL):
        """初始化。

        Args:
            base_url: base_url 参数。
        """
        self._base_url = base_url
        self._api_prefix = f"{base_url}/api/core/pipeline"

    async def trigger_run(
        self,
        project_id: str,
        config: Dict[str, Any],
        *,
        replace: bool = False,
        timeout: float = _REQUEST_TIMEOUT,
    ) -> Dict[str, Any]:
        """Trigger a pipeline run. Returns {status, run_id} immediately.

        Args:
            project_id: project 标识。
            config: config 参数。
            replace: True 时先掐掉内存中旧引擎再开新 run（强制重建）。
            timeout: 超时秒数。
        """
        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                resp = await client.post(
                    f"{self._api_prefix}/run",
                    json={
                        "project_id": project_id,
                        "config": config,
                        "replace": bool(replace),
                    },
                )
                resp.raise_for_status()
                return resp.json()
        except httpx.TimeoutException:
            _log.warning("trigger_run timeout for %s", project_id)
            return {"status": "timeout", "detail": "Core unavailable"}
        except httpx.HTTPStatusError as e:
            _log.warning("trigger_run HTTP %d for %s", e.response.status_code, project_id)
            return {"status": "error", "detail": f"HTTP {e.response.status_code}"}
        except Exception as e:
            _log.warning("trigger_run failed for %s: %s", project_id, str(e)[:200])
            return {"status": "error", "detail": str(e)[:200]}

    async def get_state(
        self,
        project_id: str,
        *,
        timeout: float = _POLL_TIMEOUT,
    ) -> Dict[str, Any]:
        """Read pipeline state for frontend polling.

        Args:
            project_id: project 标识。
            timeout: 超时秒数。
        """
        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                resp = await client.get(f"{self._api_prefix}/{project_id}/state")
                resp.raise_for_status()
                return resp.json()
        except httpx.TimeoutException:
            _log.debug("get_state timeout for %s", project_id)
            return {"project_id": project_id, "phase": "idle", "state": {}}
        except Exception as e:
            _log.debug("get_state failed for %s: %s", project_id, str(e)[:200])
            return {"project_id": project_id, "phase": "idle", "state": {}}

    async def cancel_run(
        self,
        project_id: str,
        *,
        timeout: float = _REQUEST_TIMEOUT,
    ) -> Dict[str, Any]:
        """Cancel a running pipeline.

        Args:
            project_id: project 标识。
            timeout: 超时秒数。
        """
        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                resp = await client.post(f"{self._api_prefix}/{project_id}/cancel")
                resp.raise_for_status()
                return resp.json()
        except Exception as e:
            _log.warning("cancel_run failed for %s: %s", project_id, str(e)[:200])
            return {"status": "error", "detail": str(e)[:200]}

    async def resolve_hitl(
        self,
        project_id: str,
        action: str,
        feedback: str = "",
        *,
        timeout: float = _REQUEST_TIMEOUT,
    ) -> Dict[str, Any]:
        """Resolve a HITL pause on Core — approve or reject.

        Args:
            project_id: project 标识。
            action: action 参数。
            feedback: feedback 参数。
            timeout: 超时秒数。
        """
        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                resp = await client.post(
                    f"{self._base_url}/api/core/pipeline/{project_id}/hitl-resolve",
                    json={"action": action, "feedback": feedback},
                )
                resp.raise_for_status()
                return resp.json()
        except Exception as e:
            _log.warning("resolve_hitl failed for %s: %s", project_id, str(e)[:200])
            return {"status": "error", "detail": str(e)[:200]}

    async def stage_operation(
        self,
        project_id: str,
        op: str,
        stage_id: str = "",
        feedback: str = "",
        config: Optional[Dict[str, Any]] = None,
        *,
        preserve_artifacts: Optional[List[str]] = None,
        timeout: float = _STAGE_OP_TIMEOUT,
    ) -> Dict[str, Any]:
        """Non-blocking stage-level restart on Core (regenerate/rollback/resume).

        Args:
            project_id: project 标识。
            op: op 参数。
            stage_id: stage 标识。
            feedback: feedback 参数。
            config: config 参数。
            preserve_artifacts: preserve_artifacts 参数。
            timeout: 超时秒数（仅等 Core 返回 accepted，不含整段 LLM）。
        """
        try:
            payload: Dict[str, Any] = {
                "op": op,
                "stage_id": stage_id,
                "feedback": feedback,
                "config": config or {},
            }
            if preserve_artifacts:
                payload["preserve_artifacts"] = list(preserve_artifacts)
            async with httpx.AsyncClient(timeout=timeout) as client:
                resp = await client.post(
                    f"{self._api_prefix}/{project_id}/stage-operation",
                    json=payload,
                )
                resp.raise_for_status()
                return resp.json()
        except httpx.TimeoutException:
            # Why: Core may still have accepted + spawned; treating timeout as hard
            # error left Factory UI on incomplete with a stale Model-error banner.
            _log.warning(
                "stage_operation timeout for %s — assuming accepted (fire-and-forget)",
                project_id,
            )
            return {
                "status": "accepted",
                "detail": "timeout_assumed_accepted",
                "op": op,
            }
        except httpx.HTTPStatusError as e:
            _log.warning("stage_operation HTTP %d for %s", e.response.status_code, project_id)
            return {"status": "error", "detail": f"HTTP {e.response.status_code}"}
        except Exception as e:
            _log.warning("stage_operation failed for %s: %s", project_id, str(e)[:200])
            return {"status": "error", "detail": str(e)[:200]}
