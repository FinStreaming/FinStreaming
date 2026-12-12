from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    """Load API settings from FINSTREAM_-prefixed environment variables."""
    model_config = SettingsConfigDict(env_prefix="FINSTREAM_")
    
    app_name: str = "FinStream Transaction API"
    environment: str = "development"
    
# for example, you can access the app_name by importing settings and using settings.app_name