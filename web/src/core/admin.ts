/** Types des réponses de /api/administration/. `null` = « non calculable ». */
type Maybe = number | null;

export interface AdminSummary {
  users: { total: number; active: number; inactive: number; admins: number; new_30d: number; with_farm: number };
  ai: { calls_30d: number; failed_30d: number; failure_pct: Maybe };
  markets: { prices: number; wfp_pct: Maybe; last_wfp_date: string | null };
  pests: { reports_30d: number; alerts: number };
  proposals: { pending: number; approved: number; rejected: number };
  generated_at: string;
}

export interface AdminUser {
  id: string; full_name: string; username: string; phone: string | null; email: string;
  role: string; role_label: string; is_staff: boolean; is_superuser: boolean; is_platform_admin: boolean;
  is_active: boolean; date_joined: string; last_login: string | null;
  farm: { name: string; is_demo: boolean } | null; ai_calls_30d: number | null;
}

export interface UserPage {
  count: number; page: number; page_size: number; pages: number;
  counters: AdminSummary['users']; results: AdminUser[];
}

export interface AIUsage {
  days: number; since: string; calls: number; ok: number; failed: number; success_pct: Maybe; avg_latency_ms: Maybe;
  tokens: { input_tokens: Maybe; output_tokens: Maybe; known_for_calls: number };
  distinct_users: number;
  by_day: { date: string; ok: number; failed: number }[];
  by_provider: { provider: string; model: string; calls: number; failed: number; failure_pct: Maybe; avg_latency_ms: Maybe }[];
  by_feature: { feature: string; label: string; calls: number }[];
  errors: { kind: string; count: number }[];
  top_users: { id: string; name: string | null; calls: number; failed: number }[];
}

export interface MarketsOverview {
  markets_count: number; products_count: number; prices: number; wfp: number; generated: number; other_sources: number;
  wfp_pct: Maybe; generated_pct: Maybe; last_wfp_date: string | null; last_price_date: string | null;
  markets: { id: string; name: string; region: string; prices: number; wfp: number; generated: number; wfp_pct: Maybe;
    last_wfp_date: string | null; last_price_date: string | null }[];
}

export interface PestsOverview {
  days: number; since: string; reports: number; pests: number; alerts_count: number;
  alert_rule: { threshold: number; window_days: number };
  groups: { pest: string; location: string; count: number; count_alert_window: number; last_report: string; alert: boolean }[];
  recent: { id: string; pest: string; location: string; date: string; description: string; reporter: string | null }[];
}

export interface Proposal {
  id: string; guide: string; field: string; field_label: string; pest_name: string;
  proposed_text: string; quote: string;
  source: { title: string; publisher: string; year: string; url: string; trusted: boolean };
  status: 'pending' | 'approved' | 'rejected'; status_label: string; submitted_via: string; created_at: string;
  reviewed_by: string | null; reviewed_at: string | null; review_note: string;
}

export interface ProposalList { counts: AdminSummary['proposals']; results: Proposal[] }
