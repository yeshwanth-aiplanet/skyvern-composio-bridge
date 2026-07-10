from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Composio API key (create at app.composio.dev)
    composio_api_key: str = ""
    # The Composio "user" the Gmail connection is filed under. One fixed id keeps
    # connect + read deterministic regardless of which inbox is authorized.
    composio_user_id: str = "skyvern-bridge"

    # How far back to look for a login code, and how many messages to scan.
    otp_window: str = "newer_than:5m"
    otp_max_results: int = 5


settings = Settings()
