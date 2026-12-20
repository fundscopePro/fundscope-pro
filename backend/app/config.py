from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    database_url: str = "sqlite:///./fundscope.db"
    amfi_mf_nav_url: str = "https://portal.amfiindia.com/spages/NAVAll.txt"\n    amfi_sif_nav_url: str = "https://portal.amfiindia.com/spages/SIF_NAVAll.txt"
    request_timeout_seconds: float = 45.0
    user_agent: str = "FundscopePro/0.1 (data research platform)"
    cors_origins: str = "http://localhost:5173"
    ingestion_api_key: str = ""
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

settings = Settings()
