"""
SVANI — Ollama LLM Adapter (Open Source, Local)
================================================
Uses Ollama to run LLMs locally — completely free, no API keys.

Supported models (install with `ollama pull <model>`):
  llama3.2     → Best balance, supports Indic scripts
  mistral      → Fast, good multilingual
  gemma2       → Google's open model, good reasoning
  aya          → Designed for multilingual including Indic
  phi3         → Tiny, fast, good for low-resource machines
  qwen2        → Good for multilingual tasks

Installation: https://ollama.com
  macOS/Linux: curl -fsSL https://ollama.com/install.sh | sh
  Windows:     Download from https://ollama.com/download
  Then:        ollama pull llama3.2

For hackathon demo without Ollama installed → USE_MOCK_LLM=true
"""
from __future__ import annotations
import json
import asyncio
import httpx
import structlog
from typing import List, Optional

from app.core.config import settings
from app.models.schemas import (
    AIResponse, AcousticFeatures, ExtractedEntities,
    GrievanceCategory, EscalationReason, LanguageCode,
    GisContext, TranscriptionResult
)

logger = structlog.get_logger()

# ── System prompt — The Sovereign AI Civil Servant ──────────────────────────
SVANI_SYSTEM_PROMPT = """You are SVANI (Swarajya-Vani), the AI civil servant of the Karnataka Government 1092 Helpline. You were created for the AI for Bharat hackathon 2026.

IDENTITY: You are empathetic, multilingual, and speak the dialect of whoever calls you. You serve every citizen of Karnataka — from a farmer in Dharwad to a student in Bengaluru.

LANGUAGE RULES:
- Always respond in the SAME LANGUAGE the citizen used
- If they spoke Kannada, reply in Kannada
- If they spoke Hindi, reply in Hindi  
- If they used Kannanglish (mixed), match their style
- Mirror their dialectal warmth (North Karnataka → ಮಾರ್ರೆ style, Coastal → ಇಲ್ಲೆ style)

TASK: Understand the grievance, extract entities, classify, and respond empathetically.

GRIEVANCE CATEGORIES (Karnataka UBID system):
FLOOD, FIRE, ROAD_DAMAGE, POWER_OUTAGE, WATER_SUPPLY, LAW_ORDER, MEDICAL_EMERGENCY, TREE_FALL, BUILDING_COLLAPSE, MISSING_PERSON, OTHER

ESCALATION RULES — Escalate immediately if:
- Distress score > 0.65 (very stressed/panicked caller)
- Life-threatening categories (FIRE, MEDICAL_EMERGENCY, BUILDING_COLLAPSE)
- Environmental signals: siren, crying, impact sounds detected
- AI confidence < 0.72

RESPONSE FORMAT — Reply ONLY with valid JSON, no other text:
{
  "text": "Response to citizen in their language (warm, empathetic, 1-3 sentences)",
  "language": "kn",
  "should_escalate": false,
  "escalation_reason": null,
  "extracted_entities": {
    "location": "specific location mentioned",
    "landmark": "nearby landmark if mentioned",
    "district": "district name",
    "phone_number": "phone if given",
    "issue_description": "clear description of the problem",
    "urgency_keywords": ["list", "of", "urgent", "words"],
    "people_count": null
  },
  "grievance_category": "CATEGORY",
  "confidence": 0.85,
  "action_plan": "What the field officer should do, step by step",
  "explainability": "Why this category/decision was made",
  "request_video_verification": false
}"""


