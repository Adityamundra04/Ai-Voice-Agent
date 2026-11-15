"""The live setup checker runs offline without crashing and never prints secrets."""

from backend.config import settings
from backend.tools import check_setup


def test_env_and_login_checks(monkeypatch, capsys):
    monkeypatch.setattr(settings, "GROQ_API_KEY", "gsk_secret_value_123")
    monkeypatch.setattr(settings, "SECRET_KEY", "s")
    monkeypatch.setattr(settings, "OWNER_NAME", "Aditya")
    monkeypatch.setattr(settings, "AGENT_NAME", "Riya")
    monkeypatch.setattr(settings, "APP_ENV", "production")
    monkeypatch.setattr(settings, "GMAIL_ADDRESS", "")
    monkeypatch.setattr(settings, "DASHBOARD_PASSWORD", "")
    check_setup.results.clear()
    check_setup.check_env()
    check_setup.check_production()
    statuses = {name: status for name, status, _ in check_setup.results}
    assert statuses["Required settings"] == "PASS"
    assert statuses["Dashboard login"] == "FAIL"
    assert "gsk_secret_value_123" not in capsys.readouterr().out
