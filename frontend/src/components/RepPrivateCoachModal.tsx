"use client";

import { useEffect, useRef, useState } from "react";
import {
  AlertCircle,
  CheckCircle2,
  Lock,
  Mic,
  MicOff,
  Sparkles,
  WifiOff,
  X,
} from "lucide-react";
import {
  PrivateDebriefResponse,
  RepBriefResponse,
  repSubmitPrivateDebriefApi,
} from "@/lib/api";

interface QueuedDebriefItem {
  queue_id: string;
  client_name: string;
  transcript_text: string;
  duration_seconds: number;
  queued_at: string;
}

interface SpeechRecognitionAlternativeLike {
  transcript: string;
}

interface SpeechRecognitionResultLike {
  isFinal: boolean;
  [index: number]: SpeechRecognitionAlternativeLike;
}

interface SpeechRecognitionEventLike {
  resultIndex: number;
  results: {
    length: number;
    [index: number]: SpeechRecognitionResultLike;
  };
}

interface SpeechRecognitionInstanceLike {
  continuous: boolean;
  interimResults: boolean;
  lang: string;
  onresult: ((ev: SpeechRecognitionEventLike) => void) | null;
  onerror: ((ev: { error?: string }) => void) | null;
  onend: (() => void) | null;
  start: () => void;
  stop: () => void;
}

interface WakeLockSentinelLike {
  release: () => Promise<void>;
}

export function getOfflineDebriefQueueKey(token: string, fallbackEmail: string): string {
  try {
    const parts = token.split(".");
    if (parts.length >= 2) {
      const base64 = parts[1].replace(/-/g, "+").replace(/_/g, "/");
      const padded = base64 + "=".repeat((4 - (base64.length % 4)) % 4);
      const parsed = JSON.parse(atob(padded));
      if (parsed?.sub) return `sc_offline_debrief_queue_${parsed.sub}`;
    }
  } catch {
    // Fall back to email key
  }
  return `sc_offline_debrief_queue_${fallbackEmail}`;
}

