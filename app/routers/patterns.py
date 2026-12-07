"""
Phase 4 — Parametric Pattern Engine API
Returns geometry JSON + SVG. Client-agnostic (Web / Android WebView / native later).
"""
from typing import Optional, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from sqlmodel import Session
from pydantic import BaseModel, Field

from app.database import get_session
from app.auth import get_current_device
from app.models import Device, Project
from app.engine.shirt_basic import BasicShirtPattern, ShirtParameters

router = APIRouter(prefix="/api/patterns", tags=["Parametric Patterns"])


class ShirtParamsRequest(BaseModel):
    chest: float = Field(100, ge=60, le=160)
    waist: float = Field(90, ge=50, le=150)
    hips: float = Field(100, ge=60, le=160)
    back_length: float = Field(75, ge=40, le=120)
    front_length: float = Field(72, ge=40, le=120)
    shoulder_width: float = Field(15, ge=8, le=25)
    across_back: float = Field(38, ge=25, le=55)
    neck_circ: float = Field(40, ge=28, le=55)
    sleeve_length: float = Field(62, ge=30, le=90)
    arm_circ: float = Field(32, ge=20, le=55)
    wrist_circ: float = Field(22, ge=14, le=40)
    ease_chest: Optional[float] = Field(None, ge=0, le=30)
    ease_waist: Optional[float] = Field(None, ge=0, le=30)
    seam_allowance: float = Field(1.0, ge=0.5, le=3)
    armhole_depth: float = Field(22, ge=14, le=35)
    shoulder_slope: float = Field(3.5, ge=1, le=8)
    fit: str = Field("regular", pattern="^(slim|regular|relaxed)$")
    project_id: Optional[int] = None


class PatternGenerateResponse(BaseModel):
    ok: bool = True
    garment_type: str
    parameters: Dict[str, Any]
    pieces_count: int
    pieces: list
    notes: list
    version: str
    svg_available: bool = True


@router.post("/shirt/generate", response_model=PatternGenerateResponse)
async def generate_basic_shirt(
    data: ShirtParamsRequest,
    session: Session = Depends(get_session),
    device: Device = Depends(get_current_device),
):
    """
    Generate a basic shirt pattern from body/garment parameters.
    Pure geometry — no AI. Result is JSON pieces + can request SVG.
    """
    params = ShirtParameters(
        chest=data.chest,
        waist=data.waist,
        hips=data.hips,
        back_length=data.back_length,
        front_length=data.front_length,
        shoulder_width=data.shoulder_width,
        across_back=data.across_back,
        neck_circ=data.neck_circ,
        sleeve_length=data.sleeve_length,
        arm_circ=data.arm_circ,
        wrist_circ=data.wrist_circ,
        seam_allowance=data.seam_allowance,
        armhole_depth=data.armhole_depth,
        shoulder_slope=data.shoulder_slope,
        fit=data.fit,
    )
    if data.ease_chest is not None:
        params.ease_chest = data.ease_chest
    if data.ease_waist is not None:
        params.ease_waist = data.ease_waist

    engine = BasicShirtPattern(params)
    doc = engine.generate()

    # Optionally store last params on project
    if data.project_id:
        project = session.get(Project, data.project_id)
        if project and (project.device_id == device.id or device.is_admin):
            project.garment_parameters = doc.parameters
            session.add(project)
            session.commit()

    return PatternGenerateResponse(
        garment_type=doc.garment_type,
        parameters=doc.parameters,
        pieces_count=len(doc.pieces),
        pieces=[p.to_dict() for p in doc.pieces],
        notes=doc.notes,
        version=doc.version,
    )


@router.post("/shirt/svg")
async def generate_shirt_svg(
    data: ShirtParamsRequest,
    scale: float = Query(8.0, ge=3, le=20),
    device: Device = Depends(get_current_device),
):
    """Return SVG of the generated shirt pattern (for display / print preview)."""
    params = ShirtParameters.from_dict(data.model_dump())
    if data.ease_chest is not None:
        params.ease_chest = data.ease_chest
    if data.ease_waist is not None:
        params.ease_waist = data.ease_waist
    if data.fit:
        params.fit = data.fit
        params.apply_fit_preset()
        # re-apply explicit ease if given
        if data.ease_chest is not None:
            params.ease_chest = data.ease_chest
        if data.ease_waist is not None:
            params.ease_waist = data.ease_waist

    doc = BasicShirtPattern(params).generate()
    svg = doc.to_svg(scale=scale)
    return Response(content=svg, media_type="image/svg+xml")


@router.get("/presets/shirt")
async def shirt_presets(device: Device = Depends(get_current_device)):
    """Default parameter presets for quick start."""
    return {
        "regular_m": {
            "label": "رجل — مقاس متوسط",
            "chest": 100, "waist": 88, "hips": 100,
            "back_length": 76, "front_length": 73,
            "shoulder_width": 15.5, "across_back": 40, "neck_circ": 40,
            "sleeve_length": 63, "arm_circ": 34, "wrist_circ": 22,
            "fit": "regular",
        },
        "slim_m": {
            "label": "رجل — ضيق",
            "chest": 96, "waist": 82, "hips": 96,
            "back_length": 74, "front_length": 71,
            "shoulder_width": 14.5, "across_back": 38, "neck_circ": 38,
            "sleeve_length": 62, "arm_circ": 32, "wrist_circ": 20,
            "fit": "slim",
        },
        "relaxed_m": {
            "label": "رجل — واسع",
            "chest": 108, "waist": 98, "hips": 108,
            "back_length": 78, "front_length": 75,
            "shoulder_width": 16.5, "across_back": 42, "neck_circ": 42,
            "sleeve_length": 64, "arm_circ": 36, "wrist_circ": 24,
            "fit": "relaxed",
        },
        "regular_w": {
            "label": "امرأة — متوسط",
            "chest": 92, "waist": 74, "hips": 98,
            "back_length": 68, "front_length": 66,
            "shoulder_width": 13, "across_back": 34, "neck_circ": 36,
            "sleeve_length": 58, "arm_circ": 30, "wrist_circ": 18,
            "fit": "regular",
        },
    }


@router.get("/engine/info")
async def engine_info(device: Device = Depends(get_current_device)):
    return {
        "engine": "BasicShirtPattern",
        "version": "4.0",
        "supported_garments": ["shirt_basic"],
        "output_formats": ["json_geometry", "svg"],
        "android_ready": True,
        "notes": [
            "Geometry engine is pure Python — runs on server.",
            "Clients (Web or Android WebView) only consume JSON/SVG.",
            "No desktop-only UI dependencies.",
        ],
    }
