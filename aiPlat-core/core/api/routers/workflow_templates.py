"""
Workflow Templates API — save / load / list workflow configurations.
Storage: ~/.aiplat/workflow_templates/{name}.json
"""

from __future__ import annotations
from core.utils.paths import get_aiplat_home, get_aiplat_data_dir
import logging

import json
import json as _json
import os
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

import os
import tempfile

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from pydantic import BaseModel

router = APIRouter()


class TemplateSave(BaseModel):
    """TemplateSave。"""
    name: str
    description: str = ""
    stages: List[Dict[str, Any]] = []


def _templates_dir() -> Path:
    home = get_aiplat_home()
    return Path(home) / "workflow_templates"


def _sanitize(name: str) -> str:
    return "".join(c for c in name if c.isalnum() or c in "_-").strip("_-")[:50]


@router.get("/workflow/templates", response_model=Dict[str, Any])
async def list_templates():
    """List all saved workflow templates."""
    d = _templates_dir()
    d.mkdir(parents=True, exist_ok=True)
    templates = []
    seen = set()
    for f in sorted(d.glob("*.json")):
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
            templates.append({
                "name": f.stem,
                "label": data.get("name", f.stem),
                "description": data.get("description", ""),
                "stage_count": len(data.get("stages", [])),
                "updated_at": data.get("updated_at", ""),
                "version": data.get("version", "1"),
            })
            seen.add(f.stem)
        except Exception as e:
            logging.warning(str(e), exc_info=True)
    # Directory form: {name}/workflow.yaml (WorkflowInstaller layout)
    for sub in sorted(d.iterdir()):
        if not sub.is_dir() or sub.name in seen:
            continue
        yml = sub / "workflow.yaml"
        if not yml.is_file():
            continue
        try:
            from core.apps.fde.service.delivery_pipeline_session import _parse_workflow_yaml
            data = _parse_workflow_yaml(yml.read_text(encoding="utf-8"))
            templates.append({
                "name": sub.name,
                "label": data.get("name", sub.name),
                "description": data.get("description", ""),
                "stage_count": len(data.get("stages", [])),
                "updated_at": "",
                "version": data.get("version", "1"),
            })
        except Exception as e:
            logging.warning("list template dir %s: %s", sub.name, e, exc_info=True)
    return {"templates": templates, "total": len(templates)}


@router.post("/workflow/templates", response_model=Dict[str, Any])
async def save_template(body: TemplateSave):
    """Save workflow as a named template.

    Args:
        body: 请求体 dict。
    """
    name = _sanitize(body.name)
    if not name:
        raise HTTPException(status_code=400, detail="Invalid template name")
    d = _templates_dir()
    d.mkdir(parents=True, exist_ok=True)
    fp = d / f"{name}.json"
    existing = None
    if fp.exists():
        try:
            existing = json.loads(fp.read_text(encoding="utf-8"))
        except Exception as e:
            logging.warning(str(e), exc_info=True)
    version = str(int(existing.get("version", "1") if existing else "1") + 1 if existing else "1")
    data = {
        "name": body.name,
        "description": body.description,
        "stages": body.stages,
        "version": version,
        "updated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
    }
    fp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    # 为什么：默认路径 — workflow template save 登记 Session
    try:
        from core.api.core_facade import note_external_resume

        sid = str(name)
        note_external_resume(
            sid,
            source="workflow.templates.save",
            run_id=sid,
            extra={"version": str(version)},
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on workflow.templates.save",
            exc_info=True,
        )
    return {"status": "saved", "name": name, "version": version}


@router.get("/workflow/templates/{name}", response_model=Dict[str, Any])
async def load_template(name: str):
    """Load a workflow template by name (.json or directory workflow.yaml).

    Args:
        name: 名称。
    """
    name = _sanitize(name)
    d = _templates_dir()
    fp = d / f"{name}.json"
    if fp.exists():
        return json.loads(fp.read_text(encoding="utf-8"))
    yml = d / name / "workflow.yaml"
    if yml.is_file():
        from core.apps.fde.service.delivery_pipeline_session import _parse_workflow_yaml
        return _parse_workflow_yaml(yml.read_text(encoding="utf-8"))
    raise HTTPException(status_code=404, detail="Template not found")


@router.delete("/workflow/templates/{name}", response_model=Dict[str, Any])
async def delete_template(name: str):
    """Delete a workflow template.

    Args:
        name: 名称。
    """
    name = _sanitize(name)
    d = _templates_dir()
    fp = d / f"{name}.json"
    if not fp.exists():
        raise HTTPException(status_code=404, detail="Template not found")
    fp.unlink()
    return {"status": "deleted"}


