import re
from typing import Optional, Dict, Any

class RedFlagGuard:
    """
    Deterministic <5ms emergency scanner.
    Scans English & Tinglish emergency terms.
    Triggering halts questioning, freezes questions_asked, and returns an Emergency Alert.
    """
    RED_FLAG_PATTERNS = [
        r'(?i)\b(heavy\s+bleeding|rakthasravam|raktham\s+paduthondi|ekkuva\s+raktham)\b',
        r'(?i)\b(severe\s+one-sided\s+pain|thೀವ್ರ\s+noppi|okavaipu\s+noppi)\b',
        r'(?i)\b(fainting|spruha\s+tappadam|padipovadam|unconscious)\b',
        r'(?i)\b(extreme\s+fever|chali\s+jwaram|high\s+fever\s+shivering)\b',
        r'(?i)\b(sudden\s+collapse|chest\s+pain|gunde\s+noppi|breathlessness)\b'
    ]

    @classmethod
    def check_red_flags(cls, text: str) -> Optional[Dict[str, Any]]:
        for pattern in cls.RED_FLAG_PATTERNS:
            if re.search(pattern, text):
                return {
                    "is_emergency": True,
                    "alert_type": "URGENT_HOSPITAL_REFERRAL",
                    "title": "🚨 URGENT: Immediate Medical Emergency",
                    "message": "The symptoms reported indicate a potential emergency requiring immediate in-person medical evaluation. Please direct the patient to the nearest emergency care facility immediately.",
                    "action_required": "PROCEED_TO_EMERGENCY_FACILITY"
                }
        return None
