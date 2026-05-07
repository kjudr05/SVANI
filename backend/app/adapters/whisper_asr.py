"""
SVANI — Whisper ASR Adapter (Open Source, Local)
=================================================
Uses OpenAI Whisper running LOCALLY — no API key, no cost.
Supports all Indian languages including Kannada, Hindi, Telugu, Tamil.

Model selection guide:
  tiny  → ~40MB, fast, good for demo
  base  → ~140MB, better accuracy (recommended for hackathon)
  small → ~460MB, good accuracy
  medium→ ~1.5GB, great accuracy (production recommended)
  large-v3 → ~3GB, best accuracy

Whisper natively handles:
  - Kannada (kn)
  - Hindi (hi)
  - English (en)
  - Telugu (te), Tamil (ta), Malayalam (ml)
  - Code-mixed speech (detected automatically)
"""
from __future__ import annotations
import asyncio
import io
import os
import time
import tempfile
import struct
import wave
import structlog
from typing import Optional

from app.core.config import settings
from app.models.schemas import (
    LanguageCode, TranscriptionResult, DialectRegion
)

logger = structlog.get_logger()

# Whisper language codes → our LanguageCode enum
WHISPER_LANG_MAP = {
    "kannada": LanguageCode.KANNADA,
    "hindi": LanguageCode.HINDI,
    "english": LanguageCode.ENGLISH,
    "telugu": LanguageCode.TELUGU,
    "tamil": LanguageCode.TAMIL,
    "tulu": LanguageCode.TULU,
    "konkani": LanguageCode.KONKANI,
}

# Mock transcriptions for when Whisper isn't loaded yet
MOCK_TRANSCRIPTIONS = [
    {
        "text": "ನಮ್ಮ ಮನೆ ಹತ್ತಿರ ರಸ್ತೆ ತುಂಬಾ ಹಾಳಾಗಿದೆ, ದೊಡ್ಡ ಗುಂಡಿ ಬಿದ್ದಿದೆ",
        "language": LanguageCode.KANNADA,
        "dialect": DialectRegion.BANGALORE_URBAN,
        "english": "The road near our house is very bad, a big pothole has formed",
    },
    {
        "text": "ಮಳೆ ತುಂಬಾ ಜಾಸ್ತಿ ಆಗಿದೆ, ನೀರು ಮನೆ ಒಳಗೆ ಬರ್ತಿದೆ, ಯಾರಾದರೂ ಬನ್ನಿ",
        "language": LanguageCode.KANNADA,
        "dialect": DialectRegion.COASTAL,
        "english": "Heavy rain, water is entering the house, please someone come",
    },
    {
        "text": "ಕರೆಂಟ್ ಇಲ್ಲ ಎರಡು ದಿನ ಆಯ್ತು, ಮಕ್ಕಳಿಗೆ ತೊಂದರೆ ಆಗ್ತಿದೆ",
        "language": LanguageCode.KANNADA,
        "dialect": DialectRegion.NORTH_KARNATAKA,
        "english": "No electricity for two days, children are suffering",
    },
    {
        "text": "Namma areaalli bidi mane collapse aagide, please help maadi",
        "language": LanguageCode.MIXED,
        "dialect": DialectRegion.BANGALORE_URBAN,
        "english": "A dilapidated house in our area has collapsed, please help",
    },
    {
        "text": "ಬೆಂಕಿ ಹತ್ತಿಕೊಂಡಿದೆ, fire engine ಕಳ್ಳಿ ಬೇಗ",
        "language": LanguageCode.MIXED,
        "dialect": DialectRegion.MYSURU,
        "english": "Fire has broken out, send fire engine quickly",
    },
    {
        "text": "ನಮ್ಮ ಏರಿಯಾದಲ್ಲಿ ನೀರಿನ ಸಮಸ್ಯೆ ಇದೆ, ಒಂದು ವಾರ ಆಯ್ತು ನೀರು ಬರ್ತಿಲ್ಲ",
        "language": LanguageCode.KANNADA,
        "dialect": DialectRegion.DHARWAD,
        "english": "Water problem in our area, no water supply for a week",
    },
]

