"""Regression tests for demo tenant provisioning and sanitized login failures."""

import importlib.util
from pathlib import Path
from unittest.mock import Mock

import pytest

_seed_path = Path(__file__).resolve().parents[3] / "scripts" / "seed_demo_data.py"
_spec = importlib.util.spec_from_file_location("seed_demo_data_ordering", _seed_path)
assert _spec is not None and _spec.loader is not None
seed_demo_data = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(seed_demo_data)


class FakeResponse:
    def __init__(self, status_code, payload=None, text=""):
        self.status_code = status_code
        self._payload = payload
        self.text = text

    def json(self):
        return self._payload

    def raise_for_status(self):
        if self.status_code >= 400:
            raise AssertionError(f"Unexpected HTTP {self.status_code}")


def test_demo_accounts_create_hospitals_before_users_including_hosp002():
    client = Mock()
    events = []

    def get(url, **_kwargs):
        assert url.endswith("/hospitals")
        return FakeResponse(200, [])

    def post(url, json, **_kwargs):
        if url.endswith("/hospitals"):
            events.append(("hospital", json["code"]))
            return FakeResponse(
                201,
                {"code": json["code"], "id": f"id-{json['code']}"},
            )
        if url.endswith("/auth/register"):
            events.append(("user", json["email"], json["hospitalId"]))
            return FakeResponse(201)
        raise AssertionError(f"Unexpected POST endpoint: {url}")

    client.get.side_effect = get
    client.post.side_effect = post

    hospitals = seed_demo_data.ensure_demo_accounts(client, {"Authorization": "test"})

    last_hospital_event = max(
        index for index, event in enumerate(events) if event[0] == "hospital"
    )
    first_user_event = min(
        index for index, event in enumerate(events) if event[0] == "user"
    )
    assert last_hospital_event < first_user_event
    assert hospitals["HOSP002"] == "id-HOSP002"
    hosp002_users = [event for event in events if event[0] == "user" and event[2] == "id-HOSP002"]
    assert len(hosp002_users) == 5


def test_login_failure_reports_only_status_and_email(capsys):
    client = Mock()
    client.post.return_value = FakeResponse(401, {"accessToken": "secret-token"})

    with pytest.raises(
        RuntimeError,
        match=r"Login failed: HTTP 401 for demo-contact-007@example.com",
    ) as error:
        seed_demo_data.login(client, "demo-contact-007@example.com")

    output = capsys.readouterr().out
    assert output.strip() == "Login failed: HTTP 401 for demo-contact-007@example.com"
    assert "password" not in output.lower()
    assert "secret-token" not in output
    assert "secret-token" not in str(error.value)
