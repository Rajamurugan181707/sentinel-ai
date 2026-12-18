import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.exc import SQLAlchemyError

from app.api.auth import ensure_admin
from app.api.routes import router
from app.config import settings
from app.database import models  # noqa: F401  (registers tables)
from app.database.session import Base, SessionLocal, engine

logging.basicConfig(level=logging.INFO)


@asynccontextmanager
async def lifespan(_: FastAPI):
    # shortcut: create_all instead of migrations; move to Alembic when the schema starts changing.
    try:
        Base.metadata.create_all(engine)
        with SessionLocal() as db:
            if ensure_admin(db):
                logging.getLogger("sentinel").info("Created the first administrator from the environment")
    except SQLAlchemyError:
        logging.getLogger("sentinel").warning("Database unreachable; start it with: docker compose up -d db")
    yield


def create_app() -> FastAPI:
    app = FastAPI(title=settings.app_name, version=settings.version, lifespan=lifespan,
                  docs_url="/docs" if settings.docs_enabled else None, redoc_url=None,
                  openapi_url="/openapi.json" if settings.docs_enabled else None)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["GET", "POST"],
        allow_headers=["Authorization", "Content-Type"],
    )
    app.include_router(router)

    @app.middleware("http")
    async def security_headers(request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["X-Frame-Options"] = "DENY"
        if request.url.path.startswith("/api"):
            response.headers["Cache-Control"] = "no-store"  # results and tokens must not sit in shared caches
        return response

    dist = Path(settings.static_dir).resolve()
    if (dist / "index.html").is_file():
        app.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")
        csp = ("default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; "
               "connect-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'")

        @app.get("/{path:path}", include_in_schema=False)
        def dashboard(path: str):
            if path.startswith(("api/", "docs", "redoc", "openapi.json")):  # server paths are never the app shell
                raise HTTPException(404, "Not found")
            file = (dist / path).resolve()
            if path and file.is_file() and dist in file.parents:  # never serve anything outside the build folder
                return FileResponse(file)
            return FileResponse(dist / "index.html", headers={"Content-Security-Policy": csp})

    return app


app = create_app()
