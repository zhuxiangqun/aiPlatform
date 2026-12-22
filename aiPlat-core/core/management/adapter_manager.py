"""adapter_manager：模块接口。"""

import logging
"""
Adapter Manager - Manages LLM adapters

Provides adapter configuration and monitoring operations.
"""

import os
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any
from datetime import datetime, timezone
import uuid


@dataclass
class AdapterInfo:
    """Adapter information"""
    id: str
    name: str
    provider: str  # OpenAI, Anthropic, AzureOpenAI, Ollama, vLLM, Custom
    description: str
    status: str  # active, disabled, error
    api_key: str
    api_base_url: str
    created_at: datetime
    updated_at: datetime
    organization_id: Optional[str] = None
    models: List[Dict[str, Any]] = field(default_factory=list)
    rate_limit: Dict[str, Any] = field(default_factory=dict)
    retry_config: Dict[str, Any] = field(default_factory=dict)
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ModelConfig:
    """Model configuration"""
    name: str
    enabled: bool
    max_tokens: int
    temperature: float
    top_p: Optional[float]
    frequency_penalty: Optional[float]
    presence_penalty: Optional[float]


@dataclass
class CallStats:
    """Call statistics"""
    total_calls: int = 0
    success_count: int = 0
    failed_count: int = 0
    avg_duration_ms: float =0.0
    tokens_used: int =0


@dataclass
class CallRecord:
    """Call record"""
    id: str
    adapter_id: str
    model: str
    status: str  # success, error
    duration_ms: float
    tokens: Dict[str, int]
    error: Optional[str]
    timestamp: datetime