_mock_idx = 0
_whisper_model = None
_model_loading = False


class WhisperASRAdapter:
    """
    Local Whisper-based ASR — zero cost, works offline.
    Lazy-loads the model on first use to keep startup fast.
    """

    def __init__(self):
        self.model_size = settings.WHISPER_MODEL
        self.device = settings.WHISPER_DEVICE
        self._model = None
        logger.info(
            "WhisperASRAdapter initialized",
            model=self.model_size,
            device=self.device,
            mock_mode=settings.USE_MOCK_ASR,
        )

    def _load_model(self):
        """Load Whisper model (called lazily on first transcription)."""
        global _whisper_model, _model_loading
        if _whisper_model:
            return _whisper_model
        if _model_loading:
            return None

        _model_loading = True
        try:
            import whisper
            logger.info(f"Loading Whisper model: {self.model_size}...")
            start = time.time()
            _whisper_model = whisper.load_model(self.model_size, device=self.device)
            logger.info(
                f"Whisper model loaded",
                model=self.model_size,
                seconds=round(time.time() - start, 1),
            )
            return _whisper_model
        except ImportError:
            logger.warning("whisper package not installed — using mock ASR")
            return None
        except Exception as e:
            logger.error("Whisper model load failed", error=str(e))
            return None
        finally:
            _model_loading = False

    async def transcribe(
        self,
        audio_bytes: bytes,
        hint_language: str = "kn",
    ) -> TranscriptionResult:
        """
        Transcribe raw PCM audio bytes using local Whisper.
        Falls back to mock data if Whisper unavailable.
        """
        if settings.USE_MOCK_ASR:
            return await self._mock_transcribe()

        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(
            None, self._transcribe_sync, audio_bytes, hint_language
        )

    def _transcribe_sync(self, audio_bytes: bytes, hint_language: str) -> TranscriptionResult:
        """Synchronous Whisper inference (runs in thread pool)."""
        model = self._load_model()
        if not model:
            import asyncio
            return asyncio.get_event_loop().run_until_complete(self._mock_transcribe())

        try:
            import whisper
            import numpy as np

            # Convert PCM bytes → numpy float32 array
            audio_array = self._pcm_to_numpy(audio_bytes)

            # Whisper transcription — auto-detect language
            result = model.transcribe(
                audio_array,
                language=None,          # Auto-detect! Whisper handles Kannada
                task="transcribe",      # Use "translate" for English output
                temperature=0.0,        # Deterministic
                best_of=1,
                beam_size=3,
                condition_on_previous_text=True,
                fp16=(self.device == "cuda"),
            )

            text = result["text"].strip()
            detected_lang_str = result.get("language", "kannada")
            detected_lang = WHISPER_LANG_MAP.get(detected_lang_str, LanguageCode.KANNADA)

            # Detect dialect from vocabulary
            dialect = self._detect_dialect(text)
            is_mixed = self._is_code_mixed(text)
            if is_mixed:
                detected_lang = LanguageCode.MIXED

            normalized = self._normalize_dialect(text, dialect)

            logger.debug(
                "Whisper transcription complete",
                text=text[:80],
                language=detected_lang_str,
                dialect=dialect,
            )

            return TranscriptionResult(
                raw_text=text,
                normalized_text=normalized,
                detected_language=detected_lang,
                detected_dialect=dialect,
                confidence=0.88,
                is_code_mixed=is_mixed,
                translation_to_english=None,  # Use Whisper translate task separately if needed
            )

        except Exception as e:
            logger.error("Whisper transcription error", error=str(e))
            # Fall back to mock
            import asyncio as aio
            loop = aio.new_event_loop()
            result = loop.run_until_complete(self._mock_transcribe())
            loop.close()
            return result

    def _pcm_to_numpy(self, audio_bytes: bytes):
        """Convert raw 16-bit PCM bytes to Whisper-compatible float32."""
        import numpy as np
        # Handle WAV headers if present
        if audio_bytes[:4] == b'RIFF':
            with io.BytesIO(audio_bytes) as f:
                with wave.open(f) as wf:
                    frames = wf.readframes(wf.getnframes())
                    audio_bytes = frames

        n_samples = len(audio_bytes) // 2
        samples = struct.unpack(f"<{n_samples}h", audio_bytes[:n_samples * 2])
        return np.array(samples, dtype=np.float32) / 32768.0

    async def translate_to_english(self, audio_bytes: bytes) -> Optional[str]:
        """Use Whisper's built-in translation to get English version."""
        if settings.USE_MOCK_ASR:
            return "Mock English translation"

        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, self._translate_sync, audio_bytes)

    def _translate_sync(self, audio_bytes: bytes) -> Optional[str]:
        """Whisper translate task — any language → English."""
        model = self._load_model()
        if not model:
            return None
        try:
            audio_array = self._pcm_to_numpy(audio_bytes)
            result = model.transcribe(
                audio_array,
                task="translate",  # → English
                temperature=0.0,
                fp16=(self.device == "cuda"),
            )
            return result["text"].strip()
        except Exception as e:
            logger.warning("Whisper translation failed", error=str(e))
            return None

    def _detect_dialect(self, text: str) -> DialectRegion:
        """Vocabulary-based dialect fingerprinting for Kannada dialects."""
        DIALECT_MARKERS = {
            # Coastal checked FIRST — unique markers take priority
            DialectRegion.COASTAL: [
                "ಇಲ್ಲೆ", "ಉಂಟು", "ಇಜ್ಜಿ", "ಕೊರ್ಲು", "ಆವು", "ಇದ್ದಿಜ್ಜಿ",
            ],
            DialectRegion.NORTH_KARNATAKA: [
                "ಮಾರ್ರೆ", "ಹೌದ್ರೀ", "ಇಲ್ಲೇ", "ಬಿಡ್ರಿ", "ಏನ್ರಿ", "ಮಾಡ್ರಿ",
            ],
            DialectRegion.DHARWAD: [
                "ಅದಾ", "ಏನ್ರಿ", "ಮಾಡ್ರಿ", "ಹೋಗ್ರಿ", "ಬನ್ರಿ",
            ],
            DialectRegion.MYSURU: [
                "ಮಾಡ್ರೀ", "ಬನ್ನಿರೀ", "ಅವ್ರೆ", "ಇದ್ದಾರೆ",
            ],
            DialectRegion.BANGALORE_URBAN: [
                "madi", "bidi", "namma", "swalpa", "alli", "yen",
            ],
        }
        text_lower = text.lower()
        for dialect, markers in DIALECT_MARKERS.items():
            if any(m.lower() in text_lower for m in markers):
                return dialect
        return DialectRegion.UNKNOWN

    def _is_code_mixed(self, text: str) -> bool:
        """
        Detect Kannanglish / Hinglish code-mixing.
        Handles two cases:
          1. Kannada Unicode chars mixed with Latin words (ಮನೆ collapse aagide)
          2. Transliterated Kannada in Latin script mixed with English (namma area alli + English)
        """
        kannada_chars = sum(1 for c in text if "\u0C80" <= c <= "\u0CFF")
        latin_words = sum(1 for w in text.split() if all(c.isascii() for c in w) and len(w) > 2)

        # Case 1: Kannada Unicode + Latin words
        if kannada_chars > 3 and latin_words > 1:
            return True

        # Case 2: transliterated Kannada markers (namma/alli/aagide) mixed with English
        KANNADA_LATIN_MARKERS = [
            "namma", "alli", "madi", "bidi", "swalpa", "aagide",
            "maadi", "illa", "houdhu", "ide", "illi", "enu",
        ]
        text_lower = text.lower()
        kannada_latin_count = sum(1 for m in KANNADA_LATIN_MARKERS if m in text_lower)
        if kannada_latin_count >= 2 and latin_words >= 3:
            return True

        return False

    def _normalize_dialect(self, text: str, dialect: DialectRegion) -> str:
        """
        Dialect normalization layer — maps regional slang to
        standard Kannada equivalents for UBID classification.
        """
        NORMALIZATION = {
            # Flood variants
            "ನೀರು ತುಂಬಿದೆ": "ಪ್ರವಾಹ",
            "ಉಕ್ಕಿ ಹರಿಯ್ತಿದೆ": "ಪ್ರವಾಹ",
            "ನೀರು ಒಳಗೆ ಬರ್ತಿದೆ": "ಪ್ರವಾಹ",
            # Power variants
            "ಕರೆಂಟ್ ಇಲ್ಲ": "ವಿದ್ಯುತ್ ಕಡಿತ",
            "ಲೈಟ್ ಇಲ್ಲ": "ವಿದ್ಯುತ್ ಕಡಿತ",
            # Road variants
            "ರಸ್ತೆ ಹಾಳಾಗಿದೆ": "ರಸ್ತೆ ಹಾನಿ",
            "ಗುಂಡಿ ಬಿದ್ದಿದೆ": "ರಸ್ತೆ ಹಾನಿ",
            # Kannanglish
            "bidi mane": "ಹಳೆ ಮನೆ ಕುಸಿತ",
            "road damage": "ರಸ್ತೆ ಹಾನಿ",
            "power cut": "ವಿದ್ಯುತ್ ಕಡಿತ",
        }
        normalized = text
        for term, replacement in NORMALIZATION.items():
            normalized = normalized.replace(term, replacement)
        return normalized

    async def _mock_transcribe(self) -> TranscriptionResult:
        """Realistic mock transcription for demo without Whisper loaded."""
        global _mock_idx
        await asyncio.sleep(0.25)   # Simulate inference time
        mock = MOCK_TRANSCRIPTIONS[_mock_idx % len(MOCK_TRANSCRIPTIONS)]
        _mock_idx += 1

        return TranscriptionResult(
            raw_text=mock["text"],
            normalized_text=mock["text"],
            detected_language=mock["language"],
            detected_dialect=mock["dialect"],
            confidence=0.87,
            is_code_mixed=(mock["language"] == LanguageCode.MIXED),
            translation_to_english=mock["english"],
        )


