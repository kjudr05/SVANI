"""
SVANI — Understanding Verification Engine (v2)
===============================================
THE CORE DIFFERENTIATOR per the official 1092 problem statement.

"Correct understanding is more important than speed."

The Verification Loop — 3 states as required by the problem:
  1. Citizen speaks → ASR + NLU → extract issue
  2. AI RESTATES understanding in citizen's own language/dialect
  3. AI explicitly asks: "Did I understand correctly?"
  4a. CONFIRMED    → proceed, log validated signal
  4b. PARTIAL      → citizen says "sort of / almost" → ask clarifying question
  4c. INCORRECT    → citizen says no → re-extract (max 2 rounds)
  4d. 2× failure   → graceful human handover with full context packet

Every outcome is a learning signal stored for continuous improvement.
This directly maps to problem statement requirement:
  "Capture whether interpretation was: correct / partially correct / incorrect"
"""
from __future__ import annotations
import re
from datetime import datetime
from enum import Enum
from typing import Optional, List, Dict, Any
import structlog

logger = structlog.get_logger()

MAX_VERIFICATION_ATTEMPTS = 2  # After this → human handover


class VerificationState(str, Enum):
    PENDING   = "pending"    # Awaiting citizen response
    CONFIRMED = "confirmed"  # Citizen said yes — full match
    PARTIAL   = "partial"    # Citizen said "sort of" — need clarification
    CORRECTED = "corrected"  # Citizen said no — re-extracting
    FAILED    = "failed"     # Repeated failures → escalate to human
    SKIPPED   = "skipped"    # High confidence → auto-confirm (shown to agent)


# ── Multilingual signal sets ────────────────────────────────────────────────

YES_SIGNALS = {
    # Standard Kannada
    "ಹೌದು", "ಹೌದ್", "ಸರಿ", "ಸರಿಯಾಗಿದೆ", "ಆಯ್ತು", "ಹ್ಞಾ", "ಹ್ಞು",
    "ಅದೇ", "ಅದೇ ಸರಿ", "ಹೌದ ಹೌದ", "ಸರಿಯಾಗಿ ತಿಳಿದಿದ್ದೀರಿ",
    # North Karnataka / Dharwad
    "ಹೌದ್ರಿ", "ಹೌದ್ರೀ", "ಅದs", "ಸರಿs", "ಆಯ್ತ್ ಮಾರ್ರೆ",
    # Coastal / Tulu-inflected
    "ಆವು", "ಹಾಂ ಮಾರ್ರೆ", "ಸರಿ ಮಾರ್ರೆ",
    # Mysuru
    "ಹೌದು ಮಹಾಶಯ",
    # Hindi
    "हाँ", "हां", "सही", "बिल्कुल", "ठीक है", "हाँ जी",
    "सही है", "हाँ सही", "बिलकुल सही",
    # English
    "yes", "correct", "right", "that's right", "exactly", "confirmed",
    "yes that's it", "that's correct", "yeah", "yep", "affirmative",
    # Kannanglish / code-mixed
    "yes maadi", "sari", "haan", "ha", "ok", "okay",
}

PARTIAL_SIGNALS = {
    # Kannada
    "ಸ್ವಲ್ಪ", "ಬಹುತೇಕ", "ತಕ್ಕಮಟ್ಟಿಗೆ", "ಅರ್ಧ ಸರಿ",
    "ಸ್ವಲ್ಪ ತಪ್ಪು", "ಸ್ವಲ್ಪ ಬೇರೆ", "ಅಷ್ಟೇ ಅಲ್ಲ",
    # Hindi
    "कुछ हद तक", "लगभग", "थोड़ा", "ज़्यादातर", "कुछ सही",
    "थोड़ा अलग", "बस वही नहीं",
    # English
    "sort of", "kind of", "almost", "partially", "not quite right",
    "close but", "mostly", "not entirely", "somewhat", "partly",
    "that's part of it", "not completely", "nearly",
    # Kannanglish
    "swalpа different", "almost maadi", "partly sari",
}

