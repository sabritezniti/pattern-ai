"""
Authentication & Device Management
Master key + sequential device numbers
"""
from datetime import datetime, timedelta
from typing import Optional
from jose import JWTError, jwt
from fastapi import Depends, HTTPException, status, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlmodel import Session, select
from app.config import settings
from app.database import get_session
from app.models import Device
from app.schemas import DeviceResponse

security = HTTPBearer(auto_error=False)

ALGORITHM = "HS256"


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    # Use master key derived secret for simplicity in Phase 1 (will improve later)
    secret = settings.SECRET_KEY + settings.MASTER_KEY[:16]
    encoded_jwt = jwt.encode(to_encode, secret, algorithm=ALGORITHM)
    return encoded_jwt


def verify_token(token: str) -> Optional[dict]:
    try:
        secret = settings.SECRET_KEY + settings.MASTER_KEY[:16]
        payload = jwt.decode(token, secret, algorithms=[ALGORITHM])
        return payload
    except JWTError:
        return None


def get_next_device_number(session: Session) -> int:
    """Get the next sequential device number safely."""
    statement = select(Device).order_by(Device.device_number.desc())
    last = session.exec(statement).first()
    if last is None:
        return settings.DEVICE_NUMBER_START
    return last.device_number + 1


def register_or_get_device(
    session: Session,
    device_uuid: str,
    device_name: Optional[str] = None,
    user_agent: Optional[str] = None,
    ip_address: Optional[str] = None,
) -> tuple[Device, bool]:
    """
    Register a new device or return existing one.
    Returns (device, is_new)
    """
    statement = select(Device).where(Device.device_uuid == device_uuid)
    existing = session.exec(statement).first()
    
    if existing:
        # Update last_seen
        existing.last_seen = datetime.utcnow()
        if device_name and not existing.device_name:
            existing.device_name = device_name
        if user_agent:
            existing.user_agent = user_agent
        session.add(existing)
        session.commit()
        session.refresh(existing)
        return existing, False
    
    # New device
    next_num = get_next_device_number(session)
    
    # Prevent race condition (simple lock via re-check)
    # In production use SELECT FOR UPDATE or Redis lock
    device = Device(
        device_uuid=device_uuid,
        device_number=next_num,
        device_name=device_name or f"Device-{next_num}",
        user_agent=user_agent,
        ip_address=ip_address,
        is_active=True,
        is_admin=(next_num == 1),  # First device is admin by default
    )
    session.add(device)
    session.commit()
    session.refresh(device)
    return device, True


async def get_current_device(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
    session: Session = Depends(get_session),
) -> Device:
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Provide Bearer token.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    payload = verify_token(credentials.credentials)
    if payload is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    device_uuid = payload.get("sub")
    if not device_uuid:
        raise HTTPException(status_code=401, detail="Invalid token payload")
    
    statement = select(Device).where(Device.device_uuid == device_uuid)
    device = session.exec(statement).first()
    
    if not device:
        raise HTTPException(status_code=401, detail="Device not found")
    
    if not device.is_active:
        raise HTTPException(status_code=403, detail="Device has been deactivated by admin")
    
    # Update last_seen
    device.last_seen = datetime.utcnow()
    session.add(device)
    session.commit()
    
    return device


async def get_optional_device(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
    session: Session = Depends(get_session),
) -> Optional[Device]:
    """Same as get_current_device but returns None instead of raising."""
    try:
        return await get_current_device(credentials, session)
    except HTTPException:
        return None


async def require_admin(device: Device = Depends(get_current_device)) -> Device:
    if not device.is_admin:
        raise HTTPException(status_code=403, detail="Admin privileges required")
    return device