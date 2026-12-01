import re
from typing import Dict, Any, Tuple

class OutputAuditGate:
    """
    Zero-Trust regex gate blocking prescription drift.
    Ensures field talk-tracks never prescribe medications or alter dosages.
    Enforces mandatory educational disclaimer.
    """
    FORBIDDEN_PRESCRIPTIVE_PATTERNS = [
        r'(?i)\b(take\s+(?:tablet|capsule|pill|syrup|medicine))\b',
        r'(?i)\b(\d+\s*mg|\d+\s*ml|\d+\s*tablets?)\b',
        r'(?i)\b(dosage|dose|twice\s+daily|thrice\s+daily|morning\s+and\s+night)\b',
        r'(?i)\b(i\s+prescribe|i\s+recommend\s+taking|start\s+taking)\b'
    ]

    MANDATORY_DISCLAIMER = "Notice: Doctor consultation required before diagnostic testing or medication."

    @classmethod
    def audit_talk_track(cls, talk_track: str) -> Tuple[bool, str, Dict[str, Any]]:
        for pattern in cls.FORBIDDEN_PRESCRIPTIVE_PATTERNS:
            match = re.search(pattern, talk_track)
            if match:
                return False, "", {
                    "audit_passed": False,
                    "violation": f"Prescriptive medical language detected: '{match.group(0)}'",
                    "remediation": "Field advisors are prohibited from prescribing or recommending dosages."
                }

        # Ensure educational disclaimer is present
        sanitized_track = talk_track.strip()
        if cls.MANDATORY_DISCLAIMER.lower() not in sanitized_track.lower():
            sanitized_track += f"\n\n{cls.MANDATORY_DISCLAIMER}"

        return True, sanitized_track, {"audit_passed": True}
