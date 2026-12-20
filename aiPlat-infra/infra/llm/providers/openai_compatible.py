"""
OpenAI-compatible LLM client — supports any provider using the OpenAI API protocol.

Supported providers (via base_url config):
- OpenAI (default: https://api.openai.com/v1)
- DeepSeek (base_url: https://api.deepseek.com)
- Qwen / DashScope (base_url: https://dashscope.aliyuncs.com/compatible-mode/v1)
- LM Studio / oMLX / vLLM / llama.cpp server (base_url: http://localhost:xxxx/v1)
"""

from __future__ import annotations

import time
from typing import List, AsyncIterator
from ..base import LLMClient
from ..schemas import ChatRequest, ChatResponse, StreamChunk, LLMConfig
import logging


class OpenAICompatibleClient(LLMClient):
    """Generic client for any OpenAI-compatible API.

    Credential rotation (transparent): when the provider has multiple API keys
    configured via ``{PROVIDER}_KEYS=k1,k2,k3``, this client rotates keys on
    429 / 403 / timeout via infra ``CredentialPool``. Single-key setups keep the
    exact previous behavior (``config.api_key``), so this change is backward
    compatible and invisible to callers.
    """
    def __init__(self, config: LLMConfig):
        """初始化。

        Args:
            config: config 参数。
        """
        self.config = config
        self._client = None
        self._cost_stats = {
            "prompt_tokens": 0,
            "completion_tokens": 0,
            "total_tokens": 0,
        }
        self._pool = None
        self._current_key = None
        # ── Credential pool wiring (only active for multi-key providers) ──
        try:
            provider = (config.provider or "").lower()
            if provider:
                from infra.management.model.credential_pool import get_credential_pool
                pool = get_credential_pool(provider)
                if pool.key_count > 1:
                    self._pool = pool
        except Exception:
            # single-key mode — unchanged behavior (config.api_key)
            self._pool = None

    def _get_keep_alive(self) -> str | None:
        """Ollama keep_alive for local models (API providers → None).

        Historical bug: ``local_hot → "-1"`` pinned models forever and wedged
        16GB Apple Silicon once a generate hung (single-flight llama-server).

        Policy (config/env overridable):
        - ``AIPLAT_OLLAMA_KEEP_ALIVE`` if set (``0`` / ``30`` / ``-1`` / ``60s`` …)
        - else ≤24GB RAM → ``0`` (unload immediately after each call)
        - else → ``60`` (short warm cache, never forever)
        """
        try:
            import os as _os
            provider = (getattr(self.config, "provider", "") or "").lower()
            if provider not in ("ollama", "lmstudio", "omlx"):
                # Still allow derive for unknown local OpenAI-compatible hosts
                pass
            from infra.management.model.manager import _derive_model_state

            class _M:
                pass

            m = _M()
            m.provider = getattr(self.config, "provider", "") or ""
            m.name = getattr(self.config, "model", "") or ""
            m.size = 0
            ds = _derive_model_state(m)
            if ds not in ("local_hot", "local_cold"):
                return None

            env_ka = (_os.getenv("AIPLAT_OLLAMA_KEEP_ALIVE") or "").strip()
            if env_ka:
                return env_ka

            # LLMConfig.ollama_keep_alive default is "60s" — honor explicit non-forever values.
            cfg_ka = str(getattr(self.config, "ollama_keep_alive", "") or "").strip()
            if cfg_ka and cfg_ka not in ("-1", "forever", "infinite"):
                # On ≤24GB still force unload-after-call unless operator set env above.
                ram_gb = 0.0
                try:
                    import psutil

                    ram_gb = float(psutil.virtual_memory().total) / (1024 ** 3)
                except Exception:
                    ram_gb = 0.0
                if ram_gb > 0 and ram_gb <= 24.0:
                    return "0"
                return cfg_ka

            ram_gb = 0.0
            try:
                import psutil

                ram_gb = float(psutil.virtual_memory().total) / (1024 ** 3)
            except Exception:
                ram_gb = 0.0
            # 16–24GB unified-memory laptops: never pin; unload after each call.
            if ram_gb > 0 and ram_gb <= 24.0:
                return "0"
            return "60"
        except Exception:
            logging.getLogger(__name__).debug("swallowing non-critical exception", exc_info=True)
        return None

    def _get_extra_body(self) -> dict:
        """Return extra_body dict with keep_alive, or empty dict for API models."""
        _ka = self._get_keep_alive()
        return {"keep_alive": _ka} if _ka else {}

    def _resolve_api_key(self) -> str:
        """Return the active API key — pool key when rotating, else static config key."""
        if self._pool is not None:
            if self._current_key is None:
                self._current_key = self._pool.next()
            return self._current_key
        return self.config.api_key

    @staticmethod
    def _is_rotatable_error(e: Exception) -> bool:
        """True for errors that warrant switching to another API key (429/403/401/timeout)."""
        try:
            import openai
            if isinstance(e, (openai.RateLimitError, openai.AuthenticationError,
                              openai.PermissionDeniedError, openai.APITimeoutError)):
                return True
        except Exception:  # noqa: optional-error-detection
            pass
        if isinstance(e, TimeoutError):
            return True
        msg = str(e).lower()
        return any(k in msg for k in ("rate limit", "429", "403", "401",
                                      "timeout", "timed out"))

    @staticmethod
    def _extract_retry_after(e: Exception) -> float:
        """Best-effort parse of Retry-After header (seconds); 0 if absent."""
        resp = getattr(e, "response", None)
        if resp is not None:
            try:
                ra = resp.headers.get("retry-after")
                if ra:
                    return float(ra)
            except Exception:  # noqa: optional-header-parse
                pass

    def _rotate_key(self, e: Exception) -> None:
        """Cool down the current key and switch to the next available one."""
        if self._pool is None:
            return
        self._pool.mark_rate_limited(self._current_key, self._extract_retry_after(e))
        self._current_key = self._pool.next()
        self._client = None  # force rebuild with the new key

    def _get_client(self):
        if self._client is None:
            import openai
            import httpx
            base_url = self.config.base_url or None
            # Normalize: Ollama/LM Studio/oMLX may lack /v1 suffix
            if base_url and not base_url.rstrip("/").endswith("/v1"):
                provider = (self.config.provider or "").lower()
                if provider in ("ollama", "lmstudio", "omlx", "vllm"):
                    base_url = base_url.rstrip("/") + "/v1"
            timeout_sec = self.config.timeout or 30
            self._client = openai.OpenAI(
                api_key=self._resolve_api_key(),
                base_url=base_url,
                timeout=httpx.Timeout(timeout=timeout_sec, connect=5.0),
            )
        return self._client

    def _execute_chat(self, client, request: ChatRequest) -> ChatResponse:
        """Core chat call — factored out so the retry loop can swap auth after failures."""
        start = time.time()

        messages = [{"role": m.role, "content": m.content} for m in request.messages]

        create_kwargs: dict = dict(
            model=request.model,
            messages=messages,
            temperature=request.temperature,
            max_tokens=request.max_tokens,
            top_p=request.top_p,
            stop=request.stop,
            stream=False,
        )
        if request.timeout:
            import httpx
            create_kwargs["timeout"] = httpx.Timeout(timeout=request.timeout, connect=5.0)
        # Structured JSON hard-decode (OpenAI / DeepSeek / Qwen / compatible locals)
        if getattr(request, "response_format", None):
            create_kwargs["response_format"] = request.response_format
        # Dynamic keep_alive based on model deployment state (v3)
        _ka = self._get_keep_alive()
        if _ka:
            create_kwargs["extra_body"] = {"keep_alive": _ka}
        response = client.chat.completions.create(**create_kwargs)

        latency = time.time() - start
        resp = response.choices[0].message
        usage = response.usage

        # usage may be a CompletionUsage object (openai) or a dict (DeepSeek)
        prompt_tokens = getattr(usage, 'prompt_tokens', usage.get('prompt_tokens', 0) if hasattr(usage, 'get') else 0)
        completion_tokens = getattr(usage, 'completion_tokens', usage.get('completion_tokens', 0) if hasattr(usage, 'get') else 0)
        total_tokens = getattr(usage, 'total_tokens', usage.get('total_tokens', 0) if hasattr(usage, 'get') else 0)

        self._cost_stats["prompt_tokens"] += prompt_tokens
        self._cost_stats["completion_tokens"] += completion_tokens
        self._cost_stats["total_tokens"] += total_tokens

        # ── Liveness signal for credential pool ──
        if self._pool is not None and self._current_key is not None:
            self._pool.mark_success(self._current_key)

        content = resp.content or ""
        # DeepSeek reasoner / v4-pro: CoT may fill max_tokens while content stays empty
        # (run-69d821: finish_reason=length, content='', completion_tokens=4096).
        reasoning = getattr(resp, "reasoning_content", None) or ""
        finish_reason = response.choices[0].finish_reason
        if not str(content).strip() and reasoning:
            # Prefer not to ship raw CoT as user-visible code; surface a clear empty
            # so callers can retry with higher max_tokens / non-reasoner model.
            import logging as _logging
            _logging.getLogger(__name__).warning(
                "LLM empty content with reasoning_content model=%s finish=%s "
                "completion_tokens=%s reasoning_len=%s",
                response.model, finish_reason, completion_tokens, len(str(reasoning)),
            )

        return ChatResponse(
            id=response.id,
            model=response.model,
            content=content,
            role=resp.role,
            usage={
                "prompt_tokens": prompt_tokens,
                "completion_tokens": completion_tokens,
                "total_tokens": total_tokens,
            },
            finish_reason=finish_reason,
            latency=latency,
        )

    def chat(self, request: ChatRequest) -> ChatResponse:
        """chat。

        Args:
            request: FastAPI Request。
        """
        max_attempts = self._pool.key_count if self._pool else 1
        last_exc: Exception | None = None
        for attempt in range(max_attempts):
            try:
                client = self._get_client()
                return self._execute_chat(client, request)
            except Exception as e:
                # Preserve the first seen exception for non-rotatable cases
                if last_exc is None:
                    last_exc = e
                if attempt < max_attempts - 1 and self._is_rotatable_error(e):
                    self._rotate_key(e)
                    continue
                raise RuntimeError(f"OpenAI API error: {e}")

        raise RuntimeError(f"OpenAI API error: {last_exc}")

    async def achat(self, request: ChatRequest) -> ChatResponse:
        """achat。

        Args:
            request: FastAPI Request。
        """
        import asyncio
        return await asyncio.to_thread(self.chat, request)

    async def stream_chat(self, request: ChatRequest) -> AsyncIterator[StreamChunk]:
        """stream_chat。

        Args:
            request: FastAPI Request。
        """
        messages = [{"role": m.role, "content": m.content} for m in request.messages]
        max_attempts = self._pool.key_count if self._pool else 1
        last_exc: Exception | None = None

        for attempt in range(max_attempts):
            yielded_any = False
            try:
                client = self._get_client()
                stream_kwargs: dict = dict(
                    model=request.model,
                    messages=messages,
                    temperature=request.temperature,
                    max_tokens=request.max_tokens,
                    top_p=request.top_p,
                    stop=request.stop,
                    stream=True,
                    **self._get_extra_body(),
                )
                if getattr(request, "response_format", None):
                    stream_kwargs["response_format"] = request.response_format
                response = client.chat.completions.create(**stream_kwargs)
                for chunk in response:
                    if chunk.choices and chunk.choices[0].delta:
                        delta = chunk.choices[0].delta
                        yielded_any = True
                        yield StreamChunk(
                            content=delta.content or "",
                            finish_reason=chunk.choices[0].finish_reason,
                            delta=delta.content or "",
                        )
                if self._pool is not None and self._current_key is not None:
                    self._pool.mark_success(self._current_key)
                return
            except Exception as e:
                last_exc = e
                # Only rotate/retry if nothing was streamed yet — retrying after
                # partial output would duplicate content.
                if (not yielded_any) and attempt < max_attempts - 1 and self._is_rotatable_error(e):
                    self._rotate_key(e)
                    continue
                raise RuntimeError(f"OpenAI API error: {e}")

        if last_exc is not None:
            raise RuntimeError(f"OpenAI API error: {last_exc}")

    async def embed(self, texts: List[str]) -> List[List[float]]:
        """embed。

        Args:
            texts: texts 参数。
        """
        client = self._get_client()
        model_name = (getattr(self.config, "model", None) or "").strip()
        if not model_name:
            raise RuntimeError("embedding model is not configured")
        create_kwargs: dict = dict(model=model_name, input=texts)
        _ka = self._get_keep_alive()
        if _ka:
            create_kwargs["extra_body"] = {"keep_alive": _ka}
        response = client.embeddings.create(**create_kwargs)
        return [d.embedding for d in response.data]

    def count_tokens(self, text: str) -> int:
        """count_tokens。

        Args:
            text: text 参数。
        """
        return len(text) // 4

    def close(self) -> None:
        """Release httpx connection pool and client resources."""
        if self._client is not None:
            # Unload Ollama model before closing connection
            if (self.config.provider or "").lower() == "ollama":
                try:
                    import httpx
                    ollama_url = (self.config.base_url or "http://localhost:11434").rstrip("/").replace("/v1", "")
                    httpx.post(
                        f"{ollama_url}/api/generate",
                        json={"model": self.config.model, "keep_alive": 0},
                        timeout=5.0,
                    )
                except Exception:  # noqa: best-effort-unload
                    pass
            self._client = None

    @staticmethod
    def unload_ollama_models(ollama_base_url: str = "http://localhost:11434", timeout: float = 10.0) -> dict:
        """Unload all loaded Ollama models to free GPU/RAM. Returns status dict.

        Args:
            ollama_base_url: ollama_base_url 参数。
            timeout: 超时秒数。
        """
        result = {"unloaded": [], "errors": []}
        try:
            import httpx
            r = httpx.get(f"{ollama_base_url.rstrip('/')}/api/ps", timeout=5.0)
            r.raise_for_status()
            models = r.json().get("models", [])
            for m in models:
                model_name = m.get("name", m.get("model", ""))
                if not model_name:
                    continue
                try:
                    ur = httpx.post(
                        f"{ollama_base_url.rstrip('/')}/api/generate",
                        json={"model": model_name, "keep_alive": 0},
                        timeout=timeout,
                    )
                    if ur.status_code < 400:
                        result["unloaded"].append(model_name)
                    else:
                        result["errors"].append(f"{model_name}: HTTP {ur.status_code}")
                except Exception as exc:
                    result["errors"].append(f"{model_name}: {exc}")
        except Exception as exc:
            result["errors"].append(f"list models failed: {exc}")
        return result

    def get_metrics(self) -> dict:
        """获取 metrics。
        """
        metrics = dict(self._cost_stats)
        # Observability: surface credential-pool health when rotation is active.
        if self._pool is not None:
            try:
                metrics["credential_pool"] = self._pool.status()
            except Exception:  # noqa: metrics-non-critical
                pass
        return metrics


# Backward-compat aliases
OpenAIClient = OpenAICompatibleClient
DeepSeekClient = OpenAICompatibleClient
