"use client";

import { useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import {
  Send,
  PlusCircle,
  LogOut,
  Copy,
  Check,
  AlertOctagon,
  UserPlus,
  Search,
  MessageSquareHeart,
  Sparkles,
  FileEdit,
  Eye,
  SkipForward,
} from "lucide-react";
import {
  AuthSession,
  QuickOption,
  DirectAnswer,
  TalkTrackBundle,
  RoutingMatchResponse,
  RxOverrideResponse,
  SavedPlanData,
  getStoredSession,
  clearStoredSession,
  chatStartApi,
  chatIntakeApi,
  chatConditionApi,
  routingMatchApi,
} from "@/lib/api";
import RightWorkspacePane from "@/components/RightWorkspacePane";
import RxOverrideModal from "@/components/RxOverrideModal";

interface ChatMessage {
  id: string;
  sender: "bot" | "user";
  text: string;
  isEmergency?: boolean;
  emergencyTitle?: string;
}

export default function ChatWorkspacePage() {
  const router = useRouter();
  const [auth, setAuth] = useState<AuthSession | null>(null);
  const [language, setLanguage] = useState<"EN" | "TINGLISH">("EN");
  const [copiedSlug, setCopiedSlug] = useState(false);

  // Conversation State
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [quickOptions, setQuickOptions] = useState<QuickOption[]>([]);
  const [selectedOption, setSelectedOption] = useState<
    "NEW_PATIENT" | "EXISTING_PATIENT" | "FEEDBACK" | null
  >(null);
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [convState, setConvState] = useState<string>("START");
  const [inputValue, setInputValue] = useState("");
  const [busy, setBusy] = useState(false);

  // 7-Slot Progress Tracker
  const [slots, setSlots] = useState<Record<string, unknown>>({});
  const [questionsAsked, setQuestionsAsked] = useState(0);

  // Existing Patient Sub-actions & Family Disambiguation
  const [familyMembers, setFamilyMembers] = useState<
    { patient_id: string; patient_name: string }[]
  >([]);
  const [loadedSavedPlan, setLoadedSavedPlan] = useState<SavedPlanData | null>(
    null
  );
  const [showExistingSubButtons, setShowExistingSubButtons] = useState(false);

  // Feedback Drawer State (Option 3)
  const [recoveryStatus, setRecoveryStatus] = useState("RECOVERED");
  const [discrepancyNotes, setDiscrepancyNotes] = useState("");
  const [serviceFeedback, setServiceFeedback] = useState("");

  // Right Pane State
  const [directAnswer, setDirectAnswer] = useState<DirectAnswer | null>(null);
  const [talkTrack, setTalkTrack] = useState<TalkTrackBundle | null>(null);
  const [routingData, setRoutingData] = useState<RoutingMatchResponse | null>(
    null
  );
  const [rxOverrideResult, setRxOverrideResult] =
    useState<RxOverrideResponse | null>(null);
  const [planVersion, setPlanVersion] = useState(1);
  const [isRxOverridden, setIsRxOverridden] = useState(false);
  const [isZeroLlmReload, setIsZeroLlmReload] = useState(false);
  const [rxModalOpen, setRxModalOpen] = useState(false);

  const initChat = useCallback(async (token: string) => {
    setBusy(true);
    setMessages([]);
    setSelectedOption(null);
    setSessionId(null);
    setConvState("START");
    setSlots({});
    setQuestionsAsked(0);
    setFamilyMembers([]);
    setLoadedSavedPlan(null);
    setShowExistingSubButtons(false);
    setDirectAnswer(null);
    setTalkTrack(null);
    setRoutingData(null);
    setRxOverrideResult(null);
    setPlanVersion(1);
    setIsRxOverridden(false);
    setIsZeroLlmReload(false);

    try {
      const start = await chatStartApi(token);
      setQuickOptions(start.quick_options);
      setMessages([
        {
          id: `bot-${Date.now()}`,
          sender: "bot",
          text: start.greeting,
        },
      ]);
    } catch {
      clearStoredSession();
      router.replace("/login");
    } finally {
      setBusy(false);
    }
  }, [router]);

  useEffect(() => {
    const stored = getStoredSession();
    if (!stored?.access_token) {
      router.replace("/login");
      return;
    }
    setAuth(stored);
    initChat(stored.access_token);
  }, [router, initChat]);

  function appendMessage(
    sender: "bot" | "user",
    text: string,
    extra?: Partial<ChatMessage>
  ) {
    setMessages((prev) => [
      ...prev,
      { id: `${sender}-${Date.now()}-${Math.random()}`, sender, text, ...extra },
    ]);
  }

  function handleSelectOption(opt: QuickOption) {
    setSelectedOption(opt.id);
    setQuickOptions([]);
    appendMessage("user", opt.label);

    if (opt.id === "NEW_PATIENT") {
      setConvState("AWAITING_NEW_PATIENT_INFO");
      appendMessage(
        "bot",
        "Please enter the new patient's Name, 10-digit Phone Number, and 6-digit Pincode (e.g., Lakshmi, 9848011223, 530026)."
      );
    } else if (opt.id === "EXISTING_PATIENT") {
      setConvState("AWAITING_PATIENT_LOOKUP");
      appendMessage(
        "bot",
        "Please enter the returning patient's 10-digit registered phone number."
      );
    } else if (opt.id === "FEEDBACK") {
      setConvState("FEEDBACK_FORM");
      appendMessage(
        "bot",
        "Please fill out the structured Post-Care Outcome & Feedback form below to submit directly to Clinical Curator staging."
      );
    }
  }

  async function handleConditionTurn(messageText: string) {
    if (!auth || !sessionId) return;
    setBusy(true);
    try {
      const res = await chatConditionApi(auth.access_token, {
        session_id: sessionId,
        message: messageText,
        language,
      });

      setSlots(res.current_slots || {});
      setQuestionsAsked(res.questions_asked);

      if (res.action === "RED_FLAG_EMERGENCY") {
        setConvState("RED_FLAG_EMERGENCY");
        appendMessage("bot", res.reply_message, {
          isEmergency: true,
          emergencyTitle:
            res.alert_card?.title || "URGENT: Immediate Medical Emergency",
        });
        return;
      }

      if (res.action === "ASK_QUESTION") {
        setConvState("AWAITING_CONDITION");
        appendMessage("bot", res.reply_message);
        return;
      }

      if (res.action === "LOCK_AND_PROCEED") {
        setConvState("ACTIVE_GUIDANCE");
        appendMessage(
          "bot",
          `Condition locked (${res.direct_answer?.canonical_condition || "Care Pathway"}). Loaded verified care loop, talk-track, and local provider routing on the right.`
        );
        if (res.direct_answer) setDirectAnswer(res.direct_answer);
        if (res.talk_track_bundle) setTalkTrack(res.talk_track_bundle);
        setPlanVersion(1);
        setIsRxOverridden(false);
        setIsZeroLlmReload(false);

        // Automatically run Single-Stop Provider & Lab Routing
        const routing = await routingMatchApi(auth.access_token, {
          session_id: sessionId,
          test_codes: res.direct_answer?.diagnostic_test_codes,
          specialization_code:
            res.direct_answer?.specialization_code || "PARENTHOOD",
        });
        setRoutingData(routing);
      }
    } catch (err) {
      appendMessage(
        "bot",
        `Error: ${err instanceof Error ? err.message : "Failed to process condition"}`
      );
    } finally {
      setBusy(false);
    }
  }

  function hydrateRightPaneFromSavedPlan(plan: SavedPlanData) {
    setDirectAnswer(plan.direct_answer);
    if (plan.talk_track && "field_script" in plan.talk_track) {
      setTalkTrack(plan.talk_track as TalkTrackBundle);
    } else if (plan.talk_track) {
      const legacy = plan.talk_track as {
        script?: string;
        field_talk_track?: string;
      };
      setTalkTrack({
        summary: plan.direct_answer.canonical_condition,
        field_script:
          legacy.field_talk_track ||
          legacy.script ||
          "Consult a registered doctor before testing or medication.",
        clinical_disclaimer:
          "Notice: Doctor consultation required before diagnostic testing or medication.",
        common_objections: [],
      });
    }
    if (
      plan.routed_providers &&
      "routing_mode" in plan.routed_providers
    ) {
      setRoutingData(plan.routed_providers as RoutingMatchResponse);
    }
    setPlanVersion(plan.version);
    setIsRxOverridden(plan.is_overridden_by_rx);
    setIsZeroLlmReload(true);
  }

  async function handleIntakeSubmit(text: string) {
    if (!auth || !selectedOption) return;
    setBusy(true);
    try {
      const res = await chatIntakeApi(auth.access_token, {
        session_id: sessionId,
        selected_option: selectedOption,
        message: text,
      });

      if (res.session_id) setSessionId(res.session_id);
      setConvState(res.conversation_state);
      appendMessage("bot", res.reply_message);

      if (res.family_members && res.family_members.length > 1) {
        setFamilyMembers(res.family_members);
      } else {
        setFamilyMembers([]);
      }

      if (selectedOption === "EXISTING_PATIENT" && res.saved_plan_data) {
        setLoadedSavedPlan(res.saved_plan_data);
        setShowExistingSubButtons(true);
      }
    } catch (err) {
      appendMessage(
        "bot",
        `Error: ${err instanceof Error ? err.message : "Intake error"}`
      );
    } finally {
      setBusy(false);
    }
  }

  async function handleSendMessage(e: React.FormEvent) {
    e.preventDefault();
    const trimmed = inputValue.trim();
    if (!trimmed || busy) return;
    setInputValue("");
    appendMessage("user", trimmed);

    if (
      convState === "AWAITING_CONDITION" &&
      sessionId &&
      selectedOption === "NEW_PATIENT"
    ) {
      await handleConditionTurn(trimmed);
    } else {
      await handleIntakeSubmit(trimmed);
    }
  }

  async function handleFeedbackSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!auth || busy) return;
    const summaryMsg = `Status: ${recoveryStatus} | Rx Changes: ${
      discrepancyNotes || "None"
    } | Notes: ${serviceFeedback || "N/A"}`;
    appendMessage("user", summaryMsg);
    await handleIntakeSubmit(summaryMsg);
    setDiscrepancyNotes("");
    setServiceFeedback("");
  }

  async function handleCopySlug() {
    if (!auth?.referral_slug) return;
    await navigator.clipboard.writeText(auth.referral_slug);
    setCopiedSlug(true);
    setTimeout(() => setCopiedSlug(false), 1800);
  }

  const filledSlotCount = Object.values(slots).filter(
    (v) => v !== null && v !== undefined && v !== ""
  ).length;

  return (
    <div className="flex min-h-screen flex-col bg-[#F8FAFC]">
      {/* Header Bar */}
      <header className="sticky top-0 z-30 border-b border-slate-200/80 bg-white/90 px-4 py-3 backdrop-blur md:px-6">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-[#0F766E] text-white">
              <Sparkles className="h-4 w-4" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <span className="text-sm font-semibold text-slate-900">
                  {auth?.user_name || "Advisor"}
                </span>
                <span className="rounded-full bg-[#E6F4F1] px-2.5 py-0.5 text-[11px] font-semibold text-[#0F766E]">
                  {auth?.role}
                </span>
              </div>
              {auth?.referral_slug && (
                <button
                  type="button"
                  onClick={handleCopySlug}
                  className="mt-0.5 inline-flex items-center gap-1 text-[11px] font-medium text-slate-500 hover:text-[#0F766E]"
                >
                  <span>Slug: {auth.referral_slug}</span>
                  {copiedSlug ? (
                    <Check className="h-3 w-3 text-[#0F766E]" />
                  ) : (
                    <Copy className="h-3 w-3" />
                  )}
                </button>
              )}
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            {/* Language Toggle */}
            <div className="flex rounded-xl border border-slate-200 bg-slate-100/80 p-0.5 text-xs font-semibold">
              {(["EN", "TINGLISH"] as const).map((lang) => (
                <button
                  key={lang}
                  type="button"
                  onClick={() => setLanguage(lang)}
                  className={`rounded-lg px-3 py-1 transition ${
                    language === lang
                      ? "bg-white text-[#0F766E] shadow-2xs"
                      : "text-slate-500 hover:text-slate-800"
                  }`}
                >
                  {lang}
                </button>
              ))}
            </div>

            <button
              type="button"
              onClick={() => auth && initChat(auth.access_token)}
              className="inline-flex items-center gap-1.5 rounded-xl bg-[#0F766E] px-3.5 py-2 text-xs font-semibold text-white shadow-xs hover:bg-[#0d645d]"
            >
              <PlusCircle className="h-3.5 w-3.5" />
              New Conversation
            </button>

            <button
              type="button"
              onClick={() => {
                clearStoredSession();
                router.push("/login");
              }}
              className="inline-flex items-center gap-1 rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-slate-600 hover:bg-slate-50"
            >
              <LogOut className="h-3.5 w-3.5" />
              Logout
            </button>
          </div>
        </div>
      </header>

      {/* Main Two-Pane Workspace */}
      <main className="mx-auto grid w-full max-w-7xl flex-1 grid-cols-1 gap-5 p-4 md:p-6 lg:grid-cols-12">
        {/* LEFT PANE (45% -> 5 cols): Chatbot Intake & 7-Slot Tracker */}
        <section className="flex h-[calc(100vh-7.5rem)] flex-col overflow-hidden rounded-3xl border border-slate-200/80 bg-white shadow-sm lg:col-span-5">
          {/* 7-Slot Progress Bar (Visible during condition clarifying) */}
          {(convState === "AWAITING_CONDITION" ||
            convState === "ACTIVE_GUIDANCE" ||
            filledSlotCount > 0) && (
            <div className="border-b border-slate-100 bg-[#F8FAFC] px-4 py-3">
              <div className="mb-1.5 flex items-center justify-between text-xs">
                <span className="font-semibold text-slate-700">
                  Clinical Clarifier Progress
                </span>
                <span className="font-semibold text-[#0F766E]">
                  Slot {Math.min(filledSlotCount, 7)} of 7 • Q{questionsAsked}/7
                </span>
              </div>
              <div className="h-1.5 w-full overflow-hidden rounded-full bg-slate-200">
                <div
                  className="h-full rounded-full bg-[#0F766E] transition-all duration-300"
                  style={{
                    width: `${Math.min(100, (filledSlotCount / 7) * 100)}%`,
                  }}
                />
              </div>
              {filledSlotCount > 0 && (
                <div className="mt-2 flex flex-wrap gap-1.5">
                  {Object.entries(slots)
                    .filter(([, v]) => v !== null && v !== undefined && v !== "")
                    .map(([key, val]) => (
                      <span
                        key={key}
                        className="rounded-full bg-[#E6F4F1] px-2 py-0.5 text-[10px] font-medium text-[#0F766E]"
                      >
                        {key.replace(/_/g, " ")}:{" "}
                        {typeof val === "object"
                          ? (val as { previous_hospital_name?: string })
                              .previous_hospital_name || "captured"
                          : String(val)}
                      </span>
                    ))}
                </div>
              )}
            </div>
          )}

          {/* Chat Feed */}
          <div className="flex-1 space-y-3 overflow-y-auto p-4">
            {messages.map((msg) => (
              <div
                key={msg.id}
                className={`flex ${
                  msg.sender === "user" ? "justify-end" : "justify-start"
                }`}
              >
                {msg.isEmergency ? (
                  <div className="w-full rounded-2xl border border-red-300 bg-[#FEE2E2] p-4 text-red-900">
                    <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wide">
                      <AlertOctagon className="h-4 w-4 text-red-700" />
                      {msg.emergencyTitle}
                    </div>
                    <p className="mt-1.5 text-xs leading-relaxed">
                      {msg.text}
                    </p>
                  </div>
                ) : (
                  <div
                    className={`max-w-[85%] rounded-2xl px-4 py-2.5 text-xs leading-relaxed ${
                      msg.sender === "user"
                        ? "bg-[#0F766E] text-white"
                        : "border border-slate-100 bg-[#F8FAFC] text-slate-800"
                    }`}
                  >
                    {msg.text}
                  </div>
                )}
              </div>
            ))}

            {/* 3-Option Quick-Reply Cards */}
            {quickOptions.length > 0 && (
              <div className="grid gap-2.5 pt-2">
                {quickOptions.map((opt) => {
                  const Icon =
                    opt.id === "NEW_PATIENT"
                      ? UserPlus
                      : opt.id === "EXISTING_PATIENT"
                      ? Search
                      : MessageSquareHeart;
                  return (
                    <button
                      key={opt.id}
                      type="button"
                      onClick={() => handleSelectOption(opt)}
                      className="flex items-center gap-3 rounded-2xl border border-teal-200/80 bg-[#E6F4F1]/40 p-3.5 text-left transition hover:border-[#0F766E] hover:bg-[#E6F4F1]"
                    >
                      <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-[#0F766E] text-white">
                        <Icon className="h-4 w-4" />
                      </div>
                      <div>
                        <p className="text-xs font-semibold text-slate-900">
                          {opt.label}
                        </p>
                        <p className="text-[11px] text-slate-500">
                          {opt.id === "NEW_PATIENT"
                            ? "Register patient & run 7-question clarifier"
                            : opt.id === "EXISTING_PATIENT"
                            ? "Zero-LLM plan reload or Doctor Rx Override"
                            : "Log post-care recovery & discrepancies"}
                        </p>
                      </div>
                    </button>
                  );
                })}
              </div>
            )}

            {/* Family Disambiguation Cards */}
            {familyMembers.length > 0 && (
              <div className="space-y-2 rounded-2xl border border-amber-200 bg-[#FEF3C7]/60 p-3">
                <p className="text-[11px] font-semibold text-amber-900">
                  Select Family Member:
                </p>
                {familyMembers.map((fm) => (
                  <button
                    key={fm.patient_id}
                    type="button"
                    onClick={() => {
                      appendMessage("user", `Selected: ${fm.patient_name}`);
                      handleIntakeSubmit(fm.patient_id);
                    }}
                    className="block w-full rounded-xl border border-amber-200 bg-white px-3 py-2 text-left text-xs font-semibold text-slate-800 hover:border-[#0F766E]"
                  >
                    {fm.patient_name}
                  </button>
                ))}
              </div>
            )}

            {/* Option 2 Sub-buttons: View Saved Plan / Update Doctor Rx Override */}
            {showExistingSubButtons && loadedSavedPlan && (
              <div className="flex flex-wrap gap-2 pt-1">
                <button
                  type="button"
                  onClick={() => {
                    hydrateRightPaneFromSavedPlan(loadedSavedPlan);
                    appendMessage(
                      "bot",
                      `Loaded Plan v${loadedSavedPlan.version} into the right workspace (Zero LLM calls).`
                    );
                  }}
                  className="inline-flex items-center gap-1.5 rounded-xl bg-[#0F766E] px-3.5 py-2 text-xs font-semibold text-white hover:bg-[#0d645d]"
                >
                  <Eye className="h-3.5 w-3.5" />
                  View Saved Plan
                </button>
                <button
                  type="button"
                  onClick={() => {
                    hydrateRightPaneFromSavedPlan(loadedSavedPlan);
                    setRxModalOpen(true);
                  }}
                  className="inline-flex items-center gap-1.5 rounded-xl border border-[#0F766E] bg-white px-3.5 py-2 text-xs font-semibold text-[#0F766E] hover:bg-[#E6F4F1]"
                >
                  <FileEdit className="h-3.5 w-3.5" />
                  Update Doctor Rx Override
                </button>
              </div>
            )}

            {/* Option 3 Structured Feedback Form */}
            {selectedOption === "FEEDBACK" &&
              convState === "FEEDBACK_FORM" && (
                <form
                  onSubmit={handleFeedbackSubmit}
                  className="space-y-3 rounded-2xl border border-slate-200 bg-[#F8FAFC] p-4"
                >
                  <div>
                    <label className="mb-1 block text-[11px] font-semibold text-slate-600">
                      Recovery Status
                    </label>
                    <select
                      value={recoveryStatus}
                      onChange={(e) => setRecoveryStatus(e.target.value)}
                      className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs text-slate-900"
                    >
                      <option value="RECOVERED">Recovered Well</option>
                      <option value="IMPROVING">Improving</option>
                      <option value="IN_PROGRESS">Treatment In Progress</option>
                      <option value="NO_CHANGE">No Relief / Escalated</option>
                    </select>
                  </div>
                  <div>
                    <label className="mb-1 block text-[11px] font-semibold text-slate-600">
                      Prescription Discrepancy Notes
                    </label>
                    <input
                      type="text"
                      value={discrepancyNotes}
                      onChange={(e) => setDiscrepancyNotes(e.target.value)}
                      placeholder="e.g., Doctor ordered 2 extra blood tests..."
                      className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs text-slate-900"
                    />
                  </div>
                  <div>
                    <label className="mb-1 block text-[11px] font-semibold text-slate-600">
                      Service Feedback
                    </label>
                    <textarea
                      rows={2}
                      value={serviceFeedback}
                      onChange={(e) => setServiceFeedback(e.target.value)}
                      placeholder="Lab turnaround, doctor consultation quality..."
                      className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs text-slate-900"
                    />
                  </div>
                  <button
                    type="submit"
                    disabled={busy}
                    className="w-full rounded-xl bg-[#0F766E] py-2.5 text-xs font-semibold text-white hover:bg-[#0d645d]"
                  >
                    Submit Feedback to Curator Staging
                  </button>
                </form>
              )}
          </div>

          {/* Chat Input & Quick-Skip */}
          {selectedOption && convState !== "FEEDBACK_FORM" && (
            <div className="border-t border-slate-100 bg-white p-3">
              {convState === "AWAITING_CONDITION" && (
                <div className="mb-2 flex justify-end">
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => {
                      appendMessage("user", "Patient doesn't know");
                      handleConditionTurn("not sure, patient doesn't know");
                    }}
                    className="inline-flex items-center gap-1 rounded-full border border-slate-200 bg-slate-50 px-3 py-1 text-[11px] font-medium text-slate-600 hover:bg-slate-100"
                  >
                    <SkipForward className="h-3 w-3" />
                    Patient doesn&apos;t know
                  </button>
                </div>
              )}

              <form onSubmit={handleSendMessage} className="flex gap-2">
                <input
                  type="text"
                  value={inputValue}
                  onChange={(e) => setInputValue(e.target.value)}
                  disabled={busy}
                  placeholder={
                    convState === "AWAITING_NEW_PATIENT_INFO"
                      ? "Name, Phone, Pincode..."
                      : convState === "AWAITING_PATIENT_LOOKUP"
                      ? "10-digit phone number..."
                      : `Describe symptoms or answer in ${language}...`
                  }
                  className="flex-1 rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-xs text-slate-900 outline-none focus:border-[#0F766E] focus:bg-white"
                />
                <button
                  type="submit"
                  disabled={busy || !inputValue.trim()}
                  className="inline-flex items-center justify-center rounded-xl bg-[#0F766E] px-4 py-2.5 text-white transition hover:bg-[#0d645d] disabled:opacity-50"
                >
                  <Send className="h-4 w-4" />
                </button>
              </form>
            </div>
          )}
        </section>

        {/* RIGHT PANE (55% -> 7 cols): Dual-Format Workspace */}
        <section className="h-[calc(100vh-7.5rem)] lg:col-span-7">
          <RightWorkspacePane
            directAnswer={directAnswer}
            talkTrack={talkTrack}
            routingData={routingData}
            rxOverrideResult={rxOverrideResult}
            planVersion={planVersion}
            isRxOverridden={isRxOverridden}
            isZeroLlmReload={isZeroLlmReload}
            userRole={auth?.role || "ADVISOR"}
            canOpenRxModal={Boolean(sessionId && directAnswer)}
            onOpenRxModal={() => setRxModalOpen(true)}
          />
        </section>
      </main>

      {/* Rx Override Modal */}
      {auth && sessionId && (
        <RxOverrideModal
          isOpen={rxModalOpen}
          onClose={() => setRxModalOpen(false)}
          sessionId={sessionId}
          token={auth.access_token}
          specializationCode={
            directAnswer?.specialization_code || "PARENTHOOD"
          }
          onSuccess={(res, tests, meds) => {
            setRxOverrideResult(res);
            setPlanVersion(res.plan_snapshot_version);
            setIsRxOverridden(true);
            setDirectAnswer((prev) =>
              prev
                ? {
                    ...prev,
                    diagnostic_test_codes: tests,
                    brand_medicines: meds,
                  }
                : prev
            );
            setRoutingData((prev) => ({
              routing_mode: res.routing_mode,
              doctors: prev?.doctors || [],
              pharmacies: prev?.pharmacies || [],
              lab_bundle: {
                physical_imaging_lab: res.lab_bundle.physical_lab_name,
                home_collection_lab: res.lab_bundle.home_collection_lab_name,
                total_walk_in_cost: res.lab_bundle.total_walk_in_cost,
                total_affiliate_cost: res.lab_bundle.total_affiliate_cost,
                net_patient_savings: res.lab_bundle.net_patient_savings,
              },
            }));
            appendMessage(
              "bot",
              `Doctor Rx Override saved as Plan v${res.plan_snapshot_version} (${res.routing_mode}). Exact brand medicines locked with zero generic substitution.`
            );
          }}
        />
      )}
    </div>
  );
}
