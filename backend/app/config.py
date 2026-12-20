from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    database_url: str = "sqlite:///./fundscope.db"
    amfi_mf_nav_url: str = "https://portal.amfiindia.com/spages/NAVAll.txt"
    request_timeout_seconds: float = 45.0
    user_agent: str = "FundscopePro/0.1 (data research; contact: admin@fundscope.local)"
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

settings = Settings()
