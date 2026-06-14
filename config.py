import os
from pathlib import Path
from pydantic_settings import BaseSettings
from pydantic import Field
from typing import Optional


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""
    
    # Discord Configuration
    discord_token: str = Field("test_token", alias="DISCORD_TOKEN")
    discord_application_id: Optional[str] = Field(None, alias="DISCORD_APPLICATION_ID")
    discord_guild_id: Optional[int] = Field(None, alias="DISCORD_GUILD_ID")
    
    # Bot Configuration
    bot_prefix: str = Field("!", alias="BOT_PREFIX")
    bot_status: str = Field("HERMES OMEGA", alias="BOT_STATUS")
    bot_activity_type: str = Field("watching", alias="BOT_ACTIVITY_TYPE")
    
    # Dashboard Configuration
    dashboard_update_interval: float = Field(5.0, alias="DASHBOARD_UPDATE_INTERVAL")
    dashboard_channel_name: str = Field("live-dashboard", alias="DASHBOARD_CHANNEL_NAME")
    
    # File Processing
    upload_dir: Path = Field(Path("uploads"), alias="UPLOAD_DIR")
    max_file_size: int = Field(25_000_000, alias="MAX_FILE_SIZE")  # 25MB
    allowed_extensions: list[str] = Field(
        default=["pdf", "txt", "md", "docx", "pptx"],
        alias="ALLOWED_EXTENSIONS"
    )
    
    # Voice/TTS Configuration
    tts_voice: str = Field("en-US-AriaNeural", alias="TTS_VOICE")
    tts_rate: str = Field("+0%", alias="TTS_RATE")
    voice_channel_name: str = Field("Hermes Control Room", alias="VOICE_CHANNEL_NAME")
    
    # Agent Configuration
    max_concurrent_tasks: int = Field(10, alias="MAX_CONCURRENT_TASKS")
    task_timeout: int = Field(300, alias="TASK_TIMEOUT")  # 5 minutes
    
    # Database
    database_url: str = Field("sqlite+aiosqlite:///hermes.db", alias="DATABASE_URL")
    
    # Logging
    log_level: str = Field("INFO", alias="LOG_LEVEL")
    log_file: Optional[Path] = Field(None, alias="LOG_FILE")
    
    # Feature Flags
    enable_live_dashboard: bool = Field(True, alias="ENABLE_LIVE_DASHBOARD")
    enable_voice_monitoring: bool = Field(True, alias="ENABLE_VOICE_MONITORING")
    enable_file_processing: bool = Field(True, alias="ENABLE_FILE_PROCESSING")
    enable_agent_threads: bool = Field(True, alias="ENABLE_AGENT_THREADS")
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = False
        extra = "ignore"


settings = Settings()

# Ensure upload directory exists
settings.upload_dir.mkdir(parents=True, exist_ok=True)