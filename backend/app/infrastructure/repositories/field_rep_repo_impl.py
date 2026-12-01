import json
import math
import uuid
import logging
from datetime import datetime, date, timedelta
from typing import Optional, List, Dict, Any
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, text
from app.domain.interfaces.field_rep_repo import (
    IFsmDataSource, IVisitQueueRepo, IEnrichmentRepo, IBriefRepo, IDecomposeRepo, IPrivateCoachingRepo
)
from app.infrastructure.models.field_rep import (
    RepDailyVisitQueue, PharmaCompetitorDrug, EnrichedB2BAccount,
    RepCommercialSlab, PreCallCardTemplate, ProductDisplacementPlaybook,
    RepRejectionLog, RepPrivateCoachingNote
)

logger = logging.getLogger(__name__)

class FsmDataSourceImpl(IFsmDataSource):
    """
    Connects to separate FSM PostgreSQL (`fsm_app.*`) when FSM_DATABASE_URL is configured
    (or mock `fsm_app_*` tables in SQLite unit tests). Gracefully degrades to DEMO_FALLBACK
    when testing standalone without FSM tables.
    """
    def __init__(self, fsm_db: Optional[AsyncSession] = None):
        self.fsm_db = fsm_db

    def _table_prefix(self) -> str:
        if self.fsm_db and self.fsm_db.bind and self.fsm_db.bind.dialect.name == "sqlite":
            return "fsm_app_"
        return "fsm_app."

    async def get_attendance_state(
        self, employee_id: Optional[uuid.UUID], tenant_id: uuid.UUID, work_date: date
    ) -> str:
        if not self.fsm_db or not employee_id:
            return "DEMO_FALLBACK"

        prefix = self._table_prefix()
        try:
            res = await self.fsm_db.execute(
                text(f"""
                    SELECT punch_in_time, punch_out_time
                    FROM {prefix}attendance
                    WHERE employee_id = :emp_id
                      AND tenant_id = :tid
                      AND work_date = :wdate
                      AND punch_in_time IS NOT NULL
                """),
                {"emp_id": str(employee_id), "tid": str(tenant_id), "wdate": work_date},
            )
            row = res.mappings().first()
            if not row:
                return "NOT_PUNCHED_IN"
            if row["punch_out_time"] is not None:
                return "SHIFT_COMPLETED"
            return "ACTIVE_SHIFT"
        except Exception as exc:
            logger.warning("FSM attendance lookup fell back to DEMO_FALLBACK: %s", exc)
            return "DEMO_FALLBACK"

    async def get_scheduled_visits(
        self, employee_id: Optional[uuid.UUID], tenant_id: uuid.UUID, work_date: date
    ) -> List[Dict[str, Any]]:
        if not self.fsm_db or not employee_id:
            return []

        prefix = self._table_prefix()
        dialect = self.fsm_db.bind.dialect.name if self.fsm_db.bind else "postgresql"
        try:
            if dialect == "sqlite":
                sql = text(f"""
                    SELECT fv.id AS fsm_visit_id,
                           fv.target_name AS client_name,
                           fv.target_type,
                           fv.target_identifier AS fsm_target_identifier,
                           COALESCE(l.stage, 'NEW') AS lead_stage,
                           COALESCE(l.interested_product_service, 'ORCA_PROGEST_SR') AS our_product_code,
                           COALESCE(t.priority, 'NORMAL') AS task_priority
                    FROM {prefix}field_visits fv
                    LEFT JOIN {prefix}leads l
                        ON l.field_visit_id = fv.id AND l.tenant_id = fv.tenant_id
                    LEFT JOIN {prefix}tasks t
                        ON t.assignee_id = fv.employee_id
                        AND t.tenant_id = fv.tenant_id
                        AND t.status IN ('PENDING', 'IN_PROGRESS')
                        AND LOWER(t.title) LIKE '%' || LOWER(fv.target_name) || '%'
                    WHERE fv.employee_id = :emp_id
                      AND fv.tenant_id = :tid
                      AND fv.visit_date = :wdate
                      AND fv.status = 'SCHEDULED'
                    ORDER BY
                        CASE COALESCE(t.priority, 'NORMAL')
                            WHEN 'URGENT' THEN 1
                            WHEN 'HIGH' THEN 2
                            ELSE 3
                        END ASC,
                        fv.created_at ASC
                """)
            else:
                sql = text("""
                    SELECT fv.id AS fsm_visit_id,
                           fv.target_name AS client_name,
                           fv.target_type,
                           fv.target_identifier AS fsm_target_identifier,
                           COALESCE(l.stage, 'NEW') AS lead_stage,
                           COALESCE(
                               l.interested_product_service,
                               fv.custom_fields->>'product_code',
                               'ORCA_PROGEST_SR'
                           ) AS our_product_code,
                           COALESCE(t.priority, 'NORMAL') AS task_priority
                    FROM fsm_app.field_visits fv
                    LEFT JOIN fsm_app.leads l
                        ON l.field_visit_id = fv.id AND l.tenant_id = fv.tenant_id
                    LEFT JOIN fsm_app.tasks t
                        ON t.assignee_id = fv.employee_id
                        AND t.tenant_id = fv.tenant_id
                        AND t.status IN ('PENDING', 'IN_PROGRESS')
                        AND t.title ILIKE '%' || fv.target_name || '%'
                    WHERE fv.employee_id = :emp_id
                      AND fv.tenant_id = :tid
                      AND fv.visit_date = :wdate
                      AND fv.status = 'SCHEDULED'
                    ORDER BY
                        CASE COALESCE(t.priority, 'NORMAL')
                            WHEN 'URGENT' THEN 1
                            WHEN 'HIGH' THEN 2
                            ELSE 3
                        END ASC,
                        fv.created_at ASC
                """)

            res = await self.fsm_db.execute(
                sql, {"emp_id": str(employee_id), "tid": str(tenant_id), "wdate": work_date}
            )
            return [dict(r) for r in res.mappings().all()]
        except Exception as exc:
            logger.warning("FSM visits lookup skipped: %s", exc)
            return []

    async def get_past_completed_visits(
        self, tenant_id: uuid.UUID, target_identifier: Optional[str], client_name: str, limit: int = 5
    ) -> List[Dict[str, Any]]:
        if not self.fsm_db:
            return []

        prefix = self._table_prefix()
        try:
            res = await self.fsm_db.execute(
                text(f"""
                    SELECT discussion_notes, custom_fields, visit_date
                    FROM {prefix}field_visits
                    WHERE tenant_id = :tid
                      AND status = 'COMPLETED'
                      AND (
                          (:ident IS NOT NULL AND target_identifier = :ident)
                          OR LOWER(target_name) = LOWER(:name)
                      )
                    ORDER BY visit_date DESC
                    LIMIT :lim
                """),
                {"tid": str(tenant_id), "ident": target_identifier, "name": client_name, "lim": limit},
            )
            return [dict(r) for r in res.mappings().all()]
        except Exception as exc:
            logger.warning("FSM historical visits scan skipped: %s", exc)
            return []


