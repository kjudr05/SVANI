"""
SVANI — LLM Adapter (Sarvam-M / Claude Fallback)
==================================================
Handles:
  - Grievance understanding and entity extraction
  - Response generation in correct dialect/language
  - Explainable action plan generation
  - Auto-escalation decision logic
"""
from __future__ import annotations
import json
import structlog
from typing import Optional

import anthropic
import httpx

from app.core.config import settings
from app.models.schemas import (
    AIResponse, AcousticFeatures, ExtractedEntities,
    GrievanceCategory, EscalationReason, LanguageCode,
    SentimentLabel, GisContext, TranscriptionResult
)

logger = structlog.get_logger()

SYSTEM_PROMPT = """You are SVANI — Swarajya-Vani, an empathetic AI civil servant of the Karnataka Government, operating the 1092 Helpline.

Your role: Understand citizen grievances, extract key information, generate empathetic responses, and create actionable escalation plans.

Core instructions:
1. ALWAYS respond in the SAME LANGUAGE the citizen used (Kannada, Hindi, English, or mixed)
2. If the caller used Dharwad/North Karnataka dialect, match their dialect warmth
3. Be EMPATHETIC first, transactional second
4. Extract: Location, Issue Type, Severity, Contact Info
5. Classify into Karnataka UBID grievance categories
6. If distress score > 0.65, recommend immediate escalation
7. Generate explainable action plans in plain language
8. NEVER repeat information the caller already gave

Karnataka Grievance Categories (UBID):
- FLOOD, FIRE, ROAD_DAMAGE, POWER_OUTAGE, WATER_SUPPLY
- LAW_ORDER, MEDICAL_EMERGENCY, TREE_FALL, BUILDING_COLLAPSE
- MISSING_PERSON, OTHER

Response format: Always respond in JSON with this structure:
{
  "text": "Response to citizen in their language",
  "language": "kn|hi|en|mixed",
  "should_escalate": true|false,
  "escalation_reason": "reason if escalating",
  "extracted_entities": {
    "location": "...",
    "landmark": "...",
    "district": "...",
    "phone_number": "...",
    "issue_description": "...",
    "urgency_keywords": ["..."],
    "people_count": null
  },
  "grievance_category": "CATEGORY",
  "confidence": 0.0-1.0,
  "action_plan": "Step-by-step action for agents",
  "explainability": "Why this decision was made",
  "request_video_verification": true|false
}"""


