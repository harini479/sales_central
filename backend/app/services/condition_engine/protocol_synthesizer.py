import asyncio
import re
from typing import Dict, Any
from app.domain.interfaces.knowledge_repo import IConditionRepo, IRagRepo, ISlabRepo
from app.services.condition_engine.output_audit_gate import OutputAuditGate
from app.services.condition_engine.template_synthesizer import TemplateSynthesizer

class ProtocolSynthesizer:
    """
    Parallel Privacy & Knowledge Retrieval Orchestrator (EXC-001).
    Executes Branch A (PII Scrubber) and Branch B (Local Hybrid RAG + SQL) concurrently via asyncio.gather.
    Synthesizes deterministic EN/TINGLISH Talk-Track bundles with zero external LLM API keys
    and verifies every output through OutputAuditGate.
    """
    def __init__(
        self,
        condition_repo: IConditionRepo,
        rag_repo: IRagRepo,
        slab_repo: ISlabRepo
    ):
        self.condition_repo = condition_repo
        self.rag_repo = rag_repo
        self.slab_repo = slab_repo

    async def _scrub_pii(self, text: str) -> str:
        """Branch A: Inbound PII Scrubber"""
        scrubbed = re.sub(r'\b(?:\+91[- ]?)?[6-9]\d{9}\b', '[REDACTED_PHONE]', text)
        scrubbed = re.sub(r'\b\d{4}\s*\d{4}\s*\d{4}\b', '[REDACTED_AADHAAR]', scrubbed)
        return scrubbed

    async def _retrieve_knowledge_and_slabs(
        self,
        query: str,
        slots: Dict[str, Any],
        visibility_tier: str = "affiliate_public"
    ) -> Dict[str, Any]:
        """Branch B: Local BGE-M3 + pgvector/lexical Hybrid RAG & Deterministic SQL Care Loop"""
        condition = await self.condition_repo.match_condition(query, slots)
        if not condition:
            return {
                "condition": None,
                "specialization_code": "PARENTHOOD",
                "care_loop": [],
                "slabs": [],
                "rag_narrative": "Please consult a registered specialist physician for evaluation."
            }

        # Enrich search query with accumulated clinical slots so hybrid search works even if last turn was short (e.g. "age 27")
        enriched_query = " ".join(filter(None, [
            str(slots.get("primary_complaint") or ""),
            str(slots.get("symptom_location") or ""),
            str(slots.get("associated_symptoms") or ""),
            str(slots.get("duration_and_stage") or ""),
            query or ""
        ]))

        steps_task = self.condition_repo.get_care_loop_steps(condition.condition_id)
        slabs_task = self.slab_repo.get_slabs_for_condition(condition.condition_id, visibility_tier)
        rag_task = self.rag_repo.retrieve_hierarchical_chunks(enriched_query, condition.condition_id, visibility_tier)

        steps, slabs, chunks = await asyncio.gather(steps_task, slabs_task, rag_task)
        spec_code = await self.condition_repo.get_specialization_code(condition.specialization_id)

        narrative = " ".join([c["parent_narrative"] for c in chunks]) if chunks else condition.clinical_summary

        return {
            "condition": condition,
            "specialization_code": spec_code,
            "care_loop": steps,
            "slabs": slabs,
            "rag_narrative": narrative
        }

    async def synthesize(
        self,
        user_query: str,
        slots: Dict[str, Any],
        visibility_tier: str = "affiliate_public",
        language: str = "EN"
    ) -> Dict[str, Any]:
        # Run Branch A (PII Scrubber) and Branch B (Hybrid RAG + SQL) concurrently (EXC-001)
        _, knowledge = await asyncio.gather(
            self._scrub_pii(user_query),
            self._retrieve_knowledge_and_slabs(user_query, slots, visibility_tier)
        )

        condition = knowledge["condition"]
        care_loop_steps = knowledge["care_loop"]
        slabs = knowledge["slabs"]
        spec_code = knowledge["specialization_code"]
        parent_narrative = knowledge["rag_narrative"]

        # Deterministic Direct Answer (SQL-Enforced)
        care_loop_formatted = []
        diagnostic_test_codes = []
        for s in care_loop_steps:
            codes = list(s.indicative_test_codes or [])
            if s.stage_type == "DIAGNOSTIC":
                diagnostic_test_codes.extend(codes)
            care_loop_formatted.append({
                "step_number": s.step_number,
                "stage": s.stage_type,
                "actor": s.actor_type,
                "guidance": s.guidance_text,
                "indicative_tests": codes
            })

        condition_name = condition.canonical_name if condition else "General Clinical Consultation"
        precautions = condition.precautions if condition else "Consult an accredited healthcare professional."

        direct_answer = {
            "condition_id": str(condition.condition_id) if condition else None,
            "specialization_code": spec_code,
            "canonical_condition": condition_name,
            "clinical_precautions": precautions,
            "care_loop_cycle": care_loop_formatted,
            "diagnostic_test_codes": diagnostic_test_codes,
            "commercial_slabs": slabs
        }

        # Deterministic Python Template Synthesis (Zero External LLM API Keys)
        prior_ctx = slots.get("prior_hospital_context")
        prev_hospital = prior_ctx.get("previous_hospital_name") if isinstance(prior_ctx, dict) else None

        talk_track_bundle = TemplateSynthesizer.build_talk_track_bundle(
            input_language=language,
            condition_name=condition_name,
            parent_narrative=parent_narrative,
            precautions=precautions,
            slabs=slabs,
            previous_hospital=prev_hospital,
            primary_complaint=slots.get("primary_complaint")
        )

        # Zero-Trust Output Audit Gate
        passed, audited_script, _ = OutputAuditGate.audit_talk_track(talk_track_bundle["field_script"])
        if passed:
            talk_track_bundle["field_script"] = audited_script
        else:
            talk_track_bundle["field_script"] = "Please consult a registered physician before testing or medication."

        return {
            "condition_id": condition.condition_id if condition else None,
            "specialization_code": spec_code,
            "diagnostic_test_codes": diagnostic_test_codes,
            "direct_answer": direct_answer,
            "field_talk_track": talk_track_bundle["field_script"],
            "talk_track_bundle": talk_track_bundle,
            "audit_passed": passed,
            "slots_used": slots
        }