# ── TTS Adapter ─────────────────────────────────────────────────────────────

class OpenSourceTTSAdapter:
    """
    Text-to-speech using gTTS (Google TTS, free web API)
    or espeak-ng (fully offline).
    For production: replace with Coqui TTS (local, offline).
    """

    async def synthesize(
        self,
        text: str,
        language: str = "kn",
        distress_level: float = 0.0,
    ) -> bytes:
        """
        Convert text to audio bytes.
        Returns WAV bytes; empty if synthesis fails.
        """
        engine = settings.TTS_ENGINE
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(
            None, self._synthesize_sync, text, language, engine
        )

    def _synthesize_sync(self, text: str, language: str, engine: str) -> bytes:
        if engine == "gtts":
            return self._gtts(text, language)
        elif engine == "espeak":
            return self._espeak(text, language)
        else:
            return b""

    def _gtts(self, text: str, language: str) -> bytes:
        """gTTS synthesis — free, requires internet."""
        try:
            from gtts import gTTS
            buf = io.BytesIO()
            tts = gTTS(text=text, lang=language, slow=False)
            tts.write_to_fp(buf)
            return buf.getvalue()
        except Exception as e:
            logger.warning("gTTS failed", error=str(e))
            return b""

    def _espeak(self, text: str, language: str) -> bytes:
        """espeak-ng — fully offline TTS."""
        import subprocess, tempfile
        try:
            lang_map = {"kn": "kn", "hi": "hi", "en": "en"}
            lang = lang_map.get(language, "kn")
            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
                outfile = f.name
            subprocess.run(
                ["espeak-ng", "-v", lang, "-w", outfile, text],
                capture_output=True, timeout=5
            )
            with open(outfile, "rb") as f:
                return f.read()
        except Exception as e:
            logger.warning("espeak failed", error=str(e))
            return b""


# Singletons
whisper_adapter = WhisperASRAdapter()
tts_adapter = OpenSourceTTSAdapter()
