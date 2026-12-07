"""
Phase 3 — Admin Knowledge Builder
Create and manage Garment Models, Pattern Pieces, Construction & Grading Rules,
Reference Pattern files, and Body Profiles.
"""
from typing import List, Optional
from datetime import datetime
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from fastapi.responses import FileResponse
from sqlmodel import Session, select
import uuid
import aiofiles

from app.database import get_session
from app.auth import get_current_device, require_admin
from app.models import (
    Device, GarmentModelKB, PatternPieceKB, ReferencePatternFile,
    ConstructionRule, GradingRule, BodyProfile, AdminLog
)
from app.schemas import (
    GarmentModelKBCreate, GarmentModelKBUpdate, GarmentModelKBResponse,
    PatternPieceCreate, PatternPieceUpdate, PatternPieceResponse,
    ConstructionRuleCreate, ConstructionRuleResponse,
    GradingRuleCreate, GradingRuleResponse,
    BodyProfileCreate, BodyProfileUpdate, BodyProfileResponse,
    ReferencePatternFileResponse
)
from app.config import settings

router = APIRouter(prefix="/api/knowledge", tags=["Knowledge Base"])

ALLOWED_PATTERN_EXT = {".pdf", ".dxf", ".svg", ".jpg", ".jpeg", ".png", ".webp"}
PIECE_PRESETS = [
    "Devant", "Dos", "Manche", "Col", "Poignet", "Poche",
    "Doublure", "Parementure", "Ceinture", "Capuche", "Autre"
]


def _log(session: Session, device_id: int, action: str, details: str = ""):
    log = AdminLog(device_id=device_id, action=action, details=details)
    session.add(log)
    session.commit()


# ==================== GARMENT MODELS (KB) ====================

@router.post("/models", response_model=GarmentModelKBResponse)
async def create_garment_model(
    data: GarmentModelKBCreate,
    session: Session = Depends(get_session),
    admin: Device = Depends(require_admin),
):
    model = GarmentModelKB(
        name=data.name,
        category=data.category,
        garment_type=data.garment_type,
        description=data.description,
        measurements=data.measurements or {},
        status="draft",
        image_ids=[],
        created_by_device_id=admin.id,
    )
    session.add(model)
    session.commit()
    session.refresh(model)
    _log(session, admin.id, "create_garment_model", f"id={model.id} name={model.name}")
    return GarmentModelKBResponse.model_validate(model)


@router.get("/models", response_model=List[GarmentModelKBResponse])
async def list_garment_models(
    status: Optional[str] = None,
    session: Session = Depends(get_session),
    device: Device = Depends(get_current_device),
):
    stmt = select(GarmentModelKB).order_by(GarmentModelKB.updated_at.desc())
    if status:
        stmt = stmt.where(GarmentModelKB.status == status)
    models = session.exec(stmt).all()
    return [GarmentModelKBResponse.model_validate(m) for m in models]


@router.get("/models/{model_id}", response_model=GarmentModelKBResponse)
async def get_garment_model(
    model_id: int,
    session: Session = Depends(get_session),
    device: Device = Depends(get_current_device),
):
    model = session.get(GarmentModelKB, model_id)
    if not model:
        raise HTTPException(404, "Garment model not found")
    return GarmentModelKBResponse.model_validate(model)


@router.patch("/models/{model_id}", response_model=GarmentModelKBResponse)
async def update_garment_model(
    model_id: int,
    data: GarmentModelKBUpdate,
    session: Session = Depends(get_session),
    admin: Device = Depends(require_admin),
):
    model = session.get(GarmentModelKB, model_id)
    if not model:
        raise HTTPException(404, "Garment model not found")

    update = data.model_dump(exclude_unset=True)
    for k, v in update.items():
        setattr(model, k, v)

    if data.status == "validated":
        model.validated_at = datetime.utcnow()
    model.updated_at = datetime.utcnow()

    session.add(model)
    session.commit()
    session.refresh(model)
    _log(session, admin.id, "update_garment_model", f"id={model_id} status={model.status}")
    return GarmentModelKBResponse.model_validate(model)


