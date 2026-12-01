"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { ShieldCheck, Sparkles, ArrowRight, UserCheck } from "lucide-react";
import { loginApi, saveStoredSession } from "@/lib/api";

const DEMO_ACCOUNTS = [
  {
    label: "Advisor (Harini)",
    role: "ADVISOR",
    email: "advisor@sbloom.com",
    password: "Password123!",
    badge: "affiliate_public",
  },
  {
    label: "Influencer (Sravani)",
    role: "INFLUENCER",
    email: "influencer@sbloom.com",
    password: "Password123!",
    badge: "affiliate_public",
  },
  {
    label: "Apollo Vizag Rep",
    role: "INTERNAL_FIELD_REP",
    email: "rep.vizag@apollo.com",
    password: "Password123!",
    badge: "internal_only",
  },
];

export default function LoginPage() {
  const router = useRouter();
  const [email, setEmail] = useState("advisor@sbloom.com");
  const [password, setPassword] = useState("Password123!");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const session = await loginApi(email, password);
      saveStoredSession(session);
      if (session.role === "INTERNAL_FIELD_REP") {
        router.push("/rep");
      } else {
        router.push("/chat");
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Authentication failed");
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="flex min-h-screen items-center justify-center bg-[#F8FAFC] px-4 py-10">
      <div className="w-full max-w-md rounded-3xl border border-slate-200/80 bg-white/95 p-8 shadow-xl shadow-slate-200/50 backdrop-blur">
        {/* Brand Header */}
        <div className="mb-6 flex items-center gap-3">
          <div className="flex h-11 w-11 items-center justify-center rounded-2xl bg-[#0F766E] text-white shadow-sm">
            <Sparkles className="h-5 w-5" />
          </div>
          <div>
            <h1 className="text-xl font-semibold tracking-tight text-slate-900">
              sBLOOM Sales Central
            </h1>
            <p className="text-xs font-medium text-slate-500">
              Clinical Pitch Co-Pilot &amp; Single-Stop Router
            </p>
          </div>
        </div>

        {/* Quick-Fill Demo Buttons */}
        <div className="mb-6 rounded-2xl border border-teal-100 bg-[#E6F4F1]/60 p-3.5">
          <div className="mb-2 flex items-center gap-1.5 text-xs font-semibold text-[#0F766E]">
            <UserCheck className="h-3.5 w-3.5" />
            Quick-Fill Demo Accounts
          </div>
          <div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
            {DEMO_ACCOUNTS.map((acc) => (
              <button
                key={acc.email}
                type="button"
                onClick={() => {
                  setEmail(acc.email);
                  setPassword(acc.password);
                  setError(null);
                }}
                className="flex flex-col items-start rounded-xl border border-teal-200/70 bg-white px-2.5 py-2 text-left transition hover:border-[#0F766E] hover:bg-teal-50/40"
              >
                <span className="text-xs font-semibold text-slate-800">
                  {acc.label}
                </span>
                <span className="mt-0.5 text-[10px] font-medium text-[#0F766E]">
                  {acc.role}
                </span>
              </button>
            ))}
          </div>
        </div>

        {/* Login Form */}
        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label
              htmlFor="email"
              className="mb-1.5 block text-xs font-semibold uppercase tracking-wide text-slate-600"
            >
              Work Email
            </label>
            <input
              id="email"
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="advisor@sbloom.com"
              className="w-full rounded-xl border border-slate-200 bg-slate-50/70 px-3.5 py-2.5 text-sm text-slate-900 outline-none transition focus:border-[#0F766E] focus:bg-white focus:ring-2 focus:ring-teal-500/20"
            />
          </div>

          <div>
            <label
              htmlFor="password"
              className="mb-1.5 block text-xs font-semibold uppercase tracking-wide text-slate-600"
            >
              Password
            </label>
            <input
              id="password"
              type="password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="••••••••"
              className="w-full rounded-xl border border-slate-200 bg-slate-50/70 px-3.5 py-2.5 text-sm text-slate-900 outline-none transition focus:border-[#0F766E] focus:bg-white focus:ring-2 focus:ring-teal-500/20"
            />
          </div>

          {error && (
            <div className="rounded-xl border border-red-200 bg-[#FEE2E2] px-3.5 py-2.5 text-xs font-medium text-red-800">
              {error}
            </div>
          )}

          <button
            type="submit"
            disabled={loading}
            className="flex w-full items-center justify-center gap-2 rounded-xl bg-[#0F766E] px-4 py-3 text-sm font-semibold text-white shadow-sm transition hover:bg-[#0d645d] disabled:opacity-60"
          >
            {loading ? "Authenticating..." : "Sign In to Co-Pilot"}
            <ArrowRight className="h-4 w-4" />
          </button>
        </form>

        <div className="mt-6 flex items-center justify-center gap-1.5 text-xs text-slate-500">
          <ShieldCheck className="h-4 w-4 text-[#0F766E]" />
          <span>Tenant-isolated JWT Gateway &amp; PII Masking Active</span>
        </div>
      </div>
    </main>
  );
}
