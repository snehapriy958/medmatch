import uuid
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from app.services.audit_service import AuditService


def test_audit_service_log_creates_and_returns_response():
    repo = MagicMock()
    created_id = uuid.uuid4()
    hospital_id = uuid.uuid4()
    resource_id = uuid.uuid4()
    user_id = uuid.uuid4()
    now = datetime.now(timezone.utc)
    repo.create.return_value = SimpleNamespace(
        id=created_id,
        performed_by_id=user_id,
        performed_by_username="demo-contact-001@example.com",
        performed_by_role="SYSTEM_ADMIN",
        hospital_id=hospital_id,
        hospital_name="Apollo Test Hospital",
        action="TRIAL_CREATED",
        resource_type="TRIAL",
        resource_id=resource_id,
        details="Created demo trial",
        created_at=now,
    )

    service = AuditService(repo)
    result = service.log(
        action="TRIAL_CREATED",
        resource_type="TRIAL",
        performed_by_id=user_id,
        performed_by_username="demo-contact-001@example.com",
        performed_by_role="SYSTEM_ADMIN",
        hospital_id=hospital_id,
        hospital_name="Apollo Test Hospital",
        resource_id=resource_id,
        details="Created demo trial",
    )

    assert result is not None
    assert result.id == created_id
    assert result.action == "TRIAL_CREATED"
    assert result.hospital_id == hospital_id
    repo.create.assert_called_once()


def test_audit_service_log_propagates_repository_errors():
    repo = MagicMock()
    repo.create.side_effect = RuntimeError("db failure")
    service = AuditService(repo)

    with pytest.raises(RuntimeError, match="db failure"):
        service.log(action="FAIL", resource_type="TRIAL")
