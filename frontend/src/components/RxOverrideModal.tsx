"use client";

import { useState } from "react";
import { X, Lock, Plus, Trash2, CheckCircle2 } from "lucide-react";
import { rxOverrideApi, RxOverrideResponse } from "@/lib/api";

const COMMON_TESTS = [
  "Pelvic Ultrasound",
  "TSH",
  "CBC",
  "AMH",
  "Prolactin",
  "HbA1c",
];

interface RxOverrideModalProps {
  isOpen: boolean;
  onClose: () => void;
  sessionId: string;
  token: string;
  specializationCode?: string;
  onSuccess: (
    result: RxOverrideResponse,
    tests: string[],
    meds: { brand_name: string; dosage_note: string }[]
  ) => void;
}

export default function RxOverrideModal({
  isOpen,
  onClose,
  sessionId,
  token,
  specializationCode = "PARENTHOOD",
  onSuccess,
}: RxOverrideModalProps) {
  const [selectedTests, setSelectedTests] = useState<string[]>([
    "Pelvic Ultrasound",
    "TSH",
    "CBC",
    "AMH",
    "Prolactin",
  ]);
  const [customTest, setCustomTest] = useState("");
  const [medicines, setMedicines] = useState<
    { brand_name: string; dosage_note: string }[]
  >([{ brand_name: "Duphaston 10mg", dosage_note: "1-0-1 for 10 days" }]);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (!isOpen) return null;

  function toggleTest(name: string) {
    setSelectedTests((prev) =>
      prev.includes(name) ? prev.filter((t) => t !== name) : [...prev, name]
    );
  }

  function addCustomTest() {
    const trimmed = customTest.trim();
    if (!trimmed) return;
    if (!selectedTests.includes(trimmed)) {
      setSelectedTests((prev) => [...prev, trimmed]);
    }
    setCustomTest("");
  }

  function addMedicineRow() {
    setMedicines((prev) => [...prev, { brand_name: "", dosage_note: "" }]);
  }

  function removeMedicineRow(idx: number) {
    setMedicines((prev) => prev.filter((_, i) => i !== idx));
  }

  function updateMedicine(
    idx: number,
    field: "brand_name" | "dosage_note",
    val: string
  ) {
    setMedicines((prev) =>
      prev.map((m, i) => (i === idx ? { ...m, [field]: val } : m))
    );
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    const validMeds = medicines.filter((m) => m.brand_name.trim().length > 0);
    setSubmitting(true);
    try {
      const res = await rxOverrideApi(token, {
        session_id: sessionId,
        prescribed_tests: selectedTests,
        brand_medicines: validMeds,
        specialization_code: specializationCode,
      });
      onSuccess(res, selectedTests, validMeds);
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to apply override");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 p-4 backdrop-blur-sm">
      <div className="max-h-[90vh] w-full max-w-2xl overflow-y-auto rounded-3xl border border-slate-200 bg-white p-6 shadow-2xl">
        <div className="flex items-start justify-between border-b border-slate-100 pb-4">
          <div>
            <div className="flex items-center gap-2">
              <h2 className="text-lg font-semibold text-slate-900">
                Update Doctor Rx Override
              </h2>
              <span className="inline-flex items-center gap-1 rounded-full bg-[#E6F4F1] px-2.5 py-0.5 text-[11px] font-semibold text-[#0F766E]">
                <Lock className="h-3 w-3" />
                Zero Generic Substitution Locked
              </span>
            </div>
            <p className="mt-1 text-xs text-slate-500">
              Overwrite indicative baseline tests with exact doctor-prescribed
              tests &amp; brand medications.
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-600"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="mt-5 space-y-5">
          {/* Prescribed Tests */}
          <div>
            <label className="mb-2 block text-xs font-semibold uppercase tracking-wide text-slate-600">
              Doctor Prescribed Tests ({selectedTests.length})
            </label>
            <div className="flex flex-wrap gap-2">
              {COMMON_TESTS.map((test) => {
                const active = selectedTests.includes(test);
                return (
                  <button
                    key={test}
                    type="button"
                    onClick={() => toggleTest(test)}
                    className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1.5 text-xs font-medium transition ${
                      active
                        ? "bg-[#0F766E] text-white shadow-sm"
                        : "border border-slate-200 bg-slate-50 text-slate-600 hover:border-teal-300"
                    }`}
                  >
                    {active && <CheckCircle2 className="h-3.5 w-3.5" />}
                    {test}
                  </button>
                );
              })}
              {selectedTests
                .filter((t) => !COMMON_TESTS.includes(t))
                .map((custom) => (
                  <span
                    key={custom}
                    className="inline-flex items-center gap-1 rounded-full bg-[#0F766E] px-3 py-1.5 text-xs font-medium text-white"
                  >
                    {custom}
                    <button
                      type="button"
                      onClick={() => toggleTest(custom)}
                      className="ml-1 hover:text-teal-200"
                    >
                      ×
                    </button>
                  </span>
                ))}
            </div>

            <div className="mt-3 flex gap-2">
              <input
                type="text"
                value={customTest}
                onChange={(e) => setCustomTest(e.target.value)}
                placeholder="Add handwritten / custom test name..."
                className="flex-1 rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs text-slate-900 outline-none focus:border-[#0F766E] focus:bg-white"
              />
              <button
                type="button"
                onClick={addCustomTest}
                className="inline-flex items-center gap-1 rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
              >
                <Plus className="h-3.5 w-3.5" /> Add
              </button>
            </div>
          </div>

          {/* Exact Brand Medicines */}
          <div>
            <div className="mb-2 flex items-center justify-between">
              <label className="text-xs font-semibold uppercase tracking-wide text-slate-600">
                Exact Brand Medicines (Verbatim)
              </label>
              <button
                type="button"
                onClick={addMedicineRow}
                className="inline-flex items-center gap-1 text-xs font-semibold text-[#0F766E] hover:underline"
              >
                <Plus className="h-3.5 w-3.5" /> Add Medicine
              </button>
            </div>

            <div className="space-y-2.5">
              {medicines.map((med, idx) => (
                <div key={idx} className="flex items-center gap-2">
                  <input
                    type="text"
                    value={med.brand_name}
                    onChange={(e) =>
                      updateMedicine(idx, "brand_name", e.target.value)
                    }
                    placeholder="Brand name (e.g., Duphaston 10mg)"
                    className="flex-1 rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs text-slate-900 outline-none focus:border-[#0F766E] focus:bg-white"
                  />
                  <input
                    type="text"
                    value={med.dosage_note}
                    onChange={(e) =>
                      updateMedicine(idx, "dosage_note", e.target.value)
                    }
                    placeholder="Dosage note (e.g., 1-0-1 for 10 days)"
                    className="flex-1 rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs text-slate-900 outline-none focus:border-[#0F766E] focus:bg-white"
                  />
                  <button
                    type="button"
                    onClick={() => removeMedicineRow(idx)}
                    className="rounded-lg p-2 text-slate-400 hover:bg-red-50 hover:text-red-600"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>
              ))}
            </div>
          </div>

          {error && (
            <div className="rounded-xl border border-red-200 bg-[#FEE2E2] px-3.5 py-2.5 text-xs text-red-800">
              {error}
            </div>
          )}

          <div className="flex items-center justify-end gap-3 border-t border-slate-100 pt-4">
            <button
              type="button"
              onClick={onClose}
              className="rounded-xl border border-slate-200 px-4 py-2 text-xs font-semibold text-slate-600 hover:bg-slate-50"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={submitting || selectedTests.length === 0}
              className="rounded-xl bg-[#0F766E] px-5 py-2.5 text-xs font-semibold text-white shadow-sm hover:bg-[#0d645d] disabled:opacity-60"
            >
              {submitting
                ? "Re-Routing Single-Stop Plan..."
                : "Save Override & Re-Route Labs"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
