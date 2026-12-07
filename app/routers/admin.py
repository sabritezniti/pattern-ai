"""
Admin panel endpoints
"""
from fastapi import APIRouter, Depends
from sqlmodel import Session, select, func
from app.database import get_session
from app.auth import require_admin
from app.models import Device, Project, GarmentImage, Garment3DModel, GarmentModelKB

router = APIRouter(prefix="/api/admin", tags=["Admin"])


@router.get("/stats")
async def get_stats(
    session: Session = Depends(get_session),
    admin: Device = Depends(require_admin),
):
    """Dashboard statistics for Admin."""
    devices_count = session.exec(select(func.count(Device.id))).one()
    active_devices = session.exec(
        select(func.count(Device.id)).where(Device.is_active == True)
    ).one()
    projects_count = session.exec(select(func.count(Project.id))).one()
    images_count = session.exec(select(func.count(GarmentImage.id))).one()
    models3d_count = session.exec(select(func.count(Garment3DModel.id))).one()
    kb_count = session.exec(select(func.count(GarmentModelKB.id))).one()
    
    return {
        "devices": {"total": devices_count, "active": active_devices},
        "projects": projects_count,
        "images": images_count,
        "models_3d": models3d_count,
        "knowledge_base_models": kb_count,
    }