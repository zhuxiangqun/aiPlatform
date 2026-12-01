"""Q1：生产 profile 强制 Redis lease（fail-closed）。"""

from __future__ import annotations

import pytest


def test_production_profile_forces_redis_backend(monkeypatch):
    from core.harness.execution import session_lease as sl

    monkeypatch.setenv("AIPLAT_PROFILE", "production")
    monkeypatch.delenv("AIPLAT_SESSION_LEASE_BACKEND", raising=False)
    monkeypatch.delenv("AIPLAT_SESSION_LEASE_ALLOW_FILE", raising=False)
    assert sl.lease_backend() == "redis"


def test_production_allow_file_escape(monkeypatch):
    from core.harness.execution import session_lease as sl

    monkeypatch.setenv("AIPLAT_PROFILE", "production")
    monkeypatch.setenv("AIPLAT_SESSION_LEASE_ALLOW_FILE", "1")
    monkeypatch.delenv("AIPLAT_SESSION_LEASE_BACKEND", raising=False)
    assert sl.lease_backend() == "file"


def test_production_redis_acquire_fail_closed_without_client(monkeypatch):
    from core.harness.execution import session_lease as sl

    monkeypatch.setenv("AIPLAT_PROFILE", "production")
    monkeypatch.delenv("AIPLAT_SESSION_LEASE_ALLOW_FILE", raising=False)
    monkeypatch.setattr(sl, "_redis_override", None)
    monkeypatch.setattr(sl, "_redis_client", False)  # failed
    with pytest.raises(RuntimeError):
        sl.acquire_session_writer("sess_prod_force", worker_id="w1", ttl_s=10)
