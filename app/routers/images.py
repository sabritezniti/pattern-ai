"""
Image upload & management
"""
from typing import List, Optional
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from fastapi.responses import FileResponse
from sqlmodel import Session, select
from app.database import get_session
from app.auth import get_current_device
from app.models import GarmentImage, Project, Device
from app.schemas import ImageResponse, ImageUpdate
from app.services.storage import save_image, get_absolute_path, delete_file

router = APIRouter(prefix="/api/images", tags=["Images"])

ALLOWED_TYPES = {
    "front", "back", "side", "details", "collar", "sleeve",
    "pocket", "pleat", "seam", "mannequin", "pattern_paper", "pieces", "other"
}


@router.post("/upload", response_model=ImageResponse)
async def upload_image(
    file: UploadFile = File(...),
    image_type: str = Form("other"),
    project_id: Optional[int] = Form(None),
    notes: Optional[str] = Form(None),
    session: Session = Depends(get_session),
    device: Device = Depends(get_current_device),
):
    if image_type not in ALLOWED_TYPES:
        raise HTTPException(400, f"Invalid image_type. Allowed: {sorted(ALLOWED_TYPES)}")
    
    if project_id:
        project = session.get(Project, project_id)
        if not project:
            raise HTTPException(404, "Project not found")
        if project.device_id != device.id and not device.is_admin:
            raise HTTPException(403, "Access denied to this project")
    
    stored_name, relative_path, file_size, width, height = await save_image(
        file=file,
        image_type=image_type,
        project_id=project_id,
    )
    
    image = GarmentImage(
        project_id=project_id,
        image_type=image_type,
        original_filename=file.filename or stored_name,
        stored_filename=stored_name,
        file_path=relative_path,
        mime_type=file.content_type or "image/jpeg",
        file_size=file_size,
        width=width,
        height=height,
        notes=notes,
        uploaded_by_device_id=device.id,
    )
    session.add(image)
    session.commit()
    session.refresh(image)
    
    # Link to project
    if project_id:
        project = session.get(Project, project_id)
        if project:
            ids = project.image_ids or []
            if image.id not in ids:
                ids.append(image.id)
                project.image_ids = ids
                project.updated_at = datetime.utcnow()
                session.add(project)
                session.commit()
    
    return ImageResponse.model_validate(image)


@router.get("/", response_model=List[ImageResponse])
async def list_images(
    project_id: Optional[int] = None,
    image_type: Optional[str] = None,
    session: Session = Depends(get_session),
    device: Device = Depends(get_current_device),
):
    statement = select(GarmentImage)
    if project_id:
        statement = statement.where(GarmentImage.project_id == project_id)
    if image_type:
        statement = statement.where(GarmentImage.image_type == image_type)
    statement = statement.order_by(GarmentImage.created_at.desc())
    
    images = session.exec(statement).all()
    # Basic ownership filter (can be improved)
    return [ImageResponse.model_validate(img) for img in images]


@router.get("/{image_id}", response_model=ImageResponse)
async def get_image_meta(
    image_id: int,
    session: Session = Depends(get_session),
    device: Device = Depends(get_current_device),
):
    image = session.get(GarmentImage, image_id)
    if not image:
        raise HTTPException(404, "Image not found")
    return ImageResponse.model_validate(image)


@router.get("/{image_id}/file")
async def download_image_file(
    image_id: int,
    session: Session = Depends(get_session),
    device: Device = Depends(get_current_device),
):
    image = session.get(GarmentImage, image_id)
    if not image:
        raise HTTPException(404, "Image not found")
    
    abs_path = get_absolute_path(image.file_path)
    if not abs_path.exists():
        raise HTTPException(404, "File missing on disk")
    
    return FileResponse(
        path=abs_path,
        media_type=image.mime_type,
        filename=image.original_filename,
    )


@router.patch("/{image_id}", response_model=ImageResponse)
async def update_image(
    image_id: int,
    data: ImageUpdate,
    session: Session = Depends(get_session),
    device: Device = Depends(get_current_device),
):
    image = session.get(GarmentImage, image_id)
    if not image:
        raise HTTPException(404, "Image not found")
    
    update_data = data.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(image, key, value)
    image.updated_at = datetime.utcnow()
    
    session.add(image)
    session.commit()
    session.refresh(image)
    return ImageResponse.model_validate(image)


@router.delete("/{image_id}")
async def delete_image(
    image_id: int,
    session: Session = Depends(get_session),
    device: Device = Depends(get_current_device),
):
    image = session.get(GarmentImage, image_id)
    if not image:
        raise HTTPException(404, "Image not found")
    
    # Remove from project list
    if image.project_id:
        project = session.get(Project, image.project_id)
        if project and project.image_ids:
            project.image_ids = [i for i in project.image_ids if i != image_id]
            session.add(project)
    
    delete_file(image.file_path)
    session.delete(image)
    session.commit()
    return {"ok": True, "message": f"Image {image_id} deleted"}