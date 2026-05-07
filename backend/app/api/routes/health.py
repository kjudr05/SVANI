"""SVANI — Health Check"""
from fastapi import APIRouter
from app.core.config import settings
from app.core.redis_client import redis_client

router = APIRouter()

@router.get("/")
async def health():
    redis_ok = False
    try:
        await redis_client.ping()
        redis_ok = True
    except Exception:
        pass

    return {
        "status": "healthy",
        "service": "SVANI",
        "version": "1.0.0",
        "components": {
            "whisper": "local_model",
            "ollama": "local_llm",
            "bhashini": "live" if settings.has_bhashini else "mock",
            "sarvam": "live" if settings.has_sarvam else "unavailable",
            "claude_fallback": "live" if settings.has_anthropic else "unavailable",
            "redis": "live" if redis_ok else "degraded",
            "digital_twin": "live" if not settings.USE_MOCK_IOT else "mock",
        },
        "feature_flags": {
            "acoustic_engine": settings.ENABLE_ACOUSTIC_ENGINE,
            "multimodal_verification": settings.ENABLE_MULTIMODAL_VERIFICATION,
            "bhasha_daan": settings.ENABLE_BHASHA_DAAN,
            "digital_twin": settings.ENABLE_DIGITAL_TWIN,
        },
    }
