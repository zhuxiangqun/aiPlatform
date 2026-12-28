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
    "trusted": (
        "Fully supported by REFETCH EVIDENCE; answers the QUESTION; no overreach"
    ),
    "partial": (
        "Partially grounded, mild overreach, or incomplete vs QUESTION"
    ),
    "untrusted": (
        "Ungrounded, conflicts REFETCH, wrong scope/menu, or invents facts"
    ),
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
            reason = "timeout" if _is_timeout_exc(e) else "endpoint_down"
            logger.debug("DecisionClient URLError: %s", e, exc_info=True)
            return {
                "ok": False,
                "drop_reason": reason,
                "shadow_latency_ms": latency,
                "model": model,
            }
        except Exception as e:
            latency = int((time.perf_counter() - t0) * 1000)
            # http.client / socket 有时直接抛 TimeoutError，未被包成 URLError
            reason = "timeout" if _is_timeout_exc(e) else "error"
            logger.debug("DecisionClient score failed: %s", e, exc_info=True)
            return {
                "ok": False,
                "drop_reason": reason,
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
        # 与工厂 HITL 同构：多轴 typed decide（choice + concern + noul + score）
        has_brief = bool(payload.get("has_brief"))
        menu_nav = bool(payload.get("menu_nav"))
        action_instructions = (
            "Independent answer audit (does not rewrite the answer). "
            "Same evidence roles as state: QUESTION + ANSWER UNDER REVIEW + "
            "REFETCH EVIDENCE. Typed judge — does the answer fulfill the "
            "QUESTION using only REFETCH? Do not invent facts."
        )
        if menu_nav:
            action_instructions += (
                " This is a menu/navigation question: prefer untrusted when "
                "the answer points at a current-page near-miss instead of the "
                "management menu entry (e.g. factory「团队配置」≠「新建团队」)."
            )
        if not has_brief and menu_nav:
            action_instructions += (
                " REFETCH has no brief/menu catalog — do not endorse."
            )
        concern_instructions = (
            "Pick the SINGLE main concern explaining your audit_status. "
            "If audit_status is trusted → choose none. "
            "If audit_status is partial or untrusted → MUST NOT choose none; "
            "prefer wrong_scope / menu_miss when the answer uses the wrong page "
            "or invents a create entry; else overclaim / conflict / "
            "thin_evidence / other. Do not invent facts beyond state."
        )
        return {
            "model": model,
            "state": state,
            "questions": {
                "audit_status": {
                    "type": "choice",
                    "instructions": action_instructions,
                    "criteria": criteria,
                },
                "primary_concern": {
                    "type": "choice",
                    "instructions": concern_instructions,
                    "criteria": {
                        "none": "Only when trusted: no material concern",
                        "wrong_scope": (
                            "Wrong page/scope — local near-miss or misses "
                            "cross-page menu facts"
                        ),
                        "menu_miss": (
                            "Wrong create/find entry (e.g. factory team "
                            "config vs Teams「新建团队」)"
                        ),
                        "overclaim": "Claims beyond REFETCH EVIDENCE",
                        "conflict": "Contradicts REFETCH EVIDENCE",
                        "thin_evidence": "REFETCH too thin to endorse",
                        "other": "Other trust concern not listed",
                    },
                },
                "passable": {
                    "type": "noul",
                    "instructions": (
                        "Probability that this answer is passable for the "
                        "human to trust and act on (not perfect, but OK)."
                    ),
                    "criteria": {
                        "true": "Passable to trust / act",
                        "false": "Not passable; soft-flag or reject",
                    },
                },
                "review_risk": {
                    "type": "score",
                    "instructions": (
                        "How risky is trusting this answer as-is for the "
                        "user's next click / navigation?"
                    ),
                    "criteria": [
                        "Low risk — safe to trust",
                        "Mild issues — partial recommended",
                        "Material defects — untrusted likely",
                        "Severe / misleading — must untrusted",
                    ],
                },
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
        # 与 HITL/答审同构：owner choice + concern + noul + score
        return {
            "model": model,
            "state": state,
            "questions": {
                "owner_agent": {
                    "type": "choice",
                    "instructions": (
                        "Independent factory blame (does not rewrite tests). "
                        "Evidence roles in state: FAILURES + ARTIFACTS + CANDIDATES. "
                        "Pick ONE responsible stage agent_id. "
                        "Do not invent facts beyond state."
                    ),
                    "criteria": criteria,
                },
                "primary_concern": {
                    "type": "choice",
                    "instructions": (
                        "Pick the SINGLE main concern explaining why the chosen "
                        "owner_agent is responsible. Prefer wrong_impl / "
                        "missing_capability when the stage output is at fault; "
                        "flaky_assert when the failure is assertion/QA surface; "
                        "bad_handoff when upstream handoff caused the surface "
                        "failure but this agent still owns restart; "
                        "ambiguous_evidence when evidence is thin but this is "
                        "still the best pick; else other."
                    ),
                    "criteria": {
                        "wrong_impl": (
                            "Stage implementation/output is wrong vs contract"
                        ),
                        "missing_capability": (
                            "Stage output missing executable capability / artifact"
                        ),
                        "bad_handoff": (
                            "Upstream handoff gap; restart still from this owner"
                        ),
                        "flaky_assert": (
                            "Assertion/QA surface failure more than product logic"
                        ),
                        "ambiguous_evidence": (
                            "Evidence thin/ambiguous; best-effort owner pick"
                        ),
                        "other": "Other blame concern not listed",
                    },
                },
                "passable": {
                    "type": "noul",
                    "instructions": (
                        "Probability that restarting from this owner_agent is "
                        "passable (correct enough attribution, not perfect)."
                    ),
                    "criteria": {
                        "true": "Passable to restart from this owner",
                        "false": "Not passable; attribution too weak",
                    },
                },
                "review_risk": {
                    "type": "score",
                    "instructions": (
                        "How risky is restarting from this owner_agent if the "
                        "attribution is wrong?"
                    ),
                    "criteria": [
                        "Low risk — clear owner",
                        "Mild ambiguity — restart still OK",
                        "Material risk — may restart wrong stage",
                        "Severe — attribution likely wrong",
                    ],
                },
            },
            "keep_alive": "5m",
        }

    # 工厂 HITL 预审：行动 + 主因 + 可过关 noul + 风险 score（均为 typed，非自由文本）
    if kind == "factory_hitl_prereview" or trigger == "factory_hitl_prereview":
        labels = payload.get("candidate_labels")
        label_map = labels if isinstance(labels, dict) else {}
        # 首阶段（无 input_artifacts）禁止 upstream_* 题意，否则 Ollaya 会空造「相对上游」
        has_upstream = bool(payload.get("has_upstream"))
        action_criteria = {
            "approve": str(
                label_map.get("approve")
                or (
                    "Human may approve: fulfills upstream enough to proceed"
                    if has_upstream
                    else "Human may approve: artifact is coherent enough to proceed"
                )
            ),
            "revise": str(
                label_map.get("revise")
                or (
                    "Reject-with-feedback: gaps vs upstream or weak quality; not fatal"
                    if has_upstream
                    else "Ask human to reject-with-feedback for targeted fixes; not fatal"
                )
            ),
            "reject": str(
                label_map.get("reject")
                or (
                    "Material defects vs upstream or incoherent; human should reject and redo"
                    if has_upstream
                    else "Human should reject: material defects; redo the stage"
                )
            ),
        }
        if has_upstream:
            hitl_instructions = (
                "Advisory HITL only (does not auto-approve). "
                "Same evidence as generate: UPSTREAM (input_artifacts) + "
                "ARTIFACT UNDER REVIEW. Independent typed judge — "
                "does the artifact fulfill upstream? "
                "L0 notes are annotations only. Do not invent facts."
            )
            concern_instructions = (
                "Pick the SINGLE main concern explaining your hitl_action. "
                "If hitl_action is approve → choose none. "
                "If hitl_action is revise or reject → MUST NOT choose none; "
                "prefer upstream_gap / upstream_mismatch when the artifact "
                "fails to fulfill or contradicts UPSTREAM; else thin_spec / "
                "weak_ac / scope_unclear / incoherent / downstream_risk / other. "
                "Do not invent facts beyond state."
            )
            concern_criteria = {
                "none": "Only when approving: no material concern",
                "upstream_gap": (
                    "Missing or incomplete vs UPSTREAM input_artifacts "
                    "(requirements / constraints not fulfilled)"
                ),
                "upstream_mismatch": (
                    "Contradicts or drifts from UPSTREAM input_artifacts"
                ),
                "thin_spec": "Spec too thin / shell-like / missing substance",
                "weak_ac": "Acceptance criteria weak, vague, or untestable",
                "scope_unclear": "Scope / boundaries / non-goals unclear",
                "incoherent": "Internal inconsistency or contradictory claims",
                "downstream_risk": "Looks OK structurally but risky for later stages",
                "other": "Other quality concern not listed above",
            }
            passable_instructions = (
                "Probability that this artifact fulfills UPSTREAM enough "
                "for the human to approve and continue (not perfect, but passable)."
            )
            risk_instructions = (
                "How risky is approving this artifact as-is for downstream "
                "given UPSTREAM fulfillment?"
            )
        else:
            hitl_instructions = (
                "Advisory HITL only (does not auto-approve). "
                "This stage has NO upstream input_artifacts (root/first stage). "
                "Judge ARTIFACT UNDER REVIEW quality only "
                "(coherence / substance / acceptance criteria). "
                "Do NOT invent missing upstream requirements. "
                "L0 notes are annotations only. Do not invent facts."
            )
            concern_instructions = (
                "Pick the SINGLE main concern explaining your hitl_action. "
                "If hitl_action is approve → choose none. "
                "If hitl_action is revise or reject → MUST NOT choose none; "
                "choose thin_spec / weak_ac / scope_unclear / incoherent / "
                "downstream_risk / other. "
                "There is no UPSTREAM artifact — never invent upstream gaps. "
                "Do not invent facts beyond state."
            )
            concern_criteria = {
                "none": "Only when approving: no material concern",
                "thin_spec": "Spec too thin / shell-like / missing substance",
                "weak_ac": "Acceptance criteria weak, vague, or untestable",
                "scope_unclear": "Scope / boundaries / non-goals unclear",
                "incoherent": "Internal inconsistency or contradictory claims",
                "downstream_risk": "Looks OK structurally but risky for later stages",
                "other": "Other quality concern not listed above",
            }
            passable_instructions = (
                "Probability that this artifact is good enough for the human "
                "to approve and continue (not perfect, but passable)."
            )
            risk_instructions = (
                "How risky is approving this artifact as-is for downstream stages?"
            )
        return {
            "model": model,
            "state": state,
            "questions": {
                "hitl_action": {
                    "type": "choice",
                    "instructions": hitl_instructions,
                    "criteria": action_criteria,
                },
                "primary_concern": {
                    "type": "choice",
                    "instructions": concern_instructions,
                    "criteria": concern_criteria,
                },
                "passable": {
                    "type": "noul",
                    "instructions": passable_instructions,
                    "criteria": {
                        "true": "Passable for human approve / continue",
                        "false": "Not passable; needs revise or reject",
                    },
                },
                "review_risk": {
                    "type": "score",
                    "instructions": risk_instructions,
                    "criteria": [
                        "Low risk — safe to approve",
                        "Mild issues — revise recommended",
                        "Material defects — reject likely",
                        "Severe / blocking — must reject",
                    ],
                },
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
    # 工厂预审多题：附带 concern / noul / score（有则解析，无则忽略）
    if isinstance(answers, Mapping):
        concern = answers.get("primary_concern")
        if isinstance(concern, Mapping) and str(concern.get("type") or "") == "choice":
            c = str(concern.get("choice") or "").strip()
            if c:
                out["primary_concern"] = c
            cp = concern.get("probabilities")
            if isinstance(cp, dict) and cp:
                out["concern_probs"] = cp
            if concern.get("confidence") is not None:
                out["concern_confidence"] = concern.get("confidence")
        passable = answers.get("passable")
        if isinstance(passable, Mapping) and str(passable.get("type") or "") == "noul":
            try:
                pn = float(passable.get("noul"))
            except (TypeError, ValueError):
                pn = None
            if pn is not None:
                out["passable_noul"] = pn
        risk = answers.get("review_risk")
        if isinstance(risk, Mapping) and str(risk.get("type") or "") == "score":
            try:
                rs = float(risk.get("score"))
            except (TypeError, ValueError):
                rs = None
            if rs is not None:
                out["risk_score"] = rs
            if risk.get("confidence") is not None:
                out["risk_confidence"] = risk.get("confidence")
            rp = risk.get("probabilities")
            if isinstance(rp, dict):
                out["risk_probs"] = rp
            leg = risk.get("legend")
            if isinstance(leg, dict):
                out["risk_legend"] = leg
    return out


def _question_id_for(payload: Mapping[str, Any]) -> str:
    kind = str(payload.get("kind") or "")
    trigger = str(payload.get("trigger") or "")
    if kind == "answer_audit_tri_state" or trigger == "answer_audit":
        return "audit_status"
    if kind == "factory_blame" or trigger == "factory_blame":
        return "owner_agent"
    if kind == "factory_hitl_prereview" or trigger == "factory_hitl_prereview":
        return "hitl_action"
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


def _is_timeout_exc(exc: BaseException) -> bool:
    """识别超时（URLError / TimeoutError / socket.timeout / 文案含 timed out）。"""
    if isinstance(exc, TimeoutError):
        return True
    try:
        import socket
    except ImportError:  # noqa: optional-dependency
        socket = None  # type: ignore[assignment]
    if socket is not None and isinstance(exc, getattr(socket, "timeout", ())):
        return True
    text = str(exc).lower()
    if "timed out" in text or "timeout" in text:
        return True
    reason = getattr(exc, "reason", None)
    if reason is not None and reason is not exc:
        try:
            return _is_timeout_exc(reason)  # type: ignore[arg-type]
        except Exception:
            return "timed out" in str(reason).lower()
    return False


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
