from typing import Dict, Any, List, Optional

class TemplateSynthesizer:
    """
    Deterministic Python Template Synthesizer (Zero External LLM API Keys).
    Generates structured EN / TINGLISH field talk-tracks, summaries, disclaimers,
    and objection handlers from hydrated SQL narratives, precautions, slabs, and Slot 7 context.
    """

    @staticmethod
    def build_talk_track_bundle(
        input_language: str,
        condition_name: str,
        parent_narrative: str,
        precautions: str,
        slabs: List[Dict[str, Any]],
        previous_hospital: Optional[str] = None,
        primary_complaint: Optional[str] = None
    ) -> Dict[str, Any]:
        lang = (input_language or "EN").strip().upper()
        complaint_label = primary_complaint or condition_name

        # Compute exact walk-in vs. affiliate savings in INR from SQL commercial_slabs
        total_walk_in = sum(float(s.get("walk_in_rate", 0)) for s in slabs)
        total_affiliate = sum(float(s.get("affiliate_rate", 0)) for s in slabs)
        total_savings = max(0.0, total_walk_in - total_affiliate)

        has_prior_hospital = bool(
            previous_hospital and previous_hospital.strip().upper() not in ("NONE", "NULL", "")
        )

        if lang == "TINGLISH":
            second_opinion_note = (
                f"Mundu '{previous_hospital}' lo chupinchukunnappudu relief lekapovadam valla, "
                f"ee sari vere verified specialist tho fresh second-opinion check cheyinchadam manchidi. "
                if has_prior_hospital else ""
            )
            pricing_note = (
                f"Walk-in rate ₹{total_walk_in:.0f} badulu mana affiliate partner network dwara "
                f"kevalam ₹{total_affiliate:.0f} ke (₹{total_savings:.0f} savings) consultation & baseline care pondhavachu. "
                if total_walk_in > 0 else
                "Partner network dwara transparent affiliate discount rates labhisthayi. "
            )
            field_script = (
                f"Meeru cheppina '{complaint_label}' vishayam lo mundu registered specialist doctor ni kalavadam chala avasaram. "
                f"{second_opinion_note}"
                f"{parent_narrative} "
                f"{pricing_note}"
                f"Doctor cheppina taruvatha matrame tests mariyu medicines proceed avvali."
            ).strip()

            clinical_disclaimer = (
                f"Mukhyamaina Suchana: {precautions} "
                f"Notice: Doctor consultation required before diagnostic testing or medication."
            )

            common_objections = [
                {
                    "question": "Mundu test lu cheyinchukoni taruvatha doctor degariki vellavacha?",
                    "response": "Ledu, doctor munduga examine chesi avasaramaina tests maatrame advise chestaru—danivalla anavasaramaina test kharchu taggutundi."
                },
                {
                    "question": "Ee affiliate price lo quality same ga untunda?",
                    "response": "Avunu, anni labs mariyu doctors sBLOOM verified accredited partners; meeku standard report quality tho patu direct affiliate discount labhistundi."
                }
            ]
        else:
            second_opinion_note = (
                f"Since the patient did not get full relief at {previous_hospital}, "
                f"we will arrange a fresh second-opinion evaluation at a different verified specialist center. "
                if has_prior_hospital else ""
            )
            pricing_note = (
                f"Instead of the standard ₹{total_walk_in:.0f} walk-in cost, our verified partner rate is ₹{total_affiliate:.0f}, "
                f"saving ₹{total_savings:.0f} upfront. "
                if total_walk_in > 0 else
                "Verified partner clinics offer subsidized affiliate pricing with transparent rates. "
            )
            field_script = (
                f"I understand your concern regarding '{complaint_label}'. "
                f"{second_opinion_note}"
                f"{parent_narrative} "
                f"{pricing_note}"
                f"Our first step is always an in-person doctor consultation before any diagnostic tests or medications are started."
            ).strip()

            clinical_disclaimer = (
                f"Clinical Precaution: {precautions} "
                f"Notice: Doctor consultation required before diagnostic testing or medication."
            )

            common_objections = [
                {
                    "question": "Can we complete the blood tests or scan before meeting the doctor?",
                    "response": "It is always best to consult a registered doctor first so only the exact necessary tests are ordered, avoiding duplicate scans or extra cost."
                },
                {
                    "question": "Are the tests and doctors at affiliate discount rates reliable?",
                    "response": "Yes, every listed facility is an accredited, verified sBLOOM partner delivering standard clinical quality at negotiated affiliate savings."
                }
            ]

        return {
            "summary": parent_narrative,
            "field_script": field_script,
            "clinical_disclaimer": clinical_disclaimer,
            "common_objections": common_objections
        }

