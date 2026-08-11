import os
from typing import Optional
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    PROJECT_NAME: str = "Lead Automation System"
    VERSION: str = "1.0.0"
    API_V1_STR: str = "/api/v1"

    # API Security
    API_KEY: str = "northline_super_secret_api_key_123"

    # AI Config
    GEMINI_API_KEY: Optional[str] = None
    GROQ_API_KEY: Optional[str] = None

    # Database
    MONGODB_URI: str = "mongodb://localhost:27017"
    MONGODB_DB_NAME: str = "lead_automation"
    
    # Enable MongoDB storage. If false or connection fails, will fallback to SQLite
    USE_MONGODB: bool = True
    SQLITE_DB_PATH: str = "leads.db"

    # Caching & Queue
    REDIS_URL: str = "redis://localhost:6379/0"
    CELERY_BROKER_URL: str = "redis://localhost:6379/0"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/0"
    
    # Control flag to run async operations via Celery vs standard FastAPI BackgroundTasks
    USE_CELERY: bool = False

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )


# Instantiate settings
settings = Settings()