class VisitQueueRepoImpl(IVisitQueueRepo):
    def __init__(self, db: AsyncSession):
        self.db = db

    async def upsert_scheduled_visit(self, visit_data: Dict[str, Any]) -> None:
        fsm_vid = uuid.UUID(str(visit_data["fsm_visit_id"]))
        stmt = select(RepDailyVisitQueue).where(RepDailyVisitQueue.fsm_visit_id == fsm_vid)
        res = await self.db.execute(stmt)
        existing = res.scalars().first()

        if existing:
            # Idempotent update: preserves COMPLETED / REJECTED_COUNTERED brief_status
            existing.visit_order = visit_data["visit_order"]
            existing.priority_flag = visit_data["priority_flag"]
            existing.lead_stage = visit_data["lead_stage"]
            existing.updated_at = datetime.utcnow()
        else:
            row = RepDailyVisitQueue(
                tenant_id=visit_data["tenant_id"],
                rep_user_id=visit_data["rep_user_id"],
                fsm_visit_id=fsm_vid,
                fsm_target_identifier=visit_data.get("fsm_target_identifier"),
                visit_date=visit_data["visit_date"],
                visit_order=visit_data["visit_order"],
                priority_flag=visit_data["priority_flag"],
                client_name=visit_data["client_name"],
                target_type=visit_data["target_type"],
                lead_stage=visit_data["lead_stage"],
                our_product_code=visit_data["our_product_code"],
                brief_status="READY",
            )
            self.db.add(row)
        await self.db.flush()

    async def create_walkin_visit(
        self,
        tenant_id: uuid.UUID,
        rep_user_id: uuid.UUID,
        client_name: str,
        target_type: str,
        our_product_code: str,
        visit_date: date
    ) -> Dict[str, Any]:
        max_stmt = select(func.coalesce(func.max(RepDailyVisitQueue.visit_order), 0)).where(
            RepDailyVisitQueue.tenant_id == tenant_id,
            RepDailyVisitQueue.rep_user_id == rep_user_id,
            RepDailyVisitQueue.visit_date == visit_date,
        )
        max_res = await self.db.execute(max_stmt)
        next_order = int(max_res.scalar() or 0) + 1

        row = RepDailyVisitQueue(
            tenant_id=tenant_id,
            rep_user_id=rep_user_id,
            fsm_visit_id=None,
            visit_date=visit_date,
            visit_order=next_order,
            priority_flag="NORMAL",
            client_name=client_name.strip(),
            target_type=target_type.strip().upper(),
            lead_stage="NEW",
            our_product_code=our_product_code.strip().upper(),
            brief_status="READY",
        )
        self.db.add(row)
        await self.db.flush()
        return self._serialize_queue_row(row)

    async def get_daily_queue(
        self, tenant_id: uuid.UUID, rep_user_id: uuid.UUID, visit_date: date
    ) -> List[Dict[str, Any]]:
        stmt = (
            select(RepDailyVisitQueue)
            .where(
                RepDailyVisitQueue.tenant_id == tenant_id,
                RepDailyVisitQueue.rep_user_id == rep_user_id,
                RepDailyVisitQueue.visit_date == visit_date,
            )
            .order_by(RepDailyVisitQueue.visit_order.asc())
        )
        res = await self.db.execute(stmt)
        return [self._serialize_queue_row(r) for r in res.scalars().all()]

    async def get_queue_item(
        self, queue_id: uuid.UUID, tenant_id: uuid.UUID, rep_user_id: uuid.UUID
    ) -> Optional[Dict[str, Any]]:
        stmt = select(RepDailyVisitQueue).where(
            RepDailyVisitQueue.queue_id == queue_id,
            RepDailyVisitQueue.tenant_id == tenant_id,
            RepDailyVisitQueue.rep_user_id == rep_user_id,
        )
        res = await self.db.execute(stmt)
        row = res.scalars().first()
        return self._serialize_queue_row(row) if row else None

    async def update_incumbent_product(
        self, queue_id: uuid.UUID, tenant_id: uuid.UUID, incumbent_name: Optional[str]
    ) -> None:
        stmt = select(RepDailyVisitQueue).where(
            RepDailyVisitQueue.queue_id == queue_id,
            RepDailyVisitQueue.tenant_id == tenant_id,
        )
        res = await self.db.execute(stmt)
        row = res.scalars().first()
        if row:
            row.incumbent_product = incumbent_name
            row.updated_at = datetime.utcnow()
            await self.db.flush()

    async def update_brief_status(
        self, queue_id: uuid.UUID, tenant_id: uuid.UUID, brief_status: str
    ) -> None:
        stmt = select(RepDailyVisitQueue).where(
            RepDailyVisitQueue.queue_id == queue_id,
            RepDailyVisitQueue.tenant_id == tenant_id,
        )
        res = await self.db.execute(stmt)
        row = res.scalars().first()
        if row:
            row.brief_status = brief_status
            row.updated_at = datetime.utcnow()
            await self.db.flush()

    async def rollover_demo_visits_to_date(
        self, tenant_id: uuid.UUID, rep_user_id: uuid.UUID, target_date: date
    ) -> int:
        """Roll over seeded demo visits from the latest prior date so DEMO_FALLBACK stays usable daily."""
        latest_stmt = (
            select(func.max(RepDailyVisitQueue.visit_date))
            .where(
                RepDailyVisitQueue.tenant_id == tenant_id,
                RepDailyVisitQueue.rep_user_id == rep_user_id,
                RepDailyVisitQueue.fsm_visit_id.is_not(None),
                RepDailyVisitQueue.visit_date < target_date,
            )
        )
        latest_date = (await self.db.execute(latest_stmt)).scalar()
        if not latest_date:
            return 0

        stmt = select(RepDailyVisitQueue).where(
            RepDailyVisitQueue.tenant_id == tenant_id,
            RepDailyVisitQueue.rep_user_id == rep_user_id,
            RepDailyVisitQueue.fsm_visit_id.is_not(None),
            RepDailyVisitQueue.visit_date == latest_date,
        )
        rows = (await self.db.execute(stmt)).scalars().all()
        for row in rows:
            row.visit_date = target_date
            row.updated_at = datetime.utcnow()
        await self.db.flush()
        return len(rows)

    @staticmethod
    def _serialize_queue_row(row: RepDailyVisitQueue) -> Dict[str, Any]:
        return {
            "queue_id": str(row.queue_id),
            "fsm_visit_id": str(row.fsm_visit_id) if row.fsm_visit_id else None,
            "fsm_target_identifier": row.fsm_target_identifier,
            "visit_order": row.visit_order,
            "priority_flag": row.priority_flag,
            "client_name": row.client_name,
            "target_type": row.target_type,
            "lead_stage": row.lead_stage,
            "our_product_code": row.our_product_code,
            "incumbent_product": row.incumbent_product,
            "brief_status": row.brief_status,
        }


