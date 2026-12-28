"""Ollaya decision_shadow：/api/decide 请求编解码 + mock HTTP（纯单测，不触网）。"""
from __future__ import annotations

import json

import core.harness.decision_shadow.client as ds_client
from core.harness.decision_shadow import (
    DecisionClient,
    DecisionShadowConfig,
    build_decide_request,
    parse_decide_response,
    reset_shadow_dispatcher_for_tests,
)


def test_decide_url_joins_api_decide():
    c = DecisionClient(DecisionShadowConfig(endpoint="http://127.0.0.1:11435"))
    assert c.decide_url() == "http://127.0.0.1:11435/api/decide"
    c2 = DecisionClient(
        DecisionShadowConfig(endpoint="http://127.0.0.1:11435/api/decide")
    )
    assert c2.decide_url().endswith("/api/decide")


def test_build_decide_request_answer_audit_choice():
    body = build_decide_request(
        {
            "kind": "answer_audit_tri_state",
            "trigger": "answer_audit",
            "decision_state": "rule_status=partial\nchecks=citation_ids=ok",
            "options": ["trusted", "partial", "untrusted"],
            "menu_nav": True,
            "has_brief": False,
        },
        model="laya",
    )
    assert body is not None
    assert body["model"] == "laya"
    assert "rule_status=" in body["state"] or "checks=" in body["state"]
    qs = body["questions"]
    q = qs["audit_status"]
    assert q["type"] == "choice"
    assert set(q["criteria"].keys()) == {"trusted", "partial", "untrusted"}
    # 工厂同构多轴
    assert qs["primary_concern"]["type"] == "choice"
    assert "menu_miss" in qs["primary_concern"]["criteria"]
    assert qs["passable"]["type"] == "noul"
    assert qs["review_risk"]["type"] == "score"
    assert "menu/navigation" in q["instructions"]


def test_build_decide_request_rejects_empty_state():
    assert build_decide_request({"kind": "answer_audit_tri_state"}, model="laya") is None


def test_parse_decide_response_choice():
    raw = {
        "model": "laya",
        "answers": {
            "audit_status": {
                "type": "choice",
                "choice": "partial",
                "confidence": 0.7,
                "probabilities": {"trusted": 0.1, "partial": 0.7, "untrusted": 0.2},
            },
            "primary_concern": {
                "type": "choice",
                "choice": "menu_miss",
                "confidence": 0.8,
            },
            "passable": {"type": "noul", "noul": 0.32},
            "review_risk": {"type": "score", "score": 0.71},
        },
    }
    out = parse_decide_response(raw, question_id="audit_status")
    assert out["ok"] is True
    assert out["shadow_choice"] == "partial"
    assert out["probs"]["partial"] == 0.7
    assert out["primary_concern"] == "menu_miss"
    assert out["passable_noul"] == 0.32
    assert out["risk_score"] == 0.71


def test_independent_decide_requires_kind_and_state():
    from core.harness.decision_shadow import independent_decide

    assert independent_decide(kind="", decision_state="x")["drop_reason"] == "kind_empty"
    assert independent_decide(kind="answer_audit_tri_state", decision_state="")[
        "drop_reason"
    ] == "state_empty"


def test_independent_decide_uses_client(monkeypatch):
    from core.harness.decision_shadow import independent_decide
    from core.harness.decision_shadow.config import DecisionShadowConfig

    class _Fake:
        def __init__(self, cfg):
            assert cfg.enabled is True

        def score(self, payload):
            assert payload["kind"] == "answer_audit_tri_state"
            return {
                "ok": True,
                "shadow_choice": "partial",
                "confidence": 0.5,
                "probs": {"trusted": 0.2, "partial": 0.5, "untrusted": 0.3},
            }

    monkeypatch.setattr(
        "core.harness.decision_shadow.client.DecisionClient",
        _Fake,
    )
    monkeypatch.setattr(
        "core.harness.decision_shadow.config.load_decision_shadow_config",
        lambda: DecisionShadowConfig(endpoint="http://127.0.0.1:11435", model="laya"),
    )
    out = independent_decide(
        kind="answer_audit_tri_state",
        decision_state="rule_status=partial",
        options=["trusted", "partial", "untrusted"],
    )
    assert out["ok"] is True
    assert out["shadow_choice"] == "partial"


