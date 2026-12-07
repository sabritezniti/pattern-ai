"""
Authentication routes
"""
from fastapi import APIRouter, Depends, Request, HTTPException
from sqlmodel import Session
from app.database import get_session
from app.auth import register_or_get_device, create_access_token, get_current_device
from app.schemas import MasterKeyLogin, AuthResponse, DeviceResponse
from app.config import settings
from app.models import Device

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


@router.post("/login", response_model=AuthResponse)
async def login_with_master_key(
    data: MasterKeyLogin,
    request: Request,
    session: Session = Depends(get_session),
):
    """
    Login / Register device using the master key.
    First device becomes admin automatically.
    """
    if data.master_key != settings.MASTER_KEY:
        raise HTTPException(status_code=401, detail="Invalid master key")
    
    ip = request.client.host if request.client else None
    
    device, is_new = register_or_get_device(
        session=session,
        device_uuid=data.device_uuid,
        device_name=data.device_name,
        user_agent=data.user_agent,
        ip_address=ip,
    )
    
    if not device.is_active:
        raise HTTPException(status_code=403, detail="This device has been deactivated")
    
    token = create_access_token(data={"sub": device.device_uuid, "num": device.device_number})
    
    return AuthResponse(
        access_token=token,
        device=DeviceResponse.model_validate(device),
        is_new_device=is_new,
    )


@router.get("/me", response_model=DeviceResponse)
async def get_me(device: Device = Depends(get_current_device)):
    """Return current authenticated device info."""
    return DeviceResponse.model_validate(device)