"""
Pydantic schemas for request/response validation
"""
from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field


# ---------- Device / Auth ----------

class DeviceRegisterRequest(BaseModel):
    device_uuid: str
    device_name: Optional[str] = None
    user_agent: Optional[str] = None


class DeviceResponse(BaseModel):
    id: int
    device_uuid: str
    device_number: int
    device_name: Optional[str]
    is_active: bool
    is_admin: bool
    first_seen: datetime
    last_seen: datetime

    class Config:
        from_attributes = True


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    device: DeviceResponse
    is_new_device: bool


class MasterKeyLogin(BaseModel):
    master_key: str
    device_uuid: str
    device_name: Optional[str] = None
    user_agent: Optional[str] = None


# ---------- Project ----------

class ProjectCreate(BaseModel):
    name: str
    client_name: Optional[str] = None
    garment_type: Optional[str] = None
    description: Optional[str] = None


class ProjectUpdate(BaseModel):
    name: Optional[str] = None
    client_name: Optional[str] = None
    garment_type: Optional[str] = None
    description: Optional[str] = None
    status: Optional[str] = None
    body_measurements: Optional[Dict[str, Any]] = None
    garment_parameters: Optional[Dict[str, Any]] = None


class ProjectResponse(BaseModel):
    id: int
    name: str
    client_name: Optional[str]
    garment_type: Optional[str]
    description: Optional[str]
    status: str
    image_ids: Optional[List[int]]
    model3d_ids: Optional[List[int]]
    body_measurements: Optional[Dict[str, Any]]
    garment_parameters: Optional[Dict[str, Any]]
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


# ---------- Image ----------

class ImageTypeEnum(str):
    FRONT = "front"
    BACK = "back"
    SIDE = "side"
    DETAILS = "details"
    COLLAR = "collar"
    SLEEVE = "sleeve"
    POCKET = "pocket"
    PLEAT = "pleat"
    SEAM = "seam"
    MANNEQUIN = "mannequin"
    PATTERN_PAPER = "pattern_paper"
    PIECES = "pieces"
    OTHER = "other"


class ImageUpdate(BaseModel):
    image_type: Optional[str] = None
    notes: Optional[str] = None
    rotation: Optional[int] = None
    crop_box: Optional[Dict[str, Any]] = None


class ImageResponse(BaseModel):
    id: int
    project_id: Optional[int]
    image_type: str
    original_filename: str
    stored_filename: str
    file_path: str
    mime_type: str
    file_size: int
    width: Optional[int]
    height: Optional[int]
    notes: Optional[str]
    rotation: int
    created_at: datetime

    class Config:
        from_attributes = True


# ---------- 3D Model ----------

class Model3DUpdate(BaseModel):
    model_type: Optional[str] = None
    notes: Optional[str] = None
    scale_factor: Optional[float] = None
    known_dimension: Optional[Dict[str, Any]] = None  # {"axis": "x", "value": 45.0, "unit": "cm"}


class Model3DResponse(BaseModel):
    id: int
    project_id: Optional[int]
    model_type: str
    original_filename: str
    stored_filename: str
    file_path: str
    file_format: str
    file_size: int
    vertex_count: Optional[int]
    face_count: Optional[int]
    bounding_box: Optional[Dict[str, Any]]
    dimensions: Optional[Dict[str, Any]]
    is_watertight: Optional[bool]
    scale_factor: Optional[float]
    known_dimension: Optional[Dict[str, Any]]
    notes: Optional[str]
    is_validated: bool
    created_at: datetime

    class Config:
        from_attributes = True


# ---------- Admin ----------

class DeviceAdminUpdate(BaseModel):
    is_active: Optional[bool] = None
    is_admin: Optional[bool] = None
    notes: Optional[str] = None
    device_name: Optional[str] = None

# ---------- Phase 3: Knowledge Base ----------

class GarmentModelKBCreate(BaseModel):
    name: str
    category: Optional[str] = None
    garment_type: Optional[str] = None
    description: Optional[str] = None
    measurements: Optional[Dict[str, Any]] = None


