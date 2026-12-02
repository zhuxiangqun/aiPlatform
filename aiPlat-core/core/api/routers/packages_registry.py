"""Package registry endpoints.



⚠ BOUNDARY BLUR (cross-layer audit): package registry publishing belongs in

aiPlat-platform's API layer. Currently served from core's FastAPI server.

Migration plan: move to platform/api/routers/.

"""

from __future__ import annotations
from core.utils.paths import get_aiplat_home, get_aiplat_data_dir

import logging



import hashlib

import os

import shutil

import tarfile

import tempfile

import time

from pathlib import Path

from typing import Any, Dict, List, Optional, Tuple



import yaml

from fastapi import APIRouter, HTTPException, Request

from core.api.deps import actor_from_http



from core.api.utils.governance import gate_error_envelope, governance_links, ui_url

from core.governance.changeset import record_changeset

from core.governance.gating import new_change_id

from core.governance.verification import apply_autosmoke_result, mark_resource_pending

from core.api.core_facade import get_kernel_runtime  # P0-A2: 经 CoreFacade

from core.mcp.prod_policy import runtime_env

from core.mcp.runtime_sync import sync_mcp_runtime

from core.schemas_packages import PackageInstallRequest, PackagePublishRequest, PackageUninstallRequest

from core.workspace.reload import rebuild_workspace_managers_into_runtime



router = APIRouter()







def _identity_from_http(http_request: Request, *, default_actor: str = "anonymous", default_tenant: Optional[str] = None):

    """Spoofable identity only via actor_from_http (DEV_MODE / identity secret)."""

    actor = actor_from_http(http_request, None)

    actor_id = str(actor.get("actor_id") or "").strip() or default_actor

    tenant = actor.get("tenant_id")

    tenant_id = str(tenant) if tenant else default_tenant

    return actor_id, tenant_id

def _rt():

    return get_kernel_runtime()





def _store():

    rt = _rt()

    return getattr(rt, "execution_store", None) if rt else None





def _pkg_managers():

    """Return (workspace_pkg_mgr, engine_pkg_mgr) tuple."""

    try:

        from core.apps.deploy.manager import PackageManager as _PM

        return _PM(), _PM()

    except Exception:

        logging.getLogger(__name__).debug('_pkg_managers failed', exc_info=True)
    return None, None





async def _require_package_approval(operation: str, user_id: str, details: str, metadata: dict):

    """Request approval for a package operation. Returns approval_request_id."""

    try:

        from core.governance.gating import request_approval

        return await request_approval(

            resource_type="package",

            action=operation,

            user_id=user_id,

            details=details,

            metadata=metadata,

        )

    except Exception:

        logging.getLogger(__name__).debug('_require_package_approval failed', exc_info=True)
    return None





def _engine_mcp_manager():

    """Return the engine-level MCP manager instance."""

    try:

        from core.apps.mcp.runtime import MCPRuntime

        return MCPRuntime()

    except Exception:

        logging.getLogger(__name__).debug('_engine_mcp_manager failed', exc_info=True)
    return None





def _packages_registry_dir() -> Path:

    return Path(get_aiplat_home()) / "packages" / "registry"





def _sha256_file(path: Path) -> str:

    import hashlib

    h = hashlib.sha256()

    with open(path, "rb") as f:

        for chunk in iter(lambda: f.read(1 << 16), b""):

            h.update(chunk)

    return h.hexdigest()





def _find_filesystem_package(pkg_name: str):

    """Find a package by name from workspace + engine package managers."""

    try:

        from core.api.routers.workspace_packages import _mgrs

    except Exception:

        return None

    try:

        wsp, eng = _mgrs()

    except Exception:

        return None

    for mgr in [wsp, eng]:

        if not mgr:

            continue

        try:

            pkg = mgr.get_package(pkg_name)

            if pkg is not None:

                return pkg

        except Exception as e:

            logging.warning(str(e), exc_info=True)

    return None





