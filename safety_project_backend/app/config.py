# safety_project_backend/app/config.py - THE FINAL, COMPLETE VERSION

from pydantic_settings import BaseSettings
from typing import Optional

class Settings(BaseSettings):
    # --- Core Paths ---
    DATABASE_PATH: str = "safety_events.db"
    SNAPSHOTS_DIR: str = "violation_snapshots"
    TEMP_VIDEO_DIR: str = "temp_videos"
    MODEL_PATH: str = "yolov11m.pt"

    # --- LLM Configuration ---
    GROQ_API_KEY: Optional[str] = None
    MODEL_ENGINE: str = "llama-3.3-70b-versatile"

    # --- Notification Service Credentials (loaded from .env) ---
    TELEGRAM_BOT_TOKEN: Optional[str] = None
    TELEGRAM_CHAT_ID: Optional[str] = None
    SMTP_SERVER: Optional[str] = None
    SMTP_PORT: Optional[int] = 587
    SMTP_SENDER_EMAIL: Optional[str] = None
    SMTP_SENDER_PASSWORD: Optional[str] = None
    EMAIL_RECEIVER: Optional[str] = None

    class Config:
        env_file = ".env"
        env_file_encoding = 'utf-8'

settings = Settings()