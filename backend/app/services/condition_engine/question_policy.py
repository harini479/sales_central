from typing import Dict, Any, Optional

class QuestionPolicy:
    """
    Pure Python deterministic question policy.
    Hard cap <= 7 questions.
    Terminates if required clinical slots are filled, questions_asked == 7, or consecutive_unknowns >= 2.
    """
    REQUIRED_SLOTS_ORDER = [
        ("primary_complaint", "What specific health concern or symptom is the patient experiencing?"),
        ("symptom_location", "Where is the pain or discomfort located (e.g., lower abdomen, pelvic area)?"),
        ("duration_and_stage", "How long has this symptom been present (e.g., 2 weeks, 2 months)?"),
        ("patient_age_band", "What is the patient's approximate age?"),
        ("prior_rx_status", "Has the patient already consulted a doctor or clinic for this issue?")
    ]

    @classmethod
    def evaluate(
        cls,
        slots: Dict[str, Any],
        questions_asked: int,
        consecutive_unknowns: int,
        language: str = "EN"
    ) -> Dict[str, Any]:
        # 1. Termination Condition A: Hard cap reached
        if questions_asked >= 7:
            return {
                "action": "LOCK_AND_PROCEED",
                "reason": "QUESTION_CAP_REACHED",
                "next_question": None
            }

        # 2. Termination Condition B: Two consecutive unknowns (prevents deadlock)
        if consecutive_unknowns >= 2:
            return {
                "action": "LOCK_AND_PROCEED",
                "reason": "CONSECUTIVE_UNKNOWNS_EXIT",
                "next_question": None
            }

        # 3. Check Slot 7 conditional requirement
        if slots.get("prior_rx_status") == "YES" and not slots.get("prior_hospital_context"):
            q_text = "Which hospital or clinic did the patient visit previously, and why are they seeking a change?"
            if language == "TINGLISH":
                q_text = "Mundu ae hospital lo chupincharu, and enduku change avvali anukuntunnaru?"
            return {
                "action": "ASK_QUESTION",
                "slot_target": "prior_hospital_context",
                "next_question": q_text
            }

        # 4. Check remaining unfilled standard slots
        for slot_key, default_prompt in cls.REQUIRED_SLOTS_ORDER:
            if not slots.get(slot_key):
                prompt = default_prompt
                if language == "TINGLISH":
                    if slot_key == "symptom_location":
                        prompt = "Noppi ekkada undi (e.g., lower abdomen, kadupu lo)?"
                    elif slot_key == "duration_and_stage":
                        prompt = "Enni rojulugaa ee problem undi (e.g., 2 weeks, 1 month)?"
                    elif slot_key == "patient_age_band":
                        prompt = "Patient age entha undocchu?"
                    elif slot_key == "prior_rx_status":
                        prompt = "Mundhe e doctor degarikaina vellara?"
                return {
                    "action": "ASK_QUESTION",
                    "slot_target": slot_key,
                    "next_question": prompt
                }

        # 5. All critical slots filled -> Lock and proceed
        return {
            "action": "LOCK_AND_PROCEED",
            "reason": "SLOTS_SATISFIED",
            "next_question": None
        }