class EnrichmentRepoImpl(IEnrichmentRepo):
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_cached_account(
        self, tenant_id: uuid.UUID, client_name: str, target_type: str
    ) -> Optional[Dict[str, Any]]:
        now_utc = datetime.utcnow()
        stmt = select(EnrichedB2BAccount).where(
            EnrichedB2BAccount.tenant_id == tenant_id,
            EnrichedB2BAccount.client_name == client_name,
            EnrichedB2BAccount.target_type == target_type,
            EnrichedB2BAccount.expires_at > now_utc,
        )
        res = await self.db.execute(stmt)
        row = res.scalars().first()
        if not row:
            return None
        return {
            "client_name": row.client_name,
            "target_type": row.target_type,
            "detected_specialties": list(row.detected_specialties or []),
            "detected_incumbents": list(row.detected_incumbents or []),
            "last_visit_summary": row.last_visit_summary,
            "visit_history_count": row.visit_history_count,
            "enrichment_source": "CACHE",
        }

    async def get_competitor_signatures(self, tenant_id: uuid.UUID) -> List[Dict[str, Any]]:
        stmt = select(PharmaCompetitorDrug).where(
            PharmaCompetitorDrug.tenant_id == tenant_id,
            PharmaCompetitorDrug.is_active == True,
        )
        res = await self.db.execute(stmt)
        return [
            {
                "incumbent_name": c.incumbent_name,
                "alias_keywords": list(c.alias_keywords or []),
                "our_product_code": c.our_product_code,
                "disease_indication": c.disease_indication,
                "known_drawbacks": list(c.known_drawbacks or []),
                "our_product_edge": c.our_product_edge,
            }
            for c in res.scalars().all()
        ]

    async def upsert_enriched_account(self, data: Dict[str, Any]) -> None:
        stmt = select(EnrichedB2BAccount).where(
            EnrichedB2BAccount.tenant_id == data["tenant_id"],
            EnrichedB2BAccount.client_name == data["client_name"],
            EnrichedB2BAccount.target_type == data["target_type"],
        )
        res = await self.db.execute(stmt)
        existing = res.scalars().first()
        now_utc = datetime.utcnow()
        expires = now_utc + timedelta(days=30)

        if existing:
            existing.website_url = data.get("website_url") or existing.website_url
            existing.detected_specialties = data.get("detected_specialties", [])
            existing.detected_incumbents = data.get("detected_incumbents", [])
            existing.last_visit_summary = data.get("last_visit_summary")
            existing.visit_history_count = data.get("visit_history_count", 0)
            existing.enrichment_source = data["enrichment_source"]
            existing.scraped_at = now_utc
            existing.expires_at = expires
        else:
            row = EnrichedB2BAccount(
                tenant_id=data["tenant_id"],
                fsm_target_identifier=data.get("fsm_target_identifier"),
                client_name=data["client_name"],
                target_type=data["target_type"],
                website_url=data.get("website_url"),
                detected_specialties=data.get("detected_specialties", []),
                detected_incumbents=data.get("detected_incumbents", []),
                last_visit_summary=data.get("last_visit_summary"),
                visit_history_count=data.get("visit_history_count", 0),
                enrichment_source=data["enrichment_source"],
                scraped_at=now_utc,
                expires_at=expires,
            )
            self.db.add(row)
        await self.db.flush()


