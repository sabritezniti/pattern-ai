"""
3D Model upload, analysis & management
"""
from typing import List, Optional
from datetime import datetime
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from fastapi.responses import FileResponse
from sqlmodel import Session, select
from app.database import get_session
from app.auth import get_current_device
from app.models import Garment3DModel, Project, Device
from app.schemas import Model3DResponse, Model3DUpdate
from app.services.storage import save_3d_model, get_absolute_path, delete_file
from app.services.geometry import analyze_3d_file, apply_scale_calibration

router = APIRouter(prefix="/api/models3d", tags=["3D Models"])

ALLOWED_TYPES = {"garment", "mannequin", "body", "pattern_piece", "other"}


@router.post("/upload", response_model=Model3DResponse)
async def upload_3d_model(
    file: UploadFile = File(...),
    model_type: str = Form("garment"),
    project_id: Optional[int] = Form(None),
    notes: Optional[str] = Form(None),
    session: Session = Depends(get_session),
    device: Device = Depends(get_current_device),
):
    if model_type not in ALLOWED_TYPES:
        raise HTTPException(400, f"Invalid model_type. Allowed: {sorted(ALLOWED_TYPES)}")
    
    if project_id:
        project = session.get(Project, project_id)
        if not project:
            raise HTTPException(404, "Project not found")
        if project.device_id != device.id and not device.is_admin:
            raise HTTPException(403, "Access denied")
    
    stored_name, relative_path, file_format, file_size = await save_3d_model(
        file=file,
        project_id=project_id,
    )
    
    # Analyze geometry immediately
    abs_path = get_absolute_path(relative_path)
    analysis = analyze_3d_file(abs_path)
    
    model = Garment3DModel(
        project_id=project_id,
        model_type=model_type,
        original_filename=file.filename or stored_name,
        stored_filename=stored_name,
        file_path=relative_path,
        file_format=file_format,
        mime_type=file.content_type,
        file_size=file_size,
        vertex_count=analysis.get("vertex_count"),
        face_count=analysis.get("face_count"),
        bounding_box=analysis.get("bounding_box"),
        dimensions=analysis.get("dimensions"),
        is_watertight=analysis.get("is_watertight"),
        notes=notes,
        uploaded_by_device_id=device.id,
    )
    
    if not analysis.get("success"):
        model.notes = (model.notes or "") + f"\n[Analysis warning: {analysis.get('error')}]"
    
    session.add(model)
    session.commit()
    session.refresh(model)
    
    # Link to project
    if project_id:
        project = session.get(Project, project_id)
        if project:
            ids = project.model3d_ids or []
            if model.id not in ids:
                ids.append(model.id)
                project.model3d_ids = ids
                project.updated_at = datetime.utcnow()
                session.add(project)
                session.commit()
    
    return Model3DResponse.model_validate(model)


@router.get("/", response_model=List[Model3DResponse])
async def list_3d_models(
    project_id: Optional[int] = None,
    session: Session = Depends(get_session),
    device: Device = Depends(get_current_device),
):
    statement = select(Garment3DModel)
    if project_id:
        statement = statement.where(Garment3DModel.project_id == project_id)
    statement = statement.order_by(Garment3DModel.created_at.desc())
    models = session.exec(statement).all()
    return [Model3DResponse.model_validate(m) for m in models]


@router.get("/{model_id}", response_model=Model3DResponse)
async def get_3d_model(
    model_id: int,
    session: Session = Depends(get_session),
    device: Device = Depends(get_current_device),
):
    model = session.get(Garment3DModel, model_id)
    if not model:
        raise HTTPException(404, "3D model not found")
    return Model3DResponse.model_validate(model)


@router.get("/{model_id}/file")
async def download_3d_file(
    model_id: int,
    session: Session = Depends(get_session),
    device: Device = Depends(get_current_device),
):
    model = session.get(Garment3DModel, model_id)
    if not model:
        raise HTTPException(404, "3D model not found")
    
    abs_path = get_absolute_path(model.file_path)
    if not abs_path.exists():
        raise HTTPException(404, "File missing on disk")
    
    return FileResponse(
        path=abs_path,
        media_type="application/octet-stream",
        filename=model.original_filename,
    )


@router.patch("/{model_id}", response_model=Model3DResponse)
async def update_3d_model(
    model_id: int,
    data: Model3DUpdate,
    session: Session = Depends(get_session),
    device: Device = Depends(get_current_device),
):
    model = session.get(Garment3DModel, model_id)
    if not model:
        raise HTTPException(404, "3D model not found")
    
    update_data = data.model_dump(exclude_unset=True)
    
    # Handle calibration
    if "known_dimension" in update_data and update_data["known_dimension"]:
        known = update_data["known_dimension"]
        if model.dimensions:
            calibrated = apply_scale_calibration(model.dimensions, known)
            model.dimensions = calibrated
            model.scale_factor = calibrated.get("scale_factor")
    
    for key, value in update_data.items():
        if key != "known_dimension":  # already handled
            setattr(model, key, value)
    
    model.updated_at = datetime.utcnow()
    session.add(model)
    session.commit()
    session.refresh(model)
    return Model3DResponse.model_validate(model)


@router.post("/{model_id}/reanalyze", response_model=Model3DResponse)
async def reanalyze_3d_model(
    model_id: int,
    session: Session = Depends(get_session),
    device: Device = Depends(get_current_device),
):
    """Force re-analysis of geometry (useful after replacing file)."""
    model = session.get(Garment3DModel, model_id)
    if not model:
        raise HTTPException(404, "3D model not found")
    
    abs_path = get_absolute_path(model.file_path)
    analysis = analyze_3d_file(abs_path)
    
    if analysis.get("success"):
        model.vertex_count = analysis["vertex_count"]
        model.face_count = analysis["face_count"]
        model.bounding_box = analysis["bounding_box"]
        model.dimensions = analysis["dimensions"]
        model.is_watertight = analysis["is_watertight"]
    else:
        raise HTTPException(400, f"Analysis failed: {analysis.get('error')}")
    
    model.updated_at = datetime.utcnow()
    session.add(model)
    session.commit()
    session.refresh(model)
    return Model3DResponse.model_validate(model)


@router.delete("/{model_id}")
async def delete_3d_model(
    model_id: int,
    session: Session = Depends(get_session),
    device: Device = Depends(get_current_device),
):
    model = session.get(Garment3DModel, model_id)
    if not model:
        raise HTTPException(404, "3D model not found")
    
    if model.project_id:
        project = session.get(Project, model.project_id)
        if project and project.model3d_ids:
            project.model3d_ids = [i for i in project.model3d_ids if i != model_id]
            session.add(project)
    
    delete_file(model.file_path)
    session.delete(model)
    session.commit()
    return {"ok": True, "message": f"3D model {model_id} deleted"}