def test_build_decide_request_factory_blame_multi_question():
    body = build_decide_request(
        {
            "kind": "factory_blame",
            "trigger": "factory_blame",
            "decision_state": "FAILURES:\n- B1\nCANDIDATES:\nqa, eng",
            "candidates": ["qa_agent", "agent_engineer"],
            "candidate_labels": {"qa_agent": "QA", "agent_engineer": "Engineer"},
        },
        model="laya",
    )
    assert body is not None
    qs = body["questions"]
    assert qs["owner_agent"]["type"] == "choice"
    assert set(qs["owner_agent"]["criteria"].keys()) == {
        "qa_agent",
        "agent_engineer",
    }
    assert qs["primary_concern"]["type"] == "choice"
    assert "missing_capability" in qs["primary_concern"]["criteria"]
    assert qs["passable"]["type"] == "noul"
    assert qs["review_risk"]["type"] == "score"


def test_build_decide_request_factory_hitl_prereview_multi_question():
    body = build_decide_request(
        {
            "kind": "factory_hitl_prereview",
            "trigger": "factory_hitl_prereview",
            "decision_state": "artifact=test_cases\nL0 findings:\n(none)",
            "candidates": ["approve", "revise", "reject"],
            "has_upstream": True,
        },
        model="laya",
    )
    assert body is not None
    qs = body["questions"]
    assert qs["hitl_action"]["type"] == "choice"
    assert set(qs["hitl_action"]["criteria"].keys()) == {"approve", "revise", "reject"}
    assert qs["primary_concern"]["type"] == "choice"
    assert "thin_spec" in qs["primary_concern"]["criteria"]
    assert "upstream_gap" in qs["primary_concern"]["criteria"]
    assert "upstream_mismatch" in qs["primary_concern"]["criteria"]
    assert "UPSTREAM" in qs["hitl_action"]["instructions"]
    assert qs["passable"]["type"] == "noul"
    assert qs["review_risk"]["type"] == "score"
    assert len(qs["review_risk"]["criteria"]) == 4


def test_build_decide_request_factory_hitl_prereview_root_stage_no_upstream():
    """首阶段无 input_artifacts：题面禁用 upstream_*，防空造「相对上游」。"""
    body = build_decide_request(
        {
            "kind": "factory_hitl_prereview",
            "trigger": "factory_hitl_prereview",
            "decision_state": "ROOT STAGE\ninput_artifacts=[]",
            "candidates": ["approve", "revise", "reject"],
            "has_upstream": False,
        },
        model="laya",
    )
    assert body is not None
    qs = body["questions"]
    crit = qs["primary_concern"]["criteria"]
    assert "upstream_gap" not in crit
    assert "upstream_mismatch" not in crit
    assert "thin_spec" in crit
    assert "NO upstream" in qs["hitl_action"]["instructions"]
    assert "never invent upstream" in qs["primary_concern"]["instructions"]


def test_parse_decide_response_factory_hitl_extras():
    raw = {
        "model": "laya",
        "answers": {
            "hitl_action": {
                "type": "choice",
                "choice": "revise",
                "confidence": 0.62,
                "probabilities": {"approve": 0.2, "revise": 0.55, "reject": 0.25},
            },
            "primary_concern": {
                "type": "choice",
                "choice": "weak_ac",
                "confidence": 0.5,
                "probabilities": {"none": 0.1, "weak_ac": 0.6, "thin_spec": 0.3},
            },
            "passable": {"type": "noul", "noul": 0.41},
            "review_risk": {
                "type": "score",
                "score": 0.58,
                "confidence": 0.7,
                "probabilities": {"0": 0.1, "1": 0.3, "2": 0.4, "3": 0.2},
            },
        },
    }
    out = parse_decide_response(raw, question_id="hitl_action")
    assert out["ok"] is True
    assert out["shadow_choice"] == "revise"
    assert out["confidence"] == 0.62
    assert out["primary_concern"] == "weak_ac"
    assert out["passable_noul"] == 0.41
    assert out["risk_score"] == 0.58
    assert out["probs"]["revise"] == 0.55


