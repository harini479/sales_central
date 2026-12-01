"use client";

import { useState } from "react";
import {
  CheckCircle2,
  ClipboardCopy,
  Check,
  ChevronDown,
  ChevronUp,
  Stethoscope,
  FlaskConical,
  Pill,
  AlertTriangle,
  Sparkles,
  FileEdit,
  ShieldAlert,
  Home,
  Building2,
} from "lucide-react";
import {
  DirectAnswer,
  TalkTrackBundle,
  RoutingMatchResponse,
  RxOverrideResponse,
} from "@/lib/api";

interface RightWorkspacePaneProps {
  directAnswer: DirectAnswer | null;
  talkTrack: TalkTrackBundle | null;
  routingData: RoutingMatchResponse | null;
  rxOverrideResult: RxOverrideResponse | null;
  planVersion: number;
  isRxOverridden: boolean;
  isZeroLlmReload: boolean;
  userRole: string;
  onOpenRxModal: () => void;
  canOpenRxModal: boolean;
}

export default function RightWorkspacePane({
  directAnswer,
  talkTrack,
  routingData,
  rxOverrideResult,
  planVersion,
  isRxOverridden,
  isZeroLlmReload,
  userRole,
  onOpenRxModal,
  canOpenRxModal,
}: RightWorkspacePaneProps) {
  const [activeTab, setActiveTab] = useState<
    "direct" | "talktrack" | "providers"
  >("direct");
  const [copied, setCopied] = useState(false);
  const [openObjectionIdx, setOpenObjectionIdx] = useState<number | null>(0);

  async function handleCopyScript(text: string) {
    try {
      await navigator.clipboard.writeText(text);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      // Fallback ignored
    }
  }

  if (!directAnswer && !talkTrack && !routingData) {
    return (
      <div className="flex h-full flex-col items-center justify-center rounded-3xl border border-slate-200/80 bg-white/80 p-8 text-center shadow-sm">
        <div className="mb-4 flex h-14 w-14 items-center justify-center rounded-2xl bg-[#E6F4F1] text-[#0F766E]">
          <Sparkles className="h-7 w-7" />
        </div>
        <h2 className="text-lg font-semibold text-slate-900">
          Dual-Format Clinical &amp; Routing Workspace
        </h2>
        <p className="mt-2 max-w-md text-sm text-slate-500">
          Select an option in the left chat co-pilot to load verified care
          protocols, empathetic EN/Tinglish talk-tracks, and single-stop
          diagnostic lab routing.
        </p>
        <div className="mt-6 grid w-full max-w-md grid-cols-3 gap-3 text-left">
          <div className="rounded-2xl border border-slate-100 bg-[#F8FAFC] p-3">
            <p className="text-xs font-semibold text-[#0F766E]">1. Direct Answer</p>
            <p className="mt-1 text-[11px] text-slate-500">
              SQL 6-stage care loop &amp; affiliate slabs
            </p>
          </div>
          <div className="rounded-2xl border border-slate-100 bg-[#F8FAFC] p-3">
            <p className="text-xs font-semibold text-[#0F766E]">2. Talk-Track</p>
            <p className="mt-1 text-[11px] text-slate-500">
              Zero-drift EN/Tinglish WhatsApp scripts
            </p>
          </div>
          <div className="rounded-2xl border border-slate-100 bg-[#F8FAFC] p-3">
            <p className="text-xs font-semibold text-[#0F766E]">3. Lab Router</p>
            <p className="mt-1 text-[11px] text-slate-500">
              Single-stop or hybrid doorstep savings
            </p>
          </div>
        </div>
      </div>
    );
  }

  const showInternalMargin = userRole === "INTERNAL_FIELD_REP";

  return (
    <div className="flex h-full flex-col overflow-hidden rounded-3xl border border-slate-200/80 bg-white/95 shadow-sm">
      {/* Top Status & Tabs */}
      <div className="border-b border-slate-100 bg-white px-5 pt-4">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap items-center gap-2">
            <span className="rounded-full bg-[#E6F4F1] px-3 py-1 text-xs font-semibold text-[#0F766E]">
              Plan v{planVersion}
              {isRxOverridden ? " (Rx Overridden)" : ""}
            </span>
            {isZeroLlmReload && (
              <span className="rounded-full border border-teal-200 bg-teal-50 px-2.5 py-0.5 text-[11px] font-semibold text-[#0F766E]">
                Zero-LLM Reload
              </span>
            )}
            {directAnswer?.specialization_code && (
              <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-[11px] font-medium text-slate-600">
                {directAnswer.specialization_code}
              </span>
            )}
          </div>

          {canOpenRxModal && (
            <button
              type="button"
              onClick={onOpenRxModal}
              className="inline-flex items-center gap-1.5 rounded-xl border border-[#0F766E]/30 bg-[#E6F4F1]/60 px-3 py-1.5 text-xs font-semibold text-[#0F766E] transition hover:bg-[#E6F4F1]"
            >
              <FileEdit className="h-3.5 w-3.5" />
              Update Doctor Rx Override
            </button>
          )}
        </div>

        <div className="flex gap-1">
          {[
            { id: "direct", label: "1. Direct Answer (SQL)" },
            { id: "talktrack", label: "2. Field Talk-Track" },
            { id: "providers", label: "3. Providers & Single-Stop Lab" },
          ].map((tab) => {
            const active = activeTab === tab.id;
            return (
              <button
                key={tab.id}
                type="button"
                onClick={() =>
                  setActiveTab(tab.id as "direct" | "talktrack" | "providers")
                }
                className={`border-b-2 px-3.5 py-2.5 text-xs font-semibold transition ${
                  active
                    ? "border-[#0F766E] text-[#0F766E]"
                    : "border-transparent text-slate-500 hover:text-slate-800"
                }`}
              >
                {tab.label}
              </button>
            );
          })}
        </div>
      </div>

      {/* Scrollable Content */}
      <div className="flex-1 overflow-y-auto p-5">
        {/* SECTION 1: DIRECT ANSWER */}
        {activeTab === "direct" && directAnswer && (
          <div className="space-y-5">
            {/* Condition Card */}
            <div className="rounded-2xl border border-slate-200/80 bg-[#F8FAFC] p-4">
              <div className="flex items-start justify-between gap-3">
                <div>
                  <span className="text-[11px] font-semibold uppercase tracking-wider text-[#0F766E]">
                    Canonical Condition
                  </span>
                  <h3 className="mt-0.5 text-base font-semibold text-slate-900">
                    {directAnswer.canonical_condition}
                  </h3>
                </div>
              </div>
              <div className="mt-3 flex items-start gap-2 rounded-xl border border-amber-200/80 bg-[#FEF3C7]/70 p-3 text-xs text-amber-900">
                <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" />
                <span>{directAnswer.clinical_precautions}</span>
              </div>
            </div>

            {/* Rx Overridden Preserved Brands (if any) */}
            {(rxOverrideResult?.preserved_brand_medicines?.length ||
              directAnswer.brand_medicines?.length) && (
              <div className="rounded-2xl border border-teal-200 bg-[#E6F4F1]/50 p-4">
                <div className="mb-2 flex items-center justify-between">
                  <span className="text-xs font-semibold text-[#0F766E]">
                    Doctor Prescribed Brand Medicines (Zero Generic Swap)
                  </span>
                  <span className="rounded-full bg-white px-2.5 py-0.5 text-[10px] font-semibold text-[#0F766E]">
                    Exact Fidelity Locked
                  </span>
                </div>
                <div className="grid gap-2 sm:grid-cols-2">
                  {(
                    rxOverrideResult?.preserved_brand_medicines ||
                    directAnswer.brand_medicines ||
                    []
                  ).map((m, idx) => (
                    <div
                      key={idx}
                      className="flex items-center gap-2 rounded-xl border border-teal-100 bg-white px-3 py-2 text-xs"
                    >
                      <Pill className="h-4 w-4 shrink-0 text-[#0F766E]" />
                      <div>
                        <p className="font-semibold text-slate-900">
                          {m.brand_name}
                        </p>
                        <p className="text-[11px] text-slate-500">
                          {m.dosage_note}
                        </p>
                      </div>
                    </div>
                  ))}
                </div>
                {rxOverrideResult?.unmapped_test_notes &&
                  rxOverrideResult.unmapped_test_notes.length > 0 && (
                    <p className="mt-2 text-[11px] text-amber-800">
                      Unmapped tests flagged for Curator staging:{" "}
                      {rxOverrideResult.unmapped_test_notes.join(", ")}
                    </p>
                  )}
              </div>
            )}

            {/* Indicative / Diagnostic Tests */}
            {directAnswer.diagnostic_test_codes &&
              directAnswer.diagnostic_test_codes.length > 0 && (
                <div>
                  <h4 className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">
                    Indicative Diagnostic Tests (Step 2)
                  </h4>
                  <div className="flex flex-wrap gap-2">
                    {directAnswer.diagnostic_test_codes.map((code) => (
                      <span
                        key={code}
                        className="inline-flex items-center gap-1 rounded-full border border-teal-200 bg-[#E6F4F1] px-3 py-1 text-xs font-semibold text-[#0F766E]"
                      >
                        <FlaskConical className="h-3.5 w-3.5" />
                        {code}
                      </span>
                    ))}
                  </div>
                </div>
              )}

            {/* 6-Stage Care Loop */}
            {directAnswer.care_loop_cycle &&
              directAnswer.care_loop_cycle.length > 0 && (
                <div>
                  <h4 className="mb-3 text-xs font-semibold uppercase tracking-wide text-slate-500">
                    6-Stage Verified Care Loop
                  </h4>
                  <div className="space-y-2.5">
                    {directAnswer.care_loop_cycle.map((step) => (
                      <div
                        key={step.step_number}
                        className="flex items-start gap-3 rounded-2xl border border-slate-100 bg-white p-3 shadow-2xs"
                      >
                        <div className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-[#0F766E] text-xs font-bold text-white">
                          {step.step_number}
                        </div>
                        <div className="flex-1">
                          <div className="flex flex-wrap items-center gap-2">
                            <span className="text-xs font-semibold text-slate-900">
                              {step.stage}
                            </span>
                            <span className="rounded-md bg-slate-100 px-1.5 py-0.5 text-[10px] font-medium text-slate-600">
                              {step.actor}
                            </span>
                          </div>
                          <p className="mt-1 text-xs text-slate-600">
                            {step.guidance}
                          </p>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}

            {/* Commercial Slabs */}
            {directAnswer.commercial_slabs &&
              directAnswer.commercial_slabs.length > 0 && (
                <div>
                  <h4 className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">
                    Commercial Rate Slabs (SQL Verified)
                  </h4>
                  <div className="overflow-hidden rounded-2xl border border-slate-200">
                    <table className="w-full text-left text-xs">
                      <thead className="bg-[#F8FAFC] text-slate-600">
                        <tr>
                          <th className="px-3.5 py-2.5 font-semibold">Item</th>
                          <th className="px-3.5 py-2.5 font-semibold">
                            Walk-in Rate
                          </th>
                          <th className="px-3.5 py-2.5 font-semibold">
                            Affiliate Rate
                          </th>
                          {showInternalMargin && (
                            <th className="px-3.5 py-2.5 font-semibold">
                              Margin
                            </th>
                          )}
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100 bg-white">
                        {directAnswer.commercial_slabs.map((slab, idx) => (
                          <tr key={idx}>
                            <td className="px-3.5 py-2.5 font-medium text-slate-900">
                              {slab.item_name}
                            </td>
                            <td className="px-3.5 py-2.5 text-slate-500 line-through">
                              ₹{slab.walk_in_rate.toFixed(0)}
                            </td>
                            <td className="px-3.5 py-2.5 font-semibold text-[#0F766E]">
                              ₹{slab.affiliate_rate.toFixed(0)}
                            </td>
                            {showInternalMargin && (
                              <td className="px-3.5 py-2.5 text-slate-700">
                                {slab.internal_margin !== null &&
                                slab.internal_margin !== undefined
                                  ? `₹${slab.internal_margin.toFixed(0)}`
                                  : "—"}
                              </td>
                            )}
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              )}
          </div>
        )}

        {/* SECTION 2: FIELD TALK-TRACK */}
        {activeTab === "talktrack" && talkTrack && (
          <div className="space-y-4">
            <div className="rounded-2xl border border-slate-200 bg-[#F8FAFC] p-4">
              <span className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                Clinical Guidance Summary
              </span>
              <p className="mt-1 text-xs leading-relaxed text-slate-700">
                {talkTrack.summary}
              </p>
            </div>

            <div className="rounded-2xl border border-teal-200 bg-[#E6F4F1]/40 p-4">
              <div className="mb-2 flex items-center justify-between gap-2">
                <span className="text-xs font-semibold text-[#0F766E]">
                  Ready-to-Send Field Script
                </span>
                <button
                  type="button"
                  onClick={() => handleCopyScript(talkTrack.field_script)}
                  className="inline-flex items-center gap-1.5 rounded-xl bg-[#0F766E] px-3 py-1.5 text-xs font-semibold text-white shadow-xs transition hover:bg-[#0d645d]"
                >
                  {copied ? (
                    <>
                      <Check className="h-3.5 w-3.5" /> Copied!
                    </>
                  ) : (
                    <>
                      <ClipboardCopy className="h-3.5 w-3.5" /> Copy WhatsApp
                      Script
                    </>
                  )}
                </button>
              </div>
              <p className="whitespace-pre-line rounded-xl border border-teal-100 bg-white p-3.5 text-sm leading-relaxed text-slate-800">
                {talkTrack.field_script}
              </p>
              <p className="mt-2.5 text-[11px] font-medium text-slate-600">
                {talkTrack.clinical_disclaimer}
              </p>
            </div>

            {talkTrack.common_objections &&
              talkTrack.common_objections.length > 0 && (
                <div>
                  <h4 className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">
                    Common Patient Objections &amp; Responses
                  </h4>
                  <div className="space-y-2">
                    {talkTrack.common_objections.map((obj, idx) => {
                      const isOpen = openObjectionIdx === idx;
                      return (
                        <div
                          key={idx}
                          className="overflow-hidden rounded-2xl border border-slate-200 bg-white"
                        >
                          <button
                            type="button"
                            onClick={() =>
                              setOpenObjectionIdx(isOpen ? null : idx)
                            }
                            className="flex w-full items-center justify-between px-4 py-3 text-left text-xs font-semibold text-slate-900 hover:bg-slate-50"
                          >
                            <span>{obj.question}</span>
                            {isOpen ? (
                              <ChevronUp className="h-4 w-4 text-slate-400" />
                            ) : (
                              <ChevronDown className="h-4 w-4 text-slate-400" />
                            )}
                          </button>
                          {isOpen && (
                            <div className="border-t border-slate-100 bg-[#F8FAFC] px-4 py-3 text-xs leading-relaxed text-slate-700">
                              {obj.response}
                            </div>
                          )}
                        </div>
                      );
                    })}
                  </div>
                </div>
              )}
          </div>
        )}

        {/* SECTION 3: PROVIDERS & SINGLE-STOP LAB BUNDLE */}
        {activeTab === "providers" && (
          <div className="space-y-4">
            {!routingData ? (
              <div className="rounded-2xl border border-slate-200 bg-[#F8FAFC] p-6 text-center text-xs text-slate-500">
                Complete condition clarification to match verified local
                doctors, labs, and pharmacies.
              </div>
            ) : (
              <>
                {/* Fallback Notice Banner */}
                {(routingData.routing_mode === "NO_PARTNER_AVAILABLE" ||
                  routingData.fallback_notice) && (
                  <div className="flex items-start gap-2.5 rounded-2xl border border-amber-200 bg-[#FEF3C7] p-4 text-xs text-amber-900">
                    <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" />
                    <div>
                      <p className="font-semibold">
                        Local Specialist Fallback Notice
                      </p>
                      <p className="mt-0.5">
                        {routingData.fallback_notice ||
                          "No verified partner facility is mapped in this area—consult a registered local specialist."}
                      </p>
                    </div>
                  </div>
                )}

                {/* Lab Bundle Optimization Card */}
                {routingData.lab_bundle && (
                  <div className="rounded-2xl border border-teal-200 bg-[#E6F4F1]/40 p-4">
                    <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
                      <span className="inline-flex items-center gap-1.5 rounded-full bg-[#0F766E] px-3 py-1 text-[11px] font-semibold text-white">
                        <CheckCircle2 className="h-3.5 w-3.5" />
                        {routingData.routing_mode}
                      </span>
                      <span className="rounded-full bg-white px-3 py-1 text-xs font-bold text-[#0F766E]">
                        Save ₹
                        {routingData.lab_bundle.net_patient_savings.toFixed(0)}
                      </span>
                    </div>

                    <div className="grid gap-3 sm:grid-cols-2">
                      {routingData.lab_bundle.physical_imaging_lab && (
                        <div className="rounded-xl border border-teal-100 bg-white p-3">
                          <div className="flex items-center gap-1.5 text-[11px] font-semibold text-slate-500">
                            <Building2 className="h-3.5 w-3.5 text-[#0F766E]" />
                            Single Physical Lab / Imaging
                          </div>
                          <p className="mt-1 text-sm font-semibold text-slate-900">
                            {routingData.lab_bundle.physical_imaging_lab}
                          </p>
                        </div>
                      )}

                      {routingData.lab_bundle.home_collection_lab && (
                        <div className="rounded-xl border border-teal-100 bg-white p-3">
                          <div className="flex items-center gap-1.5 text-[11px] font-semibold text-slate-500">
                            <Home className="h-3.5 w-3.5 text-[#0F766E]" />
                            Doorstep Blood Collection
                          </div>
                          <p className="mt-1 text-sm font-semibold text-slate-900">
                            {routingData.lab_bundle.home_collection_lab}
                          </p>
                        </div>
                      )}
                    </div>

                    <div className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-teal-100 pt-3 text-xs">
                      <span className="text-slate-600">
                        Walk-in Total:{" "}
                        <span className="line-through">
                          ₹
                          {routingData.lab_bundle.total_walk_in_cost.toFixed(0)}
                        </span>
                      </span>
                      <span className="font-semibold text-[#0F766E]">
                        Affiliate Total: ₹
                        {routingData.lab_bundle.total_affiliate_cost.toFixed(0)}
                      </span>
                    </div>
                  </div>
                )}

                {/* Verified Doctors */}
                {routingData.doctors.length > 0 && (
                  <div>
                    <h4 className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">
                      Verified Partner Doctors / Hospitals
                    </h4>
                    <div className="grid gap-2.5 sm:grid-cols-2">
                      {routingData.doctors.map((doc) => (
                        <div
                          key={doc.provider_id}
                          className="flex items-center gap-3 rounded-2xl border border-slate-200 bg-white p-3.5"
                        >
                          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-[#E6F4F1] text-[#0F766E]">
                            <Stethoscope className="h-4 w-4" />
                          </div>
                          <div>
                            <p className="text-xs font-semibold text-slate-900">
                              {doc.name}
                            </p>
                            <p className="text-[11px] text-[#0F766E]">
                              Verified Partner
                            </p>
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {/* Verified Pharmacies */}
                {routingData.pharmacies.length > 0 && (
                  <div>
                    <h4 className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">
                      Verified Partner Pharmacies
                    </h4>
                    <div className="grid gap-2.5 sm:grid-cols-2">
                      {routingData.pharmacies.map((ph) => (
                        <div
                          key={ph.provider_id}
                          className="flex items-center gap-3 rounded-2xl border border-slate-200 bg-white p-3.5"
                        >
                          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-[#E6F4F1] text-[#0F766E]">
                            <Pill className="h-4 w-4" />
                          </div>
                          <div>
                            <p className="text-xs font-semibold text-slate-900">
                              {ph.name}
                            </p>
                            <p className="text-[11px] text-[#0F766E]">
                              Affiliate Discount Pharmacy
                            </p>
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
