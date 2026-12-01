export const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000/api/v1";

export interface AuthSession {
  access_token: string;
  role: string;
  user_name: string;
  referral_slug?: string | null;
  email: string;
}

export interface QuickOption {
  id: "NEW_PATIENT" | "EXISTING_PATIENT" | "FEEDBACK";
  label: string;
}

export interface ChatStartResponse {
  greeting: string;
  quick_options: QuickOption[];
}

export interface IntakeResponse {
  session_id: string | null;
  conversation_state: string;
  extracted_patient_id: string | null;
  reply_message: string;
  handoff_target: string | null;
  sub_options?: { id: string; label: string }[] | null;
  saved_plan_data?: SavedPlanData | null;
  family_members?: { patient_id: string; patient_name: string }[] | null;
}

export interface CareLoopStep {
  step_number: number;
  stage: string;
  actor: string;
  guidance: string;
  indicative_tests: string[];
}

export interface CommercialSlab {
  item_name: string;
  walk_in_rate: number;
  affiliate_rate: number;
  internal_margin?: number | null;
}

export interface DirectAnswer {
  condition_id?: string | null;
  specialization_code?: string;
  canonical_condition: string;
  clinical_precautions: string;
  care_loop_cycle: CareLoopStep[];
  diagnostic_test_codes?: string[];
  commercial_slabs: CommercialSlab[];
  rx_override_tests?: string[];
  brand_medicines?: { brand_name: string; dosage_note: string }[];
}

export interface TalkTrackBundle {
  summary: string;
  field_script: string;
  clinical_disclaimer: string;
  common_objections: { question: string; response: string }[];
}

export interface ConditionResponse {
  session_id: string;
  action: "RED_FLAG_EMERGENCY" | "ASK_QUESTION" | "LOCK_AND_PROCEED";
  reply_message: string;
  current_slots: Record<string, unknown>;
  questions_asked: number;
  direct_answer?: DirectAnswer | null;
  field_talk_track?: string | null;
  talk_track_bundle?: TalkTrackBundle | null;
  alert_card?: {
    is_emergency: boolean;
    alert_type: string;
    title: string;
    message: string;
    action_required: string;
  } | null;
}

export interface RoutingMatchResponse {
  routing_mode: string;
  doctors: { provider_id: string; name: string }[];
  lab_bundle: {
    physical_imaging_lab?: string | null;
    home_collection_lab?: string | null;
    total_walk_in_cost: number;
    total_affiliate_cost: number;
    net_patient_savings: number;
    covered_tests?: string[];
    unmapped_tests?: string[];
  } | null;
  pharmacies: { provider_id: string; name: string }[];
  fallback_notice?: string | null;
}

export interface SavedPlanData {
  plan_snapshot_id: string;
  condition_id: string;
  direct_answer: DirectAnswer;
  talk_track?: TalkTrackBundle | { script?: string; field_talk_track?: string } | null;
  routed_providers?: RoutingMatchResponse | Record<string, unknown>;
  is_overridden_by_rx: boolean;
  version: number;
}

export interface RxOverrideResponse {
  status: string;
  routing_mode: string;
  lab_bundle: {
    physical_lab_id?: string | null;
    physical_lab_name?: string | null;
    home_collection_lab_id?: string | null;
    home_collection_lab_name?: string | null;
    total_walk_in_cost: number;
    total_affiliate_cost: number;
    net_patient_savings: number;
  };
  preserved_brand_medicines: { brand_name: string; dosage_note: string }[];
  unmapped_test_notes: string[];
  plan_snapshot_version: number;
}

export const AUTH_STORAGE_KEY = "sbloom_auth_session";

export function getStoredSession(): AuthSession | null {
  if (typeof window === "undefined") return null;
  const raw = window.localStorage.getItem(AUTH_STORAGE_KEY);
  if (!raw) return null;
  try {
    return JSON.parse(raw) as AuthSession;
  } catch {
    return null;
  }
}

export function saveStoredSession(session: AuthSession) {
  window.localStorage.setItem(AUTH_STORAGE_KEY, JSON.stringify(session));
}

export function clearStoredSession() {
  window.localStorage.removeItem(AUTH_STORAGE_KEY);
}

async function apiFetch<T>(
  path: string,
  options: RequestInit = {},
  token?: string
): Promise<T> {
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(options.headers as Record<string, string> | undefined),
  };
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }
  const res = await fetch(`${API_BASE_URL}${path}`, {
    ...options,
    headers,
  });
  if (!res.ok) {
    const errBody = await res.json().catch(() => ({}));
    throw new Error(errBody.detail || `Request failed (${res.status})`);
  }
  return res.json() as Promise<T>;
}

export async function loginApi(email: string, password: string) {
  const data = await apiFetch<{
    access_token: string;
    role: string;
    user_name: string;
    referral_slug?: string | null;
  }>("/auth/login", {
    method: "POST",
    body: JSON.stringify({ email, password }),
  });
  return { ...data, email };
}

export async function chatStartApi(token: string) {
  return apiFetch<ChatStartResponse>("/chat/start", { method: "POST" }, token);
}

export async function chatIntakeApi(
  token: string,
  payload: {
    session_id?: string | null;
    selected_option: string;
    message: string;
  }
) {
  return apiFetch<IntakeResponse>(
    "/chat/intake",
    {
      method: "POST",
      body: JSON.stringify(payload),
    },
    token
  );
}

export async function chatConditionApi(
  token: string,
  payload: {
    session_id: string;
    message: string;
    language: "EN" | "TINGLISH";
  }
) {
  return apiFetch<ConditionResponse>(
    "/chat/condition",
    {
      method: "POST",
      body: JSON.stringify(payload),
    },
    token
  );
}

export async function routingMatchApi(
  token: string,
  payload: {
    session_id: string;
    test_codes?: string[];
    specialization_code?: string;
  }
) {
  return apiFetch<RoutingMatchResponse>(
    "/routing/match",
    {
      method: "POST",
      body: JSON.stringify(payload),
    },
    token
  );
}

export async function rxOverrideApi(
  token: string,
  payload: {
    session_id: string;
    prescribed_tests: string[];
    brand_medicines: { brand_name: string; dosage_note: string }[];
    specialization_code?: string;
  }
) {
  return apiFetch<RxOverrideResponse>(
    "/routing/rx-override",
    {
      method: "POST",
      body: JSON.stringify(payload),
    },
    token
  );
}
