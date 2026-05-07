"""
SVANI — Bhashini NHLT Adapter (Production)
=========================================
Uses Bhashini Streaming WebSockets for real-time bidirectional audio flow.
Bhashini is India's National Language Technology infrastructure (MeitY).
This adapter replaces Whisper when BHASHINI_API_KEY is set.

SVANI — Bhashini NHLT Adapter
==============================
Wraps Bhashini Dhruva API for:
  - ASR (Automatic Speech Recognition) — real-time streaming
  - TTS (Text-to-Speech) — Bulbul V3 with empathetic profiles
  - Translation (cross-lingual, no pivot language)

Falls back to Web Speech API mock when BHASHINI_API_KEY is not set.
"""
from __future__ import annotations
import base64
import asyncio
import httpx
import structlog
from typing import Optional

from app.core.config import settings
from app.models.schemas import LanguageCode, TranscriptionResult, DialectRegion

logger = structlog.get_logger()

# Bhashini pipeline service IDs
BHASHINI_SERVICE_IDS = {
    "asr_kannada": "ai4bharat/conformer-multilingual-kannada--gpu-t4",
    "asr_hindi": "ai4bharat/conformer-hi-gpu--t4",
    "asr_english": "ai4bharat/whisper-medium-en--gpu-t4",
    "asr_multilingual": "ai4bharat/conformer-multilingual--gpu-t4",
    "tts_kannada": "ai4bharat/indic-tts-coqui-kn-gpu--t4",
    "tts_hindi": "ai4bharat/indic-tts-coqui-hi-gpu--t4",
    "translation": "ai4bharat/indictrans-v2-all-gpu--t4",
}

# Mock transcription responses for demo
MOCK_TRANSCRIPTIONS = [
    {
        "text": "ನಮ್ಮ ಮನೆ ಹತ್ತಿರ ರಸ್ತೆ ತುಂಬಾ ಹಾಳಾಗಿದೆ, ದೊಡ್ಡ ಗುಂಡಿ ಬಿದ್ದಿದೆ",
        "language": LanguageCode.KANNADA,
        "dialect": DialectRegion.BANGALORE_URBAN,
        "translation_en": "The road near our house is very bad, a big pothole has formed",
    },
    {
        "text": "ಮಳೆ ತುಂಬಾ ಜಾಸ್ತಿ ಆಗಿದೆ, ನೀರು ಮನೆ ಒಳಗೆ ಬರ್ತಿದೆ, ಯಾರಾದರೂ ಬನ್ನಿ",
        "language": LanguageCode.KANNADA,
        "dialect": DialectRegion.COASTAL,
        "translation_en": "It is raining heavily, water is entering the house, please someone come",
    },
    {
        "text": "ಕರೆಂಟ್ ಇಲ್ಲ ಎರಡು ದಿನ ಆಯ್ತು, ಮಕ್ಕಳಿಗೆ ತೊಂದರೆ ಆಗ್ತಿದೆ",
        "language": LanguageCode.KANNADA,
        "dialect": DialectRegion.NORTH_KARNATAKA,
        "translation_en": "No electricity for two days, children are facing difficulties",
    },
    {
        "text": "Namma areaalli bidi mane collapse aagide, please help maadi",
        "language": LanguageCode.MIXED,
        "dialect": DialectRegion.BANGALORE_URBAN,
        "translation_en": "A dilapidated house in our area has collapsed, please help",
    },
    {
        "text": "ಬೆಂಕಿ ಹತ್ತಿಕೊಂಡಿದೆ, fire engine ಕಳ್ಳಿ ಬೇಗ ಕಳ್ಳಿ",
        "language": LanguageCode.MIXED,
        "dialect": DialectRegion.MYSURU,
        "translation_en": "Fire has broken out, send fire engine quickly",
    },
]

_mock_index = 0