class AdapterManager:
    """
    Adapter Manager - Manages LLM adapters
    
    Provides:
    - Adapter CRUD operations
    - Model configuration
    - Call monitoring
    - Connection testing
    """
    
    def __init__(self, execution_store: Optional[Any] = None):
        """初始化。

        Args:
            execution_store: execution_store 参数。
        """
        self._adapters: Dict[str, AdapterInfo] = {}
        self._call_stats: Dict[str, CallStats] = {}
        self._call_history: Dict[str, List[CallRecord]] = {}
        self._execution_store = execution_store

    async def init_from_store(self) -> None:
        """
        Best-effort load persisted adapters from ExecutionStore.
        """
        if not self._execution_store:
            return
        try:
            res = await self._execution_store.list_adapters(limit=1000, offset=0)
            for it in res.get("items") or []:
                try:
                    adapter_id = str(it.get("adapter_id") or "")
                    if not adapter_id:
                        continue
                    # Need full record (with api_key)
                    full = await self._execution_store.get_adapter(adapter_id)
                    if not full:
                        continue
                    now = datetime.now(timezone.utc)
                    a = AdapterInfo(
                        id=adapter_id,
                        name=str(full.get("name") or adapter_id),
                        provider=str(full.get("provider") or ""),
                        description=str(full.get("description") or ""),
                        status=str(full.get("status") or "active"),
                        api_key=str(full.get("api_key") or ""),
                        api_base_url=str(full.get("api_base_url") or ""),
                        organization_id=full.get("organization_id"),
                        models=full.get("models") or [],
                        rate_limit=full.get("rate_limit") or {},
                        retry_config=full.get("retry_config") or {},
                        created_at=now,
                        updated_at=now,
                        metadata=full.get("metadata") or {},
                    )
                    self._adapters[adapter_id] = a
                    self._call_stats.setdefault(adapter_id, CallStats())
                    self._call_history.setdefault(adapter_id, [])
                except Exception:
                    continue
        except Exception:
            return
    
    async def create_adapter(
        self,
        name: str,
        provider: str,
        api_key: str,
        api_base_url: str,
        description: str = "",
        organization_id: Optional[str] = None,
        models: Optional[List[Dict[str, Any]]] = None,
        rate_limit: Optional[Dict[str, Any]] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> AdapterInfo:
        """Create a new adapter。

        Args:
            name: name 参数。
            provider: provider 参数。
            api_key: api_key 参数。
            api_base_url: api_base_url 参数。
            description: description 参数。
            organization_id: organization 标识。
            models: models 参数。
            rate_limit: rate_limit 参数。
            metadata: metadata 参数。
        """
        adapter_id = f"adapter-{uuid.uuid4().hex[:8]}"
        now = datetime.now(timezone.utc)
        
        adapter = AdapterInfo(
            id=adapter_id,
            name=name,
            provider=provider,
            description=description,
            status="active",
            api_key=api_key,
            api_base_url=api_base_url,
            organization_id=organization_id,
            models=models or [],
            rate_limit=rate_limit or {
                "rpm": 60,
                "tpm": 90000,
                "daily_quota": int(os.getenv("AIPLAT_DEFAULT_DAILY_QUOTA", "0"))
            },
            retry_config={
                "enabled": True,
                "max_retries": 3,
                "interval_seconds": 1,
                "backoff": "exponential"
            },
            created_at=now,
            updated_at=now,
            metadata=metadata or {}
        )
        
        self._adapters[adapter_id] = adapter
        self._call_stats[adapter_id] = CallStats()
        self._call_history[adapter_id] = []
        
        # Persist (best-effort)
        try:
            if self._execution_store:
                await self._execution_store.upsert_adapter(
                    {
                        "adapter_id": adapter.id,
                        "name": adapter.name,
                        "provider": adapter.provider,
                        "description": adapter.description,
                        "status": adapter.status,
                        "api_key": adapter.api_key,
                        "api_base_url": adapter.api_base_url,
                        "organization_id": adapter.organization_id,
                        "models": adapter.models,
                        "rate_limit": adapter.rate_limit,
                        "retry_config": adapter.retry_config,
                        "metadata": adapter.metadata,
                    }
                )
        except Exception as e:
            logging.debug(str(e), exc_info=True)
        # Management add-adapter → capability profile SSOT (discovered seed)
        try:
            from infra.management.model.capability_profile import (
                ensure_capability_profiles_for_models,
            )

            rows: list = []
            for entry in adapter.models or []:
                if isinstance(entry, dict) and entry.get("name"):
                    rows.append(
                        {
                            "name": entry.get("name"),
                            "provider": adapter.provider,
                            "type": entry.get("type") or "chat",
                            "capabilities": entry.get("capabilities") or ["chat"],
                        }
                    )
            if not rows and adapter.name:
                # UI often creates adapter with model name and empty models[]
                rows.append(
                    {
                        "name": adapter.name,
                        "provider": adapter.provider,
                        "type": "chat",
                        "capabilities": ["chat"],
                    }
                )
            if rows:
                ensure_capability_profiles_for_models(rows)
        except Exception:
            logging.debug(
                "ensure_capability_profiles on create_adapter skipped",
                exc_info=True,
            )
        return adapter
    
    async def get_adapter(self, adapter_id: str) -> Optional[AdapterInfo]:
        """Get adapter by ID。

        Args:
            adapter_id: adapter 标识。
        """
        return self._adapters.get(adapter_id)
    
    async def list_adapters(
        self,
        provider: Optional[str] = None,
        status: Optional[str] = None,
        limit: int = 100,
        offset: int = 0
    ) -> List[AdapterInfo]:
        """List adapters with filters。

        Args:
            provider: provider 参数。
            status: status 参数。
            limit: 返回条数上限。
            offset: 分页偏移。
        """
        adapters = list(self._adapters.values())
        
        if provider:
            adapters = [a for a in adapters if a.provider == provider]
        if status:
            adapters = [a for a in adapters if a.status == status]
        
        return adapters[offset:offset + limit]
    
    async def update_adapter(
        self,
        adapter_id: str,
        name: Optional[str] = None,
        description: Optional[str] = None,
        api_key: Optional[str] = None,
        api_base_url: Optional[str] = None,
        rate_limit: Optional[Dict[str, Any]] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> Optional[AdapterInfo]:
        """Update adapter configuration。

        Args:
            adapter_id: adapter 标识。
            name: name 参数。
            description: description 参数。
            api_key: api_key 参数。
            api_base_url: api_base_url 参数。
            rate_limit: rate_limit 参数。
            metadata: metadata 参数。
        """
        adapter = self._adapters.get(adapter_id)
        if not adapter:
            return None
        
        if name:
            adapter.name = name
        if description:
            adapter.description = description
        if api_key:
            adapter.api_key = api_key
        if api_base_url:
            adapter.api_base_url = api_base_url
        if rate_limit:
            adapter.rate_limit.update(rate_limit)
        if metadata:
            adapter.metadata.update(metadata)
        
        adapter.updated_at = datetime.now(timezone.utc)
        try:
            if self._execution_store:
                await self._execution_store.upsert_adapter(
                    {
                        "adapter_id": adapter.id,
                        "name": adapter.name,
                        "provider": adapter.provider,
                        "description": adapter.description,
                        "status": adapter.status,
                        "api_key": adapter.api_key,
                        "api_base_url": adapter.api_base_url,
                        "organization_id": adapter.organization_id,
                        "models": adapter.models,
                        "rate_limit": adapter.rate_limit,
                        "retry_config": adapter.retry_config,
                        "metadata": adapter.metadata,
                    }
                )
        except Exception as e:
            logging.debug(str(e), exc_info=True)
        
        return adapter
    
    async def delete_adapter(self, adapter_id: str) -> bool:
        """Delete adapter。

        Args:
            adapter_id: adapter 标识。
        """
        if adapter_id not in self._adapters:
            return False
        
        del self._adapters[adapter_id]
        del self._call_stats[adapter_id]
        del self._call_history[adapter_id]
        try:
            if self._execution_store:
                await self._execution_store.delete_adapter(adapter_id)
        except Exception as e:
            logging.debug(str(e), exc_info=True)
        
        return True
    
    async def enable_adapter(self, adapter_id: str) -> bool:
        """Enable adapter。

        Args:
            adapter_id: adapter 标识。
        """
        adapter = self._adapters.get(adapter_id)
        if not adapter:
            return False
        adapter.status = "active"
        adapter.updated_at = datetime.now(timezone.utc)
        try:
            if self._execution_store:
                await self._execution_store.upsert_adapter({"adapter_id": adapter.id, "name": adapter.name, "provider": adapter.provider, "status": adapter.status, "api_key": adapter.api_key, "api_base_url": adapter.api_base_url, "models": adapter.models, "rate_limit": adapter.rate_limit, "retry_config": adapter.retry_config, "metadata": adapter.metadata, "description": adapter.description, "organization_id": adapter.organization_id})
        except Exception as e:
            logging.debug(str(e), exc_info=True)
        return True
    
    async def disable_adapter(self, adapter_id: str) -> bool:
        """Disable adapter。

        Args:
            adapter_id: adapter 标识。
        """
        adapter = self._adapters.get(adapter_id)
        if not adapter:
            return False
        adapter.status = "disabled"
        adapter.updated_at = datetime.now(timezone.utc)
        try:
            if self._execution_store:
                await self._execution_store.upsert_adapter({"adapter_id": adapter.id, "name": adapter.name, "provider": adapter.provider, "status": adapter.status, "api_key": adapter.api_key, "api_base_url": adapter.api_base_url, "models": adapter.models, "rate_limit": adapter.rate_limit, "retry_config": adapter.retry_config, "metadata": adapter.metadata, "description": adapter.description, "organization_id": adapter.organization_id})
        except Exception as e:
            logging.debug(str(e), exc_info=True)
        return True
    
    @staticmethod
    def _normalize_provider(provider: str) -> str:
        """Map UI/provider labels to infra ``create_llm_client`` keys.

        Args:
            provider: Adapter provider label (any casing).
        """
        p = (provider or "").strip().lower()
        aliases = {
            "azureopenai": "openai",
            "azure": "openai",
            "azure_openai": "openai",
            "custom": "openai_compatible",
            "openai-compatible": "openai_compatible",
        }
        return aliases.get(p, p or "openai")

    @staticmethod
    def _first_enabled_model(models: Optional[List[Any]]) -> str:
        """Pick first enabled model name from adapter model list.

        Args:
            models: Adapter ``models`` entries (dict or str).
        """
        for entry in models or []:
            if isinstance(entry, dict):
                name = str(entry.get("name") or "").strip()
                if name and entry.get("enabled", True) is not False:
                    return name
            elif isinstance(entry, str) and entry.strip():
                return entry.strip()
        return ""

    @staticmethod
    def _probe_http_endpoint(base_url: str, api_key: str, timeout: float = 5.0) -> Dict[str, Any]:
        """GET ``{base}/models`` (OpenAI-compatible) — reachability only, not auth proof.

        Args:
            base_url: Adapter API base URL.
            api_key: Optional bearer token.
            timeout: urllib timeout seconds.
        """
        import urllib.error
        import urllib.request

        base = (base_url or "").rstrip("/")
        if not base:
            return {"ok": False, "error": "api_base_url_required"}
        if not base.startswith(("http://", "https://")):
            return {"ok": False, "error": "api_base_url_must_be_http"}
        # Why: many local servers expose /v1/models; Ollama also accepts /api/tags.
        candidates = []
        if base.endswith("/v1"):
            candidates.append(f"{base}/models")
        else:
            candidates.append(f"{base}/v1/models")
            candidates.append(f"{base}/models")
            candidates.append(f"{base}/api/tags")
        last_err = "unreachable"
        for url in candidates:
            try:
                req = urllib.request.Request(url, method="GET")
                if api_key:
                    req.add_header("Authorization", f"Bearer {api_key}")
                with urllib.request.urlopen(req, timeout=timeout) as resp:
                    code = int(getattr(resp, "status", None) or resp.getcode() or 0)
                if 200 <= code < 300:
                    return {"ok": True, "url": url, "http_status": code}
                last_err = f"http_{code}"
                if code >= 500:
                    continue
            except urllib.error.HTTPError as e:
                code = int(getattr(e, "code", 0) or 0)
                # Why: 404 on one candidate → try next path；401/403 = 达主机但鉴权失败，不算连通成功。
                if code == 404:
                    last_err = "http_404"
                    continue
                if code in (401, 403):
                    return {
                        "ok": False,
                        "url": url,
                        "http_status": code,
                        "error": f"http_{code}_auth",
                    }
                last_err = f"http_{code or '?'}"
            except Exception as e:
                last_err = f"{type(e).__name__}: {str(e)[:160]}"
        return {"ok": False, "error": last_err}

    async def test_connection(self, adapter_id: str) -> Dict[str, Any]:
        """Probe adapter reachability; never invent success.

        Prefer infra chat ping when a model is configured; otherwise HTTP models
        probe. Missing base URL / probe failure → ``success: false``.

        Args:
            adapter_id: adapter 标识。
        """
        import time

        adapter = self._adapters.get(adapter_id)
        if not adapter:
            return {"success": False, "available": False, "error": "Adapter not found"}

        provider = self._normalize_provider(adapter.provider)
        base = (adapter.api_base_url or "").strip()
        model_name = self._first_enabled_model(adapter.models)
        if not base:
            # Local defaults only when provider implies a well-known loopback.
            defaults = {
                "ollama": "http://localhost:11434",
                "lmstudio": "http://localhost:1234/v1",
                "omlx": "http://localhost:1234/v1",
                "vllm": "http://localhost:8000/v1",
            }
            base = defaults.get(provider, "")
        if not base and provider != "local":
            return {
                "success": False,
                "available": True,
                "error": "api_base_url_required",
                "message": "Adapter has no api_base_url; refusing fake success",
            }

        t0 = time.perf_counter()
        # Chat ping when we have a model (real validate_connection).
        if model_name and provider != "local":
            try:
                from infra.llm.factory import create_llm_client
                from infra.llm.schemas import LLMConfig
                from core.harness.infrastructure.infra_llm_adapter import InfraLLMAdapter

                known = {
                    "openai", "deepseek", "qwen", "xai", "lmstudio", "omlx", "vllm",
                    "openai_compatible", "ollama", "openrouter", "anthropic", "local",
                }
                cfg_provider = provider if provider in known else "openai_compatible"
                cfg = LLMConfig(
                    provider=cfg_provider,
                    api_key=adapter.api_key or "EMPTY",
                    base_url=base or None,
                    model=model_name,
                    timeout=10,
                    max_tokens=1,
                )
                client = create_llm_client(cfg)
                llm = InfraLLMAdapter(client, provider=cfg_provider, model=model_name)
                ok = await llm.validate_connection()
                latency_ms = int((time.perf_counter() - t0) * 1000)
                if ok:
                    return {
                        "success": True,
                        "available": True,
                        "latency_ms": latency_ms,
                        "message": "Connection successful",
                        "probe": "chat_ping",
                        "model": model_name,
                    }
                return {
                    "success": False,
                    "available": True,
                    "latency_ms": latency_ms,
                    "error": "validate_connection_failed",
                    "message": "Chat ping failed",
                    "probe": "chat_ping",
                    "model": model_name,
                }
            except Exception as e:
                latency_ms = int((time.perf_counter() - t0) * 1000)
                logging.getLogger(__name__).info(
                    "adapter test chat_ping failed id=%s: %s",
                    adapter_id,
                    e,
                    exc_info=True,
                )
                return {
                    "success": False,
                    "available": True,
                    "latency_ms": latency_ms,
                    "error": type(e).__name__,
                    "message": str(e)[:300],
                    "probe": "chat_ping",
                    "model": model_name,
                }

        # No model (or local without base): HTTP reachability only.
        import anyio

        probe = await anyio.to_thread.run_sync(
            lambda: self._probe_http_endpoint(base, adapter.api_key or "")
        )
        latency_ms = int((time.perf_counter() - t0) * 1000)
        if probe.get("ok"):
            return {
                "success": True,
                "available": True,
                "latency_ms": latency_ms,
                "message": "Endpoint reachable (models probe); configure a model for chat ping",
                "probe": "models",
                "detail": {k: v for k, v in probe.items() if k != "ok"},
            }
        return {
            "success": False,
            "available": True,
            "latency_ms": latency_ms,
            "error": "probe_failed",
            "message": str(probe.get("error") or "endpoint unreachable"),
            "probe": "models",
        }
    
    async def add_model(
        self,
        adapter_id: str,
        model_name: str,
        max_tokens: int = 4096,
        temperature: float = 0.7,
        enabled: bool = True
    ) -> bool:
        """Add model to adapter。

        Args:
            adapter_id: adapter 标识。
            model_name: model_name 参数。
            max_tokens: max_tokens 参数。
            temperature: temperature 参数。
            enabled: 是否启用。
        """
        adapter = self._adapters.get(adapter_id)
        if not adapter:
            return False
        
        model_config = {
            "name": model_name,
            "enabled": enabled,
            "max_tokens": max_tokens,
            "temperature": temperature
        }
        
        adapter.models.append(model_config)
        adapter.updated_at = datetime.now(timezone.utc)
        try:
            if self._execution_store:
                await self._execution_store.upsert_adapter({"adapter_id": adapter.id, "name": adapter.name, "provider": adapter.provider, "status": adapter.status, "api_key": adapter.api_key, "api_base_url": adapter.api_base_url, "models": adapter.models, "rate_limit": adapter.rate_limit, "retry_config": adapter.retry_config, "metadata": adapter.metadata, "description": adapter.description, "organization_id": adapter.organization_id})
        except Exception as e:
            logging.debug(str(e), exc_info=True)
        
        return True
    
    async def remove_model(self, adapter_id: str, model_name: str) -> bool:
        """Remove model from adapter。

        Args:
            adapter_id: adapter 标识。
            model_name: model_name 参数。
        """
        adapter = self._adapters.get(adapter_id)
        if not adapter:
            return False
        
        adapter.models = [m for m in adapter.models if m["name"] != model_name]
        adapter.updated_at = datetime.now(timezone.utc)
        try:
            if self._execution_store:
                await self._execution_store.upsert_adapter({"adapter_id": adapter.id, "name": adapter.name, "provider": adapter.provider, "status": adapter.status, "api_key": adapter.api_key, "api_base_url": adapter.api_base_url, "models": adapter.models, "rate_limit": adapter.rate_limit, "retry_config": adapter.retry_config, "metadata": adapter.metadata, "description": adapter.description, "organization_id": adapter.organization_id})
        except Exception as e:
            logging.debug(str(e), exc_info=True)
        
        return True
    
    async def record_call(
        self,
        adapter_id: str,
        model: str,
        status: str,
        duration_ms: float,
        tokens: Dict[str, int],
        error: Optional[str] = None
    ) -> str:
        """Record call。

        Args:
            adapter_id: adapter 标识。
            model: 模型名。
            status: status 参数。
            duration_ms: duration_ms 参数。
            tokens: tokens 参数。
            error: error 参数。
        """
        call_id = f"call-{uuid.uuid4().hex[:8]}"
        
        call = CallRecord(
            id=call_id,
            adapter_id=adapter_id,
            model=model,
            status=status,
            duration_ms=duration_ms,
            tokens=tokens,
            error=error,
            timestamp=datetime.now(timezone.utc)
        )
        
        self._call_history[adapter_id].append(call)
        
        # Update stats
        stats = self._call_stats[adapter_id]
        stats.total_calls += 1
        if status == "success":
            stats.success_count += 1
        else:
            stats.failed_count += 1
        stats.tokens_used += tokens.get("total", 0)
        
        return call_id
    
    async def get_call_stats(self, adapter_id: str) -> Optional[CallStats]:
        """Get call statistics。

        Args:
            adapter_id: adapter 标识。
        """
        return self._call_stats.get(adapter_id)
    
    async def get_call_history(
        self,
        adapter_id: str,
        limit: int = 100,
        offset: int = 0
    ) -> List[CallRecord]:
        """Get call history。

        Args:
            adapter_id: adapter 标识。
            limit: 返回条数上限。
            offset: 分页偏移。
        """
        history = self._call_history.get(adapter_id, [])
        return history[offset:offset + limit]
    
    async def get_model_distribution(self, adapter_id: str) -> Dict[str, Dict[str, Any]]:
        """Get model call distribution。

        Args:
            adapter_id: adapter 标识。
        """
        history = self._call_history.get(adapter_id, [])
        distribution: Dict[str, Dict[str, Any]] = {}
        
        for call in history:
            if call.model not in distribution:
                distribution[call.model] = {"calls": 0, "percentage": 0.0}
            distribution[call.model]["calls"] += 1
        
        total = sum(d["calls"] for d in distribution.values())
        if total > 0:
            for model_data in distribution.values():
                model_data["percentage"] = model_data["calls"] / total
        
        return distribution
    
    def get_adapter_count(self) -> Dict[str, int]:
        """Get adapter count by status"""
        return {
            "total": len(self._adapters),
            "active": sum(1 for a in self._adapters.values() if a.status == "active"),
            "disabled": sum(1 for a in self._adapters.values() if a.status == "disabled"),
            "error": sum(1 for a in self._adapters.values() if a.status == "error")
        }
