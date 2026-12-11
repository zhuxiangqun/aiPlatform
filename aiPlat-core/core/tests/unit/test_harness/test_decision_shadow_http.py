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
        },
        model="laya",
    )
    assert body is not None
    assert body["model"] == "laya"
    assert body["state"].startswith("rule_status=")
    q = body["questions"]["audit_status"]
    assert q["type"] == "choice"
    assert set(q["criteria"].keys()) == {"trusted", "partial", "untrusted"}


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
            }
        },
    }
    out = parse_decide_response(raw, question_id="audit_status")
    assert out["ok"] is True
    assert out["shadow_choice"] == "partial"
    assert out["probs"]["partial"] == 0.7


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
