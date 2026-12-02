u"""Diagram API — LLM-generated draw.io diagrams (zero external deps)."""
from typing import Dict, Any
from fastapi import APIRouter, HTTPException
from fastapi.responses import PlainTextResponse, HTMLResponse
from pydantic import BaseModel


router = APIRouter(prefix="/diagrams", tags=["diagrams"])


class DiagramGenerateRequest(BaseModel):
    """DiagramGenerateRequest。"""
    description: str = ""
    modify_id: str = ""


@router.post("/generate", response_model=Dict[str, Any])
async def generate_diagram_api(req: DiagramGenerateRequest):
    """generate_diagram_api。

    Args:
        req: req 参数。
    """
    from core.harness.syscalls.drawio_gen import generate_diagram, save_diagram, load_diagram
    context = load_diagram(req.modify_id) if req.modify_id else None
    xml = await generate_diagram(req.description, context)
    did = save_diagram(xml)
    # 为什么：默认路径 — diagram generate 登记 Session
    try:
        import logging

        from core.api.core_facade import note_external_resume

        sid = str(did)
        note_external_resume(
            sid,
            source="diagrams.generate",
            run_id=sid,
        )
    except Exception:
        logging.getLogger(__name__).debug(
            "note_external_resume failed on diagrams.generate",
            exc_info=True,
        )
    return {"diagram_id": did, "viewer_url": f"/diagrams/viewer/{did}", "xml_preview": xml[:300]}


@router.get("", response_model=Dict[str, Any])
async def list_diagrams_api():
    """列出 diagrams_api。
    """
    from core.harness.syscalls.drawio_gen import list_diagrams
    return {"diagrams": list_diagrams()}


@router.get("/{diagram_id}", response_model=Dict[str, Any])
async def get_diagram_xml(diagram_id: str):
    """获取 diagram_xml。

    Args:
        diagram_id: diagram 标识。
    """
    from core.harness.syscalls.drawio_gen import load_diagram
    import asyncio
    xml = await asyncio.to_thread(load_diagram, diagram_id)
    if not xml:
        raise HTTPException(status_code=404, detail=f"Diagram '{diagram_id}' not found")
    return PlainTextResponse(xml, media_type="application/xml")


@router.get("/viewer/{diagram_id}", response_model=Dict[str, Any])
async def view_diagram(diagram_id: str):
    """view_diagram。

    Args:
        diagram_id: diagram 标识。
    """
    from core.harness.syscalls.drawio_gen import load_diagram
    import asyncio
    xml = await asyncio.to_thread(load_diagram, diagram_id)
    if not xml:
        raise HTTPException(status_code=404, detail=f"Diagram '{diagram_id}' not found")
    html = f"""<!DOCTYPE html>
<html lang="zh">
<head>
<meta charset="UTF-8">
<title>{diagram_id}</title>
<style>
*{{margin:0;padding:0;box-sizing:border-box}}
html,body{{width:100%;height:100%;overflow:hidden}}
iframe{{position:fixed;top:0;left:0;width:100%;height:100%;border:none}}
</style>
</head>
<body>
<script>
var xml={xml!r};
function send(){{document.querySelector('iframe').contentWindow.postMessage(
  JSON.stringify({{action:'load',autosave:0,xml:xml}}),'*');}}
window.addEventListener('message',function(e){{if(e.data=='init')send();}});
document.write('<iframe src=\"https://embed.diagrams.net/?embed=1&ui=min&spin=1\"></iframe>');
setTimeout(send,800);
</script>
</body></html>"""
    return HTMLResponse(html)


@router.delete("/{diagram_id}", response_model=Dict[str, Any])
async def delete_diagram_api(diagram_id: str):
    """删除 diagram_api。

    Args:
        diagram_id: diagram 标识。
    """
    from core.harness.syscalls.drawio_gen import delete_diagram
    ok = delete_diagram(diagram_id)
    if not ok:
        raise HTTPException(status_code=404, detail=f"Diagram '{diagram_id}' not found")
    return {"status": "ok"}
