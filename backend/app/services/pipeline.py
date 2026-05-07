"""
SVANI — Master Pipeline Orchestrator v2
========================================
Wires all services together:
  - Tri-stream parallel: Whisper ASR + Acoustic AI + Digital Twin
  - 3-state Verification Loop (CONFIRMED / PARTIAL / CORRECTED)
  - Caller Memory (repeat caller recognition)
  - Call Summary (auto-generated after every call)
  - Audit Trail (immutable government accountability log)
"""
from __future__ import annotations
import asyncio, time, uuid
from typing import Any, Dict, List, Optional
import structlog

from app.adapters.whisper_asr import whisper_adapter, tts_adapter
from app.adapters.ollama_llm import ollama_adapter
from app.services.acoustic_engine import acoustic_engine
from app.services.digital_twin import digital_twin
from app.services.verification_engine import VerificationEngine, VerificationState
from app.services.bhasha_daan import bhasha_daan_service
from app.services.caller_memory import caller_memory
from app.services.call_summary import call_summary_service
from app.services.audit_trail import audit_trail
from app.services.predictive_governance import predictive_engine
from app.core.redis_client import redis_client
from app.core.config import settings
from app.models.schemas import (
    CallSession, CallStatus, EscalationReason,
    LanguageCode, DialectRegion, GrievanceCategory,
    AcousticFeatures, GisContext, TranscriptionResult,
    AgentDashboardUpdate, SentimentLabel
)

logger = structlog.get_logger()