def _build_bundle_dir_for_package(pkg_info: dict, bundle_dir: Path):

    """Copy bundled resources into the bundle directory from workspace/engine paths."""

    import shutil

    resources = pkg_info.get("resources", []) or []

    for r in resources:

        kind = r.get("kind", "")

        rid = r.get("id", "")

        bundled = r.get("bundled", False)

        scope = r.get("scope", "engine")

        if not kind or not rid:

            continue

        if bundled:

            # Bundled content lives inside the package's own bundle dir

            pkg_dir = Path(pkg_info.get("package_dir", "")) if isinstance(pkg_info.get("package_dir"), str) else None

            if pkg_dir:

                src = pkg_dir / "bundle" / f"{kind}s" / rid

                if src.exists():

                    dst = bundle_dir / f"{kind}s" / rid

                    dst.mkdir(parents=True, exist_ok=True)

                    shutil.copytree(src, dst)

        else:

            # Non-bundled: copy from engine or workspace path

            repo_root = Path(__file__).resolve().parent.parent.parent  # aiPlat-core/core

            if scope == "engine":

                src = repo_root / "core" / "engine" / f"{kind}s" / rid

            else:

                src = Path(get_aiplat_home()) / f"{kind}s" / rid

            if src.exists():

                dst = bundle_dir / f"{kind}s" / rid

                dst.mkdir(parents=True, exist_ok=True)

                shutil.copytree(src, dst)





@router.get("/packages", response_model=Dict[str, Any])

async def list_packages():

    """列出 packages。
    """
    store = _store()

    if not store:

        raise HTTPException(status_code=503, detail="ExecutionStore not initialized")

    # Query distinct package names from versions table

    import sqlite3

    db_path = store._config.db_path

    conn = sqlite3.connect(db_path)

    conn.row_factory = sqlite3.Row

    try:

        rows = conn.execute(

            "SELECT package_name, COUNT(*) as cnt FROM package_versions GROUP BY package_name ORDER BY package_name"

        ).fetchall()

        packages = [{"name": r["package_name"], "versions": r["cnt"], "installed": False} for r in rows]

        return {"packages": packages, "total": len(packages)}

    finally:

        conn.close()





@router.get("/packages/{pkg_name}/versions", response_model=Dict[str, Any])

async def list_package_versions(pkg_name: str, limit: int = 100, offset: int = 0):

    """列出 package_versions。

    Args:
        pkg_name: pkg_name 参数。
        limit: 返回条数上限。
        offset: 分页偏移。
    """
    store = _store()

    if not store:

        raise HTTPException(status_code=503, detail="ExecutionStore not initialized")

    return await store.list_package_versions(package_name=pkg_name, limit=limit, offset=offset)





@router.get("/packages/{pkg_name}/versions/{version}", response_model=Dict[str, Any])

async def get_package_version(pkg_name: str, version: str):

    """获取 package_version。

    Args:
        pkg_name: pkg_name 参数。
        version: 版本号。
    """
    store = _store()

    if not store:

        raise HTTPException(status_code=503, detail="ExecutionStore not initialized")

    v = await store.get_package_version(package_name=pkg_name, version=version)

    if not v:

        raise HTTPException(status_code=404, detail="package_version_not_found")

    return v





@router.post("/packages/{pkg_name}/publish", response_model=Dict[str, Any])

