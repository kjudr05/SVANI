"""
SVANI — Learning Store
======================
Captures every confirmed/corrected verification as a learning signal.
Addresses the "Learning from Feedback" requirement directly.

Signals are stored in SQLite (dev) and can be exported to
fine-tune the ASR/NLU models or improve dialect mapping.
"""
from __future__ import annotations
import json, uuid
from datetime import datetime
from typing import List, Dict, Any
import structlog
import aiosqlite

logger = structlog.get_logger()
DB_PATH = "svani_learning.db"


class LearningStore:
    """Append-only store of verification outcomes for model improvement."""

    def __init__(self):
        self._ready = False

    async def init(self):
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute("""
                CREATE TABLE IF NOT EXISTS learning_signals (
                    id TEXT PRIMARY KEY,
                    signal_type TEXT,
                    citizen_response TEXT,
                    was_correct INTEGER,
                    attempt INTEGER,
                    category TEXT,
                    language TEXT,
                    dialect TEXT,
                    call_id TEXT,
                    created_at TEXT
                )
            """)
            await db.execute("""
                CREATE TABLE IF NOT EXISTS correction_pairs (
                    id TEXT PRIMARY KEY,
                    call_id TEXT,
                    original_category TEXT,
                    corrected_category TEXT,
                    original_transcript TEXT,
                    corrected_transcript TEXT,
                    language TEXT,
                    dialect TEXT,
                    created_at TEXT
                )
            """)
            await db.commit()
        self._ready = True
        logger.info("LearningStore initialised", db=DB_PATH)

    async def save_signal(self, signals: List[Dict[str, Any]]):
        """Persist verification signals for later model training."""
        if not self._ready:
            return
        try:
            async with aiosqlite.connect(DB_PATH) as db:
                for s in signals:
                    await db.execute(
                        """INSERT OR IGNORE INTO learning_signals
                           (id, signal_type, citizen_response, was_correct,
                            attempt, category, language, dialect, call_id, created_at)
                           VALUES (?,?,?,?,?,?,?,?,?,?)""",
                        (
                            str(uuid.uuid4()),
                            s.get("signal_type"),
                            s.get("citizen_response", ""),
                            1 if s.get("was_correct") else 0,
                            s.get("attempt", 0),
                            str(s.get("category", "")),
                            s.get("language", "kn"),
                            s.get("dialect", "unknown"),
                            s.get("call_id", ""),
                            s.get("timestamp", datetime.utcnow().isoformat()),
                        )
                    )
                await db.commit()
        except Exception as e:
            logger.warning("LearningStore save failed", error=str(e))

    async def get_stats(self) -> Dict[str, Any]:
        if not self._ready:
            return {}
        try:
            async with aiosqlite.connect(DB_PATH) as db:
                async with db.execute("SELECT COUNT(*) FROM learning_signals") as cur:
                    total = (await cur.fetchone())[0]
                async with db.execute(
                    "SELECT COUNT(*) FROM learning_signals WHERE was_correct=1"
                ) as cur:
                    correct = (await cur.fetchone())[0]
                async with db.execute(
                    "SELECT language, COUNT(*) as c FROM learning_signals GROUP BY language"
                ) as cur:
                    by_lang = {row[0]: row[1] for row in await cur.fetchall()}
            return {
                "total_signals": total,
                "confirmed_signals": correct,
                "correction_signals": total - correct,
                "accuracy_rate": round(correct / total, 3) if total else 0,
                "by_language": by_lang,
            }
        except Exception as e:
            logger.warning("LearningStore stats failed", error=str(e))
            return {}


learning_store = LearningStore()
