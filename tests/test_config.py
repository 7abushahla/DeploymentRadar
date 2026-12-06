import pytest

from pipeline import config


def test_backend_default_is_cli(monkeypatch):
    monkeypatch.delenv("RADAR_MODEL_BACKEND", raising=False)
    assert config.model_backend() == "cli"


def test_backend_rejects_unknown(monkeypatch):
    monkeypatch.setenv("RADAR_MODEL_BACKEND", "gpt")
    with pytest.raises(ValueError):
        config.model_backend()


def test_contact_email_absent_is_none(monkeypatch):
    monkeypatch.delenv("RADAR_CONTACT_EMAIL", raising=False)
    assert config.contact_email() is None


def test_gate_values():
    assert config.GATE == {"platform_role_f1": 0.85, "application_f1": 0.80}
