"""
My Industry AI Pattern - Configuration
"""
import os
from pathlib import Path
# Detect if running in Google Colab
IN_COLAB = False
try:
    import google.colab
    IN_COLAB = True
except ImportError:
    pass


class Settings:
    APP_NAME: str = "My Industry AI Pattern"
    APP_VERSION: str = "0.8.0"
    MASTER_KEY: str = "22459129071981sabrimyindustryaipattern1"
    
    # Paths - will be overridden in Colab to use Google Drive
    BASE_DIR: Path = Path(__file__).resolve().parent.parent
    DATA_DIR: Path = BASE_DIR / "data"
    DB_PATH: Path = DATA_DIR / "db" / "my_industry.db"
    UPLOAD_IMAGES_DIR: Path = DATA_DIR / "uploads" / "images"
    UPLOAD_MODELS3D_DIR: Path = DATA_DIR / "uploads" / "models3d"
    
    # Auth
    SECRET_KEY: str = "change-this-in-production-use-env"  # Will be overridden
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 7  # 7 days
    
    # Device management
    DEVICE_NUMBER_START: int = 1
    
settings = Settings()


def setup_directories():
    """Create all required directories."""
    settings.DATA_DIR.mkdir(parents=True, exist_ok=True)
    settings.DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    settings.UPLOAD_IMAGES_DIR.mkdir(parents=True, exist_ok=True)
    settings.UPLOAD_MODELS3D_DIR.mkdir(parents=True, exist_ok=True)
    
    # Subfolders by type for better organization
    for sub in ["front", "back", "side", "details", "collar", "sleeve", 
                "pocket", "pleat", "seam", "mannequin", "pattern_paper", 
                "pieces", "other"]:
        (settings.UPLOAD_IMAGES_DIR / sub).mkdir(exist_ok=True)


def configure_for_colab(drive_base: str = "/content/drive/MyDrive/MyIndustryAIPattern"):
    """
    Call this from Colab after mounting Drive.
    Makes all data persistent across runtime restarts.
    """
    global settings
    drive_path = Path(drive_base)
    drive_path.mkdir(parents=True, exist_ok=True)
    
    settings.DATA_DIR = drive_path / "data"
    settings.DB_PATH = settings.DATA_DIR / "db" / "my_industry.db"
    settings.UPLOAD_IMAGES_DIR = settings.DATA_DIR / "uploads" / "images"
    settings.UPLOAD_MODELS3D_DIR = settings.DATA_DIR / "uploads" / "models3d"
    
    setup_directories()
    print(f"[OK] Data directory set to: {settings.DATA_DIR}")
    print(f"[OK] Database will be at: {settings.DB_PATH}")
    return settings


# Initialize local directories on import
setup_directories()