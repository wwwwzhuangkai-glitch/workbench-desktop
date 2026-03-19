import argparse
import sys
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pathlib import Path

from app.database import init_db
from app.api.packages import router as packages_router
from app.api.questions import router as questions_router
from app.api.proofread import router as proofread_router
from app.api.settings import router as settings_router
from app.api.export import router as export_router


# ── Resolve base directory (PyInstaller vs dev) ────────────────────────────
def _get_base_dir() -> Path:
    """Get base directory — handles PyInstaller frozen mode."""
    if getattr(sys, 'frozen', False):
        return Path(sys._MEIPASS)
    return Path(__file__).parent


BASE_DIR = _get_base_dir()


# ── Set Pandoc path for bundled builds ─────────────────────────────────────
def _setup_pandoc():
    """Add bundled Pandoc to PATH if available."""
    if getattr(sys, 'frozen', False):
        # 1. Look next to the executable (Electron extraResources structure)
        exe_dir = Path(sys.executable).parent
        candidates = [
            exe_dir / "pandoc",           # .app/Contents/Resources/backend/pandoc/
            Path(sys._MEIPASS) / "pandoc", # PyInstaller _MEIPASS/pandoc/
        ]
        for pandoc_dir in candidates:
            if (pandoc_dir / "pandoc").exists():
                os.environ["PATH"] = str(pandoc_dir) + os.pathsep + os.environ.get("PATH", "")
                return


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Create DB tables on startup."""
    _setup_pandoc()
    await init_db()
    yield


app = FastAPI(
    title="试题工作台",
    version="2.0.0",
    docs_url="/api/docs",
    redoc_url="/api/redoc",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Static files for images
static_dir = Path(__file__).parent / "static"
static_dir.mkdir(exist_ok=True)
app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")

# Routers (must be before frontend catch-all)
app.include_router(packages_router)
app.include_router(questions_router)
app.include_router(proofread_router)
app.include_router(settings_router)
app.include_router(export_router)


@app.get("/api/health")
async def health():
    return {"status": "ok", "app": "试题工作台", "version": "2.0.0"}


# ── Serve frontend in production ───────────────────────────────────────────
_frontend_dir = None

def _find_frontend_dir() -> Path | None:
    """Find the built frontend dist directory."""
    global _frontend_dir
    if _frontend_dir is not None:
        return _frontend_dir

    candidates = [
        BASE_DIR / "frontend_dist",                        # PyInstaller bundle
        Path(__file__).parent.parent.parent / "frontend" / "dist",  # Dev layout
    ]
    for d in candidates:
        if d.is_dir() and (d / "index.html").exists():
            _frontend_dir = d
            return d
    return None


# Mount frontend assets if available
_fd = _find_frontend_dir()
if _fd:
    app.mount("/assets", StaticFiles(directory=str(_fd / "assets")), name="frontend_assets")

    @app.get("/{full_path:path}")
    async def serve_frontend(full_path: str):
        """Catch-all: serve frontend files or fallback to index.html (SPA)."""
        fd = _find_frontend_dir()
        if fd is None:
            return {"error": "Frontend not found"}
        file_path = fd / full_path
        if file_path.is_file():
            return FileResponse(file_path)
        return FileResponse(fd / "index.html")


def main():
    """CLI entry point for running the backend."""
    parser = argparse.ArgumentParser(description="试题工作台 Backend")
    parser.add_argument("--port", type=int, default=18920)
    parser.add_argument("--host", type=str, default="127.0.0.1")
    args = parser.parse_args()

    import uvicorn
    uvicorn.run(app, host=args.host, port=args.port, log_level="info")


if __name__ == "__main__":
    main()