class SVANIOrchestrator:
    def __init__(self, call_id: str, caller_phone: str):
        self.call_id      = call_id
        self.caller_phone = caller_phone
        self.stage        = "greeting"
        self.session      = CallSession(id=call_id, caller_phone=caller_phone,
                                        status=CallStatus.INITIATED)
        self.conversation_history: List[Dict] = []
        self.caller_lat: Optional[float] = None
        self.caller_lon: Optional[float] = None
        self.verification: Optional[VerificationEngine] = None
        self._start_time  = time.time()
        self._last_transcription = None
        self._last_acoustic      = None
        self._last_ai_response   = None
        self._last_gis           = None
        self._caller_profile     = None
        self._summary            = call_summary_service.create(call_id, caller_phone)
        logger.info("Orchestrator created"  # handles both new and REPEAT CALLER, call_id=call_id)

    async def greet(self) -> Dict[str, Any]:
        # Load caller profile (repeat caller recognition)
        self._caller_profile = await caller_memory.get_profile(self.caller_phone)
        is_repeat = bool(self._caller_profile and self._caller_profile.call_count > 0)

        await audit_trail.log_call_start(self.call_id, self.caller_phone, is_repeat)

        if is_repeat and self._caller_profile:
            p = self._caller_profile
            lang = p.language_preference
            greet_map = {
                "kn": f"ನಮಸ್ಕಾರ! ಮತ್ತೆ ಸ್ವಾಗತ. ನೀವು ಮೊದಲೇ {p.call_count} ಬಾರಿ ಕರೆ ಮಾಡಿದ್ದೀರಿ. ನಿಮ್ಮ ಸಮಸ್ಯೆ ತಿಳಿಸಿ.",
                "hi": f"नमस्ते! फिर से स्वागत है। आपने पहले {p.call_count} बार कॉल किया है। अपनी समस्या बताएं।",
                "en": f"Welcome back! You've called us {p.call_count} time(s) before. Please tell us your issue.",
            }
            text = greet_map.get(lang, greet_map["kn"])
        else:
            text = (
                "ನಮಸ್ಕಾರ! ನೀವು ಕರ್ನಾಟಕ ಸರ್ಕಾರದ 1092 ಸಹಾಯವಾಣಿಗೆ ಕರೆ ಮಾಡಿದ್ದೀರಿ. "
                "ನಾನು SVANI, ನಿಮ್ಮ AI ಸಹಾಯಕ. "
                "ದಯವಿಟ್ಟು ನಿಮ್ಮ ಸಮಸ್ಯೆಯನ್ನು ಕನ್ನಡ, ಹಿಂದಿ, ಅಥವಾ ಇಂಗ್ಲಿಷ್‌ನಲ್ಲಿ ತಿಳಿಸಿ."
            )

        self.stage = "listening"
        self.session.status = CallStatus.ACTIVE
        await self._save_session()
        return {"call_id": self.call_id, "text": text, "language": "kn",
                "stage": self.stage, "repeat_caller": is_repeat}

    async def process_audio(self, audio_bytes: bytes, caller_lat=None,
                             caller_lon=None) -> Dict[str, Any]:
        self.caller_lat = caller_lat or self.caller_lat
        self.caller_lon = caller_lon or self.caller_lon
        if self.stage == "awaiting_confirm":
            return await self._handle_confirmation_audio(audio_bytes)
        if self.stage == "awaiting_partial_clarification":
            return await self._handle_partial_clarification_audio(audio_bytes)
        return await self._handle_new_audio(audio_bytes)

    async def process_text(self, text: str, language: str = "kn") -> Dict[str, Any]:
        try:
            lang = LanguageCode(language)
        except ValueError:
            lang = LanguageCode.KANNADA
        tr = TranscriptionResult(
            raw_text=text, normalized_text=text,
            detected_language=lang,
            detected_dialect=whisper_adapter._detect_dialect(text),
            confidence=0.90,
            is_code_mixed=whisper_adapter._is_code_mixed(text),
        )
        if self.stage == "awaiting_confirm":
            return await self._handle_confirmation_text(tr)
        if self.stage == "awaiting_partial_clarification":
            return await self._handle_partial_clarification_text(tr)
        return await self._handle_new_text(tr)

    # ── New input pipeline ────────────────────────────────────────────

    async def _handle_new_audio(self, audio_bytes: bytes) -> Dict[str, Any]:
        t0 = time.time()
        transcription, acoustic, gis = await asyncio.gather(
            whisper_adapter.transcribe(audio_bytes, self.session.language),
            acoustic_engine.analyze_chunk(audio_bytes, self.call_id),
            digital_twin.get_ground_truth(self.caller_lat, self.caller_lon),
        )
        return await self._run_pipeline(transcription, acoustic, gis, t0)

    async def _handle_new_text(self, tr: TranscriptionResult) -> Dict[str, Any]:
        t0 = time.time()
        acoustic, gis = await asyncio.gather(
            acoustic_engine.analyze_chunk(b"\x00"*512, self.call_id),
            digital_twin.get_ground_truth(self.caller_lat, self.caller_lon),
        )
        return await self._run_pipeline(tr, acoustic, gis, t0)

    async def _run_pipeline(self, tr, acoustic, gis, t0) -> Dict[str, Any]:
        self.session.language     = tr.detected_language
        self.session.dialect      = tr.detected_dialect
        self.session.distress_score = acoustic.distress_score
        self.session.sentiment_history.append(acoustic.sentiment)
        self._last_transcription  = tr
        self._last_acoustic       = acoustic
        self._last_gis            = gis

        self.conversation_history.append({"role": "user", "content": tr.raw_text})

        # Update live summary
        call_summary_service.append_transcript(
            self.call_id, "citizen", tr.raw_text, acoustic.sentiment.value)
        call_summary_service.append_sentiment(self.call_id, acoustic.sentiment.value)
        call_summary_service.update(
            self.call_id,
            distress_peak=max(self._summary.distress_peak, acoustic.distress_score),
            environmental_signals=list(set(
                self._summary.environmental_signals + acoustic.environmental_signals
            )),
        )

        # Audit: transcription
        await audit_trail.log_transcription(
            self.call_id, tr.raw_text,
            tr.detected_language.value, tr.detected_dialect.value, tr.confidence
        )

        # Build caller context hint for LLM
        context_hint = caller_memory.build_context_hint(self._caller_profile)

        # LLM: extract understanding (with caller context)
        ai_response = await ollama_adapter.process_grievance(
            transcription=tr, acoustic_features=acoustic,
            gis_context=gis, conversation_history=self.conversation_history,
            extra_context=context_hint,
        )
        self._last_ai_response    = ai_response
        self.session.ai_confidence = ai_response.confidence

        # Audit: understanding
        await audit_trail.log_understanding(
            self.call_id,
            str(ai_response.grievance_category),
            str(ai_response.extracted_entities.location if ai_response.extracted_entities else ""),
            ai_response.confidence,
            ai_response.explainability or "",
        )

        # Immediate escalation for life-threatening
        critical = {GrievanceCategory.FIRE, GrievanceCategory.MEDICAL_EMERGENCY,
                    GrievanceCategory.BUILDING_COLLAPSE}
        if (ai_response.grievance_category in critical
                or acoustic.distress_score >= 0.85
                or set(acoustic.environmental_signals) & {"siren", "crying", "impact_sound"}):
            return await self._escalate_immediately(ai_response, acoustic, gis, t0)

        # ── VERIFICATION LOOP ─────────────────────────────────────────
        self.verification = VerificationEngine(
            call_id=self.call_id,
            language=tr.detected_language,
            dialect=tr.detected_dialect,
        )

        if self.verification.auto_confirm_high_confidence(ai_response.confidence):
            return await self._confirmed_response(
                ai_response, acoustic, gis, t0, auto=True)

        cat      = ai_response.grievance_category or GrievanceCategory.OTHER
        entities = ai_response.extracted_entities
        restate, confirm_q = self.verification.build_restatement(
            cat, entities, tr.detected_language, tr.detected_dialect)

        full_msg  = f"{restate} {confirm_q}"
        self.stage = "awaiting_confirm"
        self.conversation_history.append({"role": "assistant", "content": full_msg})
        call_summary_service.append_transcript(self.call_id, "ai", full_msg)
        await self._save_session()

        return {
            "call_id": self.call_id, "stage": self.stage,
            "text": full_msg, "restatement": restate,
            "confirmation_question": confirm_q,
            "language": tr.detected_language.value,
            "transcription": tr.model_dump(),
            "acoustic": acoustic.model_dump(),
            "ai_response": ai_response.model_dump(),
            "gis_context": gis.model_dump(),
            "dashboard_update": self._dash(acoustic, tr, ai_response, gis, "awaiting_confirmation"),
            "should_escalate": False,
            "total_latency_ms": round((time.time()-t0)*1000),
            "type": "verification_request",
        }

    # ── Confirmation handling (3 states) ─────────────────────────────

    async def _handle_confirmation_audio(self, audio_bytes: bytes) -> Dict[str, Any]:
        tr = await whisper_adapter.transcribe(audio_bytes, self.session.language)
        return await self._handle_confirmation_text(tr)

    async def _handle_confirmation_text(self, tr: TranscriptionResult) -> Dict[str, Any]:
        t0 = time.time()
        if not self.verification:
            return await self._handle_new_text(tr)

        state = self.verification.process_citizen_response(tr.raw_text)
        await audit_trail.log_verification(
            self.call_id, state.value, self.verification.attempt_count, tr.raw_text)

        if state == VerificationState.CONFIRMED:
            if settings.ENABLE_BHASHA_DAAN and self._last_transcription:
                await bhasha_daan_service.flag_for_contribution(
                    self.call_id, self._last_transcription, 4096)
            return await self._confirmed_response(
                self._last_ai_response, self._last_acoustic, self._last_gis, t0)

        elif state == VerificationState.PARTIAL:
            # Ask targeted clarifying question
            clarification = self.verification.get_partial_clarification("default")
            self.stage = "awaiting_partial_clarification"
            self.conversation_history.append({"role": "assistant", "content": clarification})
            call_summary_service.append_transcript(self.call_id, "ai", clarification)
            return {
                "call_id": self.call_id, "stage": self.stage,
                "text": clarification,
                "language": tr.detected_language.value,
                "verification_state": "partial",
                "type": "partial_clarification_request",
                "total_latency_ms": round((time.time()-t0)*1000),
            }

        elif state == VerificationState.CORRECTED:
            prompt = self.verification.get_correction_prompt()
            self.stage = "listening"
            self.conversation_history.append({"role": "assistant", "content": prompt})
            call_summary_service.append_transcript(self.call_id, "ai", prompt)
            return {
                "call_id": self.call_id, "stage": self.stage,
                "text": prompt,
                "language": tr.detected_language.value,
                "type": "correction_request",
                "total_latency_ms": round((time.time()-t0)*1000),
            }

        else:  # FAILED
            await audit_trail.log_escalation(
                self.call_id, EscalationReason.LOW_AI_CONFIDENCE.value,
                self._last_acoustic.distress_score if self._last_acoustic else 0.0,
                self.session.ai_confidence)
            msg = self.verification.get_escalation_message()
            self.stage = "escalated"
            self.session.status = CallStatus.ESCALATED
            summary = self.verification.get_confirmed_summary_for_agent()
            await self._save_session()
            return {
                "call_id": self.call_id, "stage": self.stage, "text": msg,
                "language": tr.detected_language.value,
                "should_escalate": True,
                "escalation_reason": EscalationReason.LOW_AI_CONFIDENCE.value,
                "agent_summary": summary, "type": "escalation",
                "total_latency_ms": round((time.time()-t0)*1000),
            }

    async def _handle_partial_clarification_audio(self, audio_bytes: bytes) -> Dict[str, Any]:
        tr = await whisper_adapter.transcribe(audio_bytes, self.session.language)
        return await self._handle_partial_clarification_text(tr)

    async def _handle_partial_clarification_text(self, tr: TranscriptionResult) -> Dict[str, Any]:
        """
        Citizen provided partial correction — merge with existing understanding
        and re-run NLU on the combined context.
        """
        t0 = time.time()
        # Append correction to conversation and re-run pipeline
        self.conversation_history.append({"role": "user", "content": tr.raw_text})
        self.stage = "extracting"

        acoustic, gis = await asyncio.gather(
            acoustic_engine.analyze_chunk(b"\x00"*512, self.call_id),
            digital_twin.get_ground_truth(self.caller_lat, self.caller_lon),
        )
        # Re-run with full conversation context (includes the correction)
        ai_response = await ollama_adapter.process_grievance(
            transcription=tr, acoustic_features=acoustic,
            gis_context=gis, conversation_history=self.conversation_history,
            extra_context="CONTEXT: Citizen said the previous understanding was PARTIALLY correct. Use the correction they just provided to update the understanding.",
        )
        self._last_ai_response = ai_response

        # Build updated restatement
        self.verification = VerificationEngine(
            call_id=self.call_id,
            language=tr.detected_language,
            dialect=tr.detected_dialect,
        )
        cat      = ai_response.grievance_category or GrievanceCategory.OTHER
        entities = ai_response.extracted_entities
        restate, confirm_q = self.verification.build_restatement(
            cat, entities, tr.detected_language, tr.detected_dialect)

        full_msg  = f"{restate} {confirm_q}"
        self.stage = "awaiting_confirm"
        self.conversation_history.append({"role": "assistant", "content": full_msg})
        await self._save_session()

        return {
            "call_id": self.call_id, "stage": self.stage,
            "text": full_msg, "restatement": restate,
            "confirmation_question": confirm_q,
            "language": tr.detected_language.value,
            "type": "verification_request_updated",
            "total_latency_ms": round((time.time()-t0)*1000),
        }

    # ── Confirmed response ────────────────────────────────────────────

    async def _confirmed_response(self, ai_response, acoustic, gis, t0,
                                   auto=False) -> Dict[str, Any]:
        ticket = f"KA-1092-{uuid.uuid4().hex[:6].upper()}"
        lang   = (self._last_transcription.detected_language
                  if self._last_transcription else LanguageCode.KANNADA)
        ticket_msgs = {
            LanguageCode.KANNADA: f" ನಿಮ್ಮ ಟಿಕೆಟ್ ಸಂಖ್ಯೆ: {ticket}",
            LanguageCode.HINDI:   f" आपका टिकट नंबर: {ticket}",
            LanguageCode.ENGLISH: f" Your ticket number: {ticket}",
            LanguageCode.MIXED:   f" Nimma ticket: {ticket}",
        }
        base = (ai_response.text if ai_response and ai_response.text
                else "ನಿಮ್ಮ ದೂರು ದಾಖಲಿಸಲಾಗಿದೆ.")
        text  = base + ticket_msgs.get(lang, ticket_msgs[LanguageCode.KANNADA])

        self.conversation_history.append({"role": "assistant", "content": text})
        call_summary_service.append_transcript(self.call_id, "ai", text)

        # Update summary
        entities = ai_response.extracted_entities if ai_response else None
        call_summary_service.update(
            self.call_id,
            ticket_id=ticket,
            grievance_category=str(ai_response.grievance_category) if ai_response else "other",
            grievance_description=entities.issue_description if entities else "",
            location=entities.location if entities else None,
            district=entities.district if entities else None,
            ai_confidence=ai_response.confidence if ai_response else 0.0,
            verification_state=self.verification.state.value if self.verification else "skipped",
            verification_attempts=self.verification.attempt_count if self.verification else 0,
            gis_alerts=(gis.flood_alert_zones + gis.power_outage_zones) if gis else [],
            chronic_issue=(self._caller_profile.chronic_issue is not None
                           if self._caller_profile else False),
            priority_caller=(self._caller_profile.priority_flag
                             if self._caller_profile else False),
        )
        await audit_trail.log_call_end(
            self.call_id, ticket, time.time()-self._start_time, resolved_by_ai=True)

        # Record in predictive governance engine (God-View Heatmap)
        await __import__('asyncio').get_event_loop().run_in_executor(None,
            lambda: predictive_engine.record_call(
                call_id=self.call_id,
                category=str(ai_response.grievance_category) if ai_response else "other",
                location=entities.location if entities else None,
                district=entities.district if entities else None,
                distress_score=acoustic.distress_score if acoustic else 0.0,
            ))

        # Update caller memory
        if ai_response:
            await caller_memory.update_after_call(
                phone=self.caller_phone,
                language=lang.value,
                dialect=(self._last_transcription.detected_dialect.value
                         if self._last_transcription else "unknown"),
                location=entities.location if entities else None,
                district=entities.district if entities else None,
                category=str(ai_response.grievance_category),
                distress_score=acoustic.distress_score if acoustic else 0.0,
            )

        self.stage = "listening"
        await self._save_session()

        acoustic_safe = acoustic or AcousticFeatures(
            pitch_mean=150, pitch_variance=30, speech_rate_wpm=130,
            volume_db=-20, silence_ratio=0.2, tremor_score=0,
            environmental_signals=[], distress_score=0,
            sentiment=SentimentLabel.NEUTRAL)

        return {
            "call_id": self.call_id, "stage": "confirmed",
            "text": text, "ticket_id": ticket, "language": lang.value,
            "auto_confirmed": auto,
            "dashboard_update": self._dash(
                acoustic_safe, self._last_transcription, ai_response, gis, "confirmed"),
            "ai_response": ai_response.model_dump() if ai_response else {},
            "type": "confirmed_response",
            "total_latency_ms": round((time.time()-t0)*1000),
        }

    # ── Immediate escalation ──────────────────────────────────────────

    async def _escalate_immediately(self, ai_response, acoustic, gis, t0) -> Dict[str, Any]:
        self.stage = "escalated"
        self.session.status = CallStatus.ESCALATED
        lang   = (self._last_transcription.detected_language
                  if self._last_transcription else LanguageCode.KANNADA)
        msgs   = {
            LanguageCode.KANNADA: "ತುರ್ತು ಪರಿಸ್ಥಿತಿ! ತಜ್ಞ ಅಧಿಕಾರಿಗೆ ಸಂಪರ್ಕಿಸಲಾಗುತ್ತಿದೆ. ದಯವಿಟ್ಟು ನಿರೀಕ್ಷಿಸಿ.",
            LanguageCode.HINDI:   "आपात स्थिति! विशेषज्ञ से जोड़ रहे हैं।",
            LanguageCode.ENGLISH: "Emergency detected! Connecting to specialist now.",
            LanguageCode.MIXED:   "Emergency! Specialist connect maaduttiddeene. Please wait.",
        }
        await audit_trail.log_escalation(
            self.call_id, EscalationReason.HIGH_DISTRESS.value,
            acoustic.distress_score, ai_response.confidence)
        await self._save_session()
        return {
            "call_id": self.call_id, "stage": self.stage,
            "text": msgs.get(lang, msgs[LanguageCode.KANNADA]),
            "language": lang.value, "should_escalate": True,
            "escalation_reason": EscalationReason.HIGH_DISTRESS.value,
            "ai_response": ai_response.model_dump() if ai_response else {},
            "type": "immediate_escalation",
            "total_latency_ms": round((time.time()-t0)*1000),
        }

    def _dash(self, acoustic, tr, ai_response, gis, stage_label) -> Dict:
        try:
            u = AgentDashboardUpdate(
                call_id=self.call_id, caller_phone=self.caller_phone,
                sentiment=acoustic.sentiment if acoustic else SentimentLabel.NEUTRAL,
                distress_score=acoustic.distress_score if acoustic else 0.0,
                acoustic_features=acoustic,
                current_transcript=tr.raw_text if tr else "",
                extracted_entities=ai_response.extracted_entities if ai_response else None,
                grievance_category=ai_response.grievance_category if ai_response else None,
                gis_context=gis,
                ai_confidence=ai_response.confidence if ai_response else 0.0,
                should_takeover=(self.stage == "escalated"),
                action_plan=ai_response.action_plan if ai_response else None,
                explainability=ai_response.explainability if ai_response else None,
            )
            d = u.model_dump()
            d["call_stage"] = stage_label
            d["verification_state"] = (self.verification.state.value
                                        if self.verification else "not_started")
            d["verification_attempts"] = (self.verification.attempt_count
                                           if self.verification else 0)
            d["repeat_caller"] = (self._caller_profile.call_count > 0
                                   if self._caller_profile else False)
            d["chronic_issue"] = (self._caller_profile.chronic_issue
                                   if self._caller_profile else None)
            return d
        except Exception:
            return {"call_id": self.call_id, "stage": stage_label}

    async def end_call(self, reason="completed") -> Dict[str, Any]:
        import datetime as dt
        duration = time.time() - self._start_time
        self.stage = "ended"
        self.session.status = (CallStatus.RESOLVED if reason == "completed"
                                else CallStatus.DROPPED)
        self.session.ended_at = dt.datetime.utcnow()
        self.session.duration_seconds = duration
        # Finalize summary
        summary = call_summary_service.finalize(self.call_id)
        await self._save_session()

        lang = self.session.language or LanguageCode.KANNADA
        farewells = {
            LanguageCode.KANNADA: "ನಿಮ್ಮ ದೂರು ದಾಖಲಿಸಲಾಗಿದೆ. ಧನ್ಯವಾದಗಳು.",
            LanguageCode.HINDI:   "आपकी शिकायत दर्ज हो गई। धन्यवाद।",
            LanguageCode.ENGLISH: "Grievance registered. Thank you for calling.",
            LanguageCode.MIXED:   "Nimma complaint register aagide. Thanks!",
        }
        result = {
            "call_id": self.call_id,
            "duration_seconds": round(duration),
            "status": self.session.status.value,
            "farewell_text": farewells.get(lang, farewells[LanguageCode.KANNADA]),
        }
        if summary:
            result["summary_readable"] = summary.to_readable()
        return result

    async def _save_session(self):
        try:
            await redis_client.setex(
                f"svani:session:{self.call_id}", 3600,
                self.session.model_dump_json())
        except Exception:
            pass


# ── Registry ─────────────────────────────────────────────────────────────
_active: Dict[str, SVANIOrchestrator] = {}

def get_orchestrator(call_id: str) -> Optional[SVANIOrchestrator]:
    return _active.get(call_id)

def create_orchestrator(caller_phone: str) -> SVANIOrchestrator:
    call_id = str(uuid.uuid4())
    o = SVANIOrchestrator(call_id=call_id, caller_phone=caller_phone)
    _active[call_id] = o
    return o

def remove_orchestrator(call_id: str):
    _active.pop(call_id, None)
