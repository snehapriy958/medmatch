import json
from http import HTTPStatus

import pytest
from fastapi.exceptions import RequestValidationError
from sqlalchemy.exc import SQLAlchemyError
from starlette.requests import Request

from app.exceptions.api_exceptions import (
    APIException,
    BadRequestException,
    ConflictException,
    DatabaseException,
    ExternalServiceException,
    ForbiddenException,
    NotFoundException,
    UnauthorizedException,
)
from app.exceptions.handlers import (
    api_exception_handler,
    database_exception_handler,
    generic_exception_handler,
    invalid_llm_response_exception_handler,
    llm_configuration_exception_handler,
    llm_rate_limit_exception_handler,
    llm_timeout_exception_handler,
    validation_exception_handler,
)
from app.exceptions.llm import (
    InvalidLLMResponseError,
    LLMConfigurationError,
    LLMRateLimitError,
    LLMTimeoutError,
)


def _make_request(path: str = "/api/test", request_id: str | None = "req-123") -> Request:
    scope = {
        "type": "http",
        "method": "GET",
        "path": path,
        "headers": [],
        "query_string": b"",
    }
    request = Request(scope)
    if request_id is not None:
        request.state.request_id = request_id
    return request


@pytest.mark.parametrize(
    ("exc_cls", "expected_status", "default_msg"),
    [
        (APIException, HTTPStatus.INTERNAL_SERVER_ERROR, "boom"),
        (BadRequestException, HTTPStatus.BAD_REQUEST, "Bad request."),
        (UnauthorizedException, HTTPStatus.UNAUTHORIZED, "Authentication required."),
        (ForbiddenException, HTTPStatus.FORBIDDEN, "Access denied."),
        (NotFoundException, HTTPStatus.NOT_FOUND, "Resource not found."),
        (ConflictException, HTTPStatus.CONFLICT, "Resource already exists."),
        (DatabaseException, HTTPStatus.INTERNAL_SERVER_ERROR, "Database operation failed."),
        (ExternalServiceException, HTTPStatus.SERVICE_UNAVAILABLE, "External service unavailable."),
    ],
)
def test_api_exception_subclasses_set_status_and_message(exc_cls, expected_status, default_msg):
    exc = exc_cls("boom") if exc_cls is APIException else exc_cls()
    assert exc.status_code == expected_status
    assert exc.message == default_msg
    assert str(exc) == default_msg


@pytest.mark.anyio
async def test_api_exception_handler_includes_request_id():
    req = _make_request("/api/trials/1", "req-abc")
    resp = await api_exception_handler(req, NotFoundException("Trial missing"))
    payload = json.loads(resp.body)
    assert resp.status_code == HTTPStatus.NOT_FOUND
    assert resp.headers["X-Request-ID"] == "req-abc"
    assert payload["error"] == "NotFoundException"
    assert payload["message"] == "Trial missing"
    assert payload["path"] == "/api/trials/1"
    assert payload["request_id"] == "req-abc"


@pytest.mark.anyio
async def test_validation_exception_handler_returns_422_and_details():
    req = _make_request("/api/patients", None)
    exc = RequestValidationError([{"loc": ("body", "mrn"), "msg": "Field required", "type": "missing"}])
    resp = await validation_exception_handler(req, exc)
    payload = json.loads(resp.body)
    assert resp.status_code == HTTPStatus.UNPROCESSABLE_ENTITY
    assert "X-Request-ID" not in resp.headers
    assert payload["error"] == "ValidationError"
    assert payload["details"][0]["loc"] == ["body", "mrn"]


@pytest.mark.anyio
async def test_database_and_generic_exception_handlers_hide_internal_details():
    req = _make_request("/api/matching/search", "req-db")
    db_resp = await database_exception_handler(req, SQLAlchemyError("secret connection string"))
    db_payload = json.loads(db_resp.body)
    assert db_resp.status_code == HTTPStatus.INTERNAL_SERVER_ERROR
    assert db_resp.headers["X-Request-ID"] == "req-db"
    assert db_payload["error"] == "DatabaseError"
    assert "secret" not in db_payload["message"]

    gen_resp = await generic_exception_handler(req, RuntimeError("internal detail"))
    gen_payload = json.loads(gen_resp.body)
    assert gen_resp.status_code == HTTPStatus.INTERNAL_SERVER_ERROR
    assert gen_payload["error"] == "InternalServerError"
    assert "internal detail" not in gen_payload["message"]


