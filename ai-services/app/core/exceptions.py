from __future__ import annotations

import logging
from typing import Any

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError

logger = logging.getLogger("retara.ai")


class AppError(Exception):
    def __init__(
        self,
        code: str,
        message: str,
        status_code: int = status.HTTP_400_BAD_REQUEST,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code
        self.details = details


class UnsupportedMediaError(AppError):
    def __init__(self, message: str, code: str = "unsupported_media_type") -> None:
        super().__init__(code=code, message=message, status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE)


class PayloadTooLargeError(AppError):
    def __init__(self, message: str, code: str = "file_too_large") -> None:
        super().__init__(code=code, message=message, status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE)


class InvalidImageError(AppError):
    def __init__(self, message: str, code: str = "invalid_image") -> None:
        super().__init__(code=code, message=message, status_code=status.HTTP_400_BAD_REQUEST)


class ModelUnavailableError(AppError):
    def __init__(self, message: str, code: str = "model_unavailable") -> None:
        super().__init__(code=code, message=message, status_code=status.HTTP_503_SERVICE_UNAVAILABLE)


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def handle_app_error(_request: Request, exc: AppError) -> JSONResponse:
        payload: dict[str, Any] = {
            "status": "error",
            "code": exc.code,
            "message": exc.message,
        }
        if exc.details:
            payload["details"] = exc.details
        return JSONResponse(status_code=exc.status_code, content=payload)

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(_request: Request, exc: RequestValidationError) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content={
                "status": "error",
                "code": "validation_error",
                "message": "Request validation failed.",
                "details": {"errors": exc.errors()},
            },
        )

    @app.exception_handler(SQLAlchemyError)
    async def handle_sqlalchemy_error(_request: Request, exc: SQLAlchemyError) -> JSONResponse:
        logger.exception("Database error occurred: %s", type(exc).__name__)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={
                "status": "error",
                "code": "database_error",
                "message": "A database error occurred while processing the request.",
            },
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_error(_request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled error occurred: %s", type(exc).__name__)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={
                "status": "error",
                "code": "internal_server_error",
                "message": "An unexpected internal error occurred.",
            },
        )
