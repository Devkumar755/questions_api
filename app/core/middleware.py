"""Standardized JSON response middleware and global exception handlers."""

import json
import logging
from typing import Any, Dict, Iterable, Optional, Set

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint

from app.core.config import settings

logger = logging.getLogger(__name__)

EXCLUDED_PATHS: Set[str] = {
    "/docs",
    "/docs/oauth2-redirect",
    "/redoc",
    "/openapi.json",
}

_METHOD_MESSAGES: Dict[str, str] = {
    "GET": "Fetched successfully",
    "POST": "Created successfully",
    "PUT": "Updated successfully",
    "PATCH": "Updated successfully",
    "DELETE": "Deleted successfully",
}


def _is_envelope(payload: Any) -> bool:
    """Return True if payload already conforms to the standard response envelope."""
    if not isinstance(payload, dict):
        return False
    if not isinstance(payload.get("status"), bool):
        return False
    if "data" not in payload:
        return False
    return ("message" in payload and payload["status"] is True) or (
        "error" in payload and payload["status"] is False
    )


def _default_message(method: str, status_code: int) -> str:
    if status_code == status.HTTP_201_CREATED:
        return "Created successfully"
    return _METHOD_MESSAGES.get(method.upper(), "Request successful")


def _extract_error_message(payload: Any, fallback: str) -> str:
    if isinstance(payload, dict):
        if isinstance(payload.get("error"), str):
            return payload["error"]
        if "detail" in payload:
            detail = payload["detail"]
            return detail if isinstance(detail, str) else json.dumps(detail)
    if isinstance(payload, str) and payload:
        return payload
    return fallback


def _filtered_headers(headers: Iterable[tuple[str, str]]) -> Dict[str, str]:
    """Copy response headers while dropping stale Content-Length."""
    return {
        key: value
        for key, value in headers
        if key.lower() != "content-length"
    }


def error_response(
    *,
    status_code: int,
    message: str,
    headers: Optional[Dict[str, str]] = None,
) -> JSONResponse:
    """Build a standardized error JSONResponse."""
    return JSONResponse(
        status_code=status_code,
        content={
            "status": False,
            "error": message,
            "data": None,
        },
        headers=headers,
    )


class StandardResponseMiddleware(BaseHTTPMiddleware):
    """Wrap JSON API responses in a consistent {status, message/error, data} envelope."""

    async def dispatch(
        self,
        request: Request,
        call_next: RequestResponseEndpoint,
    ) -> Response:
        if request.url.path in EXCLUDED_PATHS:
            return await call_next(request)

        try:
            response = await call_next(request)
        except Exception as exc:
            logger.exception("Unhandled exception during request processing")
            detail = str(exc) if settings.DEBUG else "Internal server error"
            return error_response(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                message=detail,
            )

        if response.status_code in {
            status.HTTP_204_NO_CONTENT,
            status.HTTP_304_NOT_MODIFIED,
        }:
            return response

        content_type = response.headers.get("content-type", "")
        if "application/json" not in content_type.lower():
            return response

        body_bytes = b""
        async for chunk in response.body_iterator:
            body_bytes += chunk

        headers = _filtered_headers(response.headers.items())

        if not body_bytes:
            payload: Any = None
        else:
            try:
                payload = json.loads(body_bytes.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                return Response(
                    content=body_bytes,
                    status_code=response.status_code,
                    headers=headers,
                    media_type=content_type,
                )

        if _is_envelope(payload):
            return JSONResponse(
                status_code=response.status_code,
                content=payload,
                headers=headers,
            )

        if response.status_code >= 400:
            return error_response(
                status_code=response.status_code,
                message=_extract_error_message(payload, "Request failed"),
                headers=headers,
            )

        return JSONResponse(
            status_code=response.status_code,
            content={
                "status": True,
                "message": _default_message(request.method, response.status_code),
                "data": payload,
            },
            headers=headers,
        )


def register_exception_handlers(app: FastAPI) -> None:
    """Register global exception handlers returning the standardized error envelope."""

    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(
        _request: Request,
        exc: StarletteHTTPException,
    ) -> JSONResponse:
        detail = exc.detail if isinstance(exc.detail, str) else json.dumps(exc.detail)
        return error_response(
            status_code=exc.status_code,
            message=detail,
            headers=dict(exc.headers) if exc.headers else None,
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        _request: Request,
        exc: RequestValidationError,
    ) -> JSONResponse:
        formatted_errors = "; ".join(
            f"{'.'.join(str(part) for part in err['loc'])}: {err['msg']}"
            for err in exc.errors()
        )
        return error_response(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            message=formatted_errors or "Validation error",
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(
        _request: Request,
        exc: Exception,
    ) -> JSONResponse:
        logger.exception("Unhandled application exception")
        detail = str(exc) if settings.DEBUG else "Internal server error"
        return error_response(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            message=detail,
        )