NO_SIGNALS = {
    # Kannada
    "ಇಲ್ಲ", "ಅಲ್ಲ", "ಸರಿ ಇಲ್ಲ", "ತಪ್ಪು", "ಅಂತಲ್ಲ", "ಹಾಗಲ್ಲ",
    "ಬೇರೆ", "ಅಲ್ಲ ಮಾರ್ರೆ",
    # Hindi
    "नहीं", "नही", "गलत", "सही नहीं", "ऐसा नहीं",
    # English
    "no", "wrong", "incorrect", "not right", "that's wrong", "that's not right",
    "no that's wrong", "not correct", "not quite", "no that's not it",
    "nope", "nah", "not really", "that is wrong", "that is incorrect",
    "you're wrong", "that's incorrect",
    # Code-mixed
    "no maadi", "illa", "thappa",
}

# Clarifying questions per category for PARTIAL state
PARTIAL_CLARIFICATIONS = {
    "kn": {
        "location": "ನೀವು ಹೇಳಿದ ಸ್ಥಳ ಸರಿಯಾಗಿದೆಯೇ? ಸರಿಯಾದ ಸ್ಥಳ ತಿಳಿಸಿ.",
        "category": "ಸಮಸ್ಯೆಯ ವಿಧ ಬೇರೆ ಇದೆಯೇ? ದಯವಿಟ್ಟು ಸ್ಪಷ್ಟಪಡಿಸಿ.",
        "default":  "ಯಾವ ಭಾಗ ತಪ್ಪಾಗಿದೆ? ದಯವಿಟ್ಟು ತಿದ್ದಿ ಹೇಳಿ.",
    },
    "hi": {
        "location": "क्या बताया गया स्थान सही है? कृपया सही स्थान बताएं।",
        "category": "क्या समस्या का प्रकार अलग है? कृपया स्पष्ट करें।",
        "default":  "कौन सा हिस्सा गलत है? कृपया सुधार कर बताएं।",
    },
    "en": {
        "location": "Is the location I mentioned correct? Please tell me the right location.",
        "category": "Is the type of issue different? Please clarify.",
        "default":  "Which part is incorrect? Please correct me.",
    },
    "mixed": {
        "default": "Yavudu thappu ide? Correct maadi heli.",
    },
}


