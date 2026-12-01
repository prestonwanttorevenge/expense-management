from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException


class AppError(Exception):
    """Base domain/application exception rendered as RFC 7807 Problem Details."""

    def __init__(
        self,
        status_code: int,
        code: str,
        title: str,
        detail: str,
        errors: list[dict[str, Any]] | None = None,
    ) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.code = code
        self.title = title
        self.detail = detail
        self.errors = errors


class NotFoundError(AppError):
    def __init__(self, detail: str, code: str = "NOT_FOUND") -> None:
        super().__init__(
            status_code=404,
            code=code,
            title="Resource Not Found",
            detail=detail,
        )


class ConflictError(AppError):
    def __init__(self, detail: str, code: str = "CONFLICT") -> None:
        super().__init__(
            status_code=409,
            code=code,
            title="Resource Conflict",
            detail=detail,
        )


class DomainValidationError(AppError):
    def __init__(
        self,
        detail: str,
        code: str = "VALIDATION_ERROR",
        errors: list[dict[str, Any]] | None = None,
    ) -> None:
        super().__init__(
            status_code=422,
            code=code,
            title="Validation Error",
            detail=detail,
            errors=errors,
        )


def _problem_response(
    request: Request,
    status_code: int,
    code: str,
    title: str,
    detail: str,
    errors: list[dict[str, Any]] | None = None,
) -> JSONResponse:
    request_id = getattr(request.state, "request_id", None)
    payload: dict[str, Any] = {
        "type": f"https://alikaka.local/errors/{code.lower().replace('_', '-')}",
        "title": title,
        "status": status_code,
        "code": code,
        "detail": detail,
        "instance": request.url.path,
    }
    if request_id:
        payload["request_id"] = request_id
    if errors:
        payload["errors"] = errors
    headers = {"X-Request-ID": request_id} if request_id else None
    return JSONResponse(
        status_code=status_code,
        content=payload,
        media_type="application/problem+json",
        headers=headers,
    )


def register_exception_handlers(app: FastAPI) -> None:
    """Attach unified RFC 7807 exception handlers to the FastAPI instance."""

    @app.exception_handler(AppError)
    async def handle_app_error(request: Request, exc: AppError) -> JSONResponse:
        return _problem_response(
            request=request,
            status_code=exc.status_code,
            code=exc.code,
            title=exc.title,
            detail=exc.detail,
            errors=exc.errors,
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        formatted_errors = []
        for err in exc.errors():
            loc = [str(part) for part in err.get("loc", ()) if part != "body"]
            formatted_errors.append(
                {
                    "field": ".".join(loc) if loc else "body",
                    "message": err.get("msg", "Invalid value"),
                }
            )
        detail = "; ".join(
            f"{item['field']}: {item['message']}" for item in formatted_errors
        ) or "Dữ liệu gửi lên không hợp lệ."
        return _problem_response(
            request=request,
            status_code=422,
            code="VALIDATION_ERROR",
            title="Validation Error",
            detail=detail,
            errors=formatted_errors,
        )

    @app.exception_handler(StarletteHTTPException)
    async def handle_http_exception(
        request: Request, exc: StarletteHTTPException
    ) -> JSONResponse:
        code_map = {
            400: ("BAD_REQUEST", "Bad Request"),
            404: ("NOT_FOUND", "Resource Not Found"),
            405: ("METHOD_NOT_ALLOWED", "Method Not Allowed"),
            409: ("CONFLICT", "Resource Conflict"),
            422: ("VALIDATION_ERROR", "Validation Error"),
        }
        code, title = code_map.get(exc.status_code, ("HTTP_ERROR", "HTTP Error"))
        return _problem_response(
            request=request,
            status_code=exc.status_code,
            code=code,
            title=title,
            detail=str(exc.detail),
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_error(
        request: Request, exc: Exception
    ) -> JSONResponse:
        return _problem_response(
            request=request,
            status_code=500,
            code="INTERNAL_SERVER_ERROR",
            title="Internal Server Error",
            detail="Đã xảy ra lỗi hệ thống ngoài dự kiến.",
        )