class BriefRepoImpl(IBriefRepo):
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_competitor_by_product(
        self, tenant_id: uuid.UUID, our_product_code: str
    ) -> Optional[Dict[str, Any]]:
        stmt = select(PharmaCompetitorDrug).where(
            PharmaCompetitorDrug.tenant_id == tenant_id,
            PharmaCompetitorDrug.our_product_code == our_product_code,
            PharmaCompetitorDrug.is_active == True,
        )
        res = await self.db.execute(stmt)
        row = res.scalars().first()
        if not row:
            return None
        return {
            "disease_indication": row.disease_indication,
            "incumbent_name": row.incumbent_name,
            "known_drawbacks": list(row.known_drawbacks or []),
            "our_product_edge": row.our_product_edge,
        }

    async def get_card_template(
        self, tenant_id: uuid.UUID, our_product_code: str, target_type: str, lead_stage: str
    ) -> Optional[Dict[str, Any]]:
        stmt = select(PreCallCardTemplate).where(
            PreCallCardTemplate.tenant_id == tenant_id,
            PreCallCardTemplate.our_product_code == our_product_code,
            PreCallCardTemplate.target_type == target_type,
            PreCallCardTemplate.lead_stage == lead_stage,
            PreCallCardTemplate.is_active == True,
        )
        res = await self.db.execute(stmt)
        row = res.scalars().first()
        if not row:
            return None
        return {"behavior_cue": row.behavior_cue, "opener_template": row.opener_template}

    async def get_branch_slab(
        self, tenant_id: uuid.UUID, our_product_code: str, target_type: str
    ) -> Optional[Dict[str, Any]]:
        stmt = select(RepCommercialSlab).where(
            RepCommercialSlab.tenant_id == tenant_id,
            RepCommercialSlab.our_product_code == our_product_code,
            RepCommercialSlab.target_type == target_type,
            RepCommercialSlab.is_active == True,
        )
        res = await self.db.execute(stmt)
        row = res.scalars().first()
        if not row:
            return None
        return {
            "slab_label": row.slab_label,
            "ptr_rate_inr": float(row.ptr_rate_inr) if row.ptr_rate_inr is not None else None,
            "bonus_scheme": row.bonus_scheme,
            "visibility": row.visibility,
        }