async def publish_package(pkg_name: str, http_request: Request, request: PackagePublishRequest):

    """publish_package。

    Args:
        pkg_name: pkg_name 参数。
        http_request: http_request 参数。
        request: request 参数。
    """
    store = _store()

    if not store:

        raise HTTPException(status_code=503, detail="ExecutionStore not initialized")



    change_id = new_change_id()

    force_approval_in_prod = (os.getenv("AIPLAT_PACKAGES_FORCE_APPROVAL_IN_PROD", "true") or "true").strip().lower() in {"1", "true", "yes", "on"}

    if runtime_env() == "prod" and force_approval_in_prod:

        request.require_approval = True



    # Optional approval

    if request.require_approval:

        if not request.approval_request_id:

            rid = await _require_package_approval(

                operation="publish",

                user_id="admin",

                details=request.details or f"publish package {pkg_name}@{request.version}",

                metadata={"package_name": pkg_name, "version": request.version},

            )

            try:

                await record_changeset(

                    store=store,

                    name="packages.publish",

                    target_type="change",

                    target_id=change_id,

                    status="approval_required",

                    args={"package_name": pkg_name, "version": request.version},

                    approval_request_id=rid,

                    user_id=str((_id := _identity_from_http(http_request))[0]),

                    tenant_id=_id[1],

                )

            except Exception as e:

                logging.warning(str(e), exc_info=True)

            return {"status": "approval_required", "approval_request_id": rid, "change_id": change_id, "links": governance_links(change_id=change_id, approval_request_id=rid)}

        if not _is_approval_resolved_approved(request.approval_request_id):  # noqa: F821

            try:

                await record_changeset(

                    store=store,

                    name="packages.publish",

                    target_type="change",

                    target_id=change_id,

                    status="failed",

                    args={"package_name": pkg_name, "version": request.version},

                    error="not_approved",

                    approval_request_id=request.approval_request_id,

                    user_id=str((_id := _identity_from_http(http_request))[0]),

                    tenant_id=_id[1],

                )

            except Exception as e:

                logging.warning(str(e), exc_info=True)

            raise HTTPException(  # noqa: error-structured

                status_code=409,

                detail=gate_error_envelope(

                    code="not_approved",

                    message="not_approved",

                    change_id=change_id,

                    approval_request_id=str(request.approval_request_id),

                    next_actions=[{"type": "open_approvals", "label": "打开审批中心", "url": ui_url("/core/approvals"), "approval_request_id": str(request.approval_request_id)}],

                ),

            )



    pkg = _find_filesystem_package(pkg_name)

    if not pkg:

        raise HTTPException(status_code=404, detail="package_not_found")



    # Require package to be in "ready" status before publishing

    status = getattr(pkg, "status", None) or (pkg.get("status") if isinstance(pkg, dict) else None)

    if not status or status not in {"ready", "published"}:

        raise HTTPException(status_code=409, detail=f"Package must be submitted for review first (status={status or 'draft'})")



    # Build archive from bundle

    reg_dir = _packages_registry_dir() / pkg_name

    reg_dir.mkdir(parents=True, exist_ok=True)

    archive_path = reg_dir / f"{request.version}.tar.gz"



    with tempfile.TemporaryDirectory(prefix="aiplat_pkg_publish_") as td:

        td_path = Path(td)

        root = td_path / "pkg"

        root.mkdir(parents=True, exist_ok=True)

        bundle_dir = root / "bundle"

        bundle_dir.mkdir(parents=True, exist_ok=True)

        _build_bundle_dir_for_package(pkg.__dict__ if hasattr(pkg, "__dict__") else (pkg if isinstance(pkg, dict) else {}), bundle_dir)

        manifest = {

            "name": getattr(pkg, "name", pkg_name),

            "version": request.version,

            "description": getattr(pkg, "description", "") if hasattr(pkg, "description") else "",

            "resources": getattr(pkg, "resources", []) if hasattr(pkg, "resources") else (pkg.get("resources") if isinstance(pkg, dict) else []),

        }

        (root / "package.yaml").write_text(yaml.safe_dump(manifest, sort_keys=False, allow_unicode=True), encoding="utf-8")

        with tarfile.open(str(archive_path), "w:gz") as tar:

            tar.add(str(root / "package.yaml"), arcname="package.yaml")

            # Only add bundle if it contains files

            if any(bundle_dir.iterdir()):

                tar.add(str(bundle_dir), arcname="bundle")



    sha = _sha256_file(archive_path)

    rec = await store.publish_package_version(

        package_name=pkg_name,

        version=request.version,

        manifest=manifest,

        artifact_path=str(archive_path),

        artifact_sha256=sha,

        approval_request_id=request.approval_request_id,

    )

    try:

        await record_changeset(

            store=store,

            name="packages.publish",

            target_type="change",

            target_id=change_id,

            status="success",

            args={"package_name": pkg_name, "version": request.version},

            result={"artifact_sha256": sha, "artifact_path": str(archive_path)},

            approval_request_id=request.approval_request_id,

            user_id=str((_id := _identity_from_http(http_request))[0]),

            tenant_id=_id[1],

        )

    except Exception as e:

        logging.warning(str(e), exc_info=True)

    # 为什么：默认路径 — packages publish 登记 Session
    try:
        from core.api.core_facade import note_external_resume

        sid = str(pkg_name)
        note_external_resume(
            sid,
            source="packages.publish",
            run_id=sid,
            extra={"change_id": str(change_id), "version": str(getattr(request, "version", "") or "")},
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on packages.publish",
            exc_info=True,
        )
    return {"status": "published", "package_version": rec, "change_id": change_id, "links": governance_links(change_id=change_id)}





@router.post("/packages/{pkg_name}/install", response_model=Dict[str, Any])

