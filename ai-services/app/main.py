from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import check_database_connection, get_db
from app.core.exceptions import register_exception_handlers
from app.routers.images import router as images_router
from app.schemas.images import HealthResponse
from app.services.modality_validator import ONNXModalityValidator
from app.services.routing import ModalityRoutingService

logger = logging.getLogger("retara.ai")


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    validator = ONNXModalityValidator(settings)
    try:
        validator.load()
    except Exception as exc:
        logger.warning("Modality validator failed to load on startup: %s", type(exc).__name__)
    app.state.modality_validator = validator
    app.state.routing_service = ModalityRoutingService()
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        description=(
            "Retara AI Services: eye-image modality validation (ONNX EfficientNet-B0) "
            "and SCR-04 modality-to-model routing. Preliminary screening support only; "
            "not a diagnostic device."
        ),
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_exception_handlers(app)
    app.include_router(images_router)

    @app.get("/health", response_model=HealthResponse, tags=["Health"])
    def health(request: Request, db: Session = Depends(get_db)) -> HealthResponse:
        db_status = "ok"
        try:
            check_database_connection(db)
        except Exception:
            db_status = "unavailable"
        validator: ONNXModalityValidator | None = getattr(
            request.app.state, "modality_validator", None
        )
        return HealthResponse(
            status="ok" if db_status == "ok" else "degraded",
            service="retara-ai-services",
            database=db_status,
            validator_loaded=bool(validator and validator.is_loaded),
        )

    return app


app = create_app()
