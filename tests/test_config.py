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


def test_dotenv_loads_without_overriding(tmp_path, monkeypatch):
    env = tmp_path / ".env"
    env.write_text("# comment\nOPENALEX_API_KEY=abc\nRADAR_CONTACT_EMAIL=\"x@example.org\"\n")
    monkeypatch.delenv("OPENALEX_API_KEY", raising=False)
    monkeypatch.setenv("RADAR_CONTACT_EMAIL", "kept@example.org")
    config.load_dotenv(env)
    import os
    assert os.environ["OPENALEX_API_KEY"] == "abc"
    assert os.environ["RADAR_CONTACT_EMAIL"] == "kept@example.org"


def test_dotenv_missing_file_is_fine(tmp_path):
    config.load_dotenv(tmp_path / "absent.env")
