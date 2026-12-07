"""
Device management (Admin)
"""
from typing import List
from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session, select
from app.database import get_session
from app.auth import require_admin, get_current_device
from app.models import Device
from app.schemas import DeviceResponse, DeviceAdminUpdate

router = APIRouter(prefix="/api/devices", tags=["Devices"])


@router.get("/", response_model=List[DeviceResponse])
async def list_devices(
    session: Session = Depends(get_session),
    admin: Device = Depends(require_admin),
):
    """List all registered devices (Admin only)."""
    devices = session.exec(select(Device).order_by(Device.device_number)).all()
    return [DeviceResponse.model_validate(d) for d in devices]


@router.patch("/{device_id}", response_model=DeviceResponse)
async def update_device(
    device_id: int,
    data: DeviceAdminUpdate,
    session: Session = Depends(get_session),
    admin: Device = Depends(require_admin),
):
    """Activate / deactivate / rename a device (Admin only)."""
    device = session.get(Device, device_id)
    if not device:
        raise HTTPException(404, "Device not found")
    
    if data.is_active is not None:
        device.is_active = data.is_active
    if data.is_admin is not None:
        device.is_admin = data.is_admin
    if data.notes is not None:
        device.notes = data.notes
    if data.device_name is not None:
        device.device_name = data.device_name
    
    session.add(device)
    session.commit()
    session.refresh(device)
    return DeviceResponse.model_validate(device)