# ── Workflow Installer endpoints ──────────────────────────────────

@router.post("/workflows/installer/plan", response_model=Dict[str, Any])
async def workflow_installer_plan(request: dict):
    """workflow_installer_plan。

    Args:
        request: request 参数。
    """
    try:
        from core.management.asset_installer import WorkflowInstaller
        inst = WorkflowInstaller(target_base_dir=_templates_dir())
        st = str(request.get("source_type", "")).strip().lower()
        if st == "git":
            plan = inst.plan_from_git(url=str(request.get("url", "")), ref=str(request.get("ref", "")),
                subdir=request.get("subdir"), auto_detect_subdir=bool(request.get("auto_detect_subdir", True)))
        elif st == "path":
            plan = inst.plan_from_path(path=str(request.get("path", "")),
                subdir=request.get("subdir"), auto_detect_subdir=bool(request.get("auto_detect_subdir", True)))
        elif st == "zip":
            plan = inst.plan_from_zip(zip_path=str(request.get("path", "")),
                subdir=request.get("subdir"), auto_detect_subdir=bool(request.get("auto_detect_subdir", True)))
        else:
            return {"workflows": [], "warnings": ["invalid_source_type"]}
        return {"source": plan.source, "detected_subdir": plan.detected_subdir,
                "workflows": plan.assets, "warnings": plan.warnings}
    except ValueError as e:
        return {"workflows": [], "warnings": [str(e)]}


@router.post("/workflows/installer/install", response_model=Dict[str, Any])
async def workflow_installer_install(request: dict):
    """workflow_installer_install。

    Args:
        request: request 参数。
    """
    try:
        from core.management.asset_installer import WorkflowInstaller
        inst = WorkflowInstaller(target_base_dir=_templates_dir())
        st = str(request.get("source_type", "")).strip().lower()
        if st == "git":
            res = inst.install_from_git(url=str(request.get("url", "")), ref=str(request.get("ref", "")),
                subdir=request.get("subdir"), auto_detect_subdir=bool(request.get("auto_detect_subdir", True)),
                allow_overwrite=bool(request.get("allow_overwrite", False)))
        elif st == "path":
            res = inst.install_from_path(path=str(request.get("path", "")),
                subdir=request.get("subdir"), auto_detect_subdir=bool(request.get("auto_detect_subdir", True)),
                allow_overwrite=bool(request.get("allow_overwrite", False)))
        elif st == "zip":
            res = inst.install_from_zip(zip_path=str(request.get("path", "")),
                subdir=request.get("subdir"), auto_detect_subdir=bool(request.get("auto_detect_subdir", True)),
                allow_overwrite=bool(request.get("allow_overwrite", False)))
        else:
            return {"installed": [], "skipped": [{"reason": "invalid_source_type"}]}
        # 为什么：默认路径 — workflow installer install 登记 Session
        try:
            from core.api.core_facade import note_external_resume

            installed = list(res.installed or [])
            sid = str((installed[0] if installed else None) or "workflow.installer.install")
            note_external_resume(
                sid,
                source="workflows.installer.install",
                run_id=sid,
                extra={"count": len(installed)},
            )
        except Exception:
            logging.getLogger(__name__).debug(
                "note_external_resume failed on workflows.installer.install",
                exc_info=True,
            )
        return {"installed": res.installed, "skipped": res.skipped}
    except ValueError as e:
        return {"installed": [], "skipped": [{"reason": str(e)}]}


@router.post("/workflows/installer/upload-plan", response_model=Dict[str, Any])
async def workflow_installer_upload_plan(
    file: UploadFile = File(...),
    subdir: str = Form(""),
    auto_detect_subdir: str = Form("true"),
):
    """workflow_installer_upload_plan。

    Args:
        file: file 参数。
        subdir: subdir 参数。
        auto_detect_subdir: auto_detect_subdir 参数。
    """
    from core.management.asset_installer import WorkflowInstaller
    inst = WorkflowInstaller(target_base_dir=_templates_dir())
    tmp_path = None
    try:
        with tempfile.NamedTemporaryFile(suffix=".zip", delete=False) as tmp:
            tmp.write(await file.read())
            tmp_path = tmp.name
        plan = inst.plan_from_zip(zip_path=tmp_path,
            subdir=subdir or None,
            auto_detect_subdir=auto_detect_subdir.lower() in ("true", "1", "yes"))
        return {"status": "ok", "source": plan.source,
                "workflows": plan.assets, "warnings": plan.warnings}
    except ValueError as e:
        return {"workflows": [], "warnings": [str(e)]}
    finally:
        if tmp_path and os.path.exists(tmp_path):
            os.unlink(tmp_path)


@router.post("/workflows/installer/upload-install", response_model=Dict[str, Any])
async def workflow_installer_upload_install(
    file: UploadFile = File(...),
    subdir: str = Form(""),
    auto_detect_subdir: str = Form("true"),
    allow_overwrite: str = Form("false"),
):
    """workflow_installer_upload_install。

    Args:
        file: file 参数。
        subdir: subdir 参数。
        auto_detect_subdir: auto_detect_subdir 参数。
        allow_overwrite: allow_overwrite 参数。
    """
    from core.management.asset_installer import WorkflowInstaller
    inst = WorkflowInstaller(target_base_dir=_templates_dir())
    tmp_path = None
    try:
        with tempfile.NamedTemporaryFile(suffix=".zip", delete=False) as tmp:
            tmp.write(await file.read())
            tmp_path = tmp.name
        res = inst.install_from_zip(zip_path=tmp_path,
            subdir=subdir or None,
            auto_detect_subdir=auto_detect_subdir.lower() in ("true", "1", "yes"),
            allow_overwrite=allow_overwrite.lower() in ("true", "1", "yes"))
        return {"status": "ok", "installed": res.installed, "skipped": res.skipped}
    except ValueError as e:
        return {"installed": [], "skipped": [{"reason": str(e)}]}
    finally:
        if tmp_path and os.path.exists(tmp_path):
            os.unlink(tmp_path)


@router.post("/workflow/templates/{template_name}/submit-for-review", response_model=Dict[str, Any])
async def submit_workflow_for_review(template_name: str):
    """提交 Workflow 进入审批流水线。

    Args:
        template_name: template_name 参数。
    """
    import time as _time

    d = _templates_dir()
    safe = _sanitize(template_name)
    json_path = d / f"{safe}.json"
    if not json_path.exists():
        raise HTTPException(status_code=404, detail=f"Template {template_name} not found")

    lint_errors = 0
    lint_warnings = 0
    lint_messages = []

    try:
        from core.management.workflow_config_validator import validate_workflow_template
        issues = validate_workflow_template(json_path)
        for iss in issues:
            lint_messages.append(f"{'ERROR' if iss.severity == 'error' else 'WARN'}: {iss.message}")
            if iss.severity == "error":
                lint_errors += 1
            else:
                lint_warnings += 1
    except Exception as e:
        lint_messages.append(f"Validate failed: {e}")
        lint_errors += 1

    lint_result = {
        "risk_level": "high" if lint_errors > 0 else "low",
        "blocked": lint_errors > 0,
        "error_count": lint_errors,
        "warning_count": lint_warnings,
        "messages": lint_messages,
    }

    if lint_errors > 0:
        # Write governance failed
        try:
            raw = _json.loads(json_path.read_text(encoding="utf-8", errors="replace"))
            raw["_governance"] = {"status": "failed", "lint_result": lint_result, "submitted_at": _time.time()}
            json_path.write_text(_json.dumps(raw, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception as e:
            logging.warning(str(e), exc_info=True)
        raise HTTPException(status_code=422, detail={"message": f"配置校验未通过：{lint_errors} 个错误", "lint": lint_result})

    try:
        raw = _json.loads(json_path.read_text(encoding="utf-8", errors="replace"))
        raw["status"] = "ready"
        raw["_governance"] = {"status": "pending", "lint_result": lint_result, "submitted_at": _time.time()}
        json_path.write_text(_json.dumps(raw, ensure_ascii=False, indent=2), encoding="utf-8")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to update workflow: {e}")

    # 为什么：默认路径 — workflow template submit-for-review 登记 Session
    try:
        from core.api.core_facade import note_external_resume

        sid = str(template_name)
        note_external_resume(
            sid,
            source="workflow.templates.submit_for_review",
            run_id=sid,
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on workflow.templates.submit_for_review",
            exc_info=True,
        )
    return {
        "status": "ok",
        "template_name": template_name,
        "new_status": "ready",
        "governance": "pending",
        "lint": {"risk_level": lint_result["risk_level"], "error_count": lint_errors, "warning_count": lint_warnings},
    }
