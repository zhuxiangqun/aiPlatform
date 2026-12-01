"""
Code Execution Tool

Provides safe code execution capabilities for agents.
"""

import asyncio
import tempfile
from pathlib import Path
from typing import Any, Dict, Optional

from ...harness.interfaces import ToolConfig, ToolResult
from ..exec_drivers.registry import get_exec_backend, get_exec_driver
from .base import BaseTool


class CodeExecutionTool(BaseTool):
    """Code Execution Tool - Safe sandboxed code execution"""
    
    SUPPORTED_LANGUAGES = ["python", "javascript"]
    
    DEFAULT_TIMEOUT = 30000  # 30 seconds
    MAX_CPU_PERCENT = 50
    MAX_MEMORY_MB = 512
    
    def __init__(
        self,
        allowed_languages: Optional[list] = None,
        timeout: int = DEFAULT_TIMEOUT,
        max_cpu_percent: int = MAX_CPU_PERCENT,
        max_memory_mb: int = MAX_MEMORY_MB,
        network_isolation: bool = True
    ):
        """初始化。

        Args:
            allowed_languages: allowed_languages 参数。
            timeout: 超时秒数。
            max_cpu_percent: max_cpu_percent 参数。
            max_memory_mb: max_memory_mb 参数。
            network_isolation: network_isolation 参数。
        """
        self._allowed_languages = allowed_languages or self.SUPPORTED_LANGUAGES
        self._timeout = timeout / 1000
        self._max_cpu_percent = max_cpu_percent
        self._max_memory_mb = max_memory_mb
        self._network_isolation = network_isolation
        
        config = ToolConfig(
            name="code",
            description="在沙箱环境中执行代码",
            parameters={
                "type": "object",
                "properties": {
                    "language": {
                        "type": "string",
                        "description": "Programming language",
                        "enum": self._allowed_languages
                    },
                    "code": {
                        "type": "string",
                        "description": "Code to execute"
                    },
                    "timeout": {
                        "type": "integer",
                        "description": "Execution timeout in milliseconds"
                    }
                },
                "required": ["language", "code"]
            },
            metadata={
                # Used by Kernel approval/priority system
                "risk_level": "dangerous",
                "risk_weight": 40,
            },
        )
        super().__init__(config)
        
    async def execute(self, params: Dict[str, Any]) -> ToolResult:
        """Execute code in sandbox。

        Args:
            params: params 参数。
        """
        language = params.get("language", "python")
        code = params.get("code", "")
        timeout_ms = params.get("timeout", self._timeout * 1000)
        
        if not code:
            return ToolResult(
                success=False,
                error="Code is required"
            )
        
        if language not in self._allowed_languages:
            return ToolResult(
                success=False,
                error=f"Language not allowed: {language}"
            )
        
        # Phase C / Q6-legacy-min：infra Exec 优先（fixture / VIA_INFRA / BACKEND / production）
        import os as _os

        _via = (_os.getenv("AIPLAT_EXEC_VIA_INFRA") or "").strip().lower()
        _fix = (_os.getenv("AIPLAT_EXEC_FIXTURE") or "").strip().lower()
        _be = (_os.getenv("AIPLAT_EXEC_BACKEND") or "").strip()
        _profile = (_os.getenv("AIPLAT_PROFILE") or "").strip().lower()
        _forbid_legacy = (_os.getenv("AIPLAT_FORBID_LEGACY_EXEC") or "").strip().lower() in {
            "1",
            "true",
            "yes",
            "y",
        }
        # 为什么：生产/显式 backend 禁止默认静默走 legacy ExecDriver
        _prefer_infra = (
            _via in {"1", "true", "yes"}
            or _fix in {"remote_stub", "1", "true", "yes"}
            or bool(_be)
            or _profile == "production"
            or _forbid_legacy
        )
        if _prefer_infra:
            try:
                from core.harness.execution.exec_adapter import (
                    ensure_exec_handle,
                    execute_via_handle,
                    map_sandbox_dead,
                )

                sid = str(params.get("_session_id") or params.get("session_id") or "")
                handle = ensure_exec_handle(sid, reason="code_tool")
                res_i = execute_via_handle(
                    handle,
                    "run_code",
                    {
                        "language": language,
                        "code": code,
                        "timeout_s": float(timeout_ms) / 1000.0,
                    },
                )
                dead, reason = map_sandbox_dead(res_i)
                return ToolResult(
                    success=bool(res_i.ok) and not dead,
                    output={
                        "backend": getattr(handle, "backend", "infra"),
                        "exit_code": res_i.exit_code,
                        "stdout": res_i.stdout,
                        "stderr": res_i.stderr,
                        "duration_ms": res_i.duration_ms,
                        "metadata": dict(res_i.metadata or {}),
                        "is_remote": bool(getattr(handle, "is_remote", False)),
                    },
                    error=(reason if dead else res_i.error),
                    metadata={
                        "backend": getattr(handle, "backend", "infra"),
                        "via": "infra.exec",
                    },
                )
            except Exception as e:
                # 为什么：Q6-forbid — FORBID/生产优先路径失败时不得静默退回 legacy
                if _forbid_legacy or _profile == "production":
                    return ToolResult(
                        success=False,
                        error=f"infra exec required (legacy forbidden): {type(e).__name__}: {e}",
                        metadata={"via": "infra.exec", "legacy_forbidden": True},
                    )
                import logging as _lg

                _lg.getLogger(__name__).debug(
                    "infra exec path failed, fallback driver: %s", e, exc_info=True
                )

        if _forbid_legacy:
            return ToolResult(
                success=False,
                error="legacy ExecDriver forbidden (AIPLAT_FORBID_LEGACY_EXEC=1)",
                metadata={"legacy_forbidden": True},
            )

        backend = "local"
        try:
            backend = await get_exec_backend()
        except Exception:
            backend = "local"
        driver = get_exec_driver(backend)

        res = await driver.run_code(language=str(language), code=str(code), timeout_s=float(timeout_ms) / 1000.0)
        return ToolResult(
            success=bool(res.ok),
            output={
                "backend": backend,
                "exit_code": res.exit_code,
                "stdout": res.stdout,
                "stderr": res.stderr,
                "duration_ms": res.duration_ms,
                "metadata": res.metadata,
            },
            error=res.error,
            metadata={"backend": backend},
        )
        
    async def _execute_python(self, code: str, timeout: float) -> ToolResult:
        """Execute Python code"""
        return ToolResult(success=False, error="deprecated: use ExecDriver")
        
    async def _execute_javascript(self, code: str, timeout: float) -> ToolResult:
        """Execute JavaScript code"""
        return ToolResult(success=False, error="deprecated: use ExecDriver")
