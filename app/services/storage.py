"""
File storage service - images and 3D models
Organized, permanent storage
"""
import os
import uuid
import shutil
from pathlib import Path
from datetime import datetime
from typing import Optional, Tuple
from fastapi import UploadFile, HTTPException
from PIL import Image
import aiofiles

from app.config import settings


ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
ALLOWED_IMAGE_MIME = {"image/jpeg", "image/png", "image/webp", "image/jpg"}

ALLOWED_3D_EXTENSIONS = {".glb", ".gltf", ".obj", ".stl", ".ply"}
ALLOWED_3D_MIME = {
    "model/gltf-binary", "model/gltf+json", "application/octet-stream",
    "text/plain", "application/sla", "application/vnd.ms-pki.stl"
}


def _safe_filename(original: str) -> str:
    """Generate a safe unique filename preserving extension."""
    ext = Path(original).suffix.lower()
    timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    unique = uuid.uuid4().hex[:10]
    return f"{timestamp}_{unique}{ext}"


async def save_image(
    file: UploadFile,
    image_type: str = "other",
    project_id: Optional[int] = None,
) -> Tuple[str, str, int, Optional[int], Optional[int]]:
    """
    Save uploaded image.
    Returns: (stored_filename, relative_path, file_size, width, height)
    """
    if not file.filename:
        raise HTTPException(400, "No filename provided")
    
    ext = Path(file.filename).suffix.lower()
    if ext not in ALLOWED_IMAGE_EXTENSIONS:
        raise HTTPException(400, f"Unsupported image format: {ext}. Allowed: {ALLOWED_IMAGE_EXTENSIONS}")
    
    # Validate content type lightly
    content_type = file.content_type or ""
    if content_type and content_type not in ALLOWED_IMAGE_MIME and not content_type.startswith("image/"):
        raise HTTPException(400, f"Invalid content type: {content_type}")
    
    stored_name = _safe_filename(file.filename)
    
    # Organize by type
    type_dir = settings.UPLOAD_IMAGES_DIR / image_type
    type_dir.mkdir(parents=True, exist_ok=True)
    
    if project_id:
        project_dir = type_dir / f"project_{project_id}"
        project_dir.mkdir(exist_ok=True)
        full_path = project_dir / stored_name
        relative = f"images/{image_type}/project_{project_id}/{stored_name}"
    else:
        full_path = type_dir / stored_name
        relative = f"images/{image_type}/{stored_name}"
    
    # Write file
    content = await file.read()
    file_size = len(content)
    
    async with aiofiles.open(full_path, "wb") as f:
        await f.write(content)
    
    # Extract dimensions with Pillow
    width, height = None, None
    try:
        with Image.open(full_path) as img:
            width, height = img.size
            # Auto-orient based on EXIF if present
            from PIL import ImageOps
            img = ImageOps.exif_transpose(img)
            if img.size != (width, height):
                img.save(full_path)
                width, height = img.size
    except Exception as e:
        print(f"[WARN] Could not read image dimensions: {e}")
    
    return stored_name, relative, file_size, width, height


async def save_3d_model(
    file: UploadFile,
    project_id: Optional[int] = None,
) -> Tuple[str, str, str, int]:
    """
    Save uploaded 3D model.
    Returns: (stored_filename, relative_path, file_format, file_size)
    """
    if not file.filename:
        raise HTTPException(400, "No filename provided")
    
    ext = Path(file.filename).suffix.lower()
    if ext not in ALLOWED_3D_EXTENSIONS:
        raise HTTPException(
            400, 
            f"Unsupported 3D format: {ext}. Allowed: {ALLOWED_3D_EXTENSIONS}. "
            "Note: formats are validated on load with trimesh."
        )
    
    stored_name = _safe_filename(file.filename)
    file_format = ext.lstrip(".")
    
    if project_id:
        project_dir = settings.UPLOAD_MODELS3D_DIR / f"project_{project_id}"
        project_dir.mkdir(parents=True, exist_ok=True)
        full_path = project_dir / stored_name
        relative = f"models3d/project_{project_id}/{stored_name}"
    else:
        full_path = settings.UPLOAD_MODELS3D_DIR / stored_name
        relative = f"models3d/{stored_name}"
    
    content = await file.read()
    file_size = len(content)
    
    # Basic size limit (100 MB)
    if file_size > 100 * 1024 * 1024:
        raise HTTPException(400, "3D file too large (max 100 MB)")
    
    async with aiofiles.open(full_path, "wb") as f:
        await f.write(content)
    
    return stored_name, relative, file_format, file_size


def get_absolute_path(relative_path: str) -> Path:
    """Convert relative storage path to absolute."""
    # relative is like "images/front/xxx.jpg" or "models3d/xxx.glb"
    if relative_path.startswith("images/"):
        return settings.DATA_DIR / "uploads" / relative_path
    elif relative_path.startswith("models3d/"):
        return settings.DATA_DIR / "uploads" / relative_path
    else:
        return settings.DATA_DIR / "uploads" / relative_path


def delete_file(relative_path: str) -> bool:
    """Delete a stored file. Returns True if deleted."""
    abs_path = get_absolute_path(relative_path)
    if abs_path.exists():
        abs_path.unlink()
        return True
    return False