class DecomposeRepoImpl(IDecomposeRepo):
    def __init__(self, db: AsyncSession):
        self.db = db

    async def match_playbook(
        self,
        tenant_id: uuid.UUID,
        our_product_code: str,
        target_type: str,
        query_vec: List[float],
        normalized_text: str
    ) -> Optional[Dict[str, Any]]:
        dialect = self.db.bind.dialect.name if self.db.bind else "sqlite"

        if dialect == "postgresql":
            vec_literal = "[" + ",".join(f"{v:.6f}" for v in query_vec) + "]"
            sql = text("""
                SELECT playbook_id::text, objection_category, trigger_keywords,
                       pitch_flaw_diagnosis, line_1_acknowledge, line_2_reframe, line_3_micro_close,
                       COALESCE(1 - (embedding <=> CAST(:qvec AS vector)), 0.0) AS similarity
                FROM product_displacement_playbooks
                WHERE tenant_id = :tid
                  AND our_product_code = :prod
                  AND target_type = :ttype
                  AND is_active = TRUE
                  AND embedding IS NOT NULL
                ORDER BY embedding <=> CAST(:qvec AS vector) ASC
                LIMIT 1
            """)
            res = await self.db.execute(
                sql,
                {
                    "qvec": vec_literal,
                    "tid": str(tenant_id),
                    "prod": our_product_code,
                    "ttype": target_type,
                },
            )
            row = res.mappings().first()
            if not row:
                return None
            # Boost confidence if an explicit trigger keyword matches in normalized text
            sim = float(row["similarity"] or 0.0)
            kws = [k.lower() for k in (row["trigger_keywords"] or [])]
            if any(k in normalized_text for k in kws):
                sim = max(sim, 0.88)
            return {
                "playbook_id": row["playbook_id"],
                "objection_category": row["objection_category"],
                "pitch_flaw_diagnosis": row["pitch_flaw_diagnosis"],
                "line_1_acknowledge": row["line_1_acknowledge"],
                "line_2_reframe": row["line_2_reframe"],
                "line_3_micro_close": row["line_3_micro_close"],
                "similarity": round(sim, 3),
            }

        # SQLite fallback for unit tests
        stmt = select(ProductDisplacementPlaybook).where(
            ProductDisplacementPlaybook.tenant_id == tenant_id,
            ProductDisplacementPlaybook.our_product_code == our_product_code,
            ProductDisplacementPlaybook.target_type == target_type,
            ProductDisplacementPlaybook.is_active == True,
        )
        res = await self.db.execute(stmt)
        playbooks = res.scalars().all()
        if not playbooks:
            return None

        best_pb = None
        best_sim = -1.0
        for pb in playbooks:
            sim = 0.0
            emb = pb.embedding
            if isinstance(emb, list) and len(emb) == len(query_vec):
                dot = sum(a * b for a, b in zip(query_vec, emb))
                nq = math.sqrt(sum(a * a for a in query_vec)) or 1.0
                ne = math.sqrt(sum(b * b for b in emb)) or 1.0
                sim = dot / (nq * ne)
            kws = [k.lower() for k in (pb.trigger_keywords or [])]
            if any(k in normalized_text for k in kws):
                sim = max(sim, 0.88)
            if sim > best_sim:
                best_sim = sim
                best_pb = pb

        if not best_pb:
            return None
        return {
            "playbook_id": str(best_pb.playbook_id),
            "objection_category": best_pb.objection_category,
            "pitch_flaw_diagnosis": best_pb.pitch_flaw_diagnosis,
            "line_1_acknowledge": best_pb.line_1_acknowledge,
            "line_2_reframe": best_pb.line_2_reframe,
            "line_3_micro_close": best_pb.line_3_micro_close,
            "similarity": round(best_sim, 3),
        }

    async def create_rejection_log(self, log_data: Dict[str, Any]) -> str:
        log = RepRejectionLog(
            tenant_id=log_data["tenant_id"],
            rep_user_id=log_data["rep_user_id"],
            queue_id=log_data.get("queue_id"),
            fsm_visit_id=log_data.get("fsm_visit_id"),
            our_product_code=log_data["our_product_code"],
            target_type=log_data["target_type"],
            action_trigger=log_data["action_trigger"],
            detected_mode=log_data["detected_mode"],
            raw_input_text=log_data["raw_input_text"],
            matched_playbook_id=log_data.get("matched_playbook_id"),
            match_confidence=log_data["match_confidence"],
            curator_status=log_data["curator_status"],
        )
        self.db.add(log)
        await self.db.flush()
        return str(log.log_id)

    async def update_log_feedback(
        self, log_id: uuid.UUID, tenant_id: uuid.UUID, rep_user_id: uuid.UUID, feedback: str
    ) -> bool:
        stmt = select(RepRejectionLog).where(
            RepRejectionLog.log_id == log_id,
            RepRejectionLog.tenant_id == tenant_id,
            RepRejectionLog.rep_user_id == rep_user_id,
        )
        res = await self.db.execute(stmt)
        row = res.scalars().first()
        if not row:
            return False
        row.rep_outcome_feedback = feedback
        await self.db.flush()
        return True


