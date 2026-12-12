"""The error envelope. Responses and logs never carry submitted values or exception text."""

import logging
from collections.abc import Awaitable, Callable, Mapping
from typing import Any

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import InterfaceError, OperationalError
from starlette.exceptions import HTTPException

logger = logging.getLogger(__name__)

HTTP_ERROR_CODES = {404: "route.not_found", 405: "route.method_not_allowed"}
# pydantic quotes part of the input in these messages.
REPLACED_MESSAGES = {"uuid_parsing": "Input should be a valid UUID"}


class ApiError(Exception):
    def __init__(
        self, status_code: int, code: str, message: str, details: dict[str, Any] | None = None
    ) -> None:
        """`details` holds only enum values and kind names, never submitted input."""
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.details = details


def error_response(
    status_code: int,
    code: str,
    message: str,
    details: dict[str, Any] | None = None,
    headers: Mapping[str, str] | None = None,
) -> JSONResponse:
    error = {"code": code, "message": message, "details": details or {}}
    return JSONResponse({"error": error}, status_code=status_code, headers=headers)


async def handle_api_error(_: Request, error: ApiError) -> JSONResponse:
    return error_response(error.status_code, error.code, error.message, error.details)


async def handle_validation_error(_: Request, error: RequestValidationError) -> JSONResponse:
    fields = [
        {
            "loc": list(item["loc"]),
            "type": item["type"],
            "message": REPLACED_MESSAGES.get(item["type"], item["msg"]),
        }
        for item in error.errors()
    ]
    return error_response(422, "request.invalid", "The request is invalid.", {"fields": fields})


async def handle_http_error(_: Request, error: HTTPException) -> JSONResponse:
    return error_response(
        error.status_code,
        HTTP_ERROR_CODES.get(error.status_code, "request.failed"),
        str(error.detail),
        headers=error.headers,
    )


async def handle_database_unavailable(_: Request, error: Exception) -> JSONResponse:
    logger.error("Database unavailable: %s", type(error).__name__)
    return error_response(
        503, "database.unavailable", "The database is unavailable. Try again later."
    )


async def handle_unhandled_errors(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    # A middleware, because Starlette re-raises after an `Exception` handler and the server
    # would then log the traceback together with the exception text.
    try:
        return await call_next(request)
    except Exception as error:
        logger.error("Unhandled error: %s", type(error).__name__)
        return error_response(500, "internal.error", "An internal error occurred.")


def register_error_handlers(app: FastAPI) -> None:
    app.exception_handler(ApiError)(handle_api_error)
    app.exception_handler(RequestValidationError)(handle_validation_error)
    app.exception_handler(HTTPException)(handle_http_error)
    app.exception_handler(OperationalError)(handle_database_unavailable)
    app.exception_handler(InterfaceError)(handle_database_unavailable)
    app.middleware("http")(handle_unhandled_errors)
