"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { getStoredSession } from "@/lib/api";

export default function HomePage() {
  const router = useRouter();

  useEffect(() => {
    const session = getStoredSession();
    if (session?.access_token) {
      if (session.role === "INTERNAL_FIELD_REP") {
        router.replace("/rep");
      } else {
        router.replace("/chat");
      }
    } else {
      router.replace("/login");
    }
  }, [router]);

  return (
    <main className="flex min-h-screen items-center justify-center bg-[#F8FAFC]">
      <div className="rounded-2xl border border-slate-200/80 bg-white px-6 py-4 text-sm text-slate-600 shadow-sm">
        Loading sBLOOM Sales Central...
      </div>
    </main>
  );
}
