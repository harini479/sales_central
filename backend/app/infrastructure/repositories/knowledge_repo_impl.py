import asyncio
import math
import uuid
from typing import Optional, List, Dict, Any
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, text
from app.infrastructure.models.knowledge import (
    Specialization, Condition, TreatmentPlan, TreatmentPlanStep, HierarchyNode, RagChunk, CommercialSlab
)
from app.domain.interfaces.knowledge_repo import IConditionRepo, IRagRepo, ISlabRepo
from app.infrastructure.local_embedder import get_local_embedding

class ConditionRepoImpl(IConditionRepo):
    def __init__(self, session: AsyncSession):
        self.session = session

    async def match_condition(self, text_query: str, slots: Dict[str, Any]) -> Optional[Condition]:
        slot_fragments = [
            str(slots.get("primary_complaint") or ""),
            str(slots.get("symptom_location") or ""),
            str(slots.get("associated_symptoms") or ""),
            str(slots.get("duration_and_stage") or ""),
            text_query or ""
        ]
        clean_text = " ".join(slot_fragments).lower()

        stmt = select(Condition).where(Condition.approval_status == "APPROVED")
        result = await self.session.execute(stmt)
        conditions = result.scalars().all()

        best_cond = None
        best_score = 0
        for cond in conditions:
            score = 0
            if cond.canonical_name.lower() in clean_text:
                score += 3
            for syn in (cond.synonyms or []):
                if syn.lower() in clean_text:
                    score += 2
            for kw in (cond.tinglish_keywords or []):
                if kw.lower() in clean_text:
                    score += 2
            if score > best_score:
                best_score = score
                best_cond = cond

        if best_cond:
            return best_cond

        return conditions[0] if conditions else None

    async def get_by_id(self, condition_id: uuid.UUID) -> Optional[Condition]:
        stmt = select(Condition).where(Condition.condition_id == condition_id)
        result = await self.session.execute(stmt)
        return result.scalars().first()

    async def get_specialization_code(self, specialization_id: uuid.UUID) -> str:
        stmt = select(Specialization.code).where(Specialization.specialization_id == specialization_id)
        result = await self.session.execute(stmt)
        code = result.scalars().first()
        return code or "PARENTHOOD"

    async def get_care_loop_steps(self, condition_id: uuid.UUID) -> List[TreatmentPlanStep]:
        stmt = (
            select(TreatmentPlanStep)
            .join(TreatmentPlan, TreatmentPlanStep.plan_id == TreatmentPlan.plan_id)
            .where(
                TreatmentPlan.condition_id == condition_id,
                TreatmentPlan.approval_status == "APPROVED"
            )
            .order_by(TreatmentPlanStep.step_number)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

class RagRepoImpl(IRagRepo):
    def __init__(self, session: AsyncSession):
        self.session = session

    async def retrieve_hierarchical_chunks(
        self,
        query: str,
        condition_id: Optional[uuid.UUID] = None,
        visibility_tier: str = "affiliate_public",
        min_similarity: float = 0.35
    ) -> List[Dict[str, Any]]:
        # Compute local L2-normalized embedding off the event loop
        query_vec = await asyncio.to_thread(get_local_embedding, query or "health guidance")

        dialect_name = self.session.bind.dialect.name if self.session.bind else "sqlite"

        if dialect_name == "postgresql":
            vec_literal = "[" + ",".join(f"{v:.6f}" for v in query_vec) + "]"
            cond_filter = "AND c.condition_id = :condition_id" if condition_id else ""
            sql = text(f"""
                SELECT
                    rc.chunk_id::text,
                    rc.chunk_text,
                    hn.parent_narrative,
                    hn.order_index,
                    COALESCE(1 - (rc.embedding <=> CAST(:qvec AS vector)), 0.0) AS vec_sim,
                    COALESCE(ts_rank_cd(rc.tsv_lexical, plainto_tsquery('english', :qtext)), 0.0) AS lex_rank
                FROM rag_chunks rc
                JOIN hierarchy_nodes hn ON rc.node_id = hn.node_id
                JOIN conditions c ON hn.condition_id = c.condition_id
                WHERE c.approval_status = 'APPROVED'
                  AND hn.visibility_tier = :visibility_tier
                  {cond_filter}
                ORDER BY
                    (0.75 * COALESCE(1 - (rc.embedding <=> CAST(:qvec AS vector)), 0.0) +
                     0.25 * LEAST(COALESCE(ts_rank_cd(rc.tsv_lexical, plainto_tsquery('english', :qtext)), 0.0), 1.0)) DESC,
                    hn.order_index ASC
                LIMIT 5;
            """)
            params: Dict[str, Any] = {
                "qvec": vec_literal,
                "qtext": query or "",
                "visibility_tier": visibility_tier
            }
            if condition_id:
                params["condition_id"] = str(condition_id)

            result = await self.session.execute(sql, params)
            rows = result.fetchall()
            chunks = []
            for row in rows:
                vec_sim = float(row[4] or 0.0)
                lex_rank = float(row[5] or 0.0)
                if vec_sim >= min_similarity or lex_rank > 0.0 or condition_id is not None:
                    chunks.append({
                        "chunk_id": row[0],
                        "chunk_text": row[1],
                        "parent_narrative": row[2],
                        "order_index": row[3],
                        "similarity": round(vec_sim, 4),
                        "lexical_rank": round(lex_rank, 4)
                    })
            return chunks

        # SQLite fallback for offline unit tests (enforces APPROVED filter & cosine math in Python)
        stmt = (
            select(
                RagChunk.chunk_id,
                RagChunk.chunk_text,
                HierarchyNode.parent_narrative,
                HierarchyNode.order_index,
                RagChunk.embedding
            )
            .join(HierarchyNode, RagChunk.node_id == HierarchyNode.node_id)
            .join(Condition, HierarchyNode.condition_id == Condition.condition_id)
            .where(
                Condition.approval_status == "APPROVED",
                HierarchyNode.visibility_tier == visibility_tier
            )
            .order_by(HierarchyNode.order_index)
        )
        if condition_id:
            stmt = stmt.where(HierarchyNode.condition_id == condition_id)

        result = await self.session.execute(stmt)
        rows = result.all()

        chunks = []
        for chunk_id, chunk_text, parent_narrative, order_index, emb in rows:
            sim = 0.85
            if isinstance(emb, list) and len(emb) == len(query_vec):
                dot = sum(a * b for a, b in zip(query_vec, emb))
                norm_q = math.sqrt(sum(a * a for a in query_vec)) or 1.0
                norm_e = math.sqrt(sum(b * b for b in emb)) or 1.0
                sim = round(dot / (norm_q * norm_e), 4)
            chunks.append({
                "chunk_id": str(chunk_id),
                "parent_narrative": parent_narrative,
                "chunk_text": chunk_text,
                "order_index": order_index,
                "similarity": sim
            })
        return chunks

class SlabRepoImpl(ISlabRepo):
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_slabs_for_condition(
        self,
        condition_id: uuid.UUID,
        visibility_tier: str = "affiliate_public"
    ) -> List[Dict[str, Any]]:
        stmt = select(CommercialSlab).where(
            CommercialSlab.condition_id == condition_id,
            CommercialSlab.visibility_tier == visibility_tier,
            CommercialSlab.is_active == True
        )
        result = await self.session.execute(stmt)
        slabs = result.scalars().all()

        return [
            {
                "item_name": s.item_name,
                "walk_in_rate": float(s.walk_in_rate),
                "affiliate_rate": float(s.affiliate_rate),
                "internal_margin": None if visibility_tier == "affiliate_public" else (float(s.internal_margin) if s.internal_margin else None)
            }
            for s in slabs
        ]
