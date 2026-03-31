from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field


class Settings(BaseSettings):
    # OpenAI
    openai_api_key: str = Field(..., description="OpenAI API key")

    # Twilio
    twilio_account_sid: str = ""
    twilio_auth_token: str = ""
    twilio_from_number: str = ""

    # Summary recipients
    baker_phone: str = ""
    delivery_phone: str = ""
    owner_phone: str = ""

    # Scheduler
    summary_hour: int = 18
    summary_minute: int = 0

    # Storage backend: "memory" | "sheets"
    storage_backend: str = "memory"

    # Google Sheets (only used when storage_backend="sheets")
    google_sheets_id: str = ""
    google_credentials_path: str = "credentials.json"

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")


settings = Settings()
