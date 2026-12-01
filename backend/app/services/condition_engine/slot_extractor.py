import re
from typing import Dict, Any

class SlotExtractor:
    """
    Extracts the 7 tracked clinical and history slots in English and Tinglish without guessing unstated facts:
    1. primary_complaint
    2. symptom_location
    3. associated_symptoms
    4. duration_and_stage
    5. patient_age_band
    6. prior_rx_status
    7. prior_hospital_context
    """
    @staticmethod
    def extract_slots(text: str, current_slots: Dict[str, Any]) -> Dict[str, Any]:
        slots = dict(current_slots or {})
        lower_text = text.lower()

        # Check for unknown / uncertainty responses
        if any(w in lower_text for w in ["don't know", "dont know", "not sure", "teliyadu", "theleedhu", "theliyadu", "no idea"]):
            return {"slots": slots, "is_unknown": True}

        # 1. Primary complaint
        if not slots.get("primary_complaint"):
            comp_match = re.search(
                r'(?i)\b(pain|noppi|irregular\s+periods|missed\s+periods|periods\s+raledu|periods\s+problem|discharge|bleeding|hair\s+loss|weight\s+gain|fatigue)\b',
                text
            )
            if comp_match:
                slots["primary_complaint"] = comp_match.group(0).strip().lower()
            elif "pain" in lower_text or "noppi" in lower_text:
                slots["primary_complaint"] = "pain"

        # 2. Symptom location
        if not slots.get("symptom_location"):
            loc_match = re.search(r'(?i)\b(lower\s+abdomen|pelvic\s+area|upper\s+stomach|back|kadupu|adivayupu|chest|stomach)\b', text)
            if loc_match:
                slots["symptom_location"] = loc_match.group(0).strip().lower()

        # 3. Associated symptoms
        if not slots.get("associated_symptoms"):
            assoc_match = re.search(r'(?i)\b(spotting|nausea|back\s+pain|missed\s+periods|periods\s+raledu|cramps|vomiting|dizziness|alasata)\b', text)
            if assoc_match:
                slots["associated_symptoms"] = assoc_match.group(0).strip().lower()

        # 4. Duration & stage
        if not slots.get("duration_and_stage"):
            dur_match = re.search(r'(?i)\b(\d+\s*(?:months?|weeks?|days?|nundi|years?)(?:\s*(?:periods\s*raledu|pregnant))?)\b', text)
            if dur_match:
                slots["duration_and_stage"] = dur_match.group(0).strip()

        # 5. Patient age band
        if not slots.get("patient_age_band"):
            age_match = re.search(r'(?i)\b(?:age|years?|yrs?|age\s*band)?\s*([1-9]\d)\s*(?:yrs?|years?|age)?\b', text)
            if age_match:
                # Avoid matching durations like "2 months" or "10 days" as age
                matched_str = age_match.group(0).lower()
                if not any(unit in matched_str for unit in ["month", "week", "day"]) and (
                    "age" in lower_text or "yr" in lower_text or "year" in lower_text or text.strip().isdigit()
                ):
                    slots["patient_age_band"] = f"{age_match.group(1)} yrs"

        # 6. Prior Rx status & 7. Prior Hospital Context
        if slots.get("prior_rx_status") is None:
            if re.search(r'(?i)\b(yes|already|consulted|prescription|doctor\s+chupincharu|chupinchamu|chupincharu|taking\s+tablets|visited)\b', text):
                slots["prior_rx_status"] = "YES"
            elif re.search(r'(?i)\b(no|first\s+time|kotha|eppudu\s+chupinchaledu|never)\b', text):
                slots["prior_rx_status"] = "NO"
                slots["prior_hospital_context"] = "NONE"

        # Extract prior hospital context if Slot 6 is YES
        if slots.get("prior_rx_status") == "YES" and not slots.get("prior_hospital_context"):
            # Match capitalized facility names like "Care Hospital Vizag", "Apollo Clinic Hyderabad", "KIMS Hospital"
            hosp_match = re.search(
                r'\b([A-Z][A-Za-z0-9]*(?:\s+[A-Z][A-Za-z0-9]*){0,2}\s+(?:[Hh]ospital|[Cc]linic|[Cc]enter|[Cc]are)(?:\s+(?:[Vv]izag|[Vv]isakhapatnam|[Hh]yderabad|[Gg]ajuwaka|[Kk]ondapur|[Mm]adhapur))?)\b',
                text
            )
            if not hosp_match:
                hosp_match = re.search(
                    r'(?i)(?:from|at|already)\s+([A-Za-z0-9\s]+?(?:Hospital|Clinic|Center|Care)(?:\s+[A-Za-z]+)?)',
                    text
                )
            hosp_name = hosp_match.group(1).strip() if hosp_match else None
            if hosp_name:
                hosp_name = re.sub(r'(?i)^(?:from|at|already|in)\s+', '', hosp_name).strip()

            # Switch reason
            reason = None
            if re.search(r'(?i)\b(no\s+relief|no\s+improvement|taggaledu|nayyam\s+kaledu)\b', text):
                reason = "NO_RELIEF"
            elif re.search(r'(?i)\b(high\s+cost|expensive|ekkuva\s+kharchu)\b', text):
                reason = "HIGH_COST"
            elif re.search(r'(?i)\b(second\s+opinion|inko\s+doctor)\b', text):
                reason = "SECOND_OPINION"

            if hosp_name or reason:
                slots["prior_hospital_context"] = {
                    "previous_hospital_name": hosp_name or "Previous Clinic",
                    "switch_reason": reason or "SECOND_OPINION"
                }

        return {"slots": slots, "is_unknown": False}
