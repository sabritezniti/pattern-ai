"""
SQLModel database models - Phase 1 + Phase 2
All tables needed for Auth, Devices, Projects, Images, 3D Models, Admin
"""
from datetime import datetime
from typing import Optional, List
from sqlmodel import SQLModel, Field, Relationship, Column, JSON
from sqlalchemy import Text


# ==================== AUTH & DEVICES ====================

class Device(SQLModel, table=True):
    """Registered devices with sequential numbers."""
    __tablename__ = "devices"
    
    id: Optional[int] = Field(default=None, primary_key=True)
    device_uuid: str = Field(index=True, unique=True)  # Client-generated UUID
    device_number: int = Field(index=True, unique=True)  # Sequential: 1, 2, 3...
    device_name: Optional[str] = None
    user_agent: Optional[str] = None
    ip_address: Optional[str] = None
    is_active: bool = Field(default=True)
    is_admin: bool = Field(default=False)
    first_seen: datetime = Field(default_factory=datetime.utcnow)
    last_seen: datetime = Field(default_factory=datetime.utcnow)
    notes: Optional[str] = None


class User(SQLModel, table=True):
    """Optional users linked to devices (for future multi-user)."""
    __tablename__ = "users"
    
    id: Optional[int] = Field(default=None, primary_key=True)
    device_id: Optional[int] = Field(default=None, foreign_key="devices.id")
    display_name: Optional[str] = None
    role: str = Field(default="user")  # user | admin
    created_at: datetime = Field(default_factory=datetime.utcnow)


# ==================== PROJECTS ====================

class Project(SQLModel, table=True):
    __tablename__ = "projects"
    
    id: Optional[int] = Field(default=None, primary_key=True)
    name: str
    client_name: Optional[str] = None
    garment_type: Optional[str] = None  # shirt, pants, dress...
    description: Optional[str] = Field(default=None, sa_column=Column(Text))
    
    # Owner
    device_id: Optional[int] = Field(default=None, foreign_key="devices.id")
    
    # Status
    status: str = Field(default="draft")  # draft | in_progress | validated | archived
    
    # Linked assets (JSON lists of IDs for flexibility in Phase 1-2)
    image_ids: Optional[List[int]] = Field(default=None, sa_column=Column(JSON))
    model3d_ids: Optional[List[int]] = Field(default=None, sa_column=Column(JSON))
    reference_model_id: Optional[int] = None  # From Knowledge Base later
    
    # Measurements & Parameters (JSON for flexibility)
    body_measurements: Optional[dict] = Field(default=None, sa_column=Column(JSON))
    garment_parameters: Optional[dict] = Field(default=None, sa_column=Column(JSON))
    
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    last_opened: Optional[datetime] = None


# ==================== IMAGES ====================

class GarmentImage(SQLModel, table=True):
    __tablename__ = "garment_images"
    
    id: Optional[int] = Field(default=None, primary_key=True)
    project_id: Optional[int] = Field(default=None, foreign_key="projects.id", index=True)
    
    # Classification
    image_type: str = Field(index=True)  # front | back | side | details | collar | sleeve | pocket | pleat | seam | mannequin | pattern_paper | pieces | other
    original_filename: str
    stored_filename: str
    file_path: str
    mime_type: str
    file_size: int  # bytes
    
    # Metadata
    width: Optional[int] = None
    height: Optional[int] = None
    orientation: Optional[int] = None  # EXIF orientation
    notes: Optional[str] = Field(default=None, sa_column=Column(Text))
    
    # Processing
    is_processed: bool = Field(default=False)
    rotation: int = Field(default=0)  # degrees applied
    crop_box: Optional[dict] = Field(default=None, sa_column=Column(JSON))  # {x, y, w, h}
    
    uploaded_by_device_id: Optional[int] = Field(default=None, foreign_key="devices.id")
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)


# ==================== 3D MODELS ====================

class Garment3DModel(SQLModel, table=True):
    __tablename__ = "garment_3d_models"
    
    id: Optional[int] = Field(default=None, primary_key=True)
    project_id: Optional[int] = Field(default=None, foreign_key="projects.id", index=True)
    
    # Classification
    model_type: str = Field(default="garment")  # garment | mannequin | body | pattern_piece | other
    original_filename: str
    stored_filename: str
    file_path: str
    file_format: str  # glb | gltf | obj | stl | ply
    mime_type: Optional[str] = None
    file_size: int
    
    # Geometry analysis (extracted by trimesh)
    vertex_count: Optional[int] = None
    face_count: Optional[int] = None
    bounding_box: Optional[dict] = Field(default=None, sa_column=Column(JSON))  # {min: [x,y,z], max: [x,y,z]}
    dimensions: Optional[dict] = Field(default=None, sa_column=Column(JSON))  # {x, y, z} in model units
    is_watertight: Optional[bool] = None
    scale_factor: Optional[float] = None  # user calibration
    known_dimension: Optional[dict] = Field(default=None, sa_column=Column(JSON))  # user provided reference {axis, value, unit}
    
    notes: Optional[str] = Field(default=None, sa_column=Column(Text))
    is_validated: bool = Field(default=False)
    
    uploaded_by_device_id: Optional[int] = Field(default=None, foreign_key="devices.id")
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)


# ==================== ADMIN / KNOWLEDGE (skeleton for Phase 3) ====================

