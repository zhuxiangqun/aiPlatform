"""Decision service client（Ollaya / typed-decision HTTP）。

默认无流量：须 ``enabled`` 且配置 ``endpoint`` 才发 POST ``/api/decide``。
失败只返回 drop_reason，不抛到主路径调用方。
"""

from __future__ import annotations

import json
import logging
import time
import urllib.error
import urllib.request
from typing import Any, Dict, List, Mapping, Optional, Sequence
from urllib.parse import urljoin

from core.harness.decision_shadow.config import DecisionShadowConfig

logger = logging.getLogger(__name__)

_DEFAULT_AUDIT_CRITERIA = {
    "trusted": "Answer is fully supported by refetch evidence; no overreach",
    "partial": "Partially grounded or mild overreach",
    "untrusted": "Ungrounded, illegal source, empty evidence, or conflicts evidence",
}


class DecisionClient:
    """Ollaya ``/api/decide`` 薄适配；HTTP 细节隔离在此。"""

    def __init__(self, config: DecisionShadowConfig):
        """初始化。

        Args:
            config: 影子配置（enabled / endpoint / timeout / model）。
        """
        self._config = config

    @property
    def configured(self) -> bool:
        """是否已配置非空 endpoint。"""
        return bool(self._config.endpoint)

    def decide_url(self) -> str:
        """解析 ``/api/decide`` 完整 URL。

        endpoint 可为 ``http://127.0.0.1:11435`` 或已含 ``/api/decide`` 的绝对路径。
        """
        raw = (self._config.endpoint or "").strip()
        if not raw:
            return ""
        if raw.rstrip("/").endswith("/api/decide"):
            return raw
        base = raw if raw.endswith("/") else raw + "/"
        return urljoin(base, "api/decide")

    def score(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """同步调用 Ollaya decide；失败返回 ``ok=False`` + drop_reason。

        Args:
            payload: 已脱敏的影子任务（含 kind / decision_state / options 等）。
        """
        if not self._config.enabled:
            return {"ok": False, "drop_reason": "disabled"}
        if not self.configured:
            return {"ok": False, "drop_reason": "endpoint_empty"}

        url = self.decide_url()
        model = str(self._config.model or "").strip() or "laya"
        body = build_decide_request(payload, model=model)
        if not body:
            return {"ok": False, "drop_reason": "invalid_payload"}

        timeout_s = max(0.05, float(self._config.timeout_ms) / 1000.0)
        t0 = time.perf_counter()
        try:
            raw = _http_post_json(url, body, timeout_s=timeout_s)
        except urllib.error.HTTPError as e:
            latency = int((time.perf_counter() - t0) * 1000)
            code = ""
            try:
                err_body = e.read().decode("utf-8", errors="replace")
                parsed = json.loads(err_body) if err_body else {}
                code = str(parsed.get("code") or "")
            except Exception:
                code = ""
            logger.debug(
                "DecisionClient HTTPError status=%s code=%s", e.code, code, exc_info=True
            )
            return {
                "ok": False,
                "drop_reason": f"http_{e.code}" + (f":{code}" if code else ""),
                "shadow_latency_ms": latency,
                "model": model,
            }
        except urllib.error.URLError as e:
            latency = int((time.perf_counter() - t0) * 1000)
            reason = "timeout" if "timed out" in str(e).lower() else "endpoint_down"
            logger.debug("DecisionClient URLError: %s", e, exc_info=True)
            return {
                "ok": False,
                "drop_reason": reason,
                "shadow_latency_ms": latency,
                "model": model,
            }
        except Exception as e:
            latency = int((time.perf_counter() - t0) * 1000)
            logger.debug("DecisionClient score failed: %s", e, exc_info=True)
            return {
                "ok": False,
                "drop_reason": "error",
                "shadow_latency_ms": latency,
                "model": model,
            }

        latency = int((time.perf_counter() - t0) * 1000)
        parsed = parse_decide_response(raw, question_id=_question_id_for(payload))
        if not parsed.get("ok"):
            parsed["shadow_latency_ms"] = latency
            parsed["model"] = model
            return parsed
        parsed["shadow_latency_ms"] = latency
        parsed["model"] = str(raw.get("model") or model)
        parsed["runtime_version"] = str(
            (raw.get("routing") or {}).get("model") or raw.get("model") or ""
        )
        return parsed


def build_decide_request(
    payload: Mapping[str, Any],
    *,
    model: str,
) -> Optional[Dict[str, Any]]:
    """把影子 payload 编成 Ollaya ``/api/decide`` 请求体。

    Args:
        payload: 脱敏后的任务字段。
        model: 模型名。
    """
    state = _resolve_state(payload)
    if not state:
        return None
    kind = str(payload.get("kind") or "")
    trigger = str(payload.get("trigger") or "")

    if kind == "answer_audit_tri_state" or trigger == "answer_audit":
        options = _as_str_list(payload.get("options")) or [
            "trusted",
            "partial",
            "untrusted",
        ]
        criteria = {
            opt: _DEFAULT_AUDIT_CRITERIA.get(opt, opt) for opt in options if opt
        }
        if len(criteria) < 2:
            return None
        return {
            "model": model,
            "state": state,
            "questions": {
                "audit_status": {
                    "type": "choice",
                    "instructions": (
                        "Judge answer trustworthiness from the evidence features only. "
                        "Do not invent facts beyond the state."
                    ),
                    "criteria": criteria,
                }
            },
            "keep_alive": "5m",
        }

    if kind == "factory_blame" or trigger == "factory_blame":
        candidates = _as_str_list(payload.get("candidates"))
        if len(candidates) < 2:
            return None
        labels = payload.get("candidate_labels")
        label_map = labels if isinstance(labels, dict) else {}
        criteria = {
            c: str(label_map.get(c) or f"Responsible stage agent {c}")
            for c in candidates[:64]
        }
        return {
            "model": model,
            "state": state,
            "questions": {
                "owner_agent": {
                    "type": "choice",
                    "instructions": (
                        "Pick ONE factory stage agent_id responsible for the true-test "
                        "failures. Use evidence in state only; do not invent facts."
                    ),
                    "criteria": criteria,
                }
            },
            "keep_alive": "5m",
        }

    candidates = _as_str_list(payload.get("candidates"))
    if len(candidates) >= 2:
        criteria = {c: f"Domain {c}" for c in candidates[:64]}
        return {
            "model": model,
            "state": state,
            "questions": {
                "domain_id": {
                    "type": "choice",
                    "instructions": "Which registered domain best matches this query?",
                    "criteria": criteria,
                }
            },
            "keep_alive": "5m",
        }

    # 兜底：无候选时不做无效 choice
    return None


def parse_decide_response(
    raw: Mapping[str, Any],
    *,
    question_id: str,
) -> Dict[str, Any]:
    """解析 ``/api/decide`` 响应为 shadow_choice / probs。

    Args:
        raw: JSON 对象。
        question_id: 问题键（audit_status / domain_id）。
    """
    if not isinstance(raw, Mapping):
        return {"ok": False, "drop_reason": "bad_response"}
    if raw.get("error"):
        return {
            "ok": False,
            "drop_reason": f"api_error:{raw.get('code') or 'unknown'}",
        }
    answers = raw.get("answers")
    if not isinstance(answers, Mapping):
        return {"ok": False, "drop_reason": "no_answers"}
    ans = answers.get(question_id)
    if not isinstance(ans, Mapping):
        # 取第一个 choice 答案
        for _k, v in answers.items():
            if isinstance(v, Mapping) and v.get("type") == "choice":
                ans = v
                break
    if not isinstance(ans, Mapping) or ans.get("type") != "choice":
        return {"ok": False, "drop_reason": "no_choice_answer"}
    choice = str(ans.get("choice") or "").strip()
    probs = ans.get("probabilities")
    if not choice:
        return {"ok": False, "drop_reason": "empty_choice"}
    out: Dict[str, Any] = {
        "ok": True,
        "shadow_choice": choice,
        "probs": probs if isinstance(probs, dict) else {},
        "confidence": ans.get("confidence"),
    }
    return out


def _question_id_for(payload: Mapping[str, Any]) -> str:
    kind = str(payload.get("kind") or "")
    trigger = str(payload.get("trigger") or "")
    if kind == "answer_audit_tri_state" or trigger == "answer_audit":
        return "audit_status"
    if kind == "factory_blame" or trigger == "factory_blame":
        return "owner_agent"
    return "domain_id"


def _resolve_state(payload: Mapping[str, Any]) -> str:
    state = payload.get("decision_state")
    if isinstance(state, str) and state.strip():
        return state.strip()[:8000]
    redacted = payload.get("query_redacted")
    if isinstance(redacted, str) and redacted.strip():
        return redacted.strip()[:8000]
    qh = str(payload.get("query_hash") or "").strip()
    if qh:
        return f"query_hash={qh}; query_len={payload.get('query_len', '')}"
    return ""


def _as_str_list(value: Any) -> List[str]:
    if isinstance(value, Sequence) and not isinstance(value, (str, bytes)):
        return [str(x).strip() for x in value if str(x).strip()]
    return []


def _http_post_json(
    url: str,
    body: Dict[str, Any],
    *,
    timeout_s: float,
) -> Dict[str, Any]:
    """POST JSON；返回解析后的 dict。

    Args:
        url: 完整 URL。
        body: 请求体。
        timeout_s: 超时秒。
    """
    data = json.dumps(body, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json", "Accept": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout_s) as resp:
        raw = resp.read().decode("utf-8", errors="replace")
    parsed = json.loads(raw) if raw else {}
    if not isinstance(parsed, dict):
        raise ValueError("decide response not an object")
    return parsed
