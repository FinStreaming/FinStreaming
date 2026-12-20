from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Load API settings from FINSTREAM_-prefixed environment variables."""

    model_config = SettingsConfigDict(env_prefix="FINSTREAM_")

    app_name: str = "FinStream Transaction API"
    environment: str = "development"


# Example: Settings().app_name reads FINSTREAM_APP_NAME or uses the default.
