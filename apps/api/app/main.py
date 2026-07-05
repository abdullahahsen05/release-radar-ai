from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.router import api_router, v1_router
from app.core.config import APP_VERSION, get_settings
from app.core.errors import register_error_handlers
from app.core.limits import RequestSizeLimitMiddleware
from app.core.logging import configure_logging
from app.core.middleware import RequestContextMiddleware

OPENAPI_TAGS = [
    {"name": "health", "description": "Liveness, readiness, and version probes."},
    {
        "name": "scans",
        "description": (
            "Submit public GitHub repositories for scanning and read scan "
            "status, findings, evidence, and reports."
        ),
    },
    {
        "name": "evals",
        "description": "Run evaluation metrics that verify report quality and evidence coverage.",
    },
]


def create_app() -> FastAPI:
    configure_logging()
    settings = get_settings()

    app = FastAPI(
        title=settings.app_name,
        version=APP_VERSION,
        openapi_url="/openapi.json",
        openapi_tags=OPENAPI_TAGS,
        description=(
            "Release Radar scans a public GitHub repository, enriches its "
            "dependencies with release and vulnerability intelligence, and "
            "produces an evidence-backed upgrade risk report."
        ),
    )

    app.add_middleware(RequestContextMiddleware)
    app.add_middleware(RequestSizeLimitMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_error_handlers(app)

    app.include_router(api_router)
    app.include_router(v1_router)

    return app


app = create_app()
