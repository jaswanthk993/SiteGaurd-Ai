from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.v1 import actions, auth, evidence, governance, hazards, inspections, sites
from app.core.config import get_settings
from app.database.session import SessionLocal, init_db
from app.services.bootstrap_service import bootstrap_rbac_and_defaults


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    db = SessionLocal()
    try:
        bootstrap_rbac_and_defaults(db)
    finally:
        db.close()
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    settings.validate_security_posture()
    app = FastAPI(
        title="SiteGuard AI API",
        description="Autonomous Construction Safety, Hazard Intelligence & Verified Corrective-Action Platform",
        version="1.0.0",
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def add_security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        return response

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(_request: Request, _exc: Exception):
        return JSONResponse(status_code=500, content={"detail": "Internal server error"})

    prefix = "/api/v1"
    app.include_router(auth.router, prefix=prefix)
    app.include_router(sites.router, prefix=prefix)
    app.include_router(inspections.router, prefix=prefix)
    app.include_router(evidence.router, prefix=prefix)
    app.include_router(hazards.router, prefix=prefix)
    app.include_router(actions.router, prefix=prefix)
    app.include_router(governance.router, prefix=prefix)
    return app


app = create_app()
