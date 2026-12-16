import logging
import threading
from contextlib import asynccontextmanager
from urllib.parse import urlsplit

from fastapi import Depends, FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.cleanup import CleanupWorker
from app.config import settings
from app.db import SessionLocal, engine, schema_problem
from app.request_text import CleanRequestText, known_ids
from app.routers import admin, audits, auth, help, hiring, jobs, openings, resumes, sso, talent, tools, triage
from app.scanner import effective_engine, second_look_on
from app.seed import seed_if_empty
from app.studio.ai import claude_enabled

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")


log = logging.getLogger(__name__)

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "strict-origin-when-cross-origin",
}

# Methods that change state. With cookie sessions these need a same-site Origin, see _origin_allowed.
UNSAFE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


def _origin_of(url: str) -> str:
    parts = urlsplit(url.strip())
    return f"{parts.scheme}://{parts.netloc}".lower() if parts.scheme and parts.netloc else ""


def _allowed_origins() -> set[str]:
    origins = {_origin_of(origin) for origin in settings.cors_origins}
    origins.add(_origin_of(settings.public_base_url))
    origins.discard("")
    return origins


def _origin_allowed(request: Request) -> bool:
    """CSRF guard on top of SameSite=Lax: a browser always sends Origin on a cross-site POST, so an unsafe /api
    request carrying a foreign Origin is refused. No Origin (server-to-server, curl, tests) passes."""
    if request.method not in UNSAFE_METHODS or not request.url.path.startswith("/api/"):
        return True
    origin = request.headers.get("origin")
    return origin is None or _origin_of(origin) in _allowed_origins()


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
    # The schema is changed only by migrations, run as a deploy step (`alembic upgrade head`, see README), never by
    # the app: a server never alters its own database, and several workers never race to migrate it.
    problem = schema_problem(engine)
    if problem:
        raise RuntimeError(problem)
    if settings.seed_demo_data:
        with SessionLocal() as db:
            seed_if_empty(db)  # every start, but it only ever writes to an empty database
    if effective_engine() != "rules":
        threading.Thread(target=_warm_up_local_engine, name="engine-warm-up", daemon=True).start()
    cleanup = CleanupWorker(settings.cleanup_interval_hours)
    cleanup.start()
    yield
    cleanup.stop()


def create_app() -> FastAPI:
    # The interactive docs map every route for an attacker, so production doesn't serve them.
    docs = not settings.is_production
    app = FastAPI(
        title="Skora API",
        version="2.0.0",
        lifespan=lifespan,
        dependencies=[Depends(known_ids)],
        docs_url="/docs" if docs else None,
        redoc_url="/redoc" if docs else None,
        openapi_url="/openapi.json" if docs else None,
    )
    app.add_middleware(CleanRequestText)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,  # the session cookie
        allow_methods=["*"],
        allow_headers=["Content-Type"],
    )
    for module in (auth, sso, audits, admin, help, tools, triage, talent, resumes, jobs, hiring, openings):
        app.include_router(module.router)

    @app.middleware("http")
    async def origin_check(request: Request, call_next):
        if not _origin_allowed(request):
            return JSONResponse({"detail": "Cross-site request refused"}, status_code=status.HTTP_403_FORBIDDEN)
        return await call_next(request)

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
            # What else goes to Anthropic's API: unclear scan lines, and writing help when the user asks for it.
            "ai_second_look": second_look_on(),
            "ai_writing": claude_enabled(),
            # The web app shows the one-click demo sign-in only when the demo accounts exist.
            "demo_mode": settings.seed_demo_data,
        }

    return app


app = create_app()