async def install_package(pkg_name: str, http_request: Request, request: PackageInstallRequest):

    """install_package。

    Args:
        pkg_name: pkg_name 参数。
        http_request: http_request 参数。
        request: request 参数。
    """
    rt = _rt()

    store = _store()

    if not store:

        raise HTTPException(status_code=503, detail="ExecutionStore not initialized")



    workspace_pkg_mgr, engine_pkg_mgr = _pkg_managers()

    if not workspace_pkg_mgr:

        raise HTTPException(status_code=503, detail="Workspace package manager not available")



    change_id = new_change_id()

    version = (request.version or "").strip() or None

    force_approval_in_prod = (os.getenv("AIPLAT_PACKAGES_FORCE_APPROVAL_IN_PROD", "true") or "true").strip().lower() in {"1", "true", "yes", "on"}

    if runtime_env() == "prod" and force_approval_in_prod:

        request.require_approval = True



    if request.require_approval:

        if not request.approval_request_id:

            rid = await _require_package_approval(

                operation="install",

                user_id="admin",

                details=request.details or f"install package {pkg_name}@{version or 'filesystem'}",

                metadata={"package_name": pkg_name, "version": version},

            )

            try:

                await record_changeset(

                    store=store,

                    name="packages.install",

                    target_type="change",

                    target_id=change_id,

                    status="approval_required",

                    args={"package_name": pkg_name, "version": version, "scope": str(request.scope or "workspace")},

                    approval_request_id=rid,

                    user_id=str((_id := _identity_from_http(http_request))[0]),

                    tenant_id=_id[1],

                )

            except Exception as e:

                logging.warning(str(e), exc_info=True)

            return {"status": "approval_required", "approval_request_id": rid, "change_id": change_id, "links": governance_links(change_id=change_id, approval_request_id=rid)}

        if not _is_approval_resolved_approved(request.approval_request_id):  # noqa: F821

            try:

                await record_changeset(

                    store=store,

                    name="packages.install",

                    target_type="change",

                    target_id=change_id,

                    status="failed",

                    args={"package_name": pkg_name, "version": version, "scope": str(request.scope or "workspace")},

                    error="not_approved",

                    approval_request_id=request.approval_request_id,

                    user_id=str((_id := _identity_from_http(http_request))[0]),

                    tenant_id=_id[1],

                )

            except Exception as e:

                logging.warning(str(e), exc_info=True)

            raise HTTPException(  # noqa: error-structured

                status_code=409,

                detail=gate_error_envelope(

                    code="not_approved",

                    message="not_approved",

                    change_id=change_id,

                    approval_request_id=str(request.approval_request_id),

                    next_actions=[{"type": "open_approvals", "label": "打开审批中心", "url": ui_url("/core/approvals"), "approval_request_id": str(request.approval_request_id)}],

                ),

            )



    applied_record: Dict[str, Any] = {}

    manifest: Dict[str, Any] = {}

    artifact_sha256: Optional[str] = None



    if version:

        v = await store.get_package_version(package_name=pkg_name, version=version)

        if not v:

            raise HTTPException(status_code=404, detail="package_version_not_found")

        artifact_path = v.get("artifact_path")

        if not artifact_path or not Path(artifact_path).exists():

            raise HTTPException(status_code=404, detail="package_artifact_missing")

        manifest = v.get("manifest") or {}

        artifact_sha256 = v.get("artifact_sha256")

        with tempfile.TemporaryDirectory(prefix="aiplat_pkg_install_") as td:

            td_path = Path(td)

            with tarfile.open(str(artifact_path), "r:gz") as tar:

                tar.extractall(path=str(td_path))

            bundle_dir = td_path / "bundle"

            if not bundle_dir.exists():

                nested = td_path / "pkg" / "bundle"

                bundle_dir = nested if nested.exists() else bundle_dir

            if not bundle_dir.exists():

                raise HTTPException(status_code=500, detail="invalid_package_artifact_bundle")

            applied_record = workspace_pkg_mgr.install_bundle(

                pkg_name=pkg_name,

                pkg_version=version,

                manifest=manifest,

                bundle_dir=bundle_dir,

                allow_overwrite=bool(request.allow_overwrite),

            )

    else:

        mgr = workspace_pkg_mgr if (workspace_pkg_mgr and workspace_pkg_mgr.get_package(pkg_name)) else engine_pkg_mgr

        if not mgr:

            raise HTTPException(status_code=404, detail="package_not_found")

        applied_record = mgr.install(pkg_name=pkg_name, allow_overwrite=bool(request.allow_overwrite))

        try:

            manifest = {"resources": (mgr.get_package(pkg_name).resources if mgr.get_package(pkg_name) else [])}

        except Exception:

            manifest = {}



    install_rec = await store.record_package_install(

        package_name=pkg_name,

        version=version,

        scope=str(request.scope or "workspace"),

        metadata={"record": applied_record, **(request.metadata or {}), "artifact_sha256": artifact_sha256},

        approval_request_id=request.approval_request_id,

    )



    # Reload managers from filesystem into runtime and sync MCP runtime

    if rt is not None:

        await rebuild_workspace_managers_into_runtime(runtime=rt)

    await sync_mcp_runtime(mcp_manager=_engine_mcp_manager(), workspace_mcp_manager=getattr(rt, "workspace_mcp_manager", None) if rt else None)



    # Verification: mark pending + enqueue autosmoke

    try:

        scheduler = _job_scheduler()  # noqa: F821

        if scheduler is not None:

            from core.api.core_facade import enqueue_autosmoke  # P0-A2: 经 CoreFacade



            actor_id, tenant_id = _identity_from_http(
                http_request, default_actor="anonymous", default_tenant="ops_smoke"
            )

            wam, wsm, wmm = _workspace_managers()  # noqa: F821

            for it in (applied_record.get("applied") or []):

                k = str(it.get("kind") or "")

                rid = str(it.get("id") or "")

                if k not in {"agent", "skill", "mcp"} or not rid:

                    continue



                await mark_resource_pending(resource_type=k, resource_id=rid, workspace_agent_manager=wam, workspace_skill_manager=wsm, workspace_mcp_manager=wmm)



                async def _on_complete(job_run: Dict[str, Any], *, _k=k, _rid=rid):

                    await apply_autosmoke_result(resource_type=_k, resource_id=_rid, job_run=job_run, workspace_agent_manager=wam, workspace_skill_manager=wsm, workspace_mcp_manager=wmm)



                await enqueue_autosmoke(

                    execution_store=store,

                    job_scheduler=scheduler,

                    resource_type=k,

                    resource_id=rid,

                    tenant_id=tenant_id or "ops_smoke",

                    actor_id=actor_id or "anonymous",

                    detail={"op": "package_install", "package": pkg_name, "version": version},

                    on_complete=_on_complete,

                )

    except Exception as e:

        logging.warning(str(e), exc_info=True)



    # Change control record (best-effort)

    try:

        targets = []

        for it in (applied_record.get("applied") or []):

            if isinstance(it, dict) and it.get("kind") and it.get("id"):

                targets.append({"type": str(it.get("kind")), "id": str(it.get("id"))})

        await record_changeset(

            store=store,

            name="packages.install",

            target_type="change",

            target_id=change_id,

            status="success",

            args={"package_name": pkg_name, "version": version, "scope": str(request.scope or "workspace"), "targets": targets},

            result={"installed": True, "targets_count": len(targets)},

            approval_request_id=request.approval_request_id,

            user_id=str((_id := _identity_from_http(http_request))[0]),

            tenant_id=_id[1],

        )

    except Exception as e:

        logging.warning(str(e), exc_info=True)

    # 为什么：默认路径 — packages install 登记 Session
    try:
        from core.api.core_facade import note_external_resume

        sid = str(change_id or pkg_name)
        note_external_resume(
            sid,
            source="packages.install",
            run_id=sid,
            extra={"package_name": str(pkg_name), "version": str(version or "")},
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on packages.install",
            exc_info=True,
        )

    return {"status": "installed", "install": install_rec, "record": applied_record, "change_id": change_id, "links": governance_links(change_id=change_id)}