class GarmentModelKB(SQLModel, table=True):
    """Knowledge Base garment model - full definition comes in Phase 3."""
    __tablename__ = "garment_models_kb"
    
    id: Optional[int] = Field(default=None, primary_key=True)
    name: str
    category: Optional[str] = None
    garment_type: Optional[str] = None
    description: Optional[str] = Field(default=None, sa_column=Column(Text))
    
    status: str = Field(default="draft")  # draft | in_progress | pending_validation | validated | rejected
    
    # Links (will be expanded)
    image_ids: Optional[List[int]] = Field(default=None, sa_column=Column(JSON))
    model3d_id: Optional[int] = None
    
    measurements: Optional[dict] = Field(default=None, sa_column=Column(JSON))
    construction_rules: Optional[dict] = Field(default=None, sa_column=Column(JSON))
    grading_rules: Optional[dict] = Field(default=None, sa_column=Column(JSON))
    
    created_by_device_id: Optional[int] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    validated_at: Optional[datetime] = None


# ==================== LOGS ====================

class AdminLog(SQLModel, table=True):
    __tablename__ = "admin_logs"
    
    id: Optional[int] = Field(default=None, primary_key=True)
    device_id: Optional[int] = None
    action: str
    details: Optional[str] = Field(default=None, sa_column=Column(Text))
    created_at: datetime = Field(default_factory=datetime.utcnow)

# ==================== PHASE 3: KNOWLEDGE BASE DETAILS ====================

class PatternPieceKB(SQLModel, table=True):
    """Pieces that make up a reference pattern in the Knowledge Base."""
    __tablename__ = "pattern_pieces_kb"

    id: Optional[int] = Field(default=None, primary_key=True)
    garment_model_id: int = Field(foreign_key="garment_models_kb.id", index=True)

    name: str                          # Devant, Dos, Manche, Col, Poignet, Poche...
    piece_code: Optional[str] = None   # e.g. F, B, S, C
    quantity: int = Field(default=1)   # how many times cut
    is_mirrored: bool = Field(default=False)
    grainline_angle: Optional[float] = None  # degrees
    seam_allowance: Optional[float] = None   # cm default

    # Geometry (JSON for Phase 3 flexibility; later parametric engine)
    geometry: Optional[dict] = Field(default=None, sa_column=Column(JSON))
    # example: {"points": [...], "curves": [...], "dimensions": {...}}

    notes: Optional[str] = Field(default=None, sa_column=Column(Text))
    sort_order: int = Field(default=0)
    created_at: datetime = Field(default_factory=datetime.utcnow)


class ReferencePatternFile(SQLModel, table=True):
    """Uploaded reference pattern files (PDF, DXF, SVG, image with scale)."""
    __tablename__ = "reference_pattern_files"

    id: Optional[int] = Field(default=None, primary_key=True)
    garment_model_id: int = Field(foreign_key="garment_models_kb.id", index=True)

    original_filename: str
    stored_filename: str
    file_path: str
    file_format: str                   # pdf | dxf | svg | jpg | png | webp
    file_size: int
    mime_type: Optional[str] = None

    # Scale information
    has_known_scale: bool = Field(default=False)
    scale_value: Optional[float] = None      # e.g. 1.0 means 1:1
    scale_unit: Optional[str] = None         # cm | mm
    reference_length_mm: Optional[float] = None  # a known length on the drawing

    notes: Optional[str] = Field(default=None, sa_column=Column(Text))
    uploaded_by_device_id: Optional[int] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)


class ConstructionRule(SQLModel, table=True):
    """Construction rules attached to a garment model."""
    __tablename__ = "construction_rules"

    id: Optional[int] = Field(default=None, primary_key=True)
    garment_model_id: int = Field(foreign_key="garment_models_kb.id", index=True)

    rule_type: str   # seam | dart | pleat | ease | collar | sleeve | armhole | pocket | lining | button | zipper | seam_allowance | grainline | other
    name: str
    description: Optional[str] = Field(default=None, sa_column=Column(Text))

    # Flexible parameters
    parameters: Optional[dict] = Field(default=None, sa_column=Column(JSON))
    # e.g. {"value_cm": 1.0, "position": "side_seam", "affected_pieces": ["Devant", "Dos"]}

    affected_piece_ids: Optional[List[int]] = Field(default=None, sa_column=Column(JSON))
    sort_order: int = Field(default=0)
    is_active: bool = Field(default=True)
    created_at: datetime = Field(default_factory=datetime.utcnow)


class GradingRule(SQLModel, table=True):
    """Grading rules: how each measurement affects geometry."""
    __tablename__ = "grading_rules"

    id: Optional[int] = Field(default=None, primary_key=True)
    garment_model_id: int = Field(foreign_key="garment_models_kb.id", index=True)

    measurement_name: str          # chest, waist, hip, shoulder, sleeve_length...
    piece_name: Optional[str] = None
    piece_id: Optional[int] = None

    # How the measurement influences the piece
    influence_type: str = Field(default="linear")  # linear | proportional | fixed | custom
    factor: Optional[float] = None                 # e.g. 0.25 means 1/4 of the difference
    direction: Optional[str] = None               # x | y | both | radial
    parameters: Optional[dict] = Field(default=None, sa_column=Column(JSON))

    notes: Optional[str] = Field(default=None, sa_column=Column(Text))
    is_active: bool = Field(default=True)
    created_at: datetime = Field(default_factory=datetime.utcnow)


class BodyProfile(SQLModel, table=True):
    """Body measurement profiles (Phase 3 skeleton, full use in Phase 5)."""
    __tablename__ = "body_profiles"

    id: Optional[int] = Field(default=None, primary_key=True)
    device_id: Optional[int] = Field(default=None, foreign_key="devices.id")
    name: str                              # Person 1, Client A...
    gender: Optional[str] = None
    notes: Optional[str] = Field(default=None, sa_column=Column(Text))

    # Core measurements in cm
    measurements: dict = Field(default={}, sa_column=Column(JSON))
    # Expected keys: chest, waist, hips, shoulders, back_length, front_length,
    #                arm_length, arm_circumference, neck, height, ...

    unit: str = Field(default="cm")
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
