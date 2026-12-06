import logging
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .config import get_settings
from .database import Base, engine
from .routers import auth, dashboard, plan, profile, runs

logging.basicConfig(level=logging.INFO)

app = FastAPI(title="RunAI API", version="1.0.0",
              description="Intelligent GPS-based running coach — training engine, run processing, analytics and AI coaching.")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in get_settings().cors_origins.split(",") if o.strip()],
    allow_credentials=True, allow_methods=["*"], allow_headers=["*"],
)


@app.on_event("startup")
def _create_tables() -> None:
    # For a production deployment, replace with Alembic migrations.
    Base.metadata.create_all(engine)


for r in (auth.router, profile.router, plan.router, runs.router, dashboard.router):
    app.include_router(r)


@app.get("/api/health")
def health():
    return {"ok": True, "ai": bool(get_settings().anthropic_api_key)}


# Serve the built React app (frontend/dist) when present, so one container can run everything.
DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"
if DIST.exists():
    app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")

    import mimetypes
    mimetypes.add_type("application/manifest+json", ".webmanifest")
    ROOT = DIST.resolve()

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str):
        f = (DIST / path).resolve()
        if not (path and f.is_file() and ROOT in f.parents):
            f = ROOT / "index.html"
        # The app shell and service worker must always be re-checked so updates reach installed apps.
        headers = {"Cache-Control": "no-cache"} if f.name in ("index.html", "sw.js", "manifest.webmanifest") else None
        return FileResponse(f, headers=headers)