@pytest.mark.parametrize(
    ("handler_fn", "exc", "expected_status", "expected_error", "leaked_secret"),
    [
        (
            llm_timeout_exception_handler,
            LLMTimeoutError("upstream timeout ai-key=secret-123"),
            HTTPStatus.GATEWAY_TIMEOUT,
            "LLMTimeoutError",
            "secret-123",
        ),
        (
            llm_rate_limit_exception_handler,
            LLMRateLimitError("quota exhausted key=secret-456"),
            HTTPStatus.TOO_MANY_REQUESTS,
            "LLMRateLimitError",
            "secret-456",
        ),
        (
            llm_configuration_exception_handler,
            LLMConfigurationError("missing API key AIzaSecret789"),
            HTTPStatus.SERVICE_UNAVAILABLE,
            "LLMConfigurationError",
            "AIzaSecret789",
        ),
        (
            invalid_llm_response_exception_handler,
            InvalidLLMResponseError("raw malformed provider trace secret-000"),
            HTTPStatus.BAD_GATEWAY,
            "InvalidLLMResponseError",
            "secret-000",
        ),
    ],
)
@pytest.mark.anyio
async def test_llm_exception_handlers_return_sanitized_status_codes(
    handler_fn, exc, expected_status, expected_error, leaked_secret
):
    req = _make_request("/api/matching/evaluate", "req-llm-1")
    resp = await handler_fn(req, exc)
    payload = json.loads(resp.body)
    assert resp.status_code == expected_status
    assert resp.headers["X-Request-ID"] == "req-llm-1"
    assert payload["error"] == expected_error
    assert payload["status_code"] == expected_status
    assert payload["path"] == "/api/matching/evaluate"
    assert payload["request_id"] == "req-llm-1"
    assert leaked_secret not in payload["message"]


@pytest.mark.parametrize(
    ("raised_exc", "expected_status", "expected_error", "leaked_text"),
    [
        (LLMTimeoutError("provider deadline AIzaSecretTimeout"), 504, "LLMTimeoutError", "AIzaSecretTimeout"),
        (LLMRateLimitError("429 RESOURCE_EXHAUSTED raw quota"), 429, "LLMRateLimitError", "RESOURCE_EXHAUSTED"),
        (LLMConfigurationError("bad key AIzaSecretCfg"), 503, "LLMConfigurationError", "AIzaSecretCfg"),
        (InvalidLLMResponseError("raw unparseable json {bad}"), 502, "InvalidLLMResponseError", "{bad}"),
    ],
)
def test_evaluate_endpoint_maps_llm_runtime_errors_without_leaking_provider_details(
    raised_exc, expected_status, expected_error, leaked_text
):
    from unittest.mock import MagicMock
    from uuid import uuid4
    from fastapi.testclient import TestClient

    from app.api.deps import get_current_hospital_id, get_current_user, get_matching_service
    from app.main import app

    hospital_id = uuid4()
    mock_matching = MagicMock()
    mock_matching.evaluate_eligibility.side_effect = raised_exc

    app.dependency_overrides[get_current_user] = lambda: {
        "sub": "doc-1",
        "email": "doc@hospital.test",
        "role": "PHYSICIAN",
        "hospital_id": str(hospital_id),
    }
    app.dependency_overrides[get_current_hospital_id] = lambda: hospital_id
    app.dependency_overrides[get_matching_service] = lambda: mock_matching

    try:
        with TestClient(app) as client:
            response = client.post(
                "/api/matching/evaluate",
                headers={"X-Request-ID": "req-eval-err"},
                json={"patient_note": "54-year-old male with Stage II colon cancer and ECOG 0."},
            )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == expected_status
    assert response.headers["X-Request-ID"] == "req-eval-err"
    payload = response.json()
    assert payload["error"] == expected_error
    assert payload["status_code"] == expected_status
    assert payload["request_id"] == "req-eval-err"
    assert leaked_text not in response.text
