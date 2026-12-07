"""
Phase 5 — Body scaling & grading API
"""
from typing import Optional, Dict, Any, List
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlmodel import Session, select

from app.database import get_session
from app.auth import get_current_device
from app.models import Device, BodyProfile
from app.engine.grading import (
    GradingEngine, GradeRule, DEFAULT_GRADE_RULES, REFERENCE_BODY,
    body_from_profile_measurements,
)
from app.engine.shirt_basic import ShirtParameters

router = APIRouter(prefix="/api/grading", tags=["Grading & Body Scaling"])


class GradeFromBodyRequest(BaseModel):
    measurements: Dict[str, float] = Field(default_factory=dict)
    profile_name: str = "Custom"
    fit: str = Field("regular", pattern="^(slim|regular|relaxed)$")
    ease_chest: Optional[float] = Field(None, ge=0, le=30)
    ease_waist: Optional[float] = Field(None, ge=0, le=30)


class GradeFromProfileRequest(BaseModel):
    profile_id: int
    fit: str = Field("regular", pattern="^(slim|regular|relaxed)$")
    ease_chest: Optional[float] = Field(None, ge=0, le=30)
    ease_waist: Optional[float] = Field(None, ge=0, le=30)


@router.get("/reference-body")
async def get_reference_body(device: Device = Depends(get_current_device)):
    return {
        "reference": REFERENCE_BODY,
        "unit": "cm",
        "notes": "Base block size (grade zero). Deltas are computed against this.",
    }


@router.get("/rules")
async def list_default_rules(device: Device = Depends(get_current_device)):
    return {
        "rules": [
            {
                "body_key": r.body_key,
                "param_key": r.param_key,
                "factor": r.factor,
                "notes": r.notes,
            }
            for r in DEFAULT_GRADE_RULES
        ],
        "principle": "No uniform scaling. Each measurement has explicit geometric influence.",
    }


@router.post("/shirt/from-body")
async def grade_shirt_from_body(
    data: GradeFromBodyRequest,
    device: Device = Depends(get_current_device),
):
    """
    Grade basic shirt from raw body measurements.
    Returns comparison table + graded parameters + full pattern geometry.
    """
    body = body_from_profile_measurements(data.measurements)
    if not body:
        # accept keys as-is if already normalized
        body = {k: float(v) for k, v in data.measurements.items() if v is not None}

    if "chest" not in body and "waist" not in body:
        raise HTTPException(400, "At least chest or waist measurement is required")

    engine = GradingEngine()
    result = engine.grade_and_generate(
        body=body,
        profile_name=data.profile_name,
        fit=data.fit,
        ease_chest=data.ease_chest,
        ease_waist=data.ease_waist,
    )
    return result.to_dict()


@router.post("/shirt/from-profile")
async def grade_shirt_from_profile(
    data: GradeFromProfileRequest,
    session: Session = Depends(get_session),
    device: Device = Depends(get_current_device),
):
    profile = session.get(BodyProfile, data.profile_id)
    if not profile:
        raise HTTPException(404, "Body profile not found")
    if profile.device_id != device.id and not device.is_admin:
        raise HTTPException(403, "Access denied")

    body = body_from_profile_measurements(profile.measurements or {})
    if not body:
        raise HTTPException(400, "Profile has no usable numeric measurements")

    engine = GradingEngine()
    result = engine.grade_and_generate(
        body=body,
        profile_name=profile.name,
        fit=data.fit,
        ease_chest=data.ease_chest,
        ease_waist=data.ease_waist,
    )
    return result.to_dict()


@router.post("/shirt/svg")
async def grade_shirt_svg(
    data: GradeFromBodyRequest,
    scale: float = Query(7.0, ge=3, le=20),
    device: Device = Depends(get_current_device),
):
    body = body_from_profile_measurements(data.measurements) or {
        k: float(v) for k, v in data.measurements.items() if v is not None
    }
    engine = GradingEngine()
    result = engine.grade_and_generate(
        body=body,
        profile_name=data.profile_name,
        fit=data.fit,
        ease_chest=data.ease_chest,
        ease_waist=data.ease_waist,
    )
    if not result.pattern:
        raise HTTPException(500, "Pattern generation failed")
    svg = result.pattern.to_svg(scale=scale)
    return Response(content=svg, media_type="image/svg+xml")


@router.post("/compare")
async def compare_base_vs_graded(
    data: GradeFromBodyRequest,
    device: Device = Depends(get_current_device),
):
    """Lightweight endpoint: only deltas + comparison table (no full geometry)."""
    body = body_from_profile_measurements(data.measurements) or {
        k: float(v) for k, v in data.measurements.items() if v is not None
    }
    engine = GradingEngine()
    result = engine.grade_and_generate(
        body=body,
        profile_name=data.profile_name,
        fit=data.fit,
        ease_chest=data.ease_chest,
        ease_waist=data.ease_waist,
    )
    d = result.to_dict()
    return {
        "profile_name": d["body_profile_name"],
        "deltas": d["deltas"],
        "comparison": d["comparison"],
        "applied_rules": d["applied_rules"],
        "graded_parameters": d["graded_parameters"],
    }
