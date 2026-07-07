from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str = (
        "postgresql+psycopg://signalos:signalos@localhost:5433/signalos"
    )
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    environment: str = "development"
    tradingview_webhook_secret: str = "dev-secret-change-me"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    finnhub_api_key: str = ""
    news_lookback_days: int = 7
    macro_lookahead_days: int = 14
    earnings_risk_hours: int = 48


settings = Settings()