class VerificationEngine:
    """
    Manages the 3-state verification loop for a single call session.
    States: CONFIRMED / PARTIAL / CORRECTED (→ FAILED after max attempts)
    """

    def __init__(self, call_id: str, language: str, dialect: str):
        self.call_id = call_id
        self.language = language
        self.dialect = dialect
        self.attempt_count = 0
        self.state = VerificationState.PENDING
        self.learning_signals: List[Dict[str, Any]] = []
        self.current_understanding: Optional[Dict] = None
        self.partial_clarification_pending: bool = False

    @staticmethod
    def _signal_matches(text: str, signals: set) -> bool:
        """
        Word-boundary aware signal matching.
        Short tokens (≤3 chars) require full-word match to prevent
        false positives (e.g. 'ha' inside 'that', 'ok' inside 'broke').
        NO signals checked BEFORE YES to handle negation phrases
        like 'not correct' (contains 'correct' which is a YES signal).
        """
        text_l = text.lower()
        for sig in signals:
            sig_l = sig.lower()
            if len(sig_l) <= 3:
                if re.search(
                    r'(?<![\w\u0C80-\u0CFF])' + re.escape(sig_l) + r'(?![\w\u0C80-\u0CFF])',
                    text_l
                ):
                    return True
            else:
                if sig_l in text_l:
                    return True
        return False

    def process_citizen_response(self, response_text: str) -> VerificationState:
        """
        Parse citizen's spoken response to the confirmation question.
        Returns one of: CONFIRMED / PARTIAL / CORRECTED / FAILED

        Order: NO → PARTIAL → YES (prevents negation phrases
        from matching YES sub-strings like 'correct' in 'not correct')
        """
        text = response_text.lower().strip()
        self.attempt_count += 1

        # 1. Check NO first (negation takes priority)
        if self._signal_matches(text, NO_SIGNALS):
            if self.attempt_count >= MAX_VERIFICATION_ATTEMPTS:
                self.state = VerificationState.FAILED
                self._log("failed_escalate", response_text, "incorrect")
                logger.info("Verification FAILED → escalating", call_id=self.call_id)
                return VerificationState.FAILED
            self.state = VerificationState.CORRECTED
            self._log("correction_needed", response_text, "incorrect")
            return VerificationState.CORRECTED

        # 2. Check PARTIAL — citizen says "sort of / almost"
        if self._signal_matches(text, PARTIAL_SIGNALS):
            self.state = VerificationState.PARTIAL
            self.partial_clarification_pending = True
            self._log("partial_match", response_text, "partial")
            logger.info("Verification PARTIAL → asking clarification", call_id=self.call_id)
            return VerificationState.PARTIAL

        # 3. Check YES
        if self._signal_matches(text, YES_SIGNALS):
            self.state = VerificationState.CONFIRMED
            self._log("confirmed", response_text, "correct")
            logger.info("Verification CONFIRMED", call_id=self.call_id)
            return VerificationState.CONFIRMED

        # 4. Ambiguous → treat as needing correction
        if self.attempt_count >= MAX_VERIFICATION_ATTEMPTS:
            self.state = VerificationState.FAILED
            return VerificationState.FAILED
        self.state = VerificationState.CORRECTED
        return VerificationState.CORRECTED

    def get_partial_clarification(self, aspect: str = "default") -> str:
        """Return a targeted clarifying question for PARTIAL state."""
        lang = str(self.language) if hasattr(self.language, 'value') else self.language
        lang_key = lang if lang in PARTIAL_CLARIFICATIONS else "en"
        clars = PARTIAL_CLARIFICATIONS[lang_key]
        return clars.get(aspect, clars["default"])

    # Returns (restatement_text, confirm_q) — confirm_q is the confirmation question
    def build_restatement(
        self, category, entities, language, dialect
    ):
        """
        Build restatement text + confirmation question in citizen's language/dialect.
        Returns: (restatement_text, confirmation_question)
        """
        self.current_understanding = {
            "category": category, "entities": entities,
            "language": language, "dialect": dialect,
        }
        loc = (getattr(entities, 'location', None) or
               getattr(entities, 'landmark', None) or
               getattr(entities, 'district', None) or "ನಿಮ್ಮ ಪ್ರದೇಶ")
        issue = (getattr(entities, 'issue_description', None) or
                 str(category).replace("_", " ").title())

        lang_val = language.value if hasattr(language, 'value') else str(language)
        dialect_val = dialect.value if hasattr(dialect, 'value') else str(dialect)

        if lang_val == "kn":
            return self._restate_kannada(category, loc, issue, dialect_val)
        elif lang_val == "hi":
            return self._restate_hindi(category, loc, issue)
        elif lang_val == "mixed":
            return self._restate_mixed(category, loc, issue)
        else:
            return self._restate_english(category, loc, issue)

    def _restate_kannada(self, cat, loc, issue, dialect):
        CATEGORY_KN = {
            "flood": "ಪ್ರವಾಹ / ನೀರು ತುಂಬಿದೆ", "fire": "ಬೆಂಕಿ ಅಪಘಾತ",
            "road_damage": "ರಸ್ತೆ ಹಾನಿ / ಗುಂಡಿ", "power_outage": "ವಿದ್ಯುತ್ ಕಡಿತ",
            "water_supply": "ನೀರಿನ ಸಮಸ್ಯೆ", "medical_emergency": "ವೈದ್ಯಕೀಯ ತುರ್ತು",
            "building_collapse": "ಕಟ್ಟಡ ಕುಸಿತ", "tree_fall": "ಮರ ಬಿದ್ದಿದೆ",
            "missing_person": "ಕಾಣೆಯಾದ ವ್ಯಕ್ತಿ", "law_order": "ಕಾನೂನು ಸುವ್ಯವಸ್ಥೆ",
            "other": "ಸಮಸ್ಯೆ",
        }
        cat_val = cat.value if hasattr(cat, 'value') else str(cat)
        cat_kn = CATEGORY_KN.get(cat_val, "ಸಮಸ್ಯೆ")
        if dialect == "north_karnataka":
            restate = f"ನಾನು ಅರ್ಥ ಮಾಡ್ಕೊಂಡ ಪ್ರಕಾರ: {loc}ದಲ್ಲಿ {cat_kn} ಆಗ್ಯಾದ. {issue}"
            confirm = "ಇದು ಸರಿ ಐತ್ರಿ? ಹೌದು, ಸ್ವಲ್ಪ ತಪ್ಪು, ಅಥವಾ ಇಲ್ಲ ಎಂದು ತಿಳ್ಸ್ರಿ."
        elif dialect == "coastal":
            restate = f"ನಾನು ಅರ್ಥ ಮಾಡ್ಕಂಡದ್ದು: {loc}ದಲ್ಲಿ {cat_kn} ಉಂಟು. {issue}"
            confirm = "ಇದು ಸರಿ ಇಲ್ಲೆನಾ? ಹೌದು, ಬಹುತೇಕ ಸರಿ, ಅಥವಾ ಇಲ್ಲ ಹೇಳಿ."
        else:
            restate = f"ನಾನು ಅರ್ಥ ಮಾಡಿಕೊಂಡಿದ್ದೇನೆ: {loc}ದಲ್ಲಿ {cat_kn} ಆಗಿದೆ. {issue}."
            confirm = "ನಾನು ಸರಿಯಾಗಿ ಅರ್ಥ ಮಾಡಿಕೊಂಡಿದ್ದೇನಾ? 'ಹೌದು', 'ಸ್ವಲ್ಪ ತಪ್ಪು', ಅಥವಾ 'ಇಲ್ಲ' ಎಂದು ತಿಳಿಸಿ."
        confirm_q = confirm  # explicit alias for audit
        return restate, confirm_q

    def _restate_hindi(self, cat, loc, issue):
        CATEGORY_HI = {
            "flood": "बाढ़ / पानी भरना", "fire": "आग लगना",
            "road_damage": "सड़क क्षति / गड्ढा", "power_outage": "बिजली कटौती",
            "water_supply": "पानी की समस्या", "medical_emergency": "चिकित्सा आपातकाल",
            "building_collapse": "इमारत गिरना", "other": "समस्या",
        }
        cat_val = cat.value if hasattr(cat, 'value') else str(cat)
        cat_hi = CATEGORY_HI.get(cat_val, "समस्या")
        restate = f"मैंने समझा: {loc} में {cat_hi} की समस्या है। {issue}"
        confirm = "क्या मैंने सही समझा? 'हाँ', 'कुछ हद तक', या 'नहीं' बताएं।"
        confirm_q = confirm  # explicit alias for audit
        return restate, confirm_q

    def _restate_mixed(self, cat, loc, issue):
        CATEGORY_MIX = {
            "flood": "flood / ನೀರು ತುಂಬಿದೆ", "fire": "fire / ಬೆಂಕಿ",
            "road_damage": "road damage / ರಸ್ತೆ ಹಾಳಾಗಿದೆ",
            "power_outage": "power cut / ಕರೆಂಟ್ ಇಲ್ಲ",
            "water_supply": "water problem / ನೀರಿಲ್ಲ", "other": "problem / ಸಮಸ್ಯೆ",
        }
        cat_val = cat.value if hasattr(cat, 'value') else str(cat)
        cat_mix = CATEGORY_MIX.get(cat_val, "problem")
        restate = f"I understood: {loc}alli {cat_mix} ide. {issue}"
        confirm = "Nanu sari artha maadkoNdena? 'Yes', 'almost', or 'No' heli."
        confirm_q = confirm  # explicit alias for audit
        return restate, confirm_q

    def _restate_english(self, cat, loc, issue):
        cat_val = cat.value if hasattr(cat, 'value') else str(cat)
        cat_en = cat_val.replace("_", " ").title()
        restate = f"I understood: There is a {cat_en} issue at {loc}. {issue}"
        confirm = "Did I understand correctly? Please say 'yes', 'sort of', or 'no'."
        confirm_q = confirm  # explicit alias for audit
        return restate, confirm_q

    def auto_confirm_high_confidence(self, confidence: float) -> bool:
        if confidence >= 0.92:
            self.state = VerificationState.SKIPPED
            self._log("auto_confirmed_high_conf", "", "correct")
            return True
        return False

    def get_correction_prompt(self) -> str:
        lang = str(self.language.value if hasattr(self.language, 'value') else self.language)
        prompts = {
            "kn": "ಕ್ಷಮಿಸಿ, ನಾನು ತಪ್ಪಾಗಿ ಅರ್ಥ ಮಾಡಿಕೊಂಡಿದ್ದೇನೆ. ದಯವಿಟ್ಟು ನಿಮ್ಮ ಸಮಸ್ಯೆ ಮತ್ತೊಮ್ಮೆ ವಿವರಿಸಿ.",
            "hi": "क्षमा करें, मुझसे गलती हुई। कृपया अपनी समस्या फिर से बताएं।",
            "en": "I apologise for the misunderstanding. Could you please describe your issue again?",
            "mixed": "Sorry, nanu thappu artha maadkoNdenu. Dayavittu nimma problem ondha sari heli.",
        }
        return prompts.get(lang, prompts["kn"])

    def get_escalation_message(self) -> str:
        lang = str(self.language.value if hasattr(self.language, 'value') else self.language)
        messages = {
            "kn": ("ನಿಮ್ಮ ಕ್ಷಮೆ ಕೋರುತ್ತೇನೆ. ನಿಮ್ಮನ್ನು ಸಹಾಯ ಮಾಡಲು "
                   "ಒಬ್ಬ ತಜ್ಞ ಅಧಿಕಾರಿಯನ್ನು ಸಂಪರ್ಕಿಸುತ್ತಿದ್ದೇನೆ. ದಯವಿಟ್ಟು ಒಂದು ಕ್ಷಣ ನಿರೀಕ್ಷಿಸಿ."),
            "hi": "क्षमा करें, मैं एक विशेषज्ञ अधिकारी से जोड़ रहा हूँ। कृपया एक क्षण प्रतीक्षा करें।",
            "en": "I apologise. Connecting you to a specialist officer now. Please hold.",
            "mixed": "Sorry for the trouble. Specialist officer connect maaduttiddeene. Please wait.",
        }
        return messages.get(lang, messages["kn"])

    def get_confirmed_summary_for_agent(self) -> Dict[str, Any]:
        return {
            "call_id": self.call_id,
            "verification_state": self.state.value,
            "attempts_needed": self.attempt_count,
            "understanding": self.current_understanding,
            "learning_signals": self.learning_signals,
            "verified_at": datetime.utcnow().isoformat(),
        }

    def _log(self, signal_type: str, citizen_response: str, outcome: str):
        self.learning_signals.append({
            "signal_type": signal_type,
            "citizen_response": citizen_response,
            "outcome": outcome,
            "was_correct": outcome == "correct",
            "attempt": self.attempt_count,
            "category": str(self.current_understanding.get("category", "")) if self.current_understanding else "",
            "language": str(self.language.value if hasattr(self.language, 'value') else self.language),
            "dialect": str(self.dialect.value if hasattr(self.dialect, 'value') else self.dialect),
            "timestamp": datetime.utcnow().isoformat(),
        })
