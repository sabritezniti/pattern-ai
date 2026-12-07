"""
Phase 6 — Garment recognition API
"""
from typing import Optional, Dict, Any, List
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlmodel import Session, select

from app.database import get_session
from app.auth import get_current_device
from app.models import Device, GarmentImage, GarmentModelKB, Project
from app.services.storage import get_absolute_path
from app.services.recognition import recognize_image, try_ollama_enrich

router = APIRouter(prefix="/api/recognition", tags=["AI Recognition"])


class UserHints(BaseModel):
    category: Optional[str] = None
    sleeve: Optional[str] = None
    collar: Optional[str] = None
    closure: Optional[str] = None
    fit: Optional[str] = None
    extra: Optional[Dict[str, Any]] = None


class RecognizeImageRequest(BaseModel):
    image_id: int
    user_hints: Optional[UserHints] = None
    use_ollama: bool = False  # optional local LLM


class CorrectAttributesRequest(BaseModel):
    image_id: int
    attributes: Dict[str, Any]  # key -> value (user confirmed)
    project_id: Optional[int] = None


@router.post("/image")
async def recognize_from_image(
    data: RecognizeImageRequest,
    session: Session = Depends(get_session),
    device: Device = Depends(get_current_device),
):
    image = session.get(GarmentImage, data.image_id)
    if not image:
        raise HTTPException(404, "Image not found")

    abs_path = get_absolute_path(image.file_path)
    hints_dict = None
    if data.user_hints:
        hints_dict = data.user_hints.model_dump(exclude_none=True)
        if hints_dict.get("extra"):
            extra = hints_dict.pop("extra") or {}
            hints_dict.update(extra)

    result = recognize_image(
        session=session,
        file_path=abs_path if abs_path.exists() else None,
        image_type=image.image_type,
        filename=image.original_filename or "",
        image_id=image.id,
        user_hints=hints_dict,
    )

    if data.use_ollama:
        ctx = f"type={image.image_type} file={image.original_filename}"
        result = try_ollama_enrich(result, ctx)

    out = result.to_dict()

    # Attach minimal KB model info for UI
    kb_list = []
    for mid, sc in zip(result.similar_model_ids, result.similar_scores):
        m = session.get(GarmentModelKB, mid)
        if m:
            kb_list.append({
                "id": m.id,
                "name": m.name,
                "garment_type": m.garment_type,
                "category": m.category,
                "status": m.status,
                "score": sc,
            })
    out["similar_models"] = kb_list
    return out


@router.post("/correct")
async def correct_attributes(
    data: CorrectAttributesRequest,
    session: Session = Depends(get_session),
    device: Device = Depends(get_current_device),
):
    """
    Store user-confirmed attributes on the image notes / project parameters.
    Does not invent geometry — only labels for KB search and workflow.
    """
    image = session.get(GarmentImage, data.image_id)
    if not image:
        raise HTTPException(404, "Image not found")

    confirmed = {k: v for k, v in data.attributes.items() if v is not None and v != ""}
    # Append structured note (lightweight persistence for Phase 6)
    note_block = "\n[AI_CONFIRMED] " + str(confirmed)
    image.notes = (image.notes or "") + note_block
    session.add(image)

    if data.project_id:
        project = session.get(Project, data.project_id)
        if project and (project.device_id == device.id or device.is_admin):
            gp = project.garment_parameters or {}
            gp["recognized"] = confirmed
            project.garment_parameters = gp
            session.add(project)

    session.commit()
    return {"ok": True, "confirmed": confirmed}


@router.get("/image/{image_id}/suggest-models")
async def suggest_models_for_image(
    image_id: int,
    session: Session = Depends(get_session),
    device: Device = Depends(get_current_device),
):
    image = session.get(GarmentImage, image_id)
    if not image:
        raise HTTPException(404, "Image not found")
    abs_path = get_absolute_path(image.file_path)
    result = recognize_image(
        session, abs_path if abs_path.exists() else None,
        image.image_type, image.original_filename or "", image.id,
    )
    models = []
    for mid, sc in zip(result.similar_model_ids, result.similar_scores):
        m = session.get(GarmentModelKB, mid)
        if m:
            models.append({
                "id": m.id, "name": m.name, "garment_type": m.garment_type,
                "status": m.status, "score": sc,
            })
    return {"image_id": image_id, "similar_models": models, "attributes": result.to_dict()["attributes"]}


@router.get("/status")
async def recognition_status(device: Device = Depends(get_current_device)):
    ollama = False
    try:
        import urllib.request
        urllib.request.urlopen("http://127.0.0.1:11434/api/tags", timeout=1)
        ollama = True
    except Exception:
        ollama = False
    return {
        "provider_default": "heuristic_v1",
        "ollama_available": ollama,
        "invents_measurements": False,
        "statuses": ["confirmed", "probable", "to_confirm", "unknown"],
        "notes": "Geometry and grading remain in parametric engine only.",
    }