class GarmentModelKBUpdate(BaseModel):
    name: Optional[str] = None
    category: Optional[str] = None
    garment_type: Optional[str] = None
    description: Optional[str] = None
    status: Optional[str] = None
    measurements: Optional[Dict[str, Any]] = None
    construction_rules: Optional[Dict[str, Any]] = None
    grading_rules: Optional[Dict[str, Any]] = None
    image_ids: Optional[List[int]] = None
    model3d_id: Optional[int] = None


class GarmentModelKBResponse(BaseModel):
    id: int
    name: str
    category: Optional[str]
    garment_type: Optional[str]
    description: Optional[str]
    status: str
    image_ids: Optional[List[int]]
    model3d_id: Optional[int]
    measurements: Optional[Dict[str, Any]]
    construction_rules: Optional[Dict[str, Any]]
    grading_rules: Optional[Dict[str, Any]]
    created_at: datetime
    updated_at: datetime
    validated_at: Optional[datetime]

    class Config:
        from_attributes = True


class PatternPieceCreate(BaseModel):
    name: str
    piece_code: Optional[str] = None
    quantity: int = 1
    is_mirrored: bool = False
    grainline_angle: Optional[float] = None
    seam_allowance: Optional[float] = None
    geometry: Optional[Dict[str, Any]] = None
    notes: Optional[str] = None
    sort_order: int = 0


class PatternPieceUpdate(BaseModel):
    name: Optional[str] = None
    piece_code: Optional[str] = None
    quantity: Optional[int] = None
    is_mirrored: Optional[bool] = None
    grainline_angle: Optional[float] = None
    seam_allowance: Optional[float] = None
    geometry: Optional[Dict[str, Any]] = None
    notes: Optional[str] = None
    sort_order: Optional[int] = None


class PatternPieceResponse(BaseModel):
    id: int
    garment_model_id: int
    name: str
    piece_code: Optional[str]
    quantity: int
    is_mirrored: bool
    grainline_angle: Optional[float]
    seam_allowance: Optional[float]
    geometry: Optional[Dict[str, Any]]
    notes: Optional[str]
    sort_order: int
    created_at: datetime

    class Config:
        from_attributes = True


class ConstructionRuleCreate(BaseModel):
    rule_type: str
    name: str
    description: Optional[str] = None
    parameters: Optional[Dict[str, Any]] = None
    affected_piece_ids: Optional[List[int]] = None
    sort_order: int = 0


class ConstructionRuleResponse(BaseModel):
    id: int
    garment_model_id: int
    rule_type: str
    name: str
    description: Optional[str]
    parameters: Optional[Dict[str, Any]]
    affected_piece_ids: Optional[List[int]]
    sort_order: int
    is_active: bool
    created_at: datetime

    class Config:
        from_attributes = True


class GradingRuleCreate(BaseModel):
    measurement_name: str
    piece_name: Optional[str] = None
    piece_id: Optional[int] = None
    influence_type: str = "linear"
    factor: Optional[float] = None
    direction: Optional[str] = None
    parameters: Optional[Dict[str, Any]] = None
    notes: Optional[str] = None


class GradingRuleResponse(BaseModel):
    id: int
    garment_model_id: int
    measurement_name: str
    piece_name: Optional[str]
    piece_id: Optional[int]
    influence_type: str
    factor: Optional[float]
    direction: Optional[str]
    parameters: Optional[Dict[str, Any]]
    notes: Optional[str]
    is_active: bool
    created_at: datetime

    class Config:
        from_attributes = True


class BodyProfileCreate(BaseModel):
    name: str
    gender: Optional[str] = None
    notes: Optional[str] = None
    measurements: Dict[str, float] = {}
    unit: str = "cm"


class BodyProfileUpdate(BaseModel):
    name: Optional[str] = None
    gender: Optional[str] = None
    notes: Optional[str] = None
    measurements: Optional[Dict[str, float]] = None
    unit: Optional[str] = None


class BodyProfileResponse(BaseModel):
    id: int
    name: str
    gender: Optional[str]
    notes: Optional[str]
    measurements: Dict[str, Any]
    unit: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class ReferencePatternFileResponse(BaseModel):
    id: int
    garment_model_id: int
    original_filename: str
    stored_filename: str
    file_path: str
    file_format: str
    file_size: int
    has_known_scale: bool
    scale_value: Optional[float]
    scale_unit: Optional[str]
    notes: Optional[str]
    created_at: datetime

    class Config:
        from_attributes = True
