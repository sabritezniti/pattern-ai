"""
3D Geometry analysis using trimesh
"""
from pathlib import Path
from typing import Optional, Dict, Any
import trimesh


def analyze_3d_file(file_path: Path) -> Dict[str, Any]:
    """
    Analyze a 3D model file and extract geometric information.
    Returns a dict with analysis results. Never invents data.
    """
    result = {
        "success": False,
        "vertex_count": None,
        "face_count": None,
        "bounding_box": None,
        "dimensions": None,
        "is_watertight": None,
        "error": None,
        "format_detected": None,
    }
    
    if not file_path.exists():
        result["error"] = "File does not exist"
        return result
    
    try:
        # Load with trimesh (supports glb, gltf, obj, stl, ply, ...)
        loaded = trimesh.load(str(file_path), force=None)
        
        # Handle Scene (multiple meshes) vs single Trimesh
        if isinstance(loaded, trimesh.Scene):
            # Combine all geometries for overall analysis
            meshes = [g for g in loaded.geometry.values() if isinstance(g, trimesh.Trimesh)]
            if not meshes:
                result["error"] = "Scene contains no triangular meshes"
                return result
            mesh = trimesh.util.concatenate(meshes)
            result["format_detected"] = "scene"
        elif isinstance(loaded, trimesh.Trimesh):
            mesh = loaded
            result["format_detected"] = "mesh"
        else:
            result["error"] = f"Unsupported loaded type: {type(loaded)}"
            return result
        
        result["vertex_count"] = int(len(mesh.vertices))
        result["face_count"] = int(len(mesh.faces))
        result["is_watertight"] = bool(mesh.is_watertight)
        
        # Bounding box
        bounds = mesh.bounds  # shape (2, 3) -> min, max
        result["bounding_box"] = {
            "min": bounds[0].tolist(),
            "max": bounds[1].tolist(),
        }
        
        # Dimensions (in model units - may not be real-world)
        extents = mesh.extents  # max - min per axis
        result["dimensions"] = {
            "x": float(extents[0]),
            "y": float(extents[1]),
            "z": float(extents[2]),
            "unit": "model_units",  # unknown until calibrated
        }
        
        result["success"] = True
        
    except Exception as e:
        result["error"] = str(e)
        print(f"[Geometry] Analysis failed for {file_path}: {e}")
    
    return result


def apply_scale_calibration(
    dimensions: Dict[str, float],
    known: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Calibrate model dimensions using a known real-world measurement.
    known = {"axis": "x"|"y"|"z", "value": 45.0, "unit": "cm"}
    """
    if not dimensions or not known:
        return dimensions
    
    axis = known.get("axis", "x").lower()
    real_value = float(known.get("value", 0))
    unit = known.get("unit", "cm")
    
    if axis not in ("x", "y", "z") or real_value <= 0:
        return dimensions
    
    model_value = dimensions.get(axis, 0)
    if model_value <= 0:
        return dimensions
    
    scale = real_value / model_value
    
    calibrated = {
        "x": dimensions["x"] * scale,
        "y": dimensions["y"] * scale,
        "z": dimensions["z"] * scale,
        "unit": unit,
        "scale_factor": scale,
        "calibrated_from": known,
    }
    return calibrated