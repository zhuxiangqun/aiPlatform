"""GET/POST /api/platform/apps 与 /platform/apps 集合路由对齐（工厂 SPA 走 /api）。"""
from __future__ import annotations

from fastapi import FastAPI
from fastapi.testclient import TestClient


def _client(monkeypatch) -> TestClient:
    from api.routers import apps as apps_mod

    async def _list():
        return [{"id": "factory_p1"}]

    monkeypatch.setattr(apps_mod._svc, "list", _list)
    app = FastAPI()
    app.include_router(apps_mod.router)
    app.include_router(apps_mod.api_apps_collection_router)
    return TestClient(app)


def test_list_apps_on_api_platform_prefix(monkeypatch):
    client = _client(monkeypatch)
    r = client.get("/api/platform/apps")
    assert r.status_code == 200, r.text
    assert r.json()["apps"][0]["id"] == "factory_p1"


def test_list_apps_legacy_platform_prefix(monkeypatch):
    client = _client(monkeypatch)
    r = client.get("/platform/apps")
    assert r.status_code == 200, r.text
    assert r.json()["apps"][0]["id"] == "factory_p1"
