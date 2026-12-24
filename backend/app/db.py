from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker
from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str = "sqlite:///./fundscope.db"
    app_env: str = "development"
    cors_origins: str = "http://localhost:5173"
    supabase_url: str | None = None
    supabase_service_role_key: str | None = None
    raw_archive_bucket: str = "raw-provider-archives"
    raw_archive_dir: str = "./.raw-archives"
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @model_validator(mode="after")
    def normalize_database_url_and_validate_environment(self):
        # The project installs psycopg v3, so make SQLAlchemy use that driver
        # when Supabase supplies its standard postgresql:// URI.
        if self.database_url.startswith("postgresql://"):
            self.database_url = self.database_url.replace(
                "postgresql://", "postgresql+psycopg://", 1
            )

        if self.app_env.lower() == "production" and not self.database_url.startswith(
            "postgresql+psycopg://"
        ):
            raise ValueError(
                "Production requires PostgreSQL with the psycopg v3 driver; "
                "SQLite is development/test only."
            )
        return self


settings = Settings()
connect_args = { "check_same_thread": False } if settings.database_url.startswith("sqlite") else {}
engine = create_engine(settings.database_url, pool_pre_ping=True, connect_args=connect_args)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


class Base(DeclarativeBase):
    pass


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
