"""SILAMBU API. In production it also serves the built interface, so one container is enough."""
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text

from . import db
from .config import get_settings
from .routers import admin, assistant, auth, complaints, networks, notices, sites, work
from .services import monitor, seed

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"


@asynccontextmanager
async def lifespan(_: FastAPI):
    db.init_db()
    seed.first_run()
    monitor.start_timer()
    yield


app = FastAPI(title="SILAMBU", version="1.0.0", lifespan=lifespan, docs_url="/api/docs", openapi_url="/api/openapi.json", redoc_url=None)
for r in (auth, work, complaints, sites, networks, notices, assistant, admin):
    app.include_router(r.router)


@app.middleware("http")
async def headers(request: Request, call_next):
    r = await call_next(request)
    r.headers["X-Content-Type-Options"] = "nosniff"
    r.headers["X-Frame-Options"] = "DENY"
    r.headers["Referrer-Policy"] = "no-referrer"
    if not request.url.path.startswith("/api/docs"):
        r.headers["Content-Security-Policy"] = "default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; font-src 'self' data:; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
    if request.url.path.startswith("/api") and "cache-control" not in r.headers:
        r.headers["Cache-Control"] = "no-store"
    return r


@app.get("/api/health", tags=["Work"])
def health():
    try:
        with db.engine.connect() as c:
            c.execute(text("SELECT 1"))
    except Exception:
        return JSONResponse({"ok": False}, 503)
    return dict(ok=True, mode=get_settings().data_mode, pgvector=db.has_pgvector)


@app.api_route("/api/{path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE"], include_in_schema=False)
def unknown(path: str):
    raise HTTPException(404, "This address does not exist.")


if DIST.exists():
    app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def interface(path: str):
        f = (DIST / path).resolve()
        return FileResponse(f if path and f.is_relative_to(DIST) and f.is_file() else DIST / "index.html")
