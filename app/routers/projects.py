"""
Project management
"""
from typing import List
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session, select
from app.database import get_session
from app.auth import get_current_device
from app.models import Project, Device
from app.schemas import ProjectCreate, ProjectUpdate, ProjectResponse

router = APIRouter(prefix="/api/projects", tags=["Projects"])


@router.post("/", response_model=ProjectResponse)
async def create_project(
    data: ProjectCreate,
    session: Session = Depends(get_session),
    device: Device = Depends(get_current_device),
):
    project = Project(
        name=data.name,
        client_name=data.client_name,
        garment_type=data.garment_type,
        description=data.description,
        device_id=device.id,
        status="draft",
        image_ids=[],
        model3d_ids=[],
    )
    session.add(project)
    session.commit()
    session.refresh(project)
    return ProjectResponse.model_validate(project)


@router.get("/", response_model=List[ProjectResponse])
async def list_my_projects(
    session: Session = Depends(get_session),
    device: Device = Depends(get_current_device),
):
    """List projects belonging to the current device."""
    statement = select(Project).where(Project.device_id == device.id).order_by(Project.updated_at.desc())
    projects = session.exec(statement).all()
    return [ProjectResponse.model_validate(p) for p in projects]


@router.get("/{project_id}", response_model=ProjectResponse)
async def get_project(
    project_id: int,
    session: Session = Depends(get_session),
    device: Device = Depends(get_current_device),
):
    project = session.get(Project, project_id)
    if not project:
        raise HTTPException(404, "Project not found")
    # Simple ownership check (Phase 1)
    if project.device_id != device.id and not device.is_admin:
        raise HTTPException(403, "Access denied")
    
    project.last_opened = datetime.utcnow()
    session.add(project)
    session.commit()
    return ProjectResponse.model_validate(project)


@router.patch("/{project_id}", response_model=ProjectResponse)
async def update_project(
    project_id: int,
    data: ProjectUpdate,
    session: Session = Depends(get_session),
    device: Device = Depends(get_current_device),
):
    project = session.get(Project, project_id)
    if not project:
        raise HTTPException(404, "Project not found")
    if project.device_id != device.id and not device.is_admin:
        raise HTTPException(403, "Access denied")
    
    update_data = data.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(project, key, value)
    project.updated_at = datetime.utcnow()
    
    session.add(project)
    session.commit()
    session.refresh(project)
    return ProjectResponse.model_validate(project)


@router.delete("/{project_id}")
async def delete_project(
    project_id: int,
    session: Session = Depends(get_session),
    device: Device = Depends(get_current_device),
):
    project = session.get(Project, project_id)
    if not project:
        raise HTTPException(404, "Project not found")
    if project.device_id != device.id and not device.is_admin:
        raise HTTPException(403, "Access denied")
    
    session.delete(project)
    session.commit()
    return {"ok": True, "message": f"Project {project_id} deleted"}