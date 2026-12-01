import json
import uuid
from typing import Optional, List, Dict, Any
import ahocorasick
from app.domain.interfaces.field_rep_repo import IFsmDataSource, IVisitQueueRepo, IEnrichmentRepo
from app.services.field_rep.account_scraper import PoliteAccountScraper

class AccountEnrichmentService:
    """
    Component 2: Client & Competitor Enrichment Engine.
    - Checks 30-day branch-isolated cache (`enriched_b2b_accounts`)
    - Scans past COMPLETED FSM visits with pyahocorasick for incumbent drugs
    - Scrapes public hospital website politely if available, else MANUAL_FALLBACK
    """
    def __init__(
        self,
        fsm_source: IFsmDataSource,
        queue_repo: IVisitQueueRepo,
        enrichment_repo: IEnrichmentRepo,
        scraper: Optional[PoliteAccountScraper] = None
    ):
        self.fsm_source = fsm_source
        self.queue_repo = queue_repo
        self.enrichment_repo = enrichment_repo
        self.scraper = scraper or PoliteAccountScraper()

    @staticmethod
    def _build_incumbent_automaton(signatures: List[Dict[str, Any]]) -> ahocorasick.Automaton:
        automaton = ahocorasick.Automaton()
        for row in signatures:
            for kw in row.get("alias_keywords", []):
                if kw and kw.strip():
                    automaton.add_word(kw.strip().lower(), row["incumbent_name"])
        automaton.make_automaton()
        return automaton

    @staticmethod
    def _scan_notes_for_incumbents(automaton: ahocorasick.Automaton, corpus: str) -> List[str]:
        if not corpus or len(automaton) == 0:
            return []
        found: List[str] = []
        for _, incumbent_name in automaton.iter(corpus.lower()):
            if incumbent_name not in found:
                found.append(incumbent_name)
        return found

    async def enrich_visit_queue_item(
        self,
        tenant_id: uuid.UUID,
        queue_id: uuid.UUID,
        client_name: str,
        target_type: str,
        target_identifier: Optional[str],
        our_product_code: str,
        website_url: Optional[str] = None
    ) -> Dict[str, Any]:
        # 1. Check 30-day branch-isolated cache
        cached = await self.enrichment_repo.get_cached_account(tenant_id, client_name, target_type)
        if cached:
            incumbent = cached["detected_incumbents"][0] if cached["detected_incumbents"] else None
            await self.queue_repo.update_incumbent_product(queue_id, tenant_id, incumbent)
            return cached

        # 2. Load tenant-specific competitor signatures into pyahocorasick
        signatures = await self.enrichment_repo.get_competitor_signatures(tenant_id)
        automaton = self._build_incumbent_automaton(signatures)

        # 3. Scan historical COMPLETED visits in FSM
        past_visits = await self.fsm_source.get_past_completed_visits(
            tenant_id=tenant_id,
            target_identifier=target_identifier,
            client_name=client_name,
            limit=5,
        )
        notes_corpus = " ".join(
            f"{v.get('discussion_notes') or ''} {json.dumps(v.get('custom_fields') or {})}"
            for v in past_visits
        )
        detected_incumbents = self._scan_notes_for_incumbents(automaton, notes_corpus)
        last_summary = (
            str(past_visits[0]["discussion_notes"]).strip()[:200]
            if past_visits and past_visits[0].get("discussion_notes")
            else None
        )

        # 4. Polite public web scrape if website exists
        if website_url:
            specialties, web_ok = await self.scraper.extract_specialties(website_url)
        else:
            specialties, web_ok = [], False

        # 5. Graceful fallback if no incumbent detected yet
        if not detected_incumbents:
            fallback_sig = next(
                (s for s in signatures if s["our_product_code"] == our_product_code),
                None,
            )
            if fallback_sig:
                detected_incumbents = [fallback_sig["incumbent_name"]]

        source = (
            "WEB_AND_FSM"
            if web_ok and past_visits
            else ("FSM_ONLY" if past_visits else "MANUAL_FALLBACK")
        )

        # 6. Persist to 30-day cache & sync back to rep_daily_visit_queue
        await self.enrichment_repo.upsert_enriched_account({
            "tenant_id": tenant_id,
            "fsm_target_identifier": target_identifier,
            "client_name": client_name,
            "target_type": target_type,
            "website_url": website_url,
            "detected_specialties": specialties,
            "detected_incumbents": detected_incumbents,
            "last_visit_summary": last_summary,
            "visit_history_count": len(past_visits),
            "enrichment_source": source,
        })

        primary_incumbent = detected_incumbents[0] if detected_incumbents else None
        await self.queue_repo.update_incumbent_product(queue_id, tenant_id, primary_incumbent)

        return {
            "client_name": client_name,
            "target_type": target_type,
            "detected_specialties": specialties,
            "detected_incumbents": detected_incumbents,
            "last_visit_summary": last_summary,
            "visit_history_count": len(past_visits),
            "enrichment_source": source,
        }

    async def confirm_manual_incumbent(
        self,
        tenant_id: uuid.UUID,
        rep_user_id: uuid.UUID,
        queue_id: uuid.UUID,
        incumbent_name: str
    ) -> Dict[str, Any]:
        queue_item = await self.queue_repo.get_queue_item(queue_id, tenant_id, rep_user_id)
        if not queue_item:
            raise ValueError("Visit queue item not found for your branch.")

        clean_incumbent = incumbent_name.strip()
        await self.queue_repo.update_incumbent_product(queue_id, tenant_id, clean_incumbent)

        existing = await self.enrichment_repo.get_cached_account(
            tenant_id, queue_item["client_name"], queue_item["target_type"]
        )
        await self.enrichment_repo.upsert_enriched_account({
            "tenant_id": tenant_id,
            "fsm_target_identifier": queue_item.get("fsm_target_identifier"),
            "client_name": queue_item["client_name"],
            "target_type": queue_item["target_type"],
            "detected_specialties": existing["detected_specialties"] if existing else [],
            "detected_incumbents": [clean_incumbent],
            "last_visit_summary": existing["last_visit_summary"] if existing else None,
            "visit_history_count": existing["visit_history_count"] if existing else 0,
            "enrichment_source": existing["enrichment_source"] if existing else "MANUAL_FALLBACK",
        })

        return {
            "queue_id": str(queue_id),
            "client_name": queue_item["client_name"],
            "incumbent_product": clean_incumbent,
            "status": "UPDATED",
        }
