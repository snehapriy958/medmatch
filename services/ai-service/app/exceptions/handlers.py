from http import HTTPStatus
import logging
from typing import Any

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError

from app.exceptions.api_exceptions import APIException
from app.exceptions.llm import (
    InvalidLLMResponseError,
    LLMConfigurationError,
    LLMRateLimitError,
    LLMTimeoutError,
)
from app.exceptions.responses import ErrorResponse

logger = logging.getLogger(__name__)


def _build_error_response(
    request: Request,
    *,
    error_name: str,
    message: str,
    status_code: int,
    details: Any = None,
) -> JSONResponse:
    """Build a sanitized ErrorResponse JSONResponse preserving X-Request-ID."""
    request_id = getattr(request.state, "request_id", None)
    response = ErrorResponse(
        error=error_name,
        message=message,
        status_code=status_code,
        path=request.url.path,
        request_id=request_id,
        details=details,
    )
    json_response = JSONResponse(
        status_code=status_code,
        content=response.model_dump(mode="json"),
    )
    if request_id:
        json_response.headers["X-Request-ID"] = request_id
    return json_response


async def api_exception_handler(
    request: Request,
    exc: APIException,
) -> JSONResponse:
    return _build_error_response(
        request,
        error_name=exc.__class__.__name__,
        message=exc.message,
        status_code=exc.status_code,
    )


async def validation_exception_handler(
    request: Request,
    exc: RequestValidationError,
) -> JSONResponse:
    return _build_error_response(
        request,
        error_name="ValidationError",
        message="Request validation failed.",
        status_code=HTTPStatus.UNPROCESSABLE_ENTITY,
        details=exc.errors(),
    )


async def database_exception_handler(
    request: Request,
    exc: SQLAlchemyError,
) -> JSONResponse:
    logger.exception(
        "Database error while processing %s %s",
        request.method,
        request.url.path,
    )
    return _build_error_response(
        request,
        error_name="DatabaseError",
        message="A database error occurred.",
        status_code=HTTPStatus.INTERNAL_SERVER_ERROR,
    )


async def llm_configuration_exception_handler(
    request: Request,
    exc: LLMConfigurationError,
) -> JSONResponse:
    logger.warning(
        "LLM configuration unavailable while processing %s %s: %s",
        request.method,
        request.url.path,
        exc,
    )
    return _build_error_response(
        request,
        error_name="LLMConfigurationError",
        message="LLM service is not configured.",
        status_code=HTTPStatus.SERVICE_UNAVAILABLE,
    )


async def llm_timeout_exception_handler(
    request: Request,
    exc: LLMTimeoutError,
) -> JSONResponse:
    """Map upstream LLM timeouts to sanitized HTTP 504."""
    logger.warning(
        "LLM request timed out while processing %s %s: %s",
        request.method,
        request.url.path,
        exc,
    )
    return _build_error_response(
        request,
        error_name="LLMTimeoutError",
        message="Eligibility evaluation timed out. Please try again.",
        status_code=HTTPStatus.GATEWAY_TIMEOUT,
    )


async def llm_rate_limit_exception_handler(
    request: Request,
    exc: LLMRateLimitError,
) -> JSONResponse:
    """Map upstream LLM quota/rate-limit errors to sanitized HTTP 429."""
    logger.warning(
        "LLM rate limit reached while processing %s %s: %s",
        request.method,
        request.url.path,
        exc,
    )
    return _build_error_response(
        request,
        error_name="LLMRateLimitError",
        message="AI service rate limit reached. Please wait and try again.",
        status_code=HTTPStatus.TOO_MANY_REQUESTS,
    )


async def invalid_llm_response_exception_handler(
    request: Request,
    exc: InvalidLLMResponseError,
) -> JSONResponse:
    """Map unrecoverable invalid upstream LLM responses to sanitized HTTP 502."""
    logger.warning(
        "Invalid upstream LLM response while processing %s %s: %s",
        request.method,
        request.url.path,
        exc,
    )
    return _build_error_response(
        request,
        error_name="InvalidLLMResponseError",
        message="AI service returned an invalid eligibility response. Please try again.",
        status_code=HTTPStatus.BAD_GATEWAY,
    )


async def generic_exception_handler(
    request: Request,
    exc: Exception,
) -> JSONResponse:
    logger.exception(
        "Unhandled exception while processing %s %s",
        request.method,
        request.url.path,
    )
    return _build_error_response(
        request,
        error_name="InternalServerError",
        message="An unexpected error occurred.",
        status_code=HTTPStatus.INTERNAL_SERVER_ERROR,
    )