@router.get("/packages/installs", response_model=Dict[str, Any])

async def list_package_installs(scope: Optional[str] = None, limit: int = 100, offset: int = 0):

    """列出 package_installs。

    Args:
        scope: scope 参数。
        limit: 返回条数上限。
        offset: 分页偏移。
    """
    store = _store()

    if not store:

        raise HTTPException(status_code=503, detail="ExecutionStore not initialized")

    return await store.list_package_installs(scope=scope, limit=limit, offset=offset)





@router.post("/packages/{pkg_name}/uninstall", response_model=Dict[str, Any])

async def uninstall_package(pkg_name: str, http_request: Request, request: PackageUninstallRequest):

    """uninstall_package。

    Args:
        pkg_name: pkg_name 参数。
        http_request: http_request 参数。
        request: request 参数。
    """
    store = _store()

    rt = _rt()

    if not store:

        raise HTTPException(status_code=503, detail="ExecutionStore not initialized")

    workspace_pkg_mgr, _ = _pkg_managers()

    if not workspace_pkg_mgr:

        raise HTTPException(status_code=503, detail="Workspace package manager not available")



    change_id = new_change_id()

    force_approval_in_prod = (os.getenv("AIPLAT_PACKAGES_FORCE_APPROVAL_IN_PROD", "true") or "true").strip().lower() in {"1", "true", "yes", "on"}

    if runtime_env() == "prod" and force_approval_in_prod:

        request.require_approval = True



    if request.require_approval:

        if not request.approval_request_id:

            rid = await _require_package_approval(

                operation="uninstall",

                user_id="admin",

                details=request.details or f"uninstall package {pkg_name}",

                metadata={"package_name": pkg_name},

            )

            try:

                await record_changeset(store=store, name="package_uninstall", target_type="package", target_id=str(pkg_name), status="approval_required", args={"package_name": pkg_name, "keep_modified": bool(request.keep_modified)}, approval_request_id=rid)

            except Exception as e:

                logging.warning(str(e), exc_info=True)

            try:

                await record_changeset(

                    store=store,

                    name="packages.uninstall",

                    target_type="change",

                    target_id=change_id,

                    status="approval_required",

                    args={"package_name": pkg_name, "keep_modified": bool(request.keep_modified)},

                    approval_request_id=rid,

                    user_id=str((_id := _identity_from_http(http_request))[0]),

                    tenant_id=_id[1],

                )

            except Exception as e:

                logging.warning(str(e), exc_info=True)

            return {"status": "approval_required", "approval_request_id": rid, "change_id": change_id, "links": governance_links(change_id=change_id, approval_request_id=rid)}

        if not _is_approval_resolved_approved(request.approval_request_id):  # noqa: F821

            try:

                await record_changeset(

                    store=store,

                    name="packages.install",

                    target_type="change",

                    target_id=change_id,

                    status="failed",

                    args={"package_name": pkg_name, "keep_modified": bool(request.keep_modified)},

                    error="not_approved",

                    approval_request_id=request.approval_request_id,

                    user_id=str((_id := _identity_from_http(http_request))[0]),

                    tenant_id=_id[1],

                )

            except Exception as e:

                logging.warning(str(e), exc_info=True)

            raise HTTPException(  # noqa: error-structured

                status_code=409,

                detail=gate_error_envelope(

                    code="not_approved",

                    message="not_approved",

                    change_id=change_id,

                    approval_request_id=str(request.approval_request_id),

                    next_actions=[{"type": "open_approvals", "label": "打开审批中心", "url": ui_url("/core/approvals"), "approval_request_id": str(request.approval_request_id)}],

                ),

            )



    try:

        res = workspace_pkg_mgr.uninstall(pkg_name=pkg_name, keep_modified=bool(request.keep_modified))

    except ValueError as e:

        raise HTTPException(status_code=404, detail=str(e))



    try:

        await record_changeset(

            store=store,

            name="package_uninstall",

            target_type="package",

            target_id=str(pkg_name),

            args={"package_name": pkg_name, "keep_modified": bool(request.keep_modified)},

            result={"removed": len((res or {}).get("removed") or []), "kept": len((res or {}).get("kept") or [])},

            approval_request_id=request.approval_request_id,

        )

    except Exception as e:

        logging.warning(str(e), exc_info=True)



    try:

        await record_changeset(

            store=store,

            name="packages.uninstall",

            target_type="change",

            target_id=change_id,

            status="success",

            args={"package_name": pkg_name, "keep_modified": bool(request.keep_modified)},

            result={"removed": len((res or {}).get("removed") or []), "kept": len((res or {}).get("kept") or [])},

            approval_request_id=request.approval_request_id,

            user_id=str((_id := _identity_from_http(http_request))[0]),

            tenant_id=_id[1],

        )

    except Exception as e:

        logging.warning(str(e), exc_info=True)



    if rt is not None:

        await rebuild_workspace_managers_into_runtime(runtime=rt)

    await sync_mcp_runtime(mcp_manager=_engine_mcp_manager(), workspace_mcp_manager=getattr(rt, "workspace_mcp_manager", None) if rt else None)

    # 为什么：默认路径 — packages uninstall 登记 Session
    try:
        from core.api.core_facade import note_external_resume

        sid = str(change_id or pkg_name)
        note_external_resume(
            sid,
            source="packages.uninstall",
            run_id=sid,
            extra={"package_name": str(pkg_name)},
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on packages.uninstall",
            exc_info=True,
        )

    return {

        "status": "uninstalled",

        "result": res,

        "approval_request_id": request.approval_request_id,

        "change_id": change_id,

        "links": governance_links(change_id=change_id, approval_request_id=str(request.approval_request_id) if request.approval_request_id else None),

    }