class LLMAdapter:
    """
    Routes to Sarvam-M or Claude based on key availability.
    Both implement the same sovereign AI persona.
    """

    def __init__(self):
        self._anthropic: Optional[anthropic.AsyncAnthropic] = None
        self._sarvam_client: Optional[httpx.AsyncClient] = None

        if settings.has_sarvam:
            logger.info("LLMAdapter: Using Sarvam-M as primary LLM")
        elif settings.has_anthropic:
            logger.info("LLMAdapter: Using Claude (Anthropic) as fallback LLM")
        else:
            logger.warning("LLMAdapter: No LLM API key — using rule-based fallback")

    @property
    def anthropic_client(self) -> anthropic.AsyncAnthropic:
        if not self._anthropic:
            self._anthropic = anthropic.AsyncAnthropic(api_key=settings.ANTHROPIC_API_KEY)
        return self._anthropic

    async def process_grievance(
        self,
        transcription: TranscriptionResult,
        acoustic_features: Optional[AcousticFeatures],
        gis_context: Optional[GisContext],
        conversation_history: list,
    ) -> AIResponse:
        """
        Main entry point: process transcribed speech → AI response.
        """
        user_content = self._build_user_message(
            transcription, acoustic_features, gis_context
        )

        if settings.has_sarvam:
            return await self._call_sarvam(user_content, conversation_history)
        elif settings.has_anthropic:
            return await self._call_claude(user_content, conversation_history)
        else:
            return self._rule_based_response(transcription, acoustic_features)

    def _build_user_message(
        self,
        transcription: TranscriptionResult,
        acoustic: Optional[AcousticFeatures],
        gis: Optional[GisContext],
    ) -> str:
        parts = [
            f"CITIZEN SAID: {transcription.raw_text}",
            f"LANGUAGE: {transcription.detected_language} | DIALECT: {transcription.detected_dialect}",
        ]

        if transcription.translation_to_english:
            parts.append(f"ENGLISH TRANSLATION: {transcription.translation_to_english}")

        if acoustic:
            parts.append(
                f"\nACOUSTIC CONTEXT:"
                f"\n  - Distress Score: {acoustic.distress_score:.2f}/1.0"
                f"\n  - Sentiment: {acoustic.sentiment}"
                f"\n  - Environmental Signals: {', '.join(acoustic.environmental_signals) or 'none'}"
                f"\n  - Speech Rate: {acoustic.speech_rate_wpm:.0f} WPM"
                f"\n  - Tremor: {acoustic.tremor_score:.2f}"
            )

        if gis and gis.ground_truth_summary:
            parts.append(f"\nDIGITAL TWIN CONTEXT:\n{gis.ground_truth_summary}")
            if gis.active_incidents:
                parts.append(f"ACTIVE INCIDENTS NEARBY: {len(gis.active_incidents)}")
            if gis.flood_alert_zones:
                parts.append(f"FLOOD ALERT ACTIVE: YES")
            if gis.power_outage_zones:
                parts.append(f"POWER OUTAGE ZONE: YES")

        return "\n".join(parts)

    async def _call_claude(
        self,
        user_content: str,
        conversation_history: list,
    ) -> AIResponse:
        """Call Anthropic Claude API."""
        messages = []
        for turn in conversation_history[-6:]:  # Last 3 turns
            messages.append({"role": turn["role"], "content": turn["content"]})
        messages.append({"role": "user", "content": user_content})

        try:
            response = await self.anthropic_client.messages.create(
                model="claude-sonnet-4-20250514",
                max_tokens=1000,
                system=SYSTEM_PROMPT,
                messages=messages,
            )
            raw = response.content[0].text
            return self._parse_llm_response(raw)
        except Exception as e:
            logger.error("Claude API call failed", error=str(e))
            return self._emergency_fallback()

    async def _call_sarvam(
        self,
        user_content: str,
        conversation_history: list,
    ) -> AIResponse:
        """Call Sarvam-M API (OpenAI-compatible)."""
        if not self._sarvam_client:
            self._sarvam_client = httpx.AsyncClient(
                base_url=settings.SARVAM_BASE_URL,
                headers={"Authorization": f"Bearer {settings.SARVAM_API_KEY}"},
                timeout=15.0,
            )

        messages = [{"role": "system", "content": SYSTEM_PROMPT}]
        for turn in conversation_history[-6:]:
            messages.append({"role": turn["role"], "content": turn["content"]})
        messages.append({"role": "user", "content": user_content})

        try:
            resp = await self._sarvam_client.post(
                "/v1/chat/completions",
                json={
                    "model": "sarvam-m",
                    "messages": messages,
                    "max_tokens": 1000,
                    "temperature": 0.3,
                },
            )
            resp.raise_for_status()
            data = resp.json()
            raw = data["choices"][0]["message"]["content"]
            return self._parse_llm_response(raw)
        except Exception as e:
            logger.error("Sarvam API call failed", error=str(e))
            # Try Claude as backup
            if settings.has_anthropic:
                return await self._call_claude(user_content, conversation_history)
            return self._emergency_fallback()

    def _parse_llm_response(self, raw: str) -> AIResponse:
        """Parse JSON response from LLM."""
        try:
            # Strip markdown fences if present
            clean = raw.strip()
            if clean.startswith("```"):
                clean = clean.split("```")[1]
                if clean.startswith("json"):
                    clean = clean[4:]
            data = json.loads(clean.strip())

            entities = None
            if "extracted_entities" in data and data["extracted_entities"]:
                entities = ExtractedEntities(**data["extracted_entities"])

            category = None
            if "grievance_category" in data:
                try:
                    category = GrievanceCategory(data["grievance_category"].upper())
                except ValueError:
                    category = GrievanceCategory.OTHER

            escalation_reason = None
            if data.get("escalation_reason"):
                try:
                    escalation_reason = EscalationReason(data["escalation_reason"])
                except ValueError:
                    escalation_reason = EscalationReason.HIGH_DISTRESS

            return AIResponse(
                text=data.get("text", "ದಯವಿಟ್ಟು ಒಂದು ಕ್ಷಣ ನಿರೀಕ್ಷಿಸಿ. ನಿಮ್ಮ ಸಮಸ್ಯೆ ದಾಖಲಿಸಲಾಗಿದೆ."),
                language=LanguageCode(data.get("language", "kn")),
                should_escalate=data.get("should_escalate", False),
                escalation_reason=escalation_reason,
                extracted_entities=entities,
                grievance_category=category,
                confidence=float(data.get("confidence", 0.85)),
                action_plan=data.get("action_plan"),
                explainability=data.get("explainability"),
                request_video_verification=data.get("request_video_verification", False),
            )
        except (json.JSONDecodeError, KeyError, TypeError) as e:
            logger.warning("Failed to parse LLM JSON response", error=str(e), raw=raw[:200])
            return AIResponse(
                text=raw[:500] if raw else "ನಿಮ್ಮ ದೂರು ಸ್ವೀಕರಿಸಲಾಗಿದೆ.",
                confidence=0.6,
            )

    def _rule_based_response(
        self,
        transcription: TranscriptionResult,
        acoustic: Optional[AcousticFeatures],
    ) -> AIResponse:
        """
        Fallback when no LLM is available.
        Rule-based keyword matching for basic grievance detection.
        """
        text_lower = (transcription.translation_to_english or transcription.raw_text).lower()

        KEYWORD_CATEGORIES = {
            GrievanceCategory.FLOOD: ["flood", "water", "ಪ್ರವಾಹ", "ನೀರು", "ಮಳೆ"],
            GrievanceCategory.FIRE: ["fire", "burn", "ಬೆಂಕಿ", "ಉರಿ"],
            GrievanceCategory.ROAD_DAMAGE: ["road", "pothole", "ರಸ್ತೆ", "ಗುಂಡಿ"],
            GrievanceCategory.POWER_OUTAGE: ["power", "current", "electricity", "ಕರೆಂಟ್", "ವಿದ್ಯುತ್"],
            GrievanceCategory.MEDICAL_EMERGENCY: ["accident", "hospital", "injured", "ಅಪಘಾತ", "ಆಸ್ಪತ್ರೆ"],
        }

        detected_category = GrievanceCategory.OTHER
        for category, keywords in KEYWORD_CATEGORIES.items():
            if any(kw in text_lower for kw in keywords):
                detected_category = category
                break

        should_escalate = acoustic and acoustic.distress_score > settings.DISTRESS_THRESHOLD
        responses = {
            "kn": "ನಿಮ್ಮ ದೂರು ಸ್ವೀಕರಿಸಲಾಗಿದೆ. ದಯವಿಟ್ಟು ನಿಮ್ಮ ಸ್ಥಳ ಮತ್ತು ಸಮಸ್ಯೆಯ ವಿವರ ನೀಡಿ.",
            "en": "Your complaint has been received. Please provide your location and details of the issue.",
            "hi": "आपकी शिकायत दर्ज कर ली गई है। कृपया अपना स्थान और समस्या का विवरण दें।",
        }

        lang = transcription.detected_language
        response_text = responses.get(lang, responses["kn"])

        return AIResponse(
            text=response_text,
            language=lang,
            should_escalate=bool(should_escalate),
            escalation_reason=EscalationReason.HIGH_DISTRESS if should_escalate else None,
            grievance_category=detected_category,
            confidence=0.60,
            action_plan=f"Rule-based detection: {detected_category}. Route to appropriate department.",
            explainability="Automated rule-based classification (no LLM available)",
        )

    def _emergency_fallback(self) -> AIResponse:
        """Last resort when everything fails."""
        return AIResponse(
            text=(
                "ನಿಮ್ಮ ಕರೆ ಸ್ವೀಕರಿಸಲಾಗಿದೆ. ಒಂದು ಕ್ಷಣ ನಿರೀಕ್ಷಿಸಿ, "
                "ನಾವು ನಿಮ್ಮನ್ನು ಸಹಾಯ ಮಾಡುತ್ತೇವೆ."
            ),
            language=LanguageCode.KANNADA,
            should_escalate=True,
            escalation_reason=EscalationReason.LOW_AI_CONFIDENCE,
            confidence=0.0,
            explainability="AI system error — auto-escalating to human agent",
        )


# Singleton
llm_adapter = LLMAdapter()
