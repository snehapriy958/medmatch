from __future__ import annotations

import sys
from pathlib import Path
from unittest.mock import MagicMock, Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import seed_demo_data


def test_main_bootstraps_demo_admin_after_first_login_returns_401(
    monkeypatch,
) -> None:
    monkeypatch.setattr(
        seed_demo_data,
        "_local_setting",
        lambda name: "development" if name == "ENVIRONMENT" else "",
    )
    client = MagicMock()
    client.__enter__.return_value = client
    monkeypatch.setattr(seed_demo_data.httpx, "Client", lambda **_: client)

    login = Mock(
        side_effect=[
            seed_demo_data.LoginError("Login failed: HTTP 401", 401),
            *([{"accessToken": "test"}] * 9),
        ]
    )
    monkeypatch.setattr(seed_demo_data, "login", login)
    bootstrap = Mock()
    monkeypatch.setattr(seed_demo_data, "bootstrap_demo_admin", bootstrap)
    monkeypatch.setattr(seed_demo_data, "ensure_demo_accounts", Mock())
    monkeypatch.setattr(seed_demo_data, "ensure_generated_trials", Mock(return_value=set()))
    monkeypatch.setattr(seed_demo_data, "ensure_patients_and_matches", Mock())

    seed_demo_data.main()

    bootstrap.assert_called_once_with()
    assert login.call_count == 10
