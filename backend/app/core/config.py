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

    @property
    def sqlalchemy_url(self) -> str:
        if self.database_url:
            return self.database_url
        return (
            f"postgresql+psycopg://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )


settings = Settings()