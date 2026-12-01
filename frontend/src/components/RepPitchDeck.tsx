"use client";

import { useState, useRef } from "react";
import {
  AlertTriangle,
  Check,
  ChevronLeft,
  ChevronRight,
  Clock,
  Copy,
  Eye,
  EyeOff,
  Layers,
  Lock,
  Mic,
  ShieldCheck,
} from "lucide-react";
import { PrivateDebriefResponse, RepBriefResponse } from "@/lib/api";

const INCUMBENT_OPTIONS = [
  "Competitor Brand X (Twice-Daily)",
  "City Fertility Center",
  "Duphaston 10mg",
  "Susten 200mg",
];

interface RepPitchDeckProps {
  cards: RepBriefResponse[];
  activeIndex: number;
  onSelectIndex: (idx: number) => void;
  onTriggerAction: (card: RepBriefResponse, action: "A" | "B") => void;
  onConfirmIncumbent: (queueId: string, incumbentName: string) => Promise<void>;
  onMarkCompleted?: (queueId: string) => Promise<void>;
  onOpenPrivateCoach?: (card: RepBriefResponse) => void;
  activePrivateDebrief?: PrivateDebriefResponse | null;
}

export default function RepPitchDeck({
  cards,
  activeIndex,
  onSelectIndex,
  onTriggerAction,
  onConfirmIncumbent,
  onMarkCompleted,
  onOpenPrivateCoach,
  activePrivateDebrief,
}: RepPitchDeckProps) {
  const [slabRevealed, setSlabRevealed] = useState(false);
  const [copiedCardId, setCopiedCardId] = useState<string | null>(null);
  const [editingCompetitor, setEditingCompetitor] = useState(false);
  const [customIncumbent, setCustomIncumbent] = useState("");
  const touchStartX = useRef<number | null>(null);

  if (!cards || cards.length === 0) {
    return (
      <div className="flex h-full flex-col items-center justify-center rounded-3xl border border-slate-200/80 bg-white p-8 text-center shadow-sm">
        <div className="mb-3 flex h-12 w-12 items-center justify-center rounded-2xl bg-[#E6F4F1] text-[#0F766E]">
          <Layers className="h-6 w-6" />
        </div>
        <h3 className="text-base font-semibold text-slate-900">
          No Pitch Cards Queued Yet
        </h3>
        <p className="mt-1.5 max-w-xs text-xs text-slate-500">
          Tap &ldquo;+ Quick Walk-In&rdquo; above or ask the Co-Pilot Bot to build an instant 30-second pitch card.
        </p>
      </div>
    );
  }

  const safeIdx = Math.min(activeIndex, cards.length - 1);
  const card = cards[safeIdx];

  function goToCard(idx: number) {
    if (idx < 0 || idx >= cards.length) return;
    setSlabRevealed(false); // Always re-mask margin when switching cards
    setEditingCompetitor(false);
    onSelectIndex(idx);
  }

  function handleTouchStart(e: React.TouchEvent) {
    touchStartX.current = e.touches[0].clientX;
  }

  function handleTouchEnd(e: React.TouchEvent) {
    if (touchStartX.current === null) return;
    const diff = touchStartX.current - e.changedTouches[0].clientX;
    if (diff > 50 && safeIdx < cards.length - 1) {
      goToCard(safeIdx + 1);
    } else if (diff < -50 && safeIdx > 0) {
      goToCard(safeIdx - 1);
    }
    touchStartX.current = null;
  }

  async function handleCopyOpener(text: string) {
    try {
      await navigator.clipboard.writeText(text);
      setCopiedCardId(card.queue_id);
      setTimeout(() => setCopiedCardId(null), 1800);
    } catch {
      // Ignore
    }
  }

  return (
    <div className="flex flex-col space-y-3.5">
      {/* Deck Slide Selector Pills */}
      <div className="flex items-center gap-2 overflow-x-auto pb-1">
        {cards.map((c, idx) => {
          const active = idx === safeIdx;
          return (
            <button
              key={c.queue_id}
              type="button"
              onClick={() => goToCard(idx)}
              className={`flex shrink-0 items-center gap-2 rounded-2xl border px-3 py-2 text-left transition ${
                active
                  ? "border-[#0F766E] bg-[#0F766E] text-white shadow-sm"
                  : "border-slate-200 bg-white text-slate-700 hover:border-teal-300"
              }`}
            >
              <span className="text-[11px] font-bold">
                0{idx + 1}
              </span>
              <span className="text-xs font-semibold">{c.client_name}</span>
              {c.priority_flag === "URGENT" && (
                <span
                  className={`rounded-full px-1.5 py-0.5 text-[9px] font-bold ${
                    active
                      ? "bg-red-200 text-red-900"
                      : "bg-[#FEE2E2] text-red-800"
                  }`}
                >
                  URGENT
                </span>
              )}
              {c.priority_flag === "HIGH" && (
                <span
                  className={`rounded-full px-1.5 py-0.5 text-[9px] font-bold ${
                    active
                      ? "bg-amber-200 text-amber-900"
                      : "bg-[#FEF3C7] text-amber-900"
                  }`}
                >
                  HIGH
                </span>
              )}
            </button>
          );
        })}
      </div>

      {/* Main Pitch Deck Slide Card */}
      <div
        onTouchStart={handleTouchStart}
        onTouchEnd={handleTouchEnd}
        className="rounded-3xl border border-slate-200/90 bg-white p-5 shadow-md shadow-slate-200/40"
      >
        {/* Slide Top Ribbon */}
        <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-100 pb-4">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <span className="rounded-lg bg-[#E6F4F1] px-2 py-0.5 text-[11px] font-bold text-[#0F766E]">
                CARD {safeIdx + 1} / {cards.length}
              </span>
              <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-[11px] font-semibold text-slate-700">
                {card.target_type} • {card.lead_stage}
              </span>
              <span className="rounded-full bg-teal-50 px-2.5 py-0.5 text-[11px] font-semibold text-[#0F766E]">
                {card.our_product_code}
              </span>
            </div>
            <h2 className="mt-2 text-xl font-bold tracking-tight text-slate-900">
              {card.client_name}
            </h2>
            <div className="mt-1 flex flex-wrap items-center gap-2 text-xs text-slate-500">
              <span className="inline-flex items-center gap-1 font-semibold text-[#0F766E]">
                <Clock className="h-3.5 w-3.5" />
                {card.read_time_seconds}s Read ({card.word_count} words)
              </span>
              <span>•</span>
              <span>Intel: {card.enrichment_source}</span>
              <button
                type="button"
                onClick={() => setEditingCompetitor((v) => !v)}
                className="ml-1 rounded-lg border border-slate-200 px-2 py-0.5 text-[11px] font-semibold text-slate-600 hover:border-[#0F766E] hover:text-[#0F766E]"
              >
                Edit Competitor
              </button>
              {onMarkCompleted && (
                <button
                  type="button"
                  disabled={card.brief_status === "COMPLETED"}
                  onClick={() => onMarkCompleted(card.queue_id)}
                  className={`rounded-lg border px-2 py-0.5 text-[11px] font-semibold ${
                    card.brief_status === "COMPLETED"
                      ? "border-emerald-200 bg-emerald-50 text-emerald-700"
                      : "border-slate-200 text-slate-600 hover:border-[#0F766E] hover:text-[#0F766E]"
                  }`}
                >
                  {card.brief_status === "COMPLETED" ? "Visited ✓" : "Mark Visited"}
                </button>
              )}
            </div>
          </div>

          {/* Prev / Next Deck Controls */}
          <div className="flex items-center gap-1.5">
            <button
              type="button"
              disabled={safeIdx === 0}
              onClick={() => goToCard(safeIdx - 1)}
              aria-label="Previous card"
              className="rounded-xl border border-slate-200 bg-[#F8FAFC] p-2 text-slate-700 transition hover:border-[#0F766E] hover:text-[#0F766E] disabled:opacity-35"
            >
              <ChevronLeft className="h-4 w-4" />
            </button>
            <button
              type="button"
              disabled={safeIdx === cards.length - 1}
              onClick={() => goToCard(safeIdx + 1)}
              aria-label="Next card"
              className="rounded-xl border border-slate-200 bg-[#F8FAFC] p-2 text-slate-700 transition hover:border-[#0F766E] hover:text-[#0F766E] disabled:opacity-35"
            >
              <ChevronRight className="h-4 w-4" />
            </button>
          </div>
        </div>

        {/* Optional Competitor Override Chips */}
        {editingCompetitor && (
          <div className="mt-4 rounded-2xl border border-amber-200 bg-[#FEF3C7]/60 p-3.5">
            <p className="mb-2 text-xs font-semibold text-amber-900">
              Confirm Competitor Used at {card.client_name}:
            </p>
            <div className="flex flex-wrap gap-1.5">
              {INCUMBENT_OPTIONS.map((inc) => (
                <button
                  key={inc}
                  type="button"
                  onClick={async () => {
                    await onConfirmIncumbent(card.queue_id, inc);
                    setEditingCompetitor(false);
                  }}
                  className="rounded-full border border-amber-300 bg-white px-3 py-1 text-xs font-medium text-slate-800 hover:border-[#0F766E]"
                >
                  {inc}
                </button>
              ))}
            </div>
            <div className="mt-2.5 flex gap-2">
              <input
                type="text"
                value={customIncumbent}
                onChange={(e) => setCustomIncumbent(e.target.value)}
                placeholder="Or type competitor name..."
                className="flex-1 rounded-xl border border-amber-200 bg-white px-3 py-1.5 text-xs"
              />
              <button
                type="button"
                onClick={async () => {
                  if (!customIncumbent.trim()) return;
                  await onConfirmIncumbent(card.queue_id, customIncumbent.trim());
                  setCustomIncumbent("");
                  setEditingCompetitor(false);
                }}
                className="rounded-xl bg-[#0F766E] px-3.5 py-1.5 text-xs font-semibold text-white"
              >
                Save
              </button>
            </div>
          </div>
        )}

        {/* 4 Pitch Card Quadrants */}
        <div className="mt-4 grid gap-3 sm:grid-cols-2">
          {card.bullets.map((b, idx) => {
            const isMasked = Boolean(b.masked_by_default);
            const isOpener = idx === 2;
            return (
              <div
                key={idx}
                className={`rounded-2xl border p-4 transition ${
                  isMasked
                    ? "border-teal-200 bg-[#E6F4F1]/45"
                    : isOpener
                    ? "border-teal-200/70 bg-teal-50/30"
                    : "border-slate-100 bg-[#F8FAFC]"
                }`}
              >
                <div className="mb-1.5 flex items-center justify-between">
                  <span className="text-[11px] font-bold uppercase tracking-wide text-[#0F766E]">
                    {b.label}
                  </span>

                  {isOpener && (
                    <button
                      type="button"
                      onClick={() => handleCopyOpener(b.text)}
                      className="inline-flex items-center gap-1 rounded-lg bg-white px-2 py-0.5 text-[11px] font-semibold text-[#0F766E] shadow-2xs"
                    >
                      {copiedCardId === card.queue_id ? (
                        <>
                          <Check className="h-3 w-3" /> Copied
                        </>
                      ) : (
                        <>
                          <Copy className="h-3 w-3" /> Copy
                        </>
                      )}
                    </button>
                  )}

                  {isMasked && (
                    <button
                      type="button"
                      onClick={() => setSlabRevealed((v) => !v)}
                      className="inline-flex items-center gap-1 rounded-lg bg-white px-2 py-0.5 text-[11px] font-semibold text-[#0F766E] shadow-2xs"
                    >
                      {slabRevealed ? (
                        <>
                          <EyeOff className="h-3 w-3" /> Hide
                        </>
                      ) : (
                        <>
                          <Eye className="h-3 w-3" /> Reveal
                        </>
                      )}
                    </button>
                  )}
                </div>

                {isMasked && !slabRevealed ? (
                  <button
                    type="button"
                    onClick={() => setSlabRevealed(true)}
                    className="mt-1 w-full rounded-xl border border-dashed border-teal-300 bg-white/80 px-3 py-3 text-left text-xs font-semibold text-[#0F766E]"
                  >
                    🔒 [ Tap to Reveal Vizag Branch Slab &amp; Margin ]
                  </button>
                ) : (
                  <p className="text-xs leading-relaxed text-slate-800">
                    {b.text}
                  </p>
                )}
              </div>
            );
          })}
        </div>

        {/* Slide Pagination Dots + Action A / Action B / Private Coach */}
        <div className="mt-5 space-y-3 border-t border-slate-100 pt-4">
          <div className="grid gap-2.5 sm:grid-cols-2">
            <button
              type="button"
              onClick={() => onTriggerAction(card, "A")}
              className="flex items-center justify-center gap-2 rounded-2xl border border-teal-200 bg-[#E6F4F1]/70 px-4 py-2.5 text-xs font-semibold text-[#0F766E] transition hover:bg-[#E6F4F1]"
            >
              <ShieldCheck className="h-4 w-4" />
              A. Client Asked a Question
            </button>
            <button
              type="button"
              onClick={() => onTriggerAction(card, "B")}
              className="flex items-center justify-center gap-2 rounded-2xl border border-red-200 bg-[#FEE2E2]/70 px-4 py-2.5 text-xs font-semibold text-red-900 transition hover:bg-[#FEE2E2]"
            >
              <AlertTriangle className="h-4 w-4" />
              B. Proposal Rejected / Objected
            </button>
          </div>

          {onOpenPrivateCoach && (
            <button
              type="button"
              onClick={() => onOpenPrivateCoach(card)}
              className="flex w-full items-center justify-between rounded-2xl border border-slate-200 bg-slate-900 px-4 py-2.5 text-xs font-semibold text-white transition hover:bg-slate-800"
            >
              <span className="inline-flex items-center gap-2">
                <Mic className="h-4 w-4 text-teal-300" />
                Private Meeting Coach (Self-Debrief)
              </span>
              <span className="inline-flex items-center gap-1 text-[10px] font-medium text-teal-200">
                <Lock className="h-3 w-3" />
                {activePrivateDebrief
                  ? `Saved (${Math.round(activePrivateDebrief.coverage_score * 100)}%)`
                  : "Audio Not Stored"}
              </span>
            </button>
          )}

          {activePrivateDebrief && (
            <div className="rounded-2xl border border-slate-200 bg-[#F8FAFC] p-3.5 text-xs">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="inline-flex items-center gap-1 font-bold text-[#0F766E]">
                  <Lock className="h-3.5 w-3.5" />
                  {activePrivateDebrief.privacy_badge}
                </span>
                <span className="rounded-full bg-[#E6F4F1] px-2 py-0.5 text-[10px] font-bold text-[#0F766E]">
                  {Math.round(activePrivateDebrief.coverage_score * 100)}% Coverage
                </span>
              </div>
              <p className="mt-2 text-slate-700">
                <strong>Tip:</strong> {activePrivateDebrief.personal_improvement_tip}
              </p>
            </div>
          )}

          <div className="flex items-center justify-center gap-2">
            {cards.map((c, idx) => (
              <button
                key={c.queue_id}
                type="button"
                aria-label={`Go to card ${idx + 1}`}
                onClick={() => goToCard(idx)}
                className={`h-2 rounded-full transition-all ${
                  idx === safeIdx ? "w-6 bg-[#0F766E]" : "w-2 bg-slate-200 hover:bg-slate-300"
                }`}
              />
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
