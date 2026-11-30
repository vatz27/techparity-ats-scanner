import logging
import threading
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.app_settings import bootstrap_accounts
from app.config import settings
from app.db import Base, SessionLocal, add_new_columns, engine
from app.routers import admin, audits, auth, help, hiring, jobs, resumes, talent, tools, triage
from app.scanner import effective_engine
from app.seed import seed_if_empty

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")


log = logging.getLogger(__name__)

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "strict-origin-when-cross-origin",
}


def _warm_up_local_engine() -> None:
    """Load the embedding model and O*NET data (downloading them on first run) before the first real scan."""
    from app.engine.semantic.engine import semantic_scan

    try:
        semantic_scan("Warm-up role\nRequirements\n- Python", "Warm-up\n- Python developer")
        log.info("Local semantic engine ready")
    except Exception:  # scans fall back to the rule engine, so startup must not fail
        log.exception("Local semantic engine failed to warm up")


@asynccontextmanager
async def lifespan(_: FastAPI):
    # create_all plus new nullable columns is enough while every schema change is additive; switch to Alembic
    # migrations before one isn't.
    Base.metadata.create_all(engine)
    add_new_columns(engine)
    with SessionLocal() as db:
        if settings.seed_demo_data:
            seed_if_empty(db)
        bootstrap_accounts(db)
    if effective_engine() != "rules":
        threading.Thread(target=_warm_up_local_engine, name="engine-warm-up", daemon=True).start()
    yield


def create_app() -> FastAPI:
    # The interactive docs map every route for an attacker, so production doesn't serve them.
    docs = not settings.is_production
    app = FastAPI(
        title="TechParity AI - Audit Suite API",
        version="2.0.0",
        lifespan=lifespan,
        docs_url="/docs" if docs else None,
        redoc_url="/redoc" if docs else None,
        openapi_url="/openapi.json" if docs else None,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["*"],
        allow_headers=["Authorization", "Content-Type"],
    )
    for module in (auth, audits, admin, help, tools, triage, talent, resumes, jobs, hiring):
        app.include_router(module.router)

    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        response = await call_next(request)
        for name, value in SECURITY_HEADERS.items():
            response.headers.setdefault(name, value)
        return response

    @app.get("/api/health", tags=["health"])
    def health() -> dict:
        engine = effective_engine()
        return {
            "status": "ok",
            "scan_engine": engine,
            "ai_model": settings.ai_model if engine == "claude" else None,
            # The web app shows the one-click demo sign-in only when the demo accounts exist.
            "demo_mode": settings.seed_demo_data,
        }

    return app


app = create_app()