@router.delete("/models/{model_id}")
async def delete_garment_model(
    model_id: int,
    session: Session = Depends(get_session),
    admin: Device = Depends(require_admin),
):
    model = session.get(GarmentModelKB, model_id)
    if not model:
        raise HTTPException(404, "Garment model not found")
    # Cascade-like cleanup
    for piece in session.exec(select(PatternPieceKB).where(PatternPieceKB.garment_model_id == model_id)).all():
        session.delete(piece)
    for rule in session.exec(select(ConstructionRule).where(ConstructionRule.garment_model_id == model_id)).all():
        session.delete(rule)
    for rule in session.exec(select(GradingRule).where(GradingRule.garment_model_id == model_id)).all():
        session.delete(rule)
    for f in session.exec(select(ReferencePatternFile).where(ReferencePatternFile.garment_model_id == model_id)).all():
        # delete file from disk
        p = settings.DATA_DIR / "uploads" / f.file_path
        if p.exists():
            p.unlink()
        session.delete(f)
    session.delete(model)
    session.commit()
    _log(session, admin.id, "delete_garment_model", f"id={model_id}")
    return {"ok": True}


# ==================== PATTERN PIECES ====================

@router.post("/models/{model_id}/pieces", response_model=PatternPieceResponse)
async def add_pattern_piece(
    model_id: int,
    data: PatternPieceCreate,
    session: Session = Depends(get_session),
    admin: Device = Depends(require_admin),
):
    model = session.get(GarmentModelKB, model_id)
    if not model:
        raise HTTPException(404, "Garment model not found")

    piece = PatternPieceKB(
        garment_model_id=model_id,
        name=data.name,
        piece_code=data.piece_code,
        quantity=data.quantity,
        is_mirrored=data.is_mirrored,
        grainline_angle=data.grainline_angle,
        seam_allowance=data.seam_allowance,
        geometry=data.geometry,
        notes=data.notes,
        sort_order=data.sort_order,
    )
    session.add(piece)
    model.updated_at = datetime.utcnow()
    if model.status == "draft":
        model.status = "in_progress"
    session.add(model)
    session.commit()
    session.refresh(piece)
    return PatternPieceResponse.model_validate(piece)


@router.get("/models/{model_id}/pieces", response_model=List[PatternPieceResponse])
async def list_pattern_pieces(
    model_id: int,
    session: Session = Depends(get_session),
    device: Device = Depends(get_current_device),
):
    pieces = session.exec(
        select(PatternPieceKB)
        .where(PatternPieceKB.garment_model_id == model_id)
        .order_by(PatternPieceKB.sort_order, PatternPieceKB.id)
    ).all()
    return [PatternPieceResponse.model_validate(p) for p in pieces]


@router.patch("/pieces/{piece_id}", response_model=PatternPieceResponse)
async def update_pattern_piece(
    piece_id: int,
    data: PatternPieceUpdate,
    session: Session = Depends(get_session),
    admin: Device = Depends(require_admin),
):
    piece = session.get(PatternPieceKB, piece_id)
    if not piece:
        raise HTTPException(404, "Piece not found")
    for k, v in data.model_dump(exclude_unset=True).items():
        setattr(piece, k, v)
    session.add(piece)
    session.commit()
    session.refresh(piece)
    return PatternPieceResponse.model_validate(piece)


@router.delete("/pieces/{piece_id}")
async def delete_pattern_piece(
    piece_id: int,
    session: Session = Depends(get_session),
    admin: Device = Depends(require_admin),
):
    piece = session.get(PatternPieceKB, piece_id)
    if not piece:
        raise HTTPException(404, "Piece not found")
    session.delete(piece)
    session.commit()
    return {"ok": True}


@router.get("/piece-presets")
async def get_piece_presets(device: Device = Depends(get_current_device)):
    return {"presets": PIECE_PRESETS}


# ==================== REFERENCE PATTERN FILES ====================

