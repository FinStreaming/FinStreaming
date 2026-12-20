# Import the settings class being tested.
from finstream_api.core.config import Settings


def test_settings_use_defaults(monkeypatch):
    """Verify defaults are used when no matching environment variables exist."""
    # monkeypatch is a pytest fixture that temporarily changes process state
    # and restores it automatically when this test finishes.
    # Remove these variables so the test is independent of the developer's shell.
    # raising=False means deletion is allowed even if a variable is already absent.
    monkeypatch.delenv("FINSTREAM_APP_NAME", raising=False)
    monkeypatch.delenv("FINSTREAM_ENVIRONMENT", raising=False)

    # Create settings after clearing the variables so defaults are loaded.
    settings = Settings()

    # Confirm the values match the defaults declared on Settings.
    assert settings.app_name == "FinStream Transaction API"
    assert settings.environment == "development"


def test_settings_read_environment_variables(monkeypatch):
    """Verify FINSTREAM_-prefixed environment variables override defaults."""
    # Temporarily set environment variables; monkeypatch restores their prior
    # values after the test, so these changes do not leak into other tests.
    monkeypatch.setenv("FINSTREAM_APP_NAME", "FinStream Test API")
    monkeypatch.setenv("FINSTREAM_ENVIRONMENT", "test")

    # Settings reads the current environment when this instance is created.
    settings = Settings()

    # Confirm both environment values override the declared defaults.
    assert settings.app_name == "FinStream Test API"
    assert settings.environment == "test"
