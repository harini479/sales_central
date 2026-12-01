from typing import Dict, Any, List, Optional
from app.domain.interfaces.routing_repo import IProviderRepo
from app.infrastructure.models.routing import PartnerProvider

class ProviderMatcher:
    """
    Geofence + Specialization + Dissatisfied Hospital Exclusion + Zero-Partner Suppression.
    """
    def __init__(self, provider_repo: IProviderRepo):
        self.provider_repo = provider_repo

    async def match_providers(
        self,
        pincode: str,
        specialization_code: str,
        previous_hospital_name: Optional[str] = None
    ) -> Dict[str, Any]:
        providers = await self.provider_repo.get_verified_providers(
            pincode=pincode,
            specialization_code=specialization_code,
            exclude_hospital_name=previous_hospital_name
        )

        doctors: List[PartnerProvider] = []
        labs: List[PartnerProvider] = []
        pharmacies: List[PartnerProvider] = []

        for p in providers:
            if p.provider_type in ("DOCTOR", "HOSPITAL"):
                doctors.append(p)
            elif p.provider_type == "DIAGNOSTIC_LAB":
                labs.append(p)
            elif p.provider_type == "PHARMACY":
                pharmacies.append(p)

        # Zero-Partner State Check
        if not doctors and not labs and not pharmacies:
            return {
                "is_zero_partner": True,
                "doctors": [],
                "labs": [],
                "pharmacies": [],
                "fallback_notice": "No verified partner facility is mapped in this area—consult a registered local specialist."
            }

        # No Partner Doctor, but Lab / Pharmacy Exists
        fallback_notice = None
        if not doctors:
            fallback_notice = "No partner doctor mapped in this area—consult a registered local specialist."

        return {
            "is_zero_partner": False,
            "doctors": doctors,
            "labs": labs,
            "pharmacies": pharmacies,
            "fallback_notice": fallback_notice
        }