@router.post("/models/{model_id}/pattern-files", response_model=ReferencePatternFileResponse)
async def upload_reference_pattern(
    model_id: int,
    file: UploadFile = File(...),
    notes: Optional[str] = Form(None),
    has_known_scale: bool = Form(False),
    scale_value: Optional[float] = Form(None),
    scale_unit: Optional[str] = Form("cm"),
    session: Session = Depends(get_session),
    admin: Device = Depends(require_admin),
):
    model = session.get(GarmentModelKB, model_id)
    if not model:
        raise HTTPException(404, "Garment model not found")

    if not file.filename:
        raise HTTPException(400, "No filename")
    ext = Path(file.filename).suffix.lower()
    if ext not in ALLOWED_PATTERN_EXT:
        raise HTTPException(400, f"Unsupported format. Allowed: {ALLOWED_PATTERN_EXT}")

    stored = f"{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:8]}{ext}"
    dest_dir = settings.DATA_DIR / "uploads" / "patterns" / f"model_{model_id}"
    dest_dir.mkdir(parents=True, exist_ok=True)
    full_path = dest_dir / stored
    relative = f"patterns/model_{model_id}/{stored}"

    content = await file.read()
    async with aiofiles.open(full_path, "wb") as f:
        await f.write(content)

    rec = ReferencePatternFile(
        garment_model_id=model_id,
        original_filename=file.filename,
        stored_filename=stored,
        file_path=relative,
        file_format=ext.lstrip("."),
        file_size=len(content),
        mime_type=file.content_type,
        has_known_scale=has_known_scale,
        scale_value=scale_value,
        scale_unit=scale_unit,
        notes=notes,
        uploaded_by_device_id=admin.id,
    )
    session.add(rec)
    model.updated_at = datetime.utcnow()
    session.add(model)
    session.commit()
    session.refresh(rec)
    return ReferencePatternFileResponse.model_validate(rec)


@router.get("/models/{model_id}/pattern-files", response_model=List[ReferencePatternFileResponse])
async def list_pattern_files(
    model_id: int,
    session: Session = Depends(get_session),
    device: Device = Depends(get_current_device),
):
    files = session.exec(
        select(ReferencePatternFile).where(ReferencePatternFile.garment_model_id == model_id)
    ).all()
    return [ReferencePatternFileResponse.model_validate(f) for f in files]


@router.get("/pattern-files/{file_id}/download")
async def download_pattern_file(
    file_id: int,
    session: Session = Depends(get_session),
    device: Device = Depends(get_current_device),
):
    rec = session.get(ReferencePatternFile, file_id)
    if not rec:
        raise HTTPException(404, "File not found")
    abs_path = settings.DATA_DIR / "uploads" / rec.file_path
    if not abs_path.exists():
        raise HTTPException(404, "File missing on disk")
    return FileResponse(abs_path, filename=rec.original_filename)


# ==================== CONSTRUCTION RULES ====================

@router.post("/models/{model_id}/construction-rules", response_model=ConstructionRuleResponse)
async def add_construction_rule(
    model_id: int,
    data: ConstructionRuleCreate,
    session: Session = Depends(get_session),
    admin: Device = Depends(require_admin),
):
    if not session.get(GarmentModelKB, model_id):
        raise HTTPException(404, "Garment model not found")
    rule = ConstructionRule(
        garment_model_id=model_id,
        rule_type=data.rule_type,
        name=data.name,
        description=data.description,
        parameters=data.parameters,
        affected_piece_ids=data.affected_piece_ids,
        sort_order=data.sort_order,
    )
    session.add(rule)
    session.commit()
    session.refresh(rule)
    return ConstructionRuleResponse.model_validate(rule)


@router.get("/models/{model_id}/construction-rules", response_model=List[ConstructionRuleResponse])
async def list_construction_rules(
    model_id: int,
    session: Session = Depends(get_session),
    device: Device = Depends(get_current_device),
):
    rules = session.exec(
        select(ConstructionRule)
        .where(ConstructionRule.garment_model_id == model_id)
        .order_by(ConstructionRule.sort_order)
    ).all()
    return [ConstructionRuleResponse.model_validate(r) for r in rules]


