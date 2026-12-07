"""
My Industry AI Pattern - Main FastAPI application
Phase 1 + Phase 2 + Phase 3
"""
from pathlib import Path
from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, FileResponse
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings, setup_directories
from app.database import create_db_and_tables

# Routers
from app.routers import auth, devices, projects, images, models_3d, admin, knowledge, patterns, grading, recognition, validation, export

app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="Intelligent pattern design, generation, modification and validation platform for the garment industry.",
    docs_url="/api/docs",
    redoc_url="/api/redoc",
)

# CORS - allow everything in development / Colab
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(auth.router)
app.include_router(devices.router)
app.include_router(projects.router)
app.include_router(images.router)
app.include_router(models_3d.router)
app.include_router(admin.router)
app.include_router(knowledge.router)
app.include_router(patterns.router)
app.include_router(grading.router)
app.include_router(recognition.router)
app.include_router(validation.router)
app.include_router(export.router)

# Static files
STATIC_DIR = Path(__file__).resolve().parent.parent / "static"
if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.on_event("startup")
def on_startup():
    setup_directories()
    create_db_and_tables()
    print(f"\n{'='*60}")
    print(f"  {settings.APP_NAME} v{settings.APP_VERSION}")
    print(f"  Data dir : {settings.DATA_DIR}")
    print(f"  Database : {settings.DB_PATH}")
    print(f"{'='*60}\n")


@app.get("/", response_class=HTMLResponse)
async def root():
    """Serve the main frontend."""
    index = STATIC_DIR / "index.html"
    if index.exists():
        return FileResponse(index)
    return HTMLResponse("""
    <h1>My Industry AI Pattern</h1>
    <p>Backend is running. Frontend not found yet.</p>
    <p><a href="/api/docs">API Documentation</a></p>
    """)



@app.get("/view-2d3d", response_class=HTMLResponse)
async def view_2d3d_page():
    page = STATIC_DIR / "view_2d3d.html"
    if page.exists():
        return FileResponse(page)
    return HTMLResponse("<h1>2D/3D view not found</h1>")

@app.get("/health")
async def health():
    return {
        "status": "ok",
        "app": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "data_dir": str(settings.DATA_DIR),
    }


@app.get("/viewer/{model_id}")
async def viewer_page(model_id: int):
    """Serve the Three.js 3D viewer page."""
    viewer = STATIC_DIR / "viewer.html"
    if viewer.exists():
        return FileResponse(viewer)
    return HTMLResponse("<h1>3D Viewer not found</h1>")