"""
Playbook API — export and import Industry Playbooks.

POST /playbook/export  → Package skills/ontology/pipelines into .aipb
POST /playbook/import  → Load a .aipb archive into the system
GET  /playbook/manifest → Read manifest from a .aipb without importing
"""
from __future__ import annotations
from apps.common_schemas import StatusResponse, ListResponse, ItemResponse

from typing import Any, Dict, Optional
from fastapi import APIRouter, HTTPException, UploadFile, File
from core.api.core_facade import PlaybookManifest, pack_playbook, unpack_playbook

router = APIRouter(prefix="/playbook", tags=["playbook"])


@router.post("/export", response_model=StatusResponse)
async def export_playbook(
    id: str = "",
    name: str = "",
    industry: str = "general",
    version: str = "1.0.0",
    skills: str = "",          # comma-separated skill IDs
    ontology: str = "",        # comma-separated domain IDs
    pipelines: str = "",       # comma-separated pipeline names
    policies: str = "",        # comma-separated policy IDs
    cleanup_rules: str = "",   # comma-separated rule names
    tags: str = "",
):
    """Export skills, ontology, pipelines as a .aipb Playbook archive.

    Args:
        id: id 参数。
        name: name 参数。
        industry: industry 参数。
        version: version 参数。
        skills: skills 参数。
        ontology: ontology 参数。
        pipelines: pipelines 参数。
        policies: policies 参数。
        cleanup_rules: cleanup_rules 参数。
        tags: tags 参数。
    """
    if not id or not name:
        raise HTTPException(status_code=400, detail="id and name are required")

    manifest = PlaybookManifest(
        id=id,
        name=name,
        industry=industry,
        version=version,
        skills=[s.strip() for s in skills.split(",") if s.strip()] if skills else [],
        ontology=[s.strip() for s in ontology.split(",") if s.strip()] if ontology else [],
        pipelines=[s.strip() for s in pipelines.split(",") if s.strip()] if pipelines else [],
        policies=[s.strip() for s in policies.split(",") if s.strip()] if policies else [],
        cleanup_rules=[s.strip() for s in cleanup_rules.split(",") if s.strip()] if cleanup_rules else [],
        tags=[t.strip() for t in tags.split(",") if t.strip()] if tags else [],
    )

    errors = manifest.validate()
    if errors:
        raise HTTPException(status_code=400, detail=f"Invalid manifest: {errors}")

    try:
        path = await pack_playbook(manifest)
        out = {"path": path, "manifest": manifest.to_dict(), "status": "exported"}
        # 为什么：默认路径 — playbook export 登记 Session
        try:
            import logging

            from core.api.core_facade import note_external_resume

            sid = str(id)
            note_external_resume(
                sid,
                source="misc.playbook.export",
                run_id=sid,
                extra={"name": name, "version": version},
            )
        except Exception:
            logging.getLogger(__name__).debug(
                "note_external_resume failed on misc.playbook.export",
                exc_info=True,
            )
        return out
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/import", response_model=StatusResponse)
async def import_playbook(
    file: UploadFile = File(...),
    on_conflict: str = "skip",
):
    """Import a .aipb Playbook archive.

    Args:
        file: file 参数。
        on_conflict: on_conflict 参数。
    """
    if on_conflict not in ("skip", "overwrite", "merge"):
        raise HTTPException(status_code=400, detail="on_conflict must be: skip, overwrite, merge")

    import tempfile, os
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".aipb")
    try:
        tmp.write(await file.read())
        tmp.close()
        result = await unpack_playbook(tmp.name, on_conflict=on_conflict)
        # 为什么：默认路径 — playbook import 登记 Session
        try:
            import logging

            from core.api.core_facade import note_external_resume

            sid = str(
                (result or {}).get("id")
                or (result or {}).get("playbook_id")
                or (file.filename or "playbook-import")
            )
            note_external_resume(
                sid,
                source="misc.playbook.import",
                run_id=sid,
                extra={"on_conflict": on_conflict},
            )
        except Exception:
            logging.getLogger(__name__).debug(
                "note_external_resume failed on misc.playbook.import",
                exc_info=True,
            )
        return result
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        os.unlink(tmp.name)


@router.post("/manifest", response_model=StatusResponse)
async def read_playbook_manifest(
    file: UploadFile = File(...),
):
    """Read manifest from a .aipb archive without importing.

    Args:
        file: file 参数。
    """
    import tempfile, os, zipfile
    from pathlib import Path

    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".aipb")
    try:
        tmp.write(await file.read())
        tmp.close()

        with zipfile.ZipFile(tmp.name, "r") as zf:
            if "manifest.json" not in zf.namelist():
                raise HTTPException(status_code=400, detail="Not a valid Playbook (missing manifest.json)")
            manifest_json = zf.read("manifest.json").decode("utf-8")

        manifest = PlaybookManifest.from_json(manifest_json)
        out = {
            "manifest": manifest.to_dict(),
            "files": [],
            "valid": len(manifest.validate()) == 0,
        }
        # 为什么：默认路径 — playbook manifest read 登记 Session
        try:
            import logging

            from core.api.core_facade import note_external_resume

            md = manifest.to_dict() if hasattr(manifest, "to_dict") else {}
            sid = str(
                (md or {}).get("id")
                or (md or {}).get("name")
                or (file.filename or "playbook-manifest")
            )
            note_external_resume(
                sid,
                source="misc.playbook.manifest",
                run_id=sid,
                extra={"valid": bool(out.get("valid"))},
            )
        except Exception:
            logging.getLogger(__name__).debug(
                "note_external_resume failed on misc.playbook.manifest",
                exc_info=True,
            )
        return out
    finally:
        os.unlink(tmp.name)