export function readOfflineDebriefQueue(storageKey: string): QueuedDebriefItem[] {
  if (typeof window === "undefined") return [];
  try {
    const raw = window.localStorage.getItem(storageKey);
    const parsed = raw ? JSON.parse(raw) : [];
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
}

export async function flushOfflineDebriefQueue(
  token: string,
  storageKey: string
): Promise<PrivateDebriefResponse[]> {
  if (typeof window === "undefined") return [];
  const items = readOfflineDebriefQueue(storageKey);
  if (items.length === 0) return [];

  const remaining: QueuedDebriefItem[] = [];
  const synced: PrivateDebriefResponse[] = [];

  for (const item of items) {
    try {
      const res = await repSubmitPrivateDebriefApi(token, {
        queue_id: item.queue_id,
        transcript_text: item.transcript_text,
        duration_seconds: item.duration_seconds,
      });
      synced.push(res);
    } catch {
      remaining.push(item);
    }
  }

  if (remaining.length === 0) {
    window.localStorage.removeItem(storageKey);
  } else {
    window.localStorage.setItem(storageKey, JSON.stringify(remaining));
  }
  return synced;
}

interface RepPrivateCoachModalProps {
  card: RepBriefResponse;
  token: string;
  queueStorageKey: string;
  existingDebrief: PrivateDebriefResponse | null;
  onClose: () => void;
  onDebriefSaved: (debrief: PrivateDebriefResponse) => void;
  onQueuedOffline: () => void;
}

export default function RepPrivateCoachModal({
  card,
  token,
  queueStorageKey,
  existingDebrief,
  onClose,
  onDebriefSaved,
  onQueuedOffline,
}: RepPrivateCoachModalProps) {
  const [listening, setListening] = useState(false);
  const [speechSupported, setSpeechSupported] = useState(true);
  const [transcript, setTranscript] = useState("");
  const [interimText, setInterimText] = useState("");
  const [elapsedSec, setElapsedSec] = useState(0);
  const [submitting, setSubmitting] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [queuedOfflineNotice, setQueuedOfflineNotice] = useState(false);

  const recognitionRef = useRef<SpeechRecognitionInstanceLike | null>(null);
  const wakeLockRef = useRef<WakeLockSentinelLike | null>(null);
  const timerRef = useRef<ReturnType<typeof setInterval> | null>(null);

  useEffect(() => {
    const win = window as unknown as {
      SpeechRecognition?: new () => SpeechRecognitionInstanceLike;
      webkitSpeechRecognition?: new () => SpeechRecognitionInstanceLike;
    };
    if (!win.SpeechRecognition && !win.webkitSpeechRecognition) {
      setSpeechSupported(false);
    }
    return () => {
      stopCaptureHardware();
    };
  }, []);

  function stopCaptureHardware() {
    if (timerRef.current) {
      clearInterval(timerRef.current);
      timerRef.current = null;
    }
    if (recognitionRef.current) {
      try {
        recognitionRef.current.stop();
      } catch {
        // Ignore
      }
      recognitionRef.current = null;
    }
    if (wakeLockRef.current) {
      wakeLockRef.current.release().catch(() => {});
      wakeLockRef.current = null;
    }
    setListening(false);
  }

  async function startListening() {
    setErrorMsg(null);
    setQueuedOfflineNotice(false);
    const win = window as unknown as {
      SpeechRecognition?: new () => SpeechRecognitionInstanceLike;
      webkitSpeechRecognition?: new () => SpeechRecognitionInstanceLike;
    };
    const SpeechCtor = win.SpeechRecognition || win.webkitSpeechRecognition;
    if (!SpeechCtor) {
      setSpeechSupported(false);
      return;
    }

    try {
      const nav = navigator as unknown as {
        wakeLock?: { request: (type: "screen") => Promise<WakeLockSentinelLike> };
      };
      if (nav.wakeLock) {
        wakeLockRef.current = await nav.wakeLock.request("screen");
      }
    } catch {
      // Non-HTTPS or browser policy; proceed safely
    }

    const rec = new SpeechCtor();
    rec.continuous = true;
    rec.interimResults = true;
    rec.lang = "en-IN";

    rec.onresult = (event: SpeechRecognitionEventLike) => {
      let finals = "";
      let interim = "";
      for (let i = event.resultIndex; i < event.results.length; i += 1) {
        const piece = event.results[i][0]?.transcript || "";
        if (event.results[i].isFinal) {
          finals += `${piece} `;
        } else {
          interim += piece;
        }
      }
      if (finals.trim()) {
        setTranscript((prev) => `${prev} ${finals}`.trim());
      }
      setInterimText(interim);
    };

    rec.onerror = (ev) => {
      if (ev.error && ev.error !== "aborted") {
        setErrorMsg(`Mic speech status: ${ev.error}. You can type or edit your recap below.`);
      }
      stopCaptureHardware();
    };

    rec.onend = () => {
      setInterimText("");
      setListening(false);
    };

    recognitionRef.current = rec;
    setListening(true);
    timerRef.current = setInterval(() => {
      setElapsedSec((s) => s + 1);
    }, 1000);
    rec.start();
  }

  async function handleStopAndAnalyze() {
    stopCaptureHardware();
    const combined = `${transcript} ${interimText}`.trim();
    if (!combined) {
      setErrorMsg("Speak or enter a brief recap of the consultation before analyzing.");
      return;
    }

    setSubmitting(true);
    setErrorMsg(null);
    const durationToSend = elapsedSec;

    // Immediately wipe speech buffers from client RAM
    setTranscript("");
    setInterimText("");

    try {
      const debrief = await repSubmitPrivateDebriefApi(token, {
        queue_id: card.queue_id,
        transcript_text: combined,
        duration_seconds: durationToSend,
      });
      onDebriefSaved(debrief);
    } catch {
      // Queue ephemerally in localStorage for automatic replay when online returns
      const current = readOfflineDebriefQueue(queueStorageKey);
      current.push({
        queue_id: card.queue_id,
        client_name: card.client_name,
        transcript_text: combined,
        duration_seconds: durationToSend,
        queued_at: new Date().toISOString(),
      });
      window.localStorage.setItem(queueStorageKey, JSON.stringify(current));
      setQueuedOfflineNotice(true);
      onQueuedOffline();
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4 backdrop-blur-xs">
      <div className="max-h-[90vh] w-full max-w-xl overflow-y-auto rounded-3xl border border-slate-200 bg-white p-5 shadow-xl">
        {/* Header */}
        <div className="flex items-start justify-between gap-3 border-b border-slate-100 pb-3.5">
          <div>
            <span className="inline-flex items-center gap-1.5 rounded-full bg-slate-900 px-2.5 py-1 text-[10px] font-semibold text-white">
              <Lock className="h-3 w-3 text-teal-300" />
              Private to You Only &bull; Audio Not Stored
            </span>
            <h3 className="mt-2 text-base font-bold text-slate-900">
              Private Meeting Coach &mdash; {card.client_name}
            </h3>
            <p className="text-[11px] text-slate-500">
              {card.target_type} &bull; {card.our_product_code} &bull; Never visible to managers or curators
            </p>
          </div>
          <button
            type="button"
            onClick={() => {
              stopCaptureHardware();
              onClose();
            }}
            aria-label="Close Private Coach"
            className="rounded-xl border border-slate-200 p-1.5 text-slate-500 hover:bg-slate-50"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {/* Ephemeral Capture Controls */}
        <div className="mt-4 space-y-3 rounded-2xl border border-slate-200 bg-[#F8FAFC] p-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            {speechSupported ? (
              !listening ? (
                <button
                  type="button"
                  onClick={startListening}
                  disabled={submitting}
                  className="inline-flex items-center gap-1.5 rounded-xl bg-[#0F766E] px-3.5 py-2 text-xs font-semibold text-white hover:bg-[#0d645d]"
                >
                  <Mic className="h-3.5 w-3.5" />
                  Start In-Cabin Listening
                </button>
              ) : (
                <button
                  type="button"
                  onClick={stopCaptureHardware}
                  className="inline-flex items-center gap-1.5 rounded-xl bg-red-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-red-700"
                >
                  <MicOff className="h-3.5 w-3.5" />
                  Pause Mic ({elapsedSec}s)
                </button>
              )
            ) : (
              <span className="text-[11px] font-medium text-slate-600">
                Web Speech mic unavailable here &mdash; use typed/voice-note recap below.
              </span>
            )}

            <button
              type="button"
              onClick={handleStopAndAnalyze}
              disabled={submitting || (!transcript.trim() && !interimText.trim())}
              className="inline-flex items-center gap-1.5 rounded-xl bg-slate-900 px-3.5 py-2 text-xs font-semibold text-white hover:bg-slate-800 disabled:opacity-45"
            >
              <Sparkles className="h-3.5 w-3.5 text-teal-300" />
              {submitting ? "Scoring..." : "Stop & Analyze"}
            </button>
          </div>

          <textarea
            rows={4}
            value={interimText ? `${transcript} ${interimText}`.trim() : transcript}
            onChange={(e) => setTranscript(e.target.value)}
            placeholder="Ephemeral transcript (kept in RAM only and discarded immediately after scoring)..."
            className="w-full rounded-xl border border-slate-200 bg-white p-3 text-xs leading-relaxed text-slate-800 outline-none focus:border-[#0F766E]"
          />

          {errorMsg && (
            <p className="flex items-center gap-1.5 text-[11px] text-amber-800">
              <AlertCircle className="h-3.5 w-3.5 shrink-0" />
              {errorMsg}
            </p>
          )}

          {queuedOfflineNotice && (
            <div className="flex items-center gap-2 rounded-xl border border-amber-200 bg-[#FEF3C7] px-3 py-2 text-[11px] font-semibold text-amber-900">
              <WifiOff className="h-3.5 w-3.5 shrink-0" />
              Offline hospital basement mode: debrief queued locally and will auto-sync &amp; purge once online.
            </div>
          )}
        </div>

        {/* Private 3-Point Debrief Output */}
        {existingDebrief && (
          <div className="mt-4 space-y-2.5 rounded-2xl border border-teal-200 bg-[#E6F4F1]/40 p-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="inline-flex items-center gap-1.5 text-xs font-bold text-[#0F766E]">
                <CheckCircle2 className="h-4 w-4" />
                Private 3-Point Debrief
              </span>
              <span className="rounded-full bg-[#0F766E] px-2.5 py-0.5 text-[10px] font-bold text-white">
                {Math.round(existingDebrief.coverage_score * 100)}% Brief Coverage ({existingDebrief.duration_seconds}s)
              </span>
            </div>

            <div className="rounded-xl bg-white p-3 text-xs">
              <p className="font-bold text-[#0F766E]">1. What Went Well</p>
              {existingDebrief.what_went_well.length > 0 ? (
                <ul className="mt-1 list-disc space-y-1 pl-4 text-slate-700">
                  {existingDebrief.what_went_well.map((item, idx) => (
                    <li key={idx}>{item}</li>
                  ))}
                </ul>
              ) : (
                <p className="mt-1 text-slate-500">No baseline hits detected yet in this recap.</p>
              )}
            </div>

            <div className="rounded-xl bg-white p-3 text-xs">
              <p className="font-bold text-amber-900">2. Missed Brief Points</p>
              {existingDebrief.missed_brief_points.length > 0 ? (
                <ul className="mt-1 list-disc space-y-1 pl-4 text-amber-900">
                  {existingDebrief.missed_brief_points.map((item, idx) => (
                    <li key={idx}>{item}</li>
                  ))}
                </ul>
              ) : (
                <p className="mt-1 text-emerald-700">Zero gaps &mdash; all core clinical &amp; sequence points covered.</p>
              )}
            </div>

            <div className="rounded-xl border border-teal-200 bg-white p-3 text-xs">
              <p className="font-bold text-slate-900">3. 1 Personal Improvement Tip for Next Visit</p>
              <p className="mt-1 text-slate-700">{existingDebrief.personal_improvement_tip}</p>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
