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
    monkeypatch.delenv("FINSTREAM_AUTH_PUBLIC_KEYS_DIR", raising=False)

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


def test_settings_read_auth_public_keys_dir(monkeypatch, tmp_path):
    """Verify FINSTREAM_AUTH_PUBLIC_KEYS_DIR environment variable is read correctly."""
    # Temporarily set the environment variable to a temporary directory path.
    monkeypatch.setenv("FINSTREAM_AUTH_PUBLIC_KEYS_DIR", str(tmp_path))

    # Settings reads the current environment when this instance is created.
    settings = Settings()

    # Confirm the auth_public_keys_dir value matches the temporary directory path.
    assert settings.auth_public_keys_dir == tmp_path


def test_auth_public_keys_dir_default_to_none(monkeypatch):
    """Verify auth_public_keys_dir defaults to None when no environment variable is set."""
    # Remove the environment variable if it exists.
    monkeypatch.delenv("FINSTREAM_AUTH_PUBLIC_KEYS_DIR", raising=False)

    # Create settings after clearing the variable so the default is used.
    settings = Settings()

    # Confirm the auth_public_keys_dir value is None.
    assert settings.auth_public_keys_dir is None
