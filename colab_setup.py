"""
My Industry AI Pattern - Google Colab Launcher
Run this cell in Colab to start the full application.
"""

def start_app(
    use_drive: bool = True,
    drive_folder: str = "MyIndustryAIPattern",
    port: int = 8000,
    public_url: bool = True,
):
    """
    Launch My Industry AI Pattern in Google Colab.

    Parameters
    ----------
    use_drive : bool
        If True, mount Google Drive and store all data there (persistent).
    drive_folder : str
        Folder name inside MyDrive.
    port : int
        Local port for the server.
    public_url : bool
        If True, create a public ngrok-like link via Cloudflare or similar
        (Colab free tier limitations may apply — use localtunnel / cloudflared).
    """
    import os
    import sys
    import subprocess
    from pathlib import Path

    # 1. Install dependencies
    print("📦 Installing dependencies...")
    subprocess.check_call([
        sys.executable, "-m", "pip", "install", "-q",
        "fastapi", "uvicorn[standard]", "sqlmodel", "python-multipart",
        "aiofiles", "trimesh", "numpy", "pillow", "python-jose[cryptography]",
        "passlib[bcrypt]", "pydantic-settings", "httpx", "jinja2", "python-dotenv"
    ])

    # 2. Mount Drive if requested
    data_path = None
    if use_drive:
        try:
            from google.colab import drive
            drive.mount("/content/drive", force_remount=False)
            data_path = f"/content/drive/MyDrive/{drive_folder}"
            print(f"✅ Google Drive mounted. Data will be saved to: {data_path}")
        except Exception as e:
            print(f"⚠️ Could not mount Drive ({e}). Using local /content storage (ephemeral).")
            use_drive = False

    # 3. Make sure project is in path
    project_root = Path(__file__).resolve().parent if "__file__" in dir() else Path.cwd()
    if str(project_root) not in sys.path:
        sys.path.insert(0, str(project_root))

    # 4. Configure data directory
    from app.config import configure_for_colab, setup_directories, settings
    if use_drive and data_path:
        configure_for_colab(data_path)
    else:
        setup_directories()
        print(f"📁 Using local data dir: {settings.DATA_DIR}")

    # 5. Create tables
    from app.database import create_db_and_tables
    create_db_and_tables()

    # 6. Start server
    print("\n" + "="*60)
    print("  🚀 Starting My Industry AI Pattern")
    print("="*60)

    import uvicorn
    from app.main import app

    # For Colab we often use a public tunnel
    if public_url:
        try:
            # Try cloudflared or localtunnel style
            from google.colab.output import eval_js
            print("\n⏳ Creating public URL (this may take a few seconds)...")
            # Simple approach: use Colab's built-in proxy if available
            # Otherwise user can use ngrok / cloudflared manually
            print(f"\n➡️  Local URL : http://localhost:{port}")
            print("➡️  To expose publicly, run in another cell:")
            print(f'   !npx localtunnel --port {port}')
            print("   or install cloudflared / ngrok")
        except Exception:
            pass

    print(f"\n✅ Server ready on port {port}")
    print("   Open the URL and login with the master key.")
    print("   Master key: 22459129071981sabrimyindustryaipattern1")
    print("="*60 + "\n")

    uvicorn.run(app, host="0.0.0.0", port=port, log_level="info")


if __name__ == "__main__":
    start_app()