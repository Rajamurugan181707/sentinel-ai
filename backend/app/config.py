import secrets

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_prefix="SENTINEL_", extra="ignore")

    app_name: str = "SENTINEL AI"
    version: str = "0.10.0"
    database_url: str = "postgresql+psycopg://sentinel:sentinel@localhost:5432/sentinel"
    cors_origins: list[str] = ["http://localhost:5173"]
    upload_extensions: tuple[str, ...] = (".csv",)
    upload_max_mb: int = 512
    data_dir: str = "data"  # uploads and processed files; git-ignored
    # shortcut: a random key per process logs everyone out on restart; set SENTINEL_SECRET_KEY for a stable one.
    secret_key: str = Field(default_factory=lambda: secrets.token_urlsafe(48))
    token_minutes: int = 60
    login_failures_per_10min: int = 10
    bootstrap_enabled: bool = True  # set false on a public server; create the first admin with the two settings below
    admin_email: str | None = None
    admin_password: SecretStr | None = None
    static_dir: str = "../frontend/dist"  # the built dashboard; served by this app when it exists
    # Sign-in by emailed code: anyone who can read an email address's inbox gets a read-only viewer account.
    email_login: bool = True
    email_dev_log: bool = False  # no mail server: write the code to the server log. Development only.
    smtp_host: str | None = None
    smtp_port: int = 587  # 587 uses STARTTLS, 465 uses SSL
    smtp_user: str | None = None
    smtp_password: SecretStr | None = None
    smtp_from: str | None = None  # the sender address; with Brevo it must be a sender verified in the Brevo account
    brevo_api_key: SecretStr | None = None  # mail over HTTPS, for hosts that block SMTP ports
    code_minutes: int = 10
    codes_per_hour_per_email: int = 3
    codes_per_hour_per_ip: int = 20
    code_attempts: int = 5
    docs_enabled: bool = False  # /docs and /openapi.json; turn on only for development
    # Optional. Without it the SDK still finds ANTHROPIC_API_KEY or an `ant auth login` profile on its own.
    anthropic_api_key: SecretStr | None = None
    gemini_api_key: SecretStr | None = None
    analyst_provider: str = "auto"  # auto, anthropic or gemini; auto uses Anthropic if its key is set, else Gemini
    analyst_model: str = "claude-opus-5-5"  # Anthropic model
    analyst_gemini_model: str = "gemini-3.5-flash-lite"
    analyst_gemini_fallback_model: str = "gemini-3.5-flash"  # tried once if the main model stays busy; empty turns it off
    analyst_fallbacks: bool = True  # server-side refusal fallback; set false on platforms that do not offer it
    analyst_max_steps: int = 6
    analyst_questions_per_10min: int = 20


    @field_validator("database_url")
    @classmethod
    def _driver(cls, v: str) -> str:
        # Hosts hand out postgres:// or postgresql:// URLs; SQLAlchemy needs the psycopg driver named.
        for old in ("postgres://", "postgresql://"):
            if v.startswith(old):
                return "postgresql+psycopg://" + v[len(old):]
        return v


settings = Settings()
