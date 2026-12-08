"""Domain exceptions and standardized FastAPI HTTP exception handlers."""
from __future__ import annotations

from fastapi import HTTPException, Request, status
from fastapi.responses import JSONResponse


class AppError(Exception):
    def __init__(self, message: str, status_code: int = status.HTTP_400_BAD_REQUEST, code: str = "BAD_REQUEST") -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.code = code


class UnauthorizedError(AppError):
    def __init__(
        self,
        message: str = "Authentication required or token invalid.",
        code: str = "UNAUTHORIZED",
    ) -> None:
        super().__init__(message, status.HTTP_401_UNAUTHORIZED, code)


class ForbiddenError(AppError):
    def __init__(
        self,
        message: str = "You do not have permission to perform this action.",
        code: str = "FORBIDDEN",
    ) -> None:
        super().__init__(message, status.HTTP_403_FORBIDDEN, code)


class NotFoundError(AppError):
    def __init__(
        self,
        message: str = "Requested resource was not found.",
        code: str = "NOT_FOUND",
    ) -> None:
        super().__init__(message, status.HTTP_404_NOT_FOUND, code)


class ConflictError(AppError):
    def __init__(
        self,
        message: str = "Resource conflict.",
        code: str = "CONFLICT",
    ) -> None:
        super().__init__(message, status.HTTP_409_CONFLICT, code)


class RateLimitError(AppError):
    def __init__(
        self,
        message: str = "Too many requests. Please try again shortly.",
        code: str = "RATE_LIMITED",
    ) -> None:
        super().__init__(message, status.HTTP_429_TOO_MANY_REQUESTS, code)


class DatabaseUnavailableError(AppError):
    def __init__(
        self,
        message: str = "Database service is temporarily unavailable.",
        code: str = "DATABASE_UNAVAILABLE",
    ) -> None:
        super().__init__(message, status.HTTP_503_SERVICE_UNAVAILABLE, code)


async def app_error_handler(_: Request, exc: AppError) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": {"code": exc.code, "message": exc.message}, "detail": exc.message},
    )


async def value_error_handler(_: Request, exc: ValueError) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_400_BAD_REQUEST,
        content={"error": {"code": "INVALID_INPUT", "message": str(exc)}, "detail": str(exc)},
    )


async def http_exception_handler(_: Request, exc: HTTPException) -> JSONResponse:
    msg = exc.detail if isinstance(exc.detail, str) else "Request failed."
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": {"code": f"HTTP_{exc.status_code}", "message": msg}, "detail": exc.detail},
    )


async def unhandled_exception_handler(_: Request, __: Exception) -> JSONResponse:
    # Never expose internal stack traces to clients
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "error": {"code": "INTERNAL_ERROR", "message": "An unexpected server error occurred."},
            "detail": "An unexpected server error occurred.",
        },
    )