def test_score_http_success(monkeypatch):
    cfg = DecisionShadowConfig(
        enabled=True,
        endpoint="http://127.0.0.1:11435",
        model="laya",
        timeout_ms=200,
    )
    client = DecisionClient(cfg)

    def _fake_post(url, body, *, timeout_s):
        assert url.endswith("/api/decide")
        assert body["questions"]["audit_status"]["type"] == "choice"
        return {
            "model": "laya",
            "answers": {
                "audit_status": {
                    "type": "choice",
                    "choice": "trusted",
                    "confidence": 0.9,
                    "probabilities": {
                        "trusted": 0.9,
                        "partial": 0.05,
                        "untrusted": 0.05,
                    },
                }
            },
        }

    monkeypatch.setattr(ds_client, "_http_post_json", _fake_post)
    result = client.score(
        {
            "kind": "answer_audit_tri_state",
            "decision_state": "rule_status=trusted",
            "options": ["trusted", "partial", "untrusted"],
            "rule_status": "trusted",
        }
    )
    assert result["ok"] is True
    assert result["shadow_choice"] == "trusted"
    assert "shadow_latency_ms" in result


def test_score_endpoint_down(monkeypatch):
    cfg = DecisionShadowConfig(
        enabled=True, endpoint="http://127.0.0.1:9", timeout_ms=50
    )
    client = DecisionClient(cfg)
    URLError = getattr(ds_client, "urllib").error.URLError

    def _boom(url, body, *, timeout_s):
        raise URLError("Connection refused")

    monkeypatch.setattr(ds_client, "_http_post_json", _boom)
    result = client.score(
        {
            "kind": "answer_audit_tri_state",
            "decision_state": "x",
            "options": ["trusted", "partial", "untrusted"],
        }
    )
    assert result["ok"] is False
    assert result["drop_reason"] == "endpoint_down"


def test_score_http_error(monkeypatch):
    cfg = DecisionShadowConfig(
        enabled=True, endpoint="http://127.0.0.1:11435", timeout_ms=50
    )
    client = DecisionClient(cfg)
    HTTPError = getattr(ds_client, "urllib").error.HTTPError

    def _boom(url, body, *, timeout_s):
        raise HTTPError(
            "http://127.0.0.1:11435/api/decide",
            422,
            "Unprocessable",
            hdrs=None,
            fp=__import__("io").BytesIO(b'{"code":"TOO_MANY_OPTIONS"}'),
        )

    monkeypatch.setattr(ds_client, "_http_post_json", _boom)
    result = client.score(
        {
            "kind": "answer_audit_tri_state",
            "decision_state": "x",
            "options": ["trusted", "partial", "untrusted"],
        }
    )
    assert result["ok"] is False
    assert "http_422" in result["drop_reason"]


def test_drain_once_records_agree(monkeypatch):
    cfg = DecisionShadowConfig(
        enabled=True,
        endpoint="http://127.0.0.1:11435",
        sample_rate=1.0,
        queue_size=8,
        model="laya",
        timeout_ms=200,
    )
    d = reset_shadow_dispatcher_for_tests(cfg)

    def _fake_post(url, body, *, timeout_s):
        return {
            "answers": {
                "audit_status": {
                    "type": "choice",
                    "choice": "partial",
                    "confidence": 0.6,
                    "probabilities": {},
                }
            }
        }

    monkeypatch.setattr(ds_client, "_http_post_json", _fake_post)
    assert d.try_enqueue(
        {
            "kind": "answer_audit_tri_state",
            "rule_status": "partial",
            "decision_state": "rule_status=partial",
            "options": ["trusted", "partial", "untrusted"],
            "query_hash": "abc",
        }
    )
    out = d._drain_once_for_tests()
    assert out is not None
    assert out["ok"] is True
    st = d.status()
    assert st["scored"] >= 1
    assert st["agree"] >= 1
    assert st["last_score"]["agree_with_online"] is True
    assert st["http_path"] == "api_decide"
    d.shutdown_for_tests()
