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
    llm_provider: str = "gemini"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash"
    xai_api_key: str = ""
    xai_model: str = "grok-3-mini"
    finnhub_api_key: str = ""
    news_lookback_days: int = 7
    macro_lookahead_days: int = 14
    earnings_risk_hours: int = 48
    app_base_url: str = "http://localhost:3000"
    alert_email_to: str = ""
    alert_email_from: str = ""
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_use_tls: bool = True
    session_secret: str = "dev-session-secret-change-me"
    admin_emails: str = "founder@example.com"
    stripe_secret_key: str = ""
    stripe_webhook_secret: str = ""
    # Comma-separated Stripe Price IDs that map to Personal / Investor.
    stripe_price_personal: str = ""
    stripe_price_investor: str = ""
    snaptrade_client_id: str = ""
    snaptrade_consumer_key: str = ""
    snaptrade_webhook_secret: str = ""
    broker_encryption_key: str = ""
    cron_secret: str = ""
    # Comma-separated browser origins allowed for credentialed API calls (production web URL).
    cors_origins: str = "http://localhost:3000"

    @property
    def cors_origin_list(self) -> list[str]:
        return [
            origin.strip()
            for origin in self.cors_origins.split(",")
            if origin.strip()
        ]

    @property
    def admin_email_set(self) -> set[str]:
        return {
            email.strip().lower()
            for email in self.admin_emails.split(",")
            if email.strip()
        }

    @property
    def stripe_personal_price_ids(self) -> set[str]:
        return {
            p.strip()
            for p in self.stripe_price_personal.split(",")
            if p.strip()
        }

    @property
    def stripe_investor_price_ids(self) -> set[str]:
        return {
            p.strip()
            for p in self.stripe_price_investor.split(",")
            if p.strip()
        }


settings = Settings()
