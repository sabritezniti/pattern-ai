"""
Phase 8 — Export & 2D/3D relationship API
"""
from typing import Optional, Dict, Any
from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response, HTMLResponse
from pydantic import BaseModel, Field

from app.auth import get_current_device
from app.models import Device
from app.engine.shirt_basic import BasicShirtPattern, ShirtParameters
from app.engine.export import export_svg_download, export_dxf, export_pdf_bytes, export_piece_mapping, SUPPORTED_PAPER
from app.engine.validation import PatternValidator
from app.routers.patterns import ShirtParamsRequest

router = APIRouter(prefix="/api/export", tags=["Export & 2D-3D"])


def _build_doc(data: ShirtParamsRequest):
    params = ShirtParameters.from_dict(data.model_dump())
    if data.fit:
        params.fit = data.fit
        params.apply_fit_preset()
    if data.ease_chest is not None:
        params.ease_chest = data.ease_chest
    if data.ease_waist is not None:
        params.ease_waist = data.ease_waist
    doc = BasicShirtPattern(params).generate()
    return params, doc


@router.post("/shirt/svg")
async def export_shirt_svg(
    data: ShirtParamsRequest,
    scale: float = Query(10.0, ge=3, le=30),
    device: Device = Depends(get_current_device),
):
    _, doc = _build_doc(data)
    svg = export_svg_download(doc, scale_px_per_cm=scale)
    return Response(
        content=svg,
        media_type="image/svg+xml",
        headers={"Content-Disposition": 'attachment; filename="shirt_pattern.svg"'},
    )


@router.post("/shirt/dxf")
async def export_shirt_dxf(
    data: ShirtParamsRequest,
    device: Device = Depends(get_current_device),
):
    _, doc = _build_doc(data)
    dxf = export_dxf(doc)
    return Response(
        content=dxf,
        media_type="application/dxf",
        headers={"Content-Disposition": 'attachment; filename="shirt_pattern.dxf"'},
    )


@router.post("/shirt/pdf")
async def export_shirt_pdf(
    data: ShirtParamsRequest,
    paper: str = Query("A0", description="A0 A1 A2 A3 A4"),
    orientation: str = Query("landscape", description="landscape or portrait"),
    device: Device = Depends(get_current_device),
):
    """Export pattern PDF at 1:1. Default A0 landscape (plotter). Supports A0–A4."""
    paper = (paper or "A0").upper()
    if paper not in SUPPORTED_PAPER:
        from fastapi import HTTPException
        raise HTTPException(400, f"paper must be one of {SUPPORTED_PAPER}")
    orientation = (orientation or "landscape").lower()
    if orientation not in ("landscape", "portrait"):
        orientation = "landscape"

    _, doc = _build_doc(data)
    pdf = export_pdf_bytes(doc, paper=paper, orientation=orientation)
    if pdf is None:
        svg = export_svg_download(doc, 10)
        return Response(
            content=svg,
            media_type="image/svg+xml",
            headers={
                "Content-Disposition": 'attachment; filename="shirt_pattern_print.svg"',
                "X-Export-Note": "reportlab not installed; SVG fallback",
            },
        )
    fname = f"shirt_pattern_{paper}_{orientation}_1to1.pdf"
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{fname}"'},
    )


@router.post("/shirt/bundle")
async def export_bundle_meta(
    data: ShirtParamsRequest,
    device: Device = Depends(get_current_device),
):
    """JSON metadata + piece mapping for 2D/3D + validation summary."""
    params, doc = _build_doc(data)
    report = PatternValidator(doc, params.to_dict()).run()
    return {
        "garment_type": doc.garment_type,
        "version": doc.version,
        "parameters": params.to_dict(),
        "pieces": [p.to_dict() for p in doc.pieces],
        "piece_3d_mapping": export_piece_mapping(doc),
        "validation_overall": report.overall,
        "exports": {
            "svg": "POST /api/export/shirt/svg",
            "dxf": "POST /api/export/shirt/dxf",
            "pdf": "POST /api/export/shirt/pdf",
        },
        "notes": [
            "DXF units: millimeters",
            "PDF aims 1:1 — verify scale bar with a ruler",
            "3D mapping is progressive; mesh does not auto-define seams",
        ],
    }


@router.get("/formats")
async def list_formats(device: Device = Depends(get_current_device)):
    has_pdf = False
    try:
        import reportlab  # noqa
        has_pdf = True
    except ImportError:
        has_pdf = False
    return {
        "svg": {"available": True, "note": "Vector, screen + print fallback"},
        "dxf": {"available": True, "note": "R12 LINE entities, mm, CAD/CAM"},
        "pdf": {
            "available": has_pdf,
            "note": "1:1 with scale bar if reportlab installed; else SVG fallback",
        },
        "android_ready": True,
        "papers": list(SUPPORTED_PAPER),
        "orientations": ["landscape", "portrait"],
        "default_paper": "A0",
    }