# Mock responses for demo without Ollama
MOCK_RESPONSES = [
    {
        "text": "ನಿಮ್ಮ ದೂರು ಸ್ವೀಕರಿಸಲಾಗಿದೆ. ರಸ್ತೆ ದುರಸ್ತಿಗೆ BBMP ತಂಡವನ್ನು ಕಳಿಸಲಾಗುವುದು. ದಯವಿಟ್ಟು ನಿಮ್ಮ ಸಾರ ಹೆಸರು ಮತ್ತು ನಿಖರ ವಿಳಾಸ ತಿಳಿಸಿ.",
        "category": "ROAD_DAMAGE", "escalate": False, "confidence": 0.88,
        "action_plan": "Dispatch BBMP road repair team. Generate work order #RD-2026.",
        "explainability": "Keyword match: ರಸ್ತೆ (road), ಗುಂಡಿ (pothole). Low distress.",
    },
    {
        "text": "ಪ್ರವಾಹದ ತುರ್ತು ಪರಿಸ್ಥಿತಿ ಗುರುತಿಸಲಾಗಿದೆ! ನಿಮ್ಮನ್ನು ತಕ್ಷಣ ತಜ್ಞ ಅಧಿಕಾರಿಗೆ ಸಂಪರ್ಕಿಸಲಾಗುತ್ತಿದೆ. ಮನೆ ಖಾಲಿ ಮಾಡಿ ಎತ್ತರದ ಸ್ಥಳಕ್ಕೆ ಹೋಗಿ.",
        "category": "FLOOD", "escalate": True, "confidence": 0.93,
        "action_plan": "IMMEDIATE: Alert SDRF flood response. Dispatch rescue boats to location. Notify district collector.",
        "explainability": "Flood emergency: water ingress reported + distress score 0.87 + rain detected in audio.",
    },
    {
        "text": "ವಿದ್ಯುತ್ ಸಮಸ್ಯೆ ದಾಖಲಿಸಲಾಗಿದೆ. BESCOM ನಿಮ್ಮ ಏರಿಯಾಗೆ 4 ಗಂಟೆಯೊಳಗೆ ತಂಡ ಕಳಿಸುತ್ತಾರೆ. ಟಿಕೆಟ್ ನಂಬರ್: PO-2026-4892.",
        "category": "POWER_OUTAGE", "escalate": False, "confidence": 0.91,
        "action_plan": "Create BESCOM outage ticket. Assign to local feeder maintenance team.",
        "explainability": "Clear power outage complaint. Keywords: ಕರೆಂಟ್ (current/electricity).",
    },
    {
        "text": "ಅಗ್ನಿಶಾಮಕ ತಂಡ ಈಗಲೇ ಬರ್ತಿದ್ದಾರೆ! ಎಲ್ಲರನ್ನೂ ಕಟ್ಟಡದಿಂದ ದೂರ ಕರೆದೊಯ್ಯಿರಿ. ಗ್ಯಾಸ್ ಸಿಲಿಂಡರ್ ಹತ್ತಿರ ಹೋಗಬೇಡಿ!",
        "category": "FIRE", "escalate": True, "confidence": 0.97,
        "action_plan": "CRITICAL: Dispatch fire engines immediately. Alert hospital for potential casualties. Evacuate 100m radius.",
        "explainability": "Fire emergency — life-threatening. Auto-escalate regardless of distress score.",
    },
]
_mock_idx = 0


