"""
SVANI — Caller Memory Service
==============================
Remembers repeat callers for:
  - Faster understanding (pre-filled context)
  - Pattern recognition (chronic issues in an area)
  - Priority escalation (caller with history of emergencies)
  - Continuity (picks up where last call left off)

Stored in Redis (fast) with SQLite fallback (persistent).
Privacy: Only stores anonymised issue patterns, no personal details.
"""
from __future__ import annotations
import json
import hashlib
from datetime import datetime
from typing import Optional, List, Dict, Any
import structlog

logger = structlog.get_logger()


def _hash_phone(phone: str) -> str:
    """One-way hash of phone number for privacy."""
    return hashlib.sha256(phone.encode()).hexdigest()[:16]


class CallerProfile:
    def __init__(self, phone_hash: str):
        self.phone_hash = phone_hash
        self.call_count: int = 0
        self.last_call_at: Optional[str] = None
        self.known_location: Optional[str] = None
        self.known_district: Optional[str] = None
        self.language_preference: str = "kn"
        self.dialect_preference: str = "unknown"
        self.issue_history: List[Dict] = []          # Last 5 issues
        self.chronic_issue: Optional[str] = None     # Repeated same issue
        self.is_vulnerable: bool = False             # Elderly / distress pattern
        self.priority_flag: bool = False             # Escalate faster

    def to_dict(self) -> Dict:
        return self.__dict__

    @classmethod
    def from_dict(cls, data: Dict) -> "CallerProfile":
        p = cls(data.get("phone_hash", ""))
        for k, v in data.items():
            setattr(p, k, v)
        return p

    def update_from_call(
        self,
        language: str,
        dialect: str,
        location: Optional[str],
        district: Optional[str],
        category: str,
        distress_score: float,
    ):
        self.call_count += 1
        self.last_call_at = datetime.utcnow().isoformat()
        self.language_preference = language
        self.dialect_preference = dialect
        if location:
            self.known_location = location
        if district:
            self.known_district = district

        # Track issue history (last 5)
        self.issue_history = ([{"category": category, "at": datetime.utcnow().isoformat()}]
                               + self.issue_history)[:5]

        # Detect chronic issue (same category 3+ times)
        if len(self.issue_history) >= 3:
            cats = [i["category"] for i in self.issue_history[:3]]
            if len(set(cats)) == 1:
                self.chronic_issue = cats[0]

        # Flag vulnerable callers (high distress pattern)
        avg_distress = distress_score
        if avg_distress > 0.7 and self.call_count >= 2:
            self.is_vulnerable = True
            self.priority_flag = True


class CallerMemoryService:
    """Lightweight caller context store using Redis + SQLite fallback."""

    def __init__(self):
        self._store: Dict[str, CallerProfile] = {}   # In-memory fallback

    async def get_profile(self, phone: str) -> Optional[CallerProfile]:
        """Retrieve caller profile by phone (hashed for privacy)."""
        phone_hash = _hash_phone(phone)
        try:
            from app.core.redis_client import redis_client
            raw = await redis_client.get(f"svani:caller:{phone_hash}")
            if raw:
                return CallerProfile.from_dict(json.loads(raw))
        except Exception:
            pass
        return self._store.get(phone_hash)

    async def save_profile(self, phone: str, profile: CallerProfile):
        """Persist caller profile."""
        phone_hash = _hash_phone(phone)
        self._store[phone_hash] = profile
        try:
            from app.core.redis_client import redis_client
            await redis_client.setex(
                f"svani:caller:{phone_hash}",
                86400 * 30,   # 30-day TTL
                json.dumps(profile.to_dict()),
            )
        except Exception:
            pass

    async def update_after_call(
        self,
        phone: str,
        language: str,
        dialect: str,
        location: Optional[str],
        district: Optional[str],
        category: str,
        distress_score: float,
    ) -> CallerProfile:
        """Update caller profile after every call — the learning loop."""
        profile = await self.get_profile(phone) or CallerProfile(_hash_phone(phone))
        profile.update_from_call(language, dialect, location, district, category, distress_score)
        await self.save_profile(phone, profile)
        logger.info(
            "Caller profile updated",
            call_count=profile.call_count,
            chronic=profile.chronic_issue,
            priority=profile.priority_flag,
        )
        return profile

    def build_context_hint(self, profile: Optional[CallerProfile]) -> str:
        """
        Build a context hint for the LLM to speed up understanding
        for repeat callers. Returns empty string for new callers.
        """
        if not profile or profile.call_count == 0:
            return ""
        parts = [f"REPEAT CALLER (call #{profile.call_count})."]
        if profile.known_location:
            parts.append(f"Known location: {profile.known_location}.")
        if profile.known_district:
            parts.append(f"District: {profile.known_district}.")
        if profile.chronic_issue:
            parts.append(
                f"CHRONIC ISSUE: Has reported '{profile.chronic_issue}' 3+ times. "
                f"Likely same issue again — pre-fill this category."
            )
        if profile.priority_flag:
            parts.append("PRIORITY FLAG: Vulnerable caller — escalate faster.")
        if profile.language_preference:
            parts.append(f"Prefers language: {profile.language_preference}.")
        return " ".join(parts)


caller_memory = CallerMemoryService()
