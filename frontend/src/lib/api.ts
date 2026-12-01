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

// =========================================================================
// Internal Field Rep API Types & Functions (Components 1-4)
// =========================================================================

export interface RepVisitItem {
  queue_id: string;
  fsm_visit_id?: string | null;
  fsm_target_identifier?: string | null;
  visit_order: number;
  priority_flag: "NORMAL" | "HIGH" | "URGENT";
  client_name: string;
  target_type: "DOCTOR" | "CHEMIST" | "HOSPITAL" | "CLINIC" | "DIAGNOSTIC_LAB";
  lead_stage: string;
  our_product_code: string;
  incumbent_product?: string | null;
  brief_status: "READY" | "ACTIVE" | "COMPLETED" | "REJECTED_COUNTERED";
}

export interface MorningCheckinResponse {
  shift_state: "NOT_PUNCHED_IN" | "ACTIVE_SHIFT" | "SHIFT_COMPLETED" | "DEMO_FALLBACK";
  visit_date: string;
  visit_count: number;
  greeting: string;
  visits: RepVisitItem[];
}

export interface RepBriefBullet {
  label: string;
  text: string;
  visibility?: "internal_only" | "shareable";
  masked_by_default?: boolean;
}

export interface RepBriefResponse {
  queue_id: string;
  client_name: string;
  target_type: string;
  lead_stage: string;
  our_product_code: string;
  incumbent_product: string;
  enrichment_source: string;
  read_time_seconds: number;
  word_count: number;
  visit_order?: number;
  priority_flag?: "NORMAL" | "HIGH" | "URGENT";
  brief_status?: string;
  bullets: RepBriefBullet[];
  post_visit_actions: { code: "A" | "B"; label: string; default_mode: string }[];
}

export interface TodayPitchDeckResponse {
  shift_state: string;
  visit_date: string;
  greeting: string;
  visits: RepVisitItem[];
  cards: RepBriefResponse[];
}

export interface RepDecomposeResponse {
  log_id: string;
  detected_mode: "PRODUCT_ONLY" | "BEHAVIORAL_ONLY" | "BOTH";
  match_confidence: number;
  curator_status: "MAPPED" | "PENDING_REVIEW" | "APPROVED_ADDED";
  direct_answer?: {
    clinical_fact: string;
    branch_slab: string;
    visibility: string;
  } | null;
  adjusted_talk_track?: {
    what_went_wrong: string;
    line_1_acknowledge: string;
    line_2_reframe: string;
    line_3_micro_close: string;
  } | null;
}

export async function repMorningCheckinApi(token: string) {
  return apiFetch<MorningCheckinResponse>("/rep/morning-checkin", { method: "POST" }, token);
}

export async function repWalkInVisitApi(
  token: string,
  payload: { client_name: string; target_type: string; our_product_code: string }
) {
  return apiFetch<RepVisitItem>(
    "/rep/walk-in-visit",
    { method: "POST", body: JSON.stringify(payload) },
    token
  );
}

export async function repConfirmIncumbentApi(
  token: string,
  queueId: string,
  incumbentProduct: string
) {
  return apiFetch<{ queue_id: string; client_name: string; incumbent_product: string; status: string }>(
    `/rep/visit/${queueId}/incumbent`,
    { method: "PATCH", body: JSON.stringify({ incumbent_product: incumbentProduct }) },
    token
  );
}

export async function repCompleteVisitApi(token: string, queueId: string) {
  return apiFetch<{ queue_id: string; brief_status: string }>(
    `/rep/visit/${queueId}/complete`,
    { method: "PATCH" },
    token
  );
}

export async function repGetBriefApi(token: string, queueId: string) {
  return apiFetch<RepBriefResponse>(`/rep/brief/${queueId}`, { method: "GET" }, token);
}

export async function repGetTodayDeckApi(token: string) {
  return apiFetch<TodayPitchDeckResponse>("/rep/briefs/today", { method: "GET" }, token);
}

export async function repDecomposeApi(
  token: string,
  payload: {
    queue_id: string;
    action_trigger: "A" | "B";
    raw_text: string;
    selected_chips?: string[];
  }
) {
  return apiFetch<RepDecomposeResponse>(
    "/rep/decompose",
    { method: "POST", body: JSON.stringify(payload) },
    token
  );
}

export async function repLogFeedbackApi(
  token: string,
  logId: string,
  repOutcomeFeedback: "HELPFUL" | "NEEDS_EDIT" | "FOLLOWUP_BOOKED"
) {
  return apiFetch<{ log_id: string; rep_outcome_feedback: string; status: string }>(
    `/rep/logs/${logId}/feedback`,
    { method: "PATCH", body: JSON.stringify({ rep_outcome_feedback: repOutcomeFeedback }) },
    token
  );
}

export interface RepChatOption {
  id: string;
  label: string;
  action: string;
  queue_id?: string;
  priority_flag?: string;
}

export interface RepChatStartResponse {
  shift_state: string;
  visit_date: string;
  greeting: string;
  visits: RepVisitItem[];
  quick_options: RepChatOption[];
}

export interface RepChatResponse {
  response_type: "BRIEF_CARD" | "COACH_RESPONSE";
  reply_message: string;
  active_queue_id?: string | null;
  brief_card?: RepBriefResponse | null;
  coach_result?: RepDecomposeResponse | null;
  quick_options: RepChatOption[];
}

export async function repChatStartApi(token: string) {
  return apiFetch<RepChatStartResponse>("/rep/chat/start", { method: "POST" }, token);
}

export async function repChatMessageApi(
  token: string,
  payload: {
    message: string;
    queue_id?: string | null;
    action?: string | null;
    selected_chips?: string[];
  }
) {
  return apiFetch<RepChatResponse>(
    "/rep/chat",
    { method: "POST", body: JSON.stringify(payload) },
    token
  );
}

// Component 5: Private Rep-Only Meeting Coach (Zero Audio, Ephemeral Transcript)
export interface PrivateDebriefResponse {
  coaching_id: string;
  queue_id?: string | null;
  client_name: string;
  our_product_code: string;
  duration_seconds: number;
  coverage_score: number;
  what_went_well: string[];
  missed_brief_points: string[];
  personal_improvement_tip: string;
  privacy_badge: string;
  created_at?: string | null;
}

export async function repSubmitPrivateDebriefApi(
  token: string,
  payload: {
    queue_id: string;
    transcript_text: string;
    duration_seconds: number;
  }
) {
  return apiFetch<PrivateDebriefResponse>(
    "/rep/private-debrief",
    { method: "POST", body: JSON.stringify(payload) },
    token
  );
}

export async function repGetPrivateDebriefApi(token: string, queueId: string) {
  return apiFetch<{ debrief: PrivateDebriefResponse | null }>(
    `/rep/private-debrief/${queueId}`,
    { method: "GET" },
    token
  );
}