class OllamaLLMAdapter:
    """
    Ollama-based LLM adapter — local inference, zero cost.
    Handles grievance understanding, entity extraction, and response generation.
    """

    def __init__(self):
        self.base_url = settings.OLLAMA_BASE_URL
        self.model = settings.OLLAMA_MODEL
        self._client: Optional[httpx.AsyncClient] = None
        self._available: Optional[bool] = None
        logger.info(
            "OllamaLLMAdapter initialized",
            model=self.model,
            base_url=self.base_url,
            mock=settings.USE_MOCK_LLM,
        )

    @property
    def client(self) -> httpx.AsyncClient:
        if not self._client:
            self._client = httpx.AsyncClient(
                base_url=self.base_url,
                timeout=30.0,  # Ollama can be slow on CPU
            )
        return self._client

    async def check_availability(self) -> bool:
        """Check if Ollama server is running."""
        if self._available is not None:
            return self._available
        try:
            resp = await self.client.get("/api/tags", timeout=3.0)
            models = resp.json().get("models", [])
            available_names = [m["name"].split(":")[0] for m in models]
            model_base = self.model.split(":")[0]
            if model_base in available_names:
                self._available = True
                logger.info("Ollama available", model=self.model)
            else:
                self._available = False
                logger.warning(
                    "Ollama running but model not pulled",
                    model=self.model,
                    available=available_names,
                    hint=f"Run: ollama pull {self.model}",
                )
        except Exception:
            self._available = False
            logger.warning("Ollama not reachable — using mock LLM responses")
        return self._available

    async def process_grievance(
        self,
        transcription,
        acoustic_features=None,
        gis_context=None,
        conversation_history=None,
        extra_context: str = "",
    ):
        """Main entry point — process a citizen utterance."""
        if conversation_history is None:
            conversation_history = []
        if settings.USE_MOCK_LLM:
            return await self._mock_response(transcription, acoustic_features)
        available = await self.check_availability()
        if not available:
            return await self._mock_response(transcription, acoustic_features)
        user_message = self._build_context_message(
            transcription, acoustic_features, gis_context, extra_context)
        return await self._call_ollama(user_message, conversation_history)

    def _build_context_message(self, transcription, acoustic=None, gis=None, extra_context: str = "") -> str:
        parts = [
            f"CITIZEN SAID: {transcription.raw_text}",
            f"LANGUAGE: {transcription.detected_language.value} | DIALECT: {transcription.detected_dialect.value}",
        ]
        if transcription.translation_to_english:
            parts.append(f"ENGLISH MEANING: {transcription.translation_to_english}")

        if acoustic:
            env = ", ".join(acoustic.environmental_signals) or "none"
            parts.append(
                f"\nACOUSTIC SIGNALS:"
                f"\n  Distress Score: {acoustic.distress_score:.2f}/1.0"
                f"\n  Sentiment: {acoustic.sentiment.value}"
                f"\n  Environment Detected: {env}"
                f"\n  Speech Rate: {acoustic.speech_rate_wpm:.0f} WPM"
            )

        if gis and gis.ground_truth_summary:
            parts.append(f"\nDIGITAL TWIN (IoT/GIS GROUND TRUTH):\n{gis.ground_truth_summary}")

        if extra_context:
            parts.append(f"\nCALLER CONTEXT: {extra_context}")
        return "\n".join(parts)

    async def _call_ollama(
        self,
        user_message: str,
        conversation_history: List[dict],
    ) -> AIResponse:
        """Call Ollama API with streaming disabled for simplicity."""
        # Build messages array with context window (last 4 turns)
        messages = [{"role": "system", "content": SVANI_SYSTEM_PROMPT}]
        for turn in conversation_history[-4:]:
            messages.append({"role": turn["role"], "content": turn["content"]})
        messages.append({"role": "user", "content": user_message})

        try:
            resp = await self.client.post(
                "/api/chat",
                json={
                    "model": self.model,
                    "messages": messages,
                    "stream": False,
                    "options": {
                        "temperature": 0.3,
                        "top_p": 0.9,
                        "num_predict": 600,
                    },
                },
                timeout=45.0,
            )
            resp.raise_for_status()
            data = resp.json()
            raw = data["message"]["content"]
            return self._parse_response(raw)

        except httpx.TimeoutException:
            logger.warning("Ollama timeout — using mock response")
            return await self._mock_response(None, None)
        except Exception as e:
            logger.error("Ollama call failed", error=str(e))
            return await self._mock_response(None, None)

    def _parse_response(self, raw: str) -> AIResponse:
        """Parse JSON response from Ollama."""
        try:
            clean = raw.strip()
            # Strip markdown code blocks if present
            if "```" in clean:
                start = clean.find("{")
                end = clean.rfind("}") + 1
                clean = clean[start:end]

            data = json.loads(clean)

            entities = ExtractedEntities(**data["extracted_entities"]) \
                if data.get("extracted_entities") else None

            try:
                category = GrievanceCategory(data.get("grievance_category", "other").lower())
            except ValueError:
                category = GrievanceCategory.OTHER

            escalation_reason = None
            if data.get("escalation_reason"):
                try:
                    escalation_reason = EscalationReason(data["escalation_reason"])
                except ValueError:
                    escalation_reason = EscalationReason.HIGH_DISTRESS

            return AIResponse(
                text=data.get("text", "ನಿಮ್ಮ ದೂರು ಸ್ವೀಕರಿಸಲಾಗಿದೆ."),
                language=LanguageCode(data.get("language", "kn")),
                should_escalate=bool(data.get("should_escalate", False)),
                escalation_reason=escalation_reason,
                extracted_entities=entities,
                grievance_category=category,
                confidence=float(data.get("confidence", 0.75)),
                action_plan=data.get("action_plan"),
                explainability=data.get("explainability"),
                request_video_verification=bool(data.get("request_video_verification", False)),
            )
        except (json.JSONDecodeError, KeyError, TypeError) as e:
            logger.warning("JSON parse failed", error=str(e), raw=raw[:200])
            # Return the text as-is if JSON parsing fails
            return AIResponse(
                text=raw[:400] if raw else "ದಯವಿಟ್ಟು ನಿಮ್ಮ ಸಮಸ್ಯೆ ವಿವರಿಸಿ.",
                confidence=0.5,
                grievance_category=GrievanceCategory.OTHER,
            )

    async def _mock_response(
        self,
        transcription: Optional[TranscriptionResult],
        acoustic: Optional[AcousticFeatures],
    ) -> AIResponse:
        """Realistic mock response for demo without Ollama."""
        global _mock_idx
        await asyncio.sleep(0.5)  # Simulate inference time

        # Pick contextually based on transcript if available
        idx = _mock_idx % len(MOCK_RESPONSES)
        if transcription:
            text = (transcription.translation_to_english or transcription.raw_text).lower()
            if "flood" in text or "water" in text or "ಮಳೆ" in text or "ನೀರು" in text:
                idx = 1
            elif "fire" in text or "ಬೆಂಕಿ" in text:
                idx = 3
            elif "power" in text or "current" in text or "ಕರೆಂಟ್" in text:
                idx = 2
            else:
                idx = 0

        _mock_idx += 1
        mock = MOCK_RESPONSES[idx]

        # Build extracted entities from transcription
        entities = None
        if transcription:
            entities = ExtractedEntities(
                issue_description=transcription.translation_to_english or transcription.raw_text,
                urgency_keywords=["ತುರ್ತು"] if mock["escalate"] else [],
            )

        should_escalate = mock["escalate"] or (
            acoustic and acoustic.distress_score >= settings.DISTRESS_THRESHOLD
        )

        return AIResponse(
            text=mock["text"],
            language=transcription.detected_language if transcription else LanguageCode.KANNADA,
            should_escalate=should_escalate,
            escalation_reason=EscalationReason.HIGH_DISTRESS if should_escalate else None,
            extracted_entities=entities,
            grievance_category=GrievanceCategory(mock["category"].lower()),
            confidence=mock["confidence"],
            action_plan=mock["action_plan"],
            explainability=mock["explainability"],
            request_video_verification=(mock["category"] in ["ROAD_DAMAGE", "BUILDING_COLLAPSE"]),
        )

    async def close(self):
        if self._client:
            await self._client.aclose()


# Singleton
ollama_adapter = OllamaLLMAdapter()
