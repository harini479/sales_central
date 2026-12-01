"use client";

import { Suspense, useCallback, useEffect, useRef, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import {
  BriefcaseMedical,
  CheckCircle2,
  Layers,
  LogOut,
  MessageSquare,
  Plus,
  RefreshCw,
  Send,
  Sparkles,
  ThumbsUp,
  Edit3,
  CalendarCheck,
  WifiOff,
} from "lucide-react";
import {
  AuthSession,
  PrivateDebriefResponse,
  RepBriefResponse,
  RepChatOption,
  RepDecomposeResponse,
  clearStoredSession,
  getStoredSession,
  repChatMessageApi,
  repCompleteVisitApi,
  repConfirmIncumbentApi,
  repGetPrivateDebriefApi,
  repGetTodayDeckApi,
  repLogFeedbackApi,
} from "@/lib/api";
import RepPitchDeck from "@/components/RepPitchDeck";
import RepPrivateCoachModal, {
  flushOfflineDebriefQueue,
  getOfflineDebriefQueueKey,
  readOfflineDebriefQueue,
} from "@/components/RepPrivateCoachModal";

const OBJECTION_CHIPS = [
  "already writing Brand X",
  "rate ekkuva",
  "nausea vastundi",
  "patients return avvara",
  "PTR & bonus slab?",
  "stock slow",
];

interface ChatEntry {
  id: string;
  sender: "bot" | "user";
  text: string;
  coachResult?: RepDecomposeResponse | null;
  options?: RepChatOption[];
}

function RepPitchDeckWorkspace() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const isEmbedded = searchParams.get("embed") === "1";

  const [auth, setAuth] = useState<AuthSession | null>(null);
  const [shiftState, setShiftState] = useState("DEMO_FALLBACK");
  const [cards, setCards] = useState<RepBriefResponse[]>([]);
  const [activeCardIdx, setActiveCardIdx] = useState(0);
  const [loadingDeck, setLoadingDeck] = useState(true);
  const [isOffline, setIsOffline] = useState(false);

  // Mobile view switch (Deck vs Bot)
  const [mobilePane, setMobilePane] = useState<"deck" | "bot">("deck");

  // Quick Walk-In Form
  const [showWalkIn, setShowWalkIn] = useState(false);
  const [walkInName, setWalkInName] = useState("");
  const [walkInType, setWalkInType] = useState("CLINIC");
  const [walkInProd, setWalkInProd] = useState("ORCA_PROGEST_SR");

  // Co-Pilot Bot State
  const [entries, setEntries] = useState<ChatEntry[]>([]);
  const [pendingAction, setPendingAction] = useState<"A" | "B" | null>(null);
  const [inputText, setInputText] = useState("");
  const [busy, setBusy] = useState(false);
  const [feedbackMap, setFeedbackMap] = useState<Record<string, string>>({});

  // Component 5: Private Rep-Only Meeting Coach state
  const [coachModalOpen, setCoachModalOpen] = useState(false);
  const [debriefMap, setDebriefMap] = useState<Record<string, PrivateDebriefResponse | null>>({});
  const [queuedOfflineCount, setQueuedOfflineCount] = useState(0);

  const bottomRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [entries, busy, pendingAction]);

  const loadDeck = useCallback(async (session: AuthSession) => {
    setLoadingDeck(true);
    const todayStr = new Date().toISOString().slice(0, 10);
    const cacheKey = `sc_rep_deck_${session.email}_${todayStr}`;

    try {
      const data = await repGetTodayDeckApi(session.access_token);
      window.localStorage.setItem(cacheKey, JSON.stringify(data));
      setIsOffline(false);
      setShiftState(data.shift_state);
      setCards(data.cards || []);
      setActiveCardIdx(0);
      setEntries([
        {
          id: `bot-welcome-${Date.now()}`,
          sender: "bot",
          text: `${data.greeting} Swipe through your 4 Pitch Deck cards on the left, or ask me any product/slab question directly below.`,
          options: [
            {
              id: "Q_PTR",
              label: "Vizag Hospital PTR & Bonus?",
              action: "DIRECT_ASK",
            },
            {
              id: "Q_CHEM",
              label: "MedPlus Chemist Slab?",
              action: "DIRECT_ASK",
            },
            {
              id: "Q_IVF",
              label: "IVF Patient Return Assurance?",
              action: "DIRECT_ASK",
            },
          ],
        },
      ]);
    } catch {
      const cached = window.localStorage.getItem(cacheKey);
      if (cached) {
        const parsed = JSON.parse(cached);
        setIsOffline(true);
        setShiftState(parsed.shift_state || "DEMO_FALLBACK");
        setCards(parsed.cards || []);
        setEntries([
          {
            id: `bot-offline-${Date.now()}`,
            sender: "bot",
            text: "Loaded your 4 Pitch Deck cards from offline basement cache.",
          },
        ]);
      }
    } finally {
      setLoadingDeck(false);
    }
  }, []);

  useEffect(() => {
    const stored = getStoredSession();
    if (!stored?.access_token) {
      router.replace("/login");
      return;
    }
    if (stored.role !== "INTERNAL_FIELD_REP") {
      router.replace("/chat");
      return;
    }
    setAuth(stored);
    loadDeck(stored);
  }, [router, loadDeck]);

  const activeCard = cards[activeCardIdx] || null;
  const offlineQueueKey = auth
    ? getOfflineDebriefQueueKey(auth.access_token, auth.email)
    : "sc_offline_debrief_queue_anon";

  useEffect(() => {
    if (!auth) return;
    setQueuedOfflineCount(readOfflineDebriefQueue(offlineQueueKey).length);

    async function syncQueued() {
      if (!auth) return;
      const synced = await flushOfflineDebriefQueue(auth.access_token, offlineQueueKey);
      setQueuedOfflineCount(readOfflineDebriefQueue(offlineQueueKey).length);
      if (synced.length > 0) {
        setDebriefMap((prev) => {
          const next = { ...prev };
          for (const d of synced) {
            if (d.queue_id) next[d.queue_id] = d;
          }
          return next;
        });
      }
    }

    syncQueued();
    window.addEventListener("online", syncQueued);
    return () => window.removeEventListener("online", syncQueued);
  }, [auth, offlineQueueKey]);

  useEffect(() => {
    if (!auth || !activeCard) return;
    const qid = activeCard.queue_id;
    if (debriefMap[qid] !== undefined) return;
    repGetPrivateDebriefApi(auth.access_token, qid)
      .then((res) => {
        setDebriefMap((prev) => ({ ...prev, [qid]: res.debrief }));
      })
      .catch(() => {
        // Ignore offline miss
      });
  }, [auth, activeCard, debriefMap]);

  async function sendToBot(payload: {
    userLabel: string;
    message: string;
    queueId?: string | null;
    action?: string | null;
    selectedChips?: string[];
  }) {
    if (!auth) return;
    setEntries((prev) => [
      ...prev,
      { id: `user-${Date.now()}-${Math.random()}`, sender: "user", text: payload.userLabel },
    ]);
    setBusy(true);
    setPendingAction(null);

    try {
      const res = await repChatMessageApi(auth.access_token, {
        message: payload.message,
        queue_id: payload.queueId !== undefined ? payload.queueId : activeCard?.queue_id,
        action: payload.action ?? null,
        selected_chips: payload.selectedChips,
      });

      if (res.brief_card) {
        // Add or update card in deck if walk-in or switch
        setCards((prev) => {
          const idx = prev.findIndex((c) => c.queue_id === res.brief_card!.queue_id);
          if (idx >= 0) {
            setActiveCardIdx(idx);
            return prev.map((c, i) => (i === idx ? res.brief_card! : c));
          }
          const updated = [...prev, res.brief_card!];
          setActiveCardIdx(updated.length - 1);
          return updated;
        });
      }

      setEntries((prev) => [
        ...prev,
        {
          id: `bot-${Date.now()}-${Math.random()}`,
          sender: "bot",
          text: res.reply_message,
          coachResult: res.coach_result,
          options: res.quick_options,
        },
      ]);
    } catch {
      setEntries((prev) => [
        ...prev,
        {
          id: `bot-err-${Date.now()}`,
          sender: "bot",
          text: "Could not reach Sales Central server. Your 4 Pitch Deck cards remain available offline.",
        },
      ]);
    } finally {
      setBusy(false);
    }
  }

  function handleTriggerActionFromCard(card: RepBriefResponse, action: "A" | "B") {
    setMobilePane("bot");
    setPendingAction(action);
    setEntries((prev) => [
      ...prev,
      {
        id: `user-act-${Date.now()}`,
        sender: "user",
        text:
          action === "A"
            ? `${card.client_name}: Client Asked a Question`
            : `${card.client_name}: Proposal Rejected / Objected`,
      },
      {
        id: `bot-act-${Date.now()}`,
        sender: "bot",
        text:
          action === "A"
            ? `What did ${card.client_name} ask? Tap a quick topic below or type your question.`
            : `Why did ${card.client_name} object? Tap a reason chip or type what happened (EN / Tinglish).`,
      },
    ]);
  }

  async function handleConfirmIncumbent(queueId: string, incumbentName: string) {
    if (!auth) return;
    await repConfirmIncumbentApi(auth.access_token, queueId, incumbentName);
    await loadDeck(auth);
  }

  async function handleMarkCompleted(queueId: string) {
    if (!auth) return;
    await repCompleteVisitApi(auth.access_token, queueId);
    setCards((prev) =>
      prev.map((c) =>
        c.queue_id === queueId ? { ...c, brief_status: "COMPLETED" } : c
      )
    );
  }

  async function handleWalkInSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!walkInName.trim() || busy) return;
    const msg = `walk-in: ${walkInName.trim()}, ${walkInType}, ${walkInProd}`;
    setWalkInName("");
    setShowWalkIn(false);
    await sendToBot({
      userLabel: `Walk-In: ${walkInName.trim() || msg}`,
      message: msg,
      action: "CREATE_WALKIN",
    });
  }

  async function handleTextSubmit(e: React.FormEvent) {
    e.preventDefault();
    const trimmed = inputText.trim();
    if (!trimmed || busy) return;
    setInputText("");
    await sendToBot({
      userLabel: trimmed,
      message: trimmed,
      queueId: activeCard?.queue_id || null,
      action: pendingAction,
    });
  }

  async function handleFeedback(logId: string, choice: "HELPFUL" | "NEEDS_EDIT" | "FOLLOWUP_BOOKED") {
    if (!auth) return;
    try {
      await repLogFeedbackApi(auth.access_token, logId, choice);
      setFeedbackMap((prev) => ({ ...prev, [logId]: choice }));
    } catch {
      // Ignore
    }
  }

  return (
    <div className="min-h-screen bg-[#F8FAFC] pb-8">
      {/* Header Bar */}
      <header className="sticky top-0 z-30 border-b border-slate-200/80 bg-white/95 px-4 py-2.5 backdrop-blur">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center rounded-xl bg-[#0F766E] text-white">
              <BriefcaseMedical className="h-4 w-4" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <span className="text-sm font-semibold text-slate-900">
                  {auth?.user_name || "Field Rep"}
                </span>
                <span className="rounded-full bg-[#E6F4F1] px-2 py-0.5 text-[10px] font-semibold text-[#0F766E]">
                  4-Card Pitch Deck + Co-Pilot
                </span>
              </div>
              <p className="text-[11px] text-slate-500">
                {shiftState}
                {activeCard ? ` • Active Slide: ${activeCard.client_name}` : ""}
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {isOffline && (
              <span className="inline-flex items-center gap-1 rounded-full bg-[#FEF3C7] px-2.5 py-1 text-[11px] font-semibold text-amber-900">
                <WifiOff className="h-3 w-3" /> Cached Deck
              </span>
            )}
            {queuedOfflineCount > 0 && (
              <span className="inline-flex items-center gap-1 rounded-full bg-slate-900 px-2.5 py-1 text-[11px] font-semibold text-teal-200">
                <WifiOff className="h-3 w-3" /> {queuedOfflineCount} Debrief Queued
              </span>
            )}
            <button
              type="button"
              onClick={() => setShowWalkIn((v) => !v)}
              className="inline-flex items-center gap-1 rounded-xl bg-[#0F766E] px-3 py-1.5 text-xs font-semibold text-white hover:bg-[#0d645d]"
            >
              <Plus className="h-3.5 w-3.5" /> Quick Walk-In
            </button>
            <button
              type="button"
              onClick={() => auth && loadDeck(auth)}
              className="inline-flex items-center gap-1 rounded-xl border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
            >
              <RefreshCw className="h-3.5 w-3.5" /> Sync
            </button>
            {!isEmbedded && (
              <button
                type="button"
                onClick={() => {
                  clearStoredSession();
                  router.push("/login");
                }}
                className="inline-flex items-center gap-1 rounded-xl border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-semibold text-slate-600 hover:bg-slate-50"
              >
                <LogOut className="h-3.5 w-3.5" /> Logout
              </button>
            )}
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-7xl p-4 md:p-6">
        {/* Ad-Hoc Walk-In Bar */}
        {showWalkIn && (
          <form
            onSubmit={handleWalkInSubmit}
            className="mb-4 grid gap-2.5 rounded-2xl border border-teal-200 bg-[#E6F4F1]/50 p-3.5 sm:grid-cols-4"
          >
            <input
              type="text"
              required
              value={walkInName}
              onChange={(e) => setWalkInName(e.target.value)}
              placeholder="Walk-In Clinic / Doctor Name..."
              className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs sm:col-span-2"
            />
            <select
              value={walkInType}
              onChange={(e) => setWalkInType(e.target.value)}
              className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs"
            >
              <option value="CLINIC">CLINIC</option>
              <option value="HOSPITAL">HOSPITAL</option>
              <option value="DOCTOR">DOCTOR</option>
              <option value="CHEMIST">CHEMIST</option>
              <option value="DIAGNOSTIC_LAB">DIAGNOSTIC_LAB</option>
            </select>
            <div className="flex gap-2">
              <select
                value={walkInProd}
                onChange={(e) => setWalkInProd(e.target.value)}
                className="flex-1 rounded-xl border border-slate-200 bg-white px-2.5 py-2 text-xs"
              >
                <option value="ORCA_PROGEST_SR">ORCA_PROGEST_SR</option>
                <option value="BABY_IVF_REFERRAL">BABY_IVF_REFERRAL</option>
              </select>
              <button
                type="submit"
                className="rounded-xl bg-[#0F766E] px-3.5 py-2 text-xs font-semibold text-white"
              >
                Add Card
              </button>
            </div>
          </form>
        )}

        {/* Mobile View Switcher */}
        <div className="mb-4 grid grid-cols-2 gap-2 rounded-2xl border border-slate-200 bg-white p-1 lg:hidden">
          <button
            type="button"
            onClick={() => setMobilePane("deck")}
            className={`flex items-center justify-center gap-1.5 rounded-xl py-2 text-xs font-semibold transition ${
              mobilePane === "deck"
                ? "bg-[#0F766E] text-white"
                : "text-slate-600"
            }`}
          >
            <Layers className="h-3.5 w-3.5" />
            Pitch Deck ({cards.length})
          </button>
          <button
            type="button"
            onClick={() => setMobilePane("bot")}
            className={`flex items-center justify-center gap-1.5 rounded-xl py-2 text-xs font-semibold transition ${
              mobilePane === "bot"
                ? "bg-[#0F766E] text-white"
                : "text-slate-600"
            }`}
          >
            <MessageSquare className="h-3.5 w-3.5" />
            Co-Pilot Bot
          </button>
        </div>

        {/* Two-Pane Desktop Workspace: 7 cols Pitch Deck + 5 cols Co-Pilot Bot */}
        <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
          {/* LEFT: Interactive 4-Card Pitch Deck */}
          <section
            className={`lg:col-span-7 ${
              mobilePane === "deck" ? "block" : "hidden lg:block"
            }`}
          >
            {loadingDeck ? (
              <div className="rounded-3xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500">
                Loading today&apos;s 4-Card Pitch Deck...
              </div>
            ) : (
              <RepPitchDeck
                cards={cards}
                activeIndex={activeCardIdx}
                onSelectIndex={(idx) => setActiveCardIdx(idx)}
                onTriggerAction={handleTriggerActionFromCard}
                onConfirmIncumbent={handleConfirmIncumbent}
                onMarkCompleted={handleMarkCompleted}
                onOpenPrivateCoach={() => setCoachModalOpen(true)}
                activePrivateDebrief={activeCard ? (debriefMap[activeCard.queue_id] ?? null) : null}
              />
            )}
          </section>

          {/* RIGHT: FSM Co-Pilot Bot Drawer */}
          <section
            className={`flex h-[calc(100vh-9.5rem)] flex-col overflow-hidden rounded-3xl border border-slate-200/80 bg-white shadow-sm lg:col-span-5 ${
              mobilePane === "bot" ? "flex" : "hidden lg:flex"
            }`}
          >
            <div className="border-b border-slate-100 bg-[#F8FAFC] px-4 py-3">
              <div className="flex items-center justify-between">
                <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-[#0F766E]">
                  <Sparkles className="h-3.5 w-3.5" />
                  FSM Co-Pilot Bot
                </span>
                {activeCard && (
                  <span className="rounded-full bg-[#E6F4F1] px-2.5 py-0.5 text-[10px] font-semibold text-[#0F766E]">
                    Context: {activeCard.client_name}
                  </span>
                )}
              </div>
            </div>

            <div className="flex-1 space-y-3 overflow-y-auto p-4">
              {entries.map((entry) => (
                <div key={entry.id} className="space-y-2">
                  <div
                    className={`flex ${
                      entry.sender === "user" ? "justify-end" : "justify-start"
                    }`}
                  >
                    <div
                      className={`max-w-[88%] rounded-2xl px-3.5 py-2.5 text-xs leading-relaxed ${
                        entry.sender === "user"
                          ? "bg-[#0F766E] text-white"
                          : "border border-slate-100 bg-[#F8FAFC] text-slate-800"
                      }`}
                    >
                      {entry.text}
                    </div>
                  </div>

                  {entry.coachResult && (
                    <div className="space-y-2 rounded-2xl border border-slate-200 bg-[#F8FAFC] p-3.5">
                      <div className="flex flex-wrap items-center gap-1.5">
                        <span className="rounded-full bg-[#0F766E] px-2.5 py-0.5 text-[10px] font-semibold text-white">
                          Mode: {entry.coachResult.detected_mode}
                        </span>
                        <span
                          className={`rounded-full px-2.5 py-0.5 text-[10px] font-semibold ${
                            entry.coachResult.curator_status === "PENDING_REVIEW"
                              ? "bg-[#FEF3C7] text-amber-900"
                              : "bg-[#E6F4F1] text-[#0F766E]"
                          }`}
                        >
                          {entry.coachResult.curator_status} (
                          {Math.round(entry.coachResult.match_confidence * 100)}%)
                        </span>
                      </div>

                      {entry.coachResult.direct_answer && (
                        <div className="rounded-xl border border-slate-200 bg-white p-2.5 text-xs text-slate-800">
                          <p>
                            <strong>Clinical Edge:</strong>{" "}
                            {entry.coachResult.direct_answer.clinical_fact}
                          </p>
                          <p className="mt-1">
                            <strong>Branch Slab:</strong>{" "}
                            {entry.coachResult.direct_answer.branch_slab}
                          </p>
                        </div>
                      )}

                      {entry.coachResult.adjusted_talk_track && (
                        <div className="space-y-1.5 rounded-xl border border-teal-200 bg-[#E6F4F1]/40 p-2.5 text-xs text-slate-800">
                          <p className="rounded-lg bg-[#FEF3C7]/80 px-2.5 py-1 text-[11px] text-amber-900">
                            <strong>What Went Wrong:</strong>{" "}
                            {entry.coachResult.adjusted_talk_track.what_went_wrong}
                          </p>
                          <p>
                            <strong>1. Acknowledge:</strong>{" "}
                            {entry.coachResult.adjusted_talk_track.line_1_acknowledge}
                          </p>
                          <p>
                            <strong>2. Reframe:</strong>{" "}
                            {entry.coachResult.adjusted_talk_track.line_2_reframe}
                          </p>
                          <p>
                            <strong>3. Micro-Close:</strong>{" "}
                            {entry.coachResult.adjusted_talk_track.line_3_micro_close}
                          </p>
                        </div>
                      )}

                      {entry.coachResult.log_id && (
                        <div className="flex flex-wrap items-center gap-1.5 pt-1">
                          {(
                            [
                              { id: "HELPFUL", label: "Helpful", icon: ThumbsUp },
                              { id: "FOLLOWUP_BOOKED", label: "Follow-up", icon: CalendarCheck },
                              { id: "NEEDS_EDIT", label: "Needs Edit", icon: Edit3 },
                            ] as const
                          ).map((fb) => {
                            const Icon = fb.icon;
                            const active = feedbackMap[entry.coachResult!.log_id] === fb.id;
                            return (
                              <button
                                key={fb.id}
                                type="button"
                                onClick={() =>
                                  entry.coachResult?.log_id &&
                                  handleFeedback(entry.coachResult.log_id, fb.id)
                                }
                                className={`inline-flex items-center gap-1 rounded-lg border px-2 py-1 text-[10px] font-semibold ${
                                  active
                                    ? "border-[#0F766E] bg-[#0F766E] text-white"
                                    : "border-slate-200 bg-white text-slate-700"
                                }`}
                              >
                                {active ? (
                                  <CheckCircle2 className="h-3 w-3" />
                                ) : (
                                  <Icon className="h-3 w-3" />
                                )}
                                {fb.label}
                              </button>
                            );
                          })}
                        </div>
                      )}
                    </div>
                  )}

                  {entry.options && entry.options.length > 0 && (
                    <div className="flex flex-wrap gap-1.5">
                      {entry.options.map((opt) => (
                        <button
                          key={opt.id}
                          type="button"
                          disabled={busy}
                          onClick={() => {
                            if (opt.action === "SELECT_VISIT" && opt.queue_id) {
                              const idx = cards.findIndex((c) => c.queue_id === opt.queue_id);
                              if (idx >= 0) setActiveCardIdx(idx);
                            } else {
                              sendToBot({
                                userLabel: opt.label,
                                message: opt.label,
                                queueId: opt.queue_id || activeCard?.queue_id || null,
                                action:
                                  opt.action === "PROMPT_ACTION_A"
                                    ? "A"
                                    : opt.action === "PROMPT_ACTION_B"
                                    ? "B"
                                    : null,
                              });
                            }
                          }}
                          className="rounded-full border border-teal-200 bg-[#E6F4F1]/60 px-2.5 py-1 text-[11px] font-semibold text-[#0F766E] hover:bg-[#E6F4F1]"
                        >
                          {opt.label}
                        </button>
                      ))}
                    </div>
                  )}
                </div>
              ))}

              {pendingAction && (
                <div className="flex flex-wrap gap-1.5 rounded-2xl border border-teal-100 bg-[#E6F4F1]/30 p-2.5">
                  {OBJECTION_CHIPS.map((chip) => (
                    <button
                      key={chip}
                      type="button"
                      disabled={busy}
                      onClick={() =>
                        sendToBot({
                          userLabel: chip,
                          message: chip,
                          queueId: activeCard?.queue_id || null,
                          action: pendingAction,
                          selectedChips: [chip],
                        })
                      }
                      className="rounded-full border border-slate-200 bg-white px-2.5 py-1 text-[11px] font-medium text-slate-700 hover:border-[#0F766E]"
                    >
                      {chip}
                    </button>
                  ))}
                </div>
              )}

              <div ref={bottomRef} />
            </div>

            <form
              onSubmit={handleTextSubmit}
              className="flex items-center gap-2 border-t border-slate-100 bg-white p-2.5"
            >
              <input
                type="text"
                value={inputText}
                onChange={(e) => setInputText(e.target.value)}
                disabled={busy}
                placeholder={
                  activeCard
                    ? `Ask about ${activeCard.client_name} or type objection...`
                    : "Ask any product / slab question..."
                }
                className="flex-1 rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs text-slate-900 outline-none focus:border-[#0F766E] focus:bg-white"
              />
              <button
                type="submit"
                disabled={busy || !inputText.trim()}
                className="inline-flex items-center gap-1 rounded-xl bg-[#0F766E] px-3.5 py-2 text-xs font-semibold text-white hover:bg-[#0d645d] disabled:opacity-50"
              >
                <Send className="h-3.5 w-3.5" />
                {busy ? "..." : "Send"}
              </button>
            </form>
          </section>
        </div>
      </main>

      {coachModalOpen && auth && activeCard && (
        <RepPrivateCoachModal
          card={activeCard}
          token={auth.access_token}
          queueStorageKey={offlineQueueKey}
          existingDebrief={debriefMap[activeCard.queue_id] ?? null}
          onClose={() => setCoachModalOpen(false)}
          onDebriefSaved={(saved) =>
            setDebriefMap((prev) => ({ ...prev, [activeCard.queue_id]: saved }))
          }
          onQueuedOffline={() =>
            setQueuedOfflineCount(readOfflineDebriefQueue(offlineQueueKey).length)
          }
        />
      )}
    </div>
  );
}

export default function FieldRepPage() {
  return (
    <Suspense
      fallback={
        <div className="flex min-h-screen items-center justify-center bg-[#F8FAFC] text-xs text-slate-500">
          Loading 4-Card Pitch Deck...
        </div>
      }
    >
      <RepPitchDeckWorkspace />
    </Suspense>
  );
}
