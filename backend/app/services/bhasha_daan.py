"""
SVANI — Bhasha Daan Pipeline
==============================
Every unique dialect interaction is flagged for the
Bhashini Samudaye platform, contributing to national
language AI improvement with citizen consent.

This is SVANI's contribution to India's Language AI DPI.
"""
from __future__ import annotations
import asyncio
import structlog
from datetime import datetime
from typing import List
import httpx

from app.core.config import settings
from app.models.schemas import BhashaDaanEntry, DialectRegion, LanguageCode, TranscriptionResult

logger = structlog.get_logger()

# Vocabulary that marks dialectal uniqueness
DIALECT_UNIQUE_TERMS = {
    DialectRegion.NORTH_KARNATAKA: ["ಮಾರ್ರೆ", "ಹೌದ್ರೀ", "ಇಲ್ಲೇ", "ಅದಾ", "ಬಿಡ್ರಿ"],
    DialectRegion.COASTAL: ["ಮಾರ್ರೆ", "ಇಲ್ಲೆ", "ಉಂಟು", "ಇಜ್ಜಿ", "ಕೊರ್ಲು"],
    DialectRegion.DHARWAD: ["ಮಾಡ್ರಿ", "ಏನ್ರಿ", "ಬನ್ರಿ", "ಹೋಗ್ರಿ"],
    DialectRegion.BANGALORE_URBAN: ["madi", "bidi", "namma", "swalpa"],
    DialectRegion.MYSURU: ["ಮಾಡ್ರೀ", "ಬನ್ನಿರೀ", "ಅವ್ರೆ"],
}


class BhashaDaanService:
    """
    Dialect contribution pipeline.
    Flags unique dialect audio snippets for national corpus improvement.
    """

    def __init__(self):
        self._pending_queue: List[BhashaDaanEntry] = []
        self._submitted_count = 0
        logger.info("BhashaDaanService initialized")

    async def flag_for_contribution(
        self,
        call_id: str,
        transcription: TranscriptionResult,
        audio_size: int,
    ) -> BhashaDaanEntry | None:
        """
        Flag a transcription for Bhasha Daan if it contains
        unique dialectal terms not yet in the national corpus.
        """
        unique_terms = self._extract_unique_slang(
            transcription.raw_text,
            transcription.detected_dialect,
        )

        if not unique_terms and transcription.detected_dialect == DialectRegion.UNKNOWN:
            return None  # Nothing unique to contribute

        entry = BhashaDaanEntry(
            call_id=call_id,
            dialect=transcription.detected_dialect,
            language=transcription.detected_language,
            audio_snippet_duration_ms=int(audio_size / (settings.AUDIO_SAMPLE_RATE * 2 / 1000)),
            transcription=transcription.raw_text,
            normalized_transcription=transcription.normalized_text,
            unique_slang_terms=unique_terms,
            consent_given=False,  # Must be explicitly obtained from caller
            submitted_to_bhashini=False,
            created_at=datetime.utcnow(),
        )

        self._pending_queue.append(entry)
        logger.info(
            "Bhasha Daan: Flagged dialect contribution",
            call_id=call_id,
            dialect=transcription.detected_dialect,
            unique_terms=unique_terms,
        )
        return entry

    async def submit_with_consent(self, entry_id: str, caller_consent: bool) -> bool:
        """
        Called when caller gives/denies consent for data contribution.
        If consented, submits to Bhashini Samudaye API.
        """
        entry = next((e for e in self._pending_queue if e.id == entry_id), None)
        if not entry:
            return False

        entry.consent_given = caller_consent
        if not caller_consent:
            self._pending_queue.remove(entry)
            logger.info("Bhasha Daan: Consent denied, entry removed", entry_id=entry_id)
            return True

        # Submit to Bhashini
        success = await self._submit_to_bhashini(entry)
        entry.submitted_to_bhashini = success

        if success:
            self._submitted_count += 1
            self._pending_queue.remove(entry)
            logger.info("Bhasha Daan: Successfully submitted to Bhashini", entry_id=entry_id)

        return success

    async def _submit_to_bhashini(self, entry: BhashaDaanEntry) -> bool:
        """Submit contribution to Bhashini Samudaye platform."""
        if not settings.has_bhashini:
            logger.info("Bhasha Daan: Mock submission (no API key)", entry_id=entry.id)
            return True  # Mock success

        try:
            async with httpx.AsyncClient() as client:
                resp = await client.post(
                    f"{settings.BHASHINI_BASE_URL}/samudaye/contribute",
                    json={
                        "transcription": entry.transcription,
                        "dialect": entry.dialect.value,
                        "language": entry.language.value,
                        "unique_terms": entry.unique_slang_terms,
                        "normalized": entry.normalized_transcription,
                        "duration_ms": entry.audio_snippet_duration_ms,
                    },
                    headers={"ulcaApiKey": settings.BHASHINI_API_KEY},
                    timeout=5.0,
                )
                return resp.status_code == 200
        except Exception as e:
            logger.error("Bhasha Daan submission failed", error=str(e))
            return False

    def _extract_unique_slang(
        self,
        text: str,
        dialect: DialectRegion,
    ) -> List[str]:
        """Extract dialectal terms unique to the detected region."""
        found = []
        text_lower = text.lower()

        # Check dialect-specific terms
        markers = DIALECT_UNIQUE_TERMS.get(dialect, [])
        for term in markers:
            if term.lower() in text_lower:
                found.append(term)

        # Check cross-dialect code-mixing
        if any(w in text_lower for w in ["madi", "bidi", "swalpa", "namma"]):
            if "kannanglish" not in found:
                found.append("kannanglish_codemix")

        return found

    def get_stats(self) -> dict:
        return {
            "pending_contributions": len(self._pending_queue),
            "submitted_total": self._submitted_count,
            "dialects_covered": list({e.dialect for e in self._pending_queue}),
        }


# Singleton
bhasha_daan_service = BhashaDaanService()
