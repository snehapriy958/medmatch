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
    validation_exception_handler,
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
