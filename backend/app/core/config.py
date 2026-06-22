from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """App settings. Reads from .env file.

    Reuses the same variables as the db service.
    """

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str | None = None

    postgres_user: str = "waterthingy"
    postgres_password: str = "changeme"
    postgres_db: str = "waterthingy"
    postgres_host: str = "localhost"
    postgres_port: int = 5432

    # --- Auth ---
    # Required: no default, so the app fails to start if JWT_SECRET is unset.
    jwt_secret: str
    # Access-token / cookie lifetime in seconds (default 1 hour).
    access_token_lifetime_seconds: int = 3600
    # Lifetime when "remember me" is checked at login (default 30 days).
    remember_token_lifetime_seconds: int = 2592000
    # Cookie that carries the JWT. httpOnly + SameSite=Lax are set in the auth
    # backend; `secure` must be True in production (requires HTTPS).
    auth_cookie_name: str = "waterthingy_auth"
    auth_cookie_secure: bool = False

    # --- Plant reference data (Trefle) ---
    # Optional: import endpoints return 503 until a token is configured.
    trefle_api_key: str | None = None
    trefle_base_url: str = "https://trefle.io/api/v1"

    @property
    def sqlalchemy_url(self) -> str:
        if self.database_url:
            return self.database_url
        return (
            f"postgresql+psycopg://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )


settings = Settings()