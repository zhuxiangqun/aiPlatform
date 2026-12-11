"""Bounded shadow dispatcher + optional HTTP drain worker.

默认 enabled=false：try_enqueue 记 drop=disabled，不启 worker。
启用且配置 endpoint 后，后台线程异步 ``DecisionClient.score``；不阻塞主路径。
DomainRouter.classify 仍未挂钩。
"""

from __future__ import annotations

import logging
import threading
import time
from collections import deque
from typing import Any, Deque, Dict, Optional

from core.harness.decision_shadow.audit import redact_payload
from core.harness.decision_shadow.client import DecisionClient
from core.harness.decision_shadow.config import (
    DecisionShadowConfig,
    load_decision_shadow_config,
)

logger = logging.getLogger(__name__)

_DISPATCHER: Optional["ShadowDispatcher"] = None
_DISPATCHER_LOCK = threading.Lock()


class ShadowDispatcher:
    """进程内有界队列；启用时后台消费并调用 Ollaya HTTP。"""

    def __init__(self, config: Optional[DecisionShadowConfig] = None):
        """初始化。

        Args:
            config: 可选覆盖配置；默认 load_decision_shadow_config()。
        """
        self._config = config or load_decision_shadow_config()
        self._client = DecisionClient(self._config)
        self._queue: Deque[Dict[str, Any]] = deque()
        self._lock = threading.Lock()
        self._drops: Dict[str, int] = {
            "disabled": 0,
            "queue_full": 0,
            "not_sampled": 0,
            "error": 0,
            "timeout": 0,
            "endpoint_empty": 0,
            "endpoint_down": 0,
            "http_error": 0,
            "invalid_payload": 0,
        }
        self._enqueue_attempts = 0
        self._enqueued = 0
        self._scored = 0
        self._agree = 0
        self._disagree = 0
        self._last_score: Dict[str, Any] = {}
        self._started_at = time.time()
        self._stop = threading.Event()
        self._worker: Optional[threading.Thread] = None
        self._worker_lock = threading.Lock()
        if self._config.enabled:
            self._ensure_worker()

    @property
    def config(self) -> DecisionShadowConfig:
        """当前配置。"""
        return self._config

    def try_enqueue(self, payload: Dict[str, Any]) -> bool:
        """非阻塞入队；仅 accepted=True 时进入队列。

        Args:
            payload: 载荷 dict。
        """
        with self._lock:
            self._enqueue_attempts += 1
            cfg = self._config
            if not cfg.enabled:
                self._drops["disabled"] = int(self._drops.get("disabled", 0)) + 1
                return False
            try:
                rate = float(cfg.sample_rate)
                if rate <= 0.0:
                    self._drops["not_sampled"] = int(self._drops.get("not_sampled", 0)) + 1
                    return False
                if rate < 1.0:
                    token = str(
                        payload.get("query_hash") or payload.get("trace_id") or ""
                    )
                    bucket = (hash(token) % 10_000) / 10_000.0 if token else 0.0
                    if bucket >= rate:
                        self._drops["not_sampled"] = (
                            int(self._drops.get("not_sampled", 0)) + 1
                        )
                        return False

                record = redact_payload(payload, store_raw_text=cfg.store_raw_text)
                record.setdefault("trigger", cfg.trigger)
                record.setdefault("model", cfg.model)
                # redact 可能丢掉 decision_state；允许白名单字段从原 payload 回填
                for k in (
                    "kind",
                    "rule_status",
                    "options",
                    "decision_state",
                    "answer_len",
                    "refetch_len",
                    "checks",
                    "candidates",
                    "domain_id_online",
                ):
                    if k not in record and k in payload:
                        record[k] = payload[k]

                if len(self._queue) >= max(1, int(cfg.queue_size)):
                    self._drops["queue_full"] = int(self._drops.get("queue_full", 0)) + 1
                    return False
                self._queue.append(record)
                self._enqueued += 1
            except Exception:
                logger.warning("decision_shadow try_enqueue failed", exc_info=True)
                self._drops["error"] = int(self._drops.get("error", 0)) + 1
                return False

        self._ensure_worker()
        return True

    def queue_depth(self) -> int:
        """当前队列深度。"""
        with self._lock:
            return len(self._queue)

    def _drain_once_for_tests(self) -> Optional[Dict[str, Any]]:
        """单测专用：同步消费一条（不依赖后台线程时序）。

        Returns:
            score 结果 dict；队列空则 None。
        """
        item = self._pop()
        if item is None:
            return None
        return self._score_and_record(item)

    def status(self) -> Dict[str, Any]:
        """运维快照（含 HTTP 计数）。"""
        cfg = self._config
        with self._lock:
            drops = dict(self._drops)
            depth = len(self._queue)
            enqueued = self._enqueued
            attempts = self._enqueue_attempts
            scored = self._scored
            agree = self._agree
            disagree = self._disagree
            last = dict(self._last_score)
        worker_alive = bool(self._worker and self._worker.is_alive())
        return {
            "ok": True,
            "enabled": bool(cfg.enabled),
            "sample_rate": cfg.sample_rate,
            "trigger": cfg.trigger,
            "queue_size": cfg.queue_size,
            "queue_depth": depth,
            "timeout_ms": cfg.timeout_ms,
            "endpoint_configured": bool(cfg.endpoint),
            "http_path": "api_decide" if cfg.endpoint else "none",
            "store_raw_text": bool(cfg.store_raw_text),
            "enqueue_attempts": attempts,
            "enqueued": enqueued,
            "scored": scored,
            "agree": agree,
            "disagree": disagree,
            "drops": drops,
            "last_score": last,
            "worker_alive": worker_alive,
            "classify_hook_wired": False,
            "uptime_s": round(time.time() - self._started_at, 1),
            "scope": "process",
            "honesty": (
                "HTTP /api/decide when enabled+endpoint; async drain; "
                "DomainRouter.classify NOT hooked; default enabled=false; "
                "≠ soft-audit replace; ≠ Go Phase 1b"
            ),
            "config": cfg.to_public_dict(),
        }

    def shutdown_for_tests(self) -> None:
        """单测：停 worker。"""
        self._stop.set()
        w = self._worker
        if w and w.is_alive():
            w.join(timeout=1.0)

    def _ensure_worker(self) -> None:
        if not self._config.enabled:
            return
        with self._worker_lock:
            if self._worker is not None and self._worker.is_alive():
                return
            self._stop.clear()
            t = threading.Thread(
                target=self._worker_loop,
                name="decision-shadow-drain",
                daemon=True,
            )
            self._worker = t
            t.start()

    def _worker_loop(self) -> None:
        while not self._stop.is_set():
            item = self._pop()
            if item is None:
                self._stop.wait(0.05)
                continue
            try:
                self._score_and_record(item)
            except Exception:
                logger.debug("decision_shadow worker score failed", exc_info=True)
                with self._lock:
                    self._drops["error"] = int(self._drops.get("error", 0)) + 1

    def _pop(self) -> Optional[Dict[str, Any]]:
        with self._lock:
            if not self._queue:
                return None
            return self._queue.popleft()

    def _score_and_record(self, item: Dict[str, Any]) -> Dict[str, Any]:
        result = self._client.score(item)
        online = str(
            item.get("rule_status") or item.get("domain_id_online") or ""
        ).strip()
        choice = str(result.get("shadow_choice") or "").strip()
        agree: Optional[bool] = None
        if result.get("ok") and online and choice:
            agree = choice == online

        with self._lock:
            if result.get("ok"):
                self._scored += 1
                if agree is True:
                    self._agree += 1
                elif agree is False:
                    self._disagree += 1
            else:
                reason = str(result.get("drop_reason") or "error")
                self._bump_drop(reason)
            snap = {
                "ok": bool(result.get("ok")),
                "shadow_choice": choice or None,
                "online": online or None,
                "agree_with_online": agree,
                "drop_reason": result.get("drop_reason"),
                "shadow_latency_ms": result.get("shadow_latency_ms"),
                "model": result.get("model"),
                "kind": item.get("kind"),
                "trigger": item.get("trigger"),
            }
            self._last_score = snap
        return result

    def _bump_drop(self, reason: str) -> None:
        key = reason
        if reason.startswith("http_"):
            key = "http_error"
        elif reason.startswith("api_error"):
            key = "http_error"
        elif reason not in self._drops:
            key = "error"
        self._drops[key] = int(self._drops.get(key, 0)) + 1


def get_shadow_dispatcher() -> ShadowDispatcher:
    """获取进程单例 dispatcher。"""
    global _DISPATCHER
    with _DISPATCHER_LOCK:
        if _DISPATCHER is None:
            _DISPATCHER = ShadowDispatcher()
        return _DISPATCHER


def reset_shadow_dispatcher_for_tests(
    config: Optional[DecisionShadowConfig] = None,
) -> ShadowDispatcher:
    """替换进程单例（仅单测）。

    Args:
        config: 测试配置。
    """
    global _DISPATCHER
    with _DISPATCHER_LOCK:
        old = _DISPATCHER
        if old is not None:
            try:
                old.shutdown_for_tests()
            except Exception:
                logger.debug("shutdown old dispatcher failed", exc_info=True)
        _DISPATCHER = ShadowDispatcher(config=config)
        return _DISPATCHER
