"""
SVANI — Auto Call Summary Generator
=====================================
Generates structured, human-readable summaries after every call.
Used by:
  - Government audit trail (IAS officer accountability)
  - Agent handover notes
  - Searchable records (secondary requirement)
  - District-level reporting dashboards
"""
from __future__ import annotations
from datetime import datetime
from typing import Optional, Dict, Any, List
import structlog

logger = structlog.get_logger()


class CallSummary:
    """Structured summary of a completed call."""

    def __init__(self, call_id: str, caller_phone: str):
        self.call_id = call_id
        self.caller_phone = caller_phone
        self.started_at: str = datetime.utcnow().isoformat()
        self.ended_at: Optional[str] = None
        self.duration_seconds: float = 0
        self.language: str = "kn"
        self.dialect: str = "unknown"
        self.grievance_category: str = "other"
        self.grievance_description: str = ""
        self.location: Optional[str] = None
        self.district: Optional[str] = None
        self.ticket_id: Optional[str] = None
        self.distress_peak: float = 0.0
        self.sentiment_arc: List[str] = []
        self.verification_state: str = "not_started"
        self.verification_attempts: int = 0
        self.was_escalated: bool = False
        self.escalation_reason: Optional[str] = None
        self.agent_id: Optional[str] = None
        self.environmental_signals: List[str] = []
        self.action_taken: Optional[str] = None
        self.ai_confidence: float = 0.0
        self.transcript_lines: List[Dict] = []
        self.learning_signals: List[Dict] = []
        self.gis_alerts: List[str] = []
        self.chronic_issue: bool = False
        self.priority_caller: bool = False

    def to_readable(self) -> str:
        """
        Generate plain-language summary for agents and officers.
        Designed for government audit trail readability.
        """
        lines = [
            f"{'='*55}",
            f"SVANI CALL SUMMARY — {self.ticket_id or self.call_id}",
            f"{'='*55}",
            f"Date/Time : {self.started_at[:19].replace('T', ' ')} UTC",
            f"Duration  : {int(self.duration_seconds)}s",
            f"Caller    : {self._mask_phone(self.caller_phone)}",
            f"Language  : {self.language.upper()} / {self.dialect.replace('_', ' ').title()}",
            f"",
            f"--- GRIEVANCE ---",
            f"Category  : {self.grievance_category.replace('_', ' ').upper()}",
            f"Location  : {self.location or 'Not specified'}",
            f"District  : {self.district or 'Not specified'}",
            f"Issue     : {self.grievance_description or 'See transcript'}",
            f"",
            f"--- AI ANALYSIS ---",
            f"Confidence       : {int(self.ai_confidence * 100)}%",
            f"Distress Peak    : {int(self.distress_peak * 100)}%",
            f"Sentiment Arc    : {' → '.join(self.sentiment_arc) if self.sentiment_arc else 'N/A'}",
            f"Env. Signals     : {', '.join(self.environmental_signals) or 'None'}",
            f"Verification     : {self.verification_state.upper()} ({self.verification_attempts} attempt/s)",
        ]
        if self.gis_alerts:
            lines.append(f"GIS Alerts       : {'; '.join(self.gis_alerts)}")
        if self.chronic_issue:
            lines.append(f"⚠️  CHRONIC ISSUE : Caller has reported this issue 3+ times")
        if self.priority_caller:
            lines.append(f"🔴 PRIORITY       : Vulnerable caller — expedite response")
        lines += [
            f"",
            f"--- RESOLUTION ---",
            f"Escalated : {'YES — ' + (self.escalation_reason or '') if self.was_escalated else 'NO (AI resolved)'}",
            f"Agent     : {self.agent_id or 'N/A'}",
            f"Action    : {self.action_taken or 'Pending'}",
            f"Ticket ID : {self.ticket_id or 'Not assigned'}",
            f"{'='*55}",
        ]
        return "\n".join(lines)

    def to_dict(self) -> Dict[str, Any]:
        return self.__dict__

    @staticmethod
    def _mask_phone(phone: str) -> str:
        if len(phone) >= 6:
            return phone[:3] + "****" + phone[-3:]
        return "***"


class CallSummaryService:
    """Manages call summary generation and storage."""

    def __init__(self):
        self._summaries: Dict[str, CallSummary] = {}

    def create(self, call_id: str, caller_phone: str) -> CallSummary:
        summary = CallSummary(call_id, caller_phone)
        self._summaries[call_id] = summary
        return summary

    def get(self, call_id: str) -> Optional[CallSummary]:
        return self._summaries.get(call_id)

    def update(self, call_id: str, **kwargs):
        """Update fields on a summary mid-call."""
        summary = self._summaries.get(call_id)
        if summary:
            for k, v in kwargs.items():
                if hasattr(summary, k):
                    setattr(summary, k, v)

    def append_transcript(self, call_id: str, role: str, text: str, sentiment: str = "neutral"):
        summary = self._summaries.get(call_id)
        if summary:
            summary.transcript_lines.append({
                "role": role, "text": text,
                "sentiment": sentiment,
                "at": datetime.utcnow().isoformat(),
            })

    def append_sentiment(self, call_id: str, sentiment: str):
        summary = self._summaries.get(call_id)
        if summary:
            # Keep arc compact — only record changes
            if not summary.sentiment_arc or summary.sentiment_arc[-1] != sentiment:
                summary.sentiment_arc.append(sentiment)

    def finalize(self, call_id: str) -> Optional[CallSummary]:
        """Finalize the summary and persist it."""
        summary = self._summaries.get(call_id)
        if not summary:
            return None
        summary.ended_at = datetime.utcnow().isoformat()
        readable = summary.to_readable()
        logger.info("Call summary generated", call_id=call_id, ticket=summary.ticket_id)
        return summary

    def get_all(self) -> List[Dict]:
        return [s.to_dict() for s in self._summaries.values()]

    def get_district_report(self, district: str) -> Dict[str, Any]:
        """Aggregate stats for a district — for government dashboards."""
        district_calls = [
            s for s in self._summaries.values()
            if s.district and district.lower() in s.district.lower()
        ]
        if not district_calls:
            return {"district": district, "total": 0}

        from collections import Counter
        cats = Counter(s.grievance_category for s in district_calls)
        escalated = sum(1 for s in district_calls if s.was_escalated)
        avg_distress = sum(s.distress_peak for s in district_calls) / len(district_calls)

        return {
            "district": district,
            "total_calls": len(district_calls),
            "top_issues": cats.most_common(3),
            "escalation_rate": round(escalated / len(district_calls), 2),
            "avg_distress": round(avg_distress, 2),
            "chronic_issues": sum(1 for s in district_calls if s.chronic_issue),
        }


call_summary_service = CallSummaryService()