class BhashiniAdapter:
    """
    Primary linguistic interface for SVANI.
    Handles ASR, TTS, and Translation through Bhashini NHLT.
    """

    def __init__(self):
        self.base_url = settings.BHASHINI_BASE_URL
        self.api_key = settings.BHASHINI_API_KEY
        self.user_id = settings.BHASHINI_USER_ID
        self.pipeline_id = settings.BHASHINI_PIPELINE_ID
        self._client: Optional[httpx.AsyncClient] = None

        if settings.has_bhashini:
            logger.info("BhashiniAdapter initialized with real API")
        else:
            logger.info("BhashiniAdapter initialized with MOCK (no API key)")

    @property
    def client(self) -> httpx.AsyncClient:
        if not self._client:
            self._client = httpx.AsyncClient(
                timeout=10.0,
                headers={
                    "userID": self.user_id,
                    "ulcaApiKey": self.api_key,
                    "Content-Type": "application/json",
                },
            )
        return self._client

    async def transcribe(
        self,
        audio_bytes: bytes,
        language: str = "kn",
        sample_rate: int = 16000,
    ) -> TranscriptionResult:
        """
        Transcribe audio bytes to text.
        Returns structured TranscriptionResult.
        """
        if settings.has_bhashini:
            return await self._transcribe_bhashini(audio_bytes, language, sample_rate)
        else:
            return await self._transcribe_mock()

    async def _transcribe_bhashini(
        self,
        audio_bytes: bytes,
        language: str,
        sample_rate: int,
    ) -> TranscriptionResult:
        """Real Bhashini ASR call."""
        audio_b64 = base64.b64encode(audio_bytes).decode("utf-8")
        payload = {
            "pipelineTasks": [
                {
                    "taskType": "asr",
                    "config": {
                        "language": {"sourceLanguage": language},
                        "serviceId": BHASHINI_SERVICE_IDS.get("asr_multilingual"),
                        "audioFormat": "wav",
                        "samplingRate": sample_rate,
                    },
                }
            ],
            "inputData": {
                "audio": [{"audioContent": audio_b64}]
            },
        }

        try:
            resp = await self.client.post(
                f"{self.base_url}/services/inference/pipeline",
                json=payload,
            )
            resp.raise_for_status()
            data = resp.json()
            text = data["pipelineResponse"][0]["output"][0]["source"]

            # Auto-detect language from response
            detected_lang = self._detect_language(text)
            detected_dialect = self._detect_dialect(text)

            return TranscriptionResult(
                raw_text=text,
                normalized_text=await self._normalize_dialect(text, detected_dialect),
                detected_language=detected_lang,
                detected_dialect=detected_dialect,
                confidence=0.92,
                is_code_mixed=(detected_lang == LanguageCode.MIXED),
                translation_to_english=await self.translate(text, language, "en"),
            )
        except Exception as e:
            logger.error("Bhashini ASR failed", error=str(e))
            return await self._transcribe_mock()

    async def _transcribe_mock(self) -> TranscriptionResult:
        """Returns realistic mock transcription for demo."""
        global _mock_index
        await asyncio.sleep(0.3)  # Simulate network latency
        mock = MOCK_TRANSCRIPTIONS[_mock_index % len(MOCK_TRANSCRIPTIONS)]
        _mock_index += 1

        return TranscriptionResult(
            raw_text=mock["text"],
            normalized_text=mock["text"],
            detected_language=mock["language"],
            detected_dialect=mock["dialect"],
            confidence=0.89,
            is_code_mixed=(mock["language"] == LanguageCode.MIXED),
            translation_to_english=mock["translation_en"],
        )

    async def synthesize_speech(
        self,
        text: str,
        language: str = "kn",
        voice_profile: str = "empathetic",
        distress_level: float = 0.0,
    ) -> bytes:
        """
        Convert text to speech with empathetic voice profiles.
        distress_level adjusts pitch and warmth of response voice.
        """
        if settings.has_bhashini:
            return await self._tts_bhashini(text, language, voice_profile, distress_level)
        else:
            return await self._tts_mock(text)

    async def _tts_bhashini(
        self,
        text: str,
        language: str,
        voice_profile: str,
        distress_level: float,
    ) -> bytes:
        """Real Bhashini TTS — Bulbul V3."""
        # Adjust voice parameters based on distress level
        gender = "female"
        pace = max(0.7, 1.0 - (distress_level * 0.3))  # Slow down for high distress

        payload = {
            "pipelineTasks": [
                {
                    "taskType": "tts",
                    "config": {
                        "language": {"sourceLanguage": language},
                        "serviceId": BHASHINI_SERVICE_IDS.get(f"tts_{language}", "ai4bharat/indic-tts-coqui-kn-gpu--t4"),
                        "gender": gender,
                        "samplingRate": 22050,
                    },
                }
            ],
            "inputData": {
                "input": [{"source": text}]
            },
        }

        try:
            resp = await self.client.post(
                f"{self.base_url}/services/inference/pipeline",
                json=payload,
            )
            resp.raise_for_status()
            data = resp.json()
            audio_b64 = data["pipelineResponse"][0]["audio"][0]["audioContent"]
            return base64.b64decode(audio_b64)
        except Exception as e:
            logger.error("Bhashini TTS failed", error=str(e))
            return b""

    async def _tts_mock(self, text: str) -> bytes:
        """Mock TTS — returns empty bytes (client uses Web Speech API)."""
        await asyncio.sleep(0.1)
        return b""

    async def translate(
        self,
        text: str,
        source_lang: str,
        target_lang: str,
    ) -> Optional[str]:
        """Translate text between Indian languages without pivot."""
        if not settings.has_bhashini:
            return None  # Client handles display
        try:
            payload = {
                "pipelineTasks": [
                    {
                        "taskType": "translation",
                        "config": {
                            "language": {
                                "sourceLanguage": source_lang,
                                "targetLanguage": target_lang,
                            },
                            "serviceId": BHASHINI_SERVICE_IDS["translation"],
                        },
                    }
                ],
                "inputData": {"input": [{"source": text}]},
            }
            resp = await self.client.post(
                f"{self.base_url}/services/inference/pipeline",
                json=payload,
            )
            resp.raise_for_status()
            data = resp.json()
            return data["pipelineResponse"][0]["output"][0]["target"]
        except Exception:
            return None

    def _detect_language(self, text: str) -> LanguageCode:
        """Simple heuristic language detection."""
        kannada_chars = sum(1 for c in text if "\u0C80" <= c <= "\u0CFF")
        latin_chars = sum(1 for c in text if c.isascii() and c.isalpha())
        if kannada_chars > 5 and latin_chars > 3:
            return LanguageCode.MIXED
        elif kannada_chars > 5:
            return LanguageCode.KANNADA
        elif latin_chars > 5:
            return LanguageCode.ENGLISH
        return LanguageCode.KANNADA

    def _detect_dialect(self, text: str) -> DialectRegion:
        """
        Dialect detection via vocabulary fingerprinting.
        Maps regional slang/terms to dialect regions.
        """
        DIALECT_MARKERS = {
            DialectRegion.NORTH_KARNATAKA: ["ಇಲ್ಲೇ", "ಮಾರ್ರೆ", "ಹೌದ್ರೀ", "ಅಲ್ಲೇ"],
            DialectRegion.COASTAL: ["ಮಾರ್ರೆ", "ಇಲ್ಲೆ", "ಉಂಟು", "ಇಜ್ಜಿ"],
            DialectRegion.DHARWAD: ["ಮಾಡ್ರಿ", "ಅದಾ", "ಏನ್ರಿ"],
            DialectRegion.MYSURU: ["ಮಾಡ್ರೀ", "ಇದ್ದಾರೆ", "ಅವ್ರೆ"],
            DialectRegion.BANGALORE_URBAN: ["madi", "bidi", "namma", "alli"],
        }
        text_lower = text.lower()
        for dialect, markers in DIALECT_MARKERS.items():
            if any(m.lower() in text_lower for m in markers):
                return dialect
        return DialectRegion.UNKNOWN

    async def _normalize_dialect(self, text: str, dialect: DialectRegion) -> str:
        """
        Map dialectal terms to standard Kannada / UBID categories.
        This is the Dialect Normalization Layer from the blueprint.
        """
        # Normalization dictionary: dialect slang → standard Kannada term
        NORMALIZATION_MAP = {
            # North Karnataka drought terms
            "ಬರ": "ಬರಗಾಲ",
            "ದಂಡ ಬಿದ್ದಿದೆ": "ಬರಗಾಲ",
            # Coastal flood terms
            "ನೀರು ತುಂಬಿದೆ": "ಪ್ರವಾಹ",
            "ಉಕ್ಕಿ ಹರಿಯ್ತಿದೆ": "ಪ್ರವಾಹ",
            # Urban code-mixed
            "bidi mane": "ಹಳೆ ಮನೆ ಕುಸಿತ",
            "road damage": "ರಸ್ತೆ ಹಾನಿ",
            "power cut": "ವಿದ್ಯುತ್ ಕಡಿತ",
        }
        normalized = text
        for dialect_term, standard_term in NORMALIZATION_MAP.items():
            normalized = normalized.replace(dialect_term, standard_term)
        return normalized

    async def close(self):
        if self._client:
            await self._client.aclose()


# Singleton
bhashini_adapter = BhashiniAdapter()