@router.delete("/construction-rules/{rule_id}")
async def delete_construction_rule(
    rule_id: int,
    session: Session = Depends(get_session),
    admin: Device = Depends(require_admin),
):
    rule = session.get(ConstructionRule, rule_id)
    if not rule:
        raise HTTPException(404, "Rule not found")
    session.delete(rule)
    session.commit()
    return {"ok": True}


# ==================== GRADING RULES ====================

@router.post("/models/{model_id}/grading-rules", response_model=GradingRuleResponse)
async def add_grading_rule(
    model_id: int,
    data: GradingRuleCreate,
    session: Session = Depends(get_session),
    admin: Device = Depends(require_admin),
):
    if not session.get(GarmentModelKB, model_id):
        raise HTTPException(404, "Garment model not found")
    rule = GradingRule(
        garment_model_id=model_id,
        measurement_name=data.measurement_name,
        piece_name=data.piece_name,
        piece_id=data.piece_id,
        influence_type=data.influence_type,
        factor=data.factor,
        direction=data.direction,
        parameters=data.parameters,
        notes=data.notes,
    )
    session.add(rule)
    session.commit()
    session.refresh(rule)
    return GradingRuleResponse.model_validate(rule)


@router.get("/models/{model_id}/grading-rules", response_model=List[GradingRuleResponse])
async def list_grading_rules(
    model_id: int,
    session: Session = Depends(get_session),
    device: Device = Depends(get_current_device),
):
    rules = session.exec(
        select(GradingRule).where(GradingRule.garment_model_id == model_id)
    ).all()
    return [GradingRuleResponse.model_validate(r) for r in rules]


@router.delete("/grading-rules/{rule_id}")
async def delete_grading_rule(
    rule_id: int,
    session: Session = Depends(get_session),
    admin: Device = Depends(require_admin),
):
    rule = session.get(GradingRule, rule_id)
    if not rule:
        raise HTTPException(404, "Rule not found")
    session.delete(rule)
    session.commit()
    return {"ok": True}


# ==================== BODY PROFILES ====================

@router.post("/body-profiles", response_model=BodyProfileResponse)
async def create_body_profile(
    data: BodyProfileCreate,
    session: Session = Depends(get_session),
    device: Device = Depends(get_current_device),
):
    profile = BodyProfile(
        device_id=device.id,
        name=data.name,
        gender=data.gender,
        notes=data.notes,
        measurements=data.measurements or {},
        unit=data.unit,
    )
    session.add(profile)
    session.commit()
    session.refresh(profile)
    return BodyProfileResponse.model_validate(profile)


@router.get("/body-profiles", response_model=List[BodyProfileResponse])
async def list_body_profiles(
    session: Session = Depends(get_session),
    device: Device = Depends(get_current_device),
):
    profiles = session.exec(
        select(BodyProfile).where(BodyProfile.device_id == device.id)
        .order_by(BodyProfile.updated_at.desc())
    ).all()
    return [BodyProfileResponse.model_validate(p) for p in profiles]


@router.patch("/body-profiles/{profile_id}", response_model=BodyProfileResponse)
async def update_body_profile(
    profile_id: int,
    data: BodyProfileUpdate,
    session: Session = Depends(get_session),
    device: Device = Depends(get_current_device),
):
    profile = session.get(BodyProfile, profile_id)
    if not profile:
        raise HTTPException(404, "Profile not found")
    if profile.device_id != device.id and not device.is_admin:
        raise HTTPException(403, "Access denied")
    for k, v in data.model_dump(exclude_unset=True).items():
        setattr(profile, k, v)
    profile.updated_at = datetime.utcnow()
    session.add(profile)
    session.commit()
    session.refresh(profile)
    return BodyProfileResponse.model_validate(profile)


@router.delete("/body-profiles/{profile_id}")
async def delete_body_profile(
    profile_id: int,
    session: Session = Depends(get_session),
    device: Device = Depends(get_current_device),
):
    profile = session.get(BodyProfile, profile_id)
    if not profile:
        raise HTTPException(404, "Profile not found")
    if profile.device_id != device.id and not device.is_admin:
        raise HTTPException(403, "Access denied")
    session.delete(profile)
    session.commit()
    return {"ok": True}