class PrivateCoachingRepoImpl(IPrivateCoachingRepo):
    """Rep-locked repository storing only structured coaching takeaways (zero audio/transcript)."""
    def __init__(self, db: AsyncSession):
        self.db = db

    async def save_private_note(self, note_data: Dict[str, Any]) -> Dict[str, Any]:
        row = RepPrivateCoachingNote(
            tenant_id=note_data["tenant_id"],
            rep_user_id=note_data["rep_user_id"],
            queue_id=note_data["queue_id"],
            client_name=note_data["client_name"],
            our_product_code=note_data["our_product_code"],
            duration_seconds=note_data["duration_seconds"],
            coverage_score=note_data["coverage_score"],
            what_went_well=json.dumps(note_data["what_went_well"]),
            missed_brief_points=json.dumps(note_data["missed_brief_points"]),
            personal_improvement_tip=note_data["personal_improvement_tip"],
        )
        self.db.add(row)
        await self.db.flush()
        return self._serialize(row)

    async def get_latest_note_for_visit(
        self, tenant_id: uuid.UUID, rep_user_id: uuid.UUID, queue_id: uuid.UUID
    ) -> Optional[Dict[str, Any]]:
        stmt = (
            select(RepPrivateCoachingNote)
            .where(
                RepPrivateCoachingNote.tenant_id == tenant_id,
                RepPrivateCoachingNote.rep_user_id == rep_user_id,
                RepPrivateCoachingNote.queue_id == queue_id,
            )
            .order_by(RepPrivateCoachingNote.created_at.desc())
        )
        row = (await self.db.execute(stmt)).scalars().first()
        return self._serialize(row) if row else None

    @staticmethod
    def _serialize(row: RepPrivateCoachingNote) -> Dict[str, Any]:
        return {
            "coaching_id": str(row.coaching_id),
            "queue_id": str(row.queue_id) if row.queue_id else None,
            "client_name": row.client_name,
            "our_product_code": row.our_product_code,
            "duration_seconds": row.duration_seconds,
            "coverage_score": float(row.coverage_score),
            "what_went_well": json.loads(row.what_went_well or "[]"),
            "missed_brief_points": json.loads(row.missed_brief_points or "[]"),
            "personal_improvement_tip": row.personal_improvement_tip,
            "privacy_badge": "Private to You Only • Audio Not Stored",
            "created_at": row.created_at.isoformat() if row.created_at else None,
        }
