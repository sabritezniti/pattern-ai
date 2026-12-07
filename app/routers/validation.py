"""
Phase 7 — Validation + editor-oriented pattern API
"""
from typing import Optional, Dict, Any, List
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlmodel import Session

from app.database import get_session
from app.auth import get_current_device
from app.models import Device, Project
from app.engine.shirt_basic import BasicShirtPattern, ShirtParameters
from app.engine.validation import PatternValidator, validate_shirt_params_and_doc
from app.engine.grading import GradingEngine, body_from_profile_measurements
from app.routers.patterns import ShirtParamsRequest

router = APIRouter(prefix="/api/validation", tags=["Validation & Editor"])


class ValidateShirtRequest(ShirtParamsRequest):
    pass


class EditorUpdateRequest(BaseModel):
    """Partial parameter update from interactive editor — recalculate + validate."""
    base: ShirtParamsRequest
    overrides: Dict[str, float] = Field(default_factory=dict)


@router.post("/shirt")
async def validate_shirt(
    data: ValidateShirtRequest,
    device: Device = Depends(get_current_device),
):
    params = ShirtParameters.from_dict(data.model_dump())
    if data.fit:
        params.fit = data.fit
        params.apply_fit_preset()
    if data.ease_chest is not None:
        params.ease_chest = data.ease_chest
    if data.ease_waist is not None:
        params.ease_waist = data.ease_waist

    doc = BasicShirtPattern(params).generate()
    report = PatternValidator(doc, params.to_dict()).run()
    return {
        "validation": report.to_dict(),
        "parameters": params.to_dict(),
        "pieces": [
            {
                "name": p.name,
                "code": p.code,
                "quantity": p.quantity,
                "mirrored": p.mirrored,
                "bbox_cm": p.bounding_box(),
                "outline_count": len(p.outlines),
                "has_grainline": p.grainline is not None,
            }
            for p in doc.pieces
        ],
    }


@router.post("/shirt/full")
async def validate_and_render(
    data: ValidateShirtRequest,
    scale: float = Query(7.0, ge=3, le=20),
    device: Device = Depends(get_current_device),
):
    """Generate + validate + return SVG in one call (editor refresh)."""
    params = ShirtParameters.from_dict(data.model_dump())
    if data.fit:
        params.fit = data.fit
        params.apply_fit_preset()
    if data.ease_chest is not None:
        params.ease_chest = data.ease_chest
    if data.ease_waist is not None:
        params.ease_waist = data.ease_waist

    doc = BasicShirtPattern(params).generate()
    report = PatternValidator(doc, params.to_dict()).run()
    svg = doc.to_svg(scale=scale)
    return {
        "validation": report.to_dict(),
        "parameters": params.to_dict(),
        "pieces_count": len(doc.pieces),
        "svg": svg,
        "pieces": [p.to_dict() for p in doc.pieces],
    }


@router.post("/editor/recalculate")
async def editor_recalculate(
    data: EditorUpdateRequest,
    scale: float = Query(7.0, ge=3, le=20),
    device: Device = Depends(get_current_device),
):
    """
    Interactive editor path:
    start from base params, apply numeric overrides, regenerate, validate.
    """
    raw = data.base.model_dump()
    for k, v in data.overrides.items():
        if k in raw and isinstance(v, (int, float)):
            raw[k] = float(v)
    params = ShirtParameters.from_dict(raw)
    if raw.get("fit"):
        params.fit = raw["fit"]
        params.apply_fit_preset()
    # re-apply explicit ease if in overrides
    if "ease_chest" in data.overrides:
        params.ease_chest = float(data.overrides["ease_chest"])
    if "ease_waist" in data.overrides:
        params.ease_waist = float(data.overrides["ease_waist"])

    doc = BasicShirtPattern(params).generate()
    report = PatternValidator(doc, params.to_dict()).run()
    return {
        "parameters": params.to_dict(),
        "validation": report.to_dict(),
        "svg": doc.to_svg(scale=scale),
        "pieces": [
            {
                "name": p.name,
                "code": p.code,
                "quantity": p.quantity,
                "bbox_cm": [round(x, 2) for x in p.bounding_box()],
            }
            for p in doc.pieces
        ],
    }


@router.get("/checks/catalog")
async def checks_catalog(device: Device = Depends(get_current_device)):
    return {
        "geometric": [
            "MISSING_PIECE", "DEGENERATE_BBOX", "NO_OUTLINES", "HAS_OUTLINES", "BBOX_OK",
        ],
        "construction": [
            "FRONT_BACK_LENGTH_DIFF", "SLEEVE_BODY_RATIO", "MISSING_GRAINLINE", "GRAINLINE_OK",
        ],
        "parameters": [
            "CHEST_RANGE", "WAIST_GT_CHEST", "BACK_LENGTH_RANGE", "SLEEVE_RANGE",
            "EASE_HIGH", "EASE_NEGATIVE", "SHOULDER_BACK_RATIO",
        ],
        "physical_prototype": [
            "ARMHOLE_MATCH — always needs_expert_review until sample logged",
        ],
        "overall_levels": ["valid", "warning", "error", "needs_expert_review"],
        "note": "Passing geometric checks ≠ approved for production.",
    }
