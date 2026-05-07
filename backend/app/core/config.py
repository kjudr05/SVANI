"""SVANI Core Configuration — Open Source Stack"""
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", case_sensitive=False,
    )

    APP_ENV: str = "development"
    APP_SECRET_KEY: str = "svani-sovereign-voice-2026"
    DEBUG: bool = True
    LOG_LEVEL: str = "INFO"

    # Ollama (local LLM — free)
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    OLLAMA_MODEL: str = "llama3.2"

    # Whisper (local ASR — free)
    WHISPER_MODEL: str = "base"
    WHISPER_DEVICE: str = "cpu"

    # TTS
    TTS_ENGINE: str = "gtts"

    # Database
    DATABASE_URL: str = "sqlite+aiosqlite:///./svani.db"

    # Redis
    REDIS_HOST: str = "localhost"
    REDIS_PORT: int = 6379
    REDIS_PASSWORD: str = ""
    REDIS_DB: int = 0

    # CORS
    CORS_ORIGINS: str = "http://localhost:3000,http://localhost:3001"

    # Audio
    AUDIO_SAMPLE_RATE: int = 16000
    AUDIO_CHUNK_SIZE: int = 4096
    MAX_CALL_DURATION_SECONDS: int = 600

    # AI thresholds
    DISTRESS_THRESHOLD: float = 0.65
    AI_CONFIDENCE_THRESHOLD: float = 0.72

    # Feature flags
    ENABLE_ACOUSTIC_ENGINE: bool = True
    ENABLE_DIGITAL_TWIN: bool = True
    ENABLE_BHASHA_DAAN: bool = True
    ENABLE_MULTIMODAL_VERIFICATION: bool = True

    # Mock modes (demo without Ollama/Whisper)
    USE_MOCK_LLM: bool = False
    USE_MOCK_ASR: bool = False
    USE_MOCK_IOT: bool = True

    @property
    def CORS_ORIGINS_LIST(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",")]

    @property
    def REDIS_URL(self) -> str:
        if self.REDIS_PASSWORD:
            return f"redis://:{self.REDIS_PASSWORD}@{self.REDIS_HOST}:{self.REDIS_PORT}/{self.REDIS_DB}"
        return f"redis://{self.REDIS_HOST}:{self.REDIS_PORT}/{self.REDIS_DB}"


settings = Settings()
