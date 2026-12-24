export interface JobItem {
  title: string;
  company: string;
  url: string;
  posted: string;
  score?: number;
  reason?: string;
  added_at?: string;
  applied_at?: string;
  ghost_score?: number;
  ghost_risk?: 'Low' | 'Medium' | 'High';
  ghost_reasons?: string[];
  company_type?: 'Direct / Product' | 'Consultancy / Staffing';
}

export interface TrackerRow {
  date: string;
  auto_applied: number;
  manual_applied: number;
  manual_queued: number;
  profile_refreshed?: number;
}

export interface StatusData {
  is_running: boolean;
  task: string;
  logs: string[];
  last_run: string | null;
  last_exit_code: number | null;
  sessions: Record<'naukri' | 'linkedin' | 'instahyre' | 'hirist', boolean>;
  manual_jobs?: JobItem[];
  naukri_external_jobs?: JobItem[];
  applied_jobs?: JobItem[];
  portal_logs?: Record<PortalKey, string[]>;
  applied_today?: number;
  daily_tracker?: TrackerRow[];
  naukri_inbox?: Array<{ summary: string; fetched_at: string }>;
  linkedin_manual_jobs?: JobItem[];
  linkedin_applied_jobs?: JobItem[];
  linkedin_applied_today?: number;
  linkedin_daily_tracker?: TrackerRow[];
  instahyre_manual_jobs?: JobItem[];
  instahyre_applied_jobs?: JobItem[];
  instahyre_applied_today?: number;
  instahyre_daily_tracker?: TrackerRow[];
  hirist_manual_jobs?: JobItem[];
  hirist_applied_jobs?: JobItem[];
  hirist_applied_today?: number;
  hirist_daily_tracker?: TrackerRow[];
  pending_questions?: string[];
  learned_answers?: Record<string, string>;
  resume_info?: { filename: string; exists: boolean; size_kb?: number; updated_at: string | null };
  scheduler?: { enabled: boolean; last_slot: string; slots: Array<{ time: string; label: string }> };
  jobpitch_history?: Array<{
    company: string;
    role: string;
    recruiter_email: string;
    whatsapp_phone: string;
    ats_score?: number;
    stage?: string;
    created_at: string;
    result: any;
  }>;
  interviews?: InterviewItem[];
  interview_scan_meta?: InterviewScanMeta;
  crm_jobs?: CrmJobItem[];
  crm_followup_due?: number;
  funnel_analytics?: FunnelAnalytics;
  resume_variants?: ResumeVariant[];
  offers?: OfferItem[];
  ats_watchlist?: AtsWatchItem[];
  ats_radar_jobs?: AtsRadarJob[];
  contacts?: ContactItem[];
  skill_gap_summary?: {
    top_missing: Array<{ skill: string; count: number }>;
    suggested_project: { title: string; summary: string };
  };
  rejection_insights?: {
    ghosted_count: number;
    rejected_count: number;
    best_portal: string;
    takeaway: string;
  };
  daily_focus?: Array<{ type: string; title: string; subtitle: string; page: NavPage }>;
  health_check?: {
    ok: boolean;
    portals: Record<string, boolean>;
    gmail_configured: boolean;
    ai_configured: boolean;
    warnings: string[];
    checked_at: string;
  };
  system_analyzer?: {
    readiness_score: number;
    portal_audits: Array<{
      portal: string;
      key: PortalKey;
      session_ok: boolean;
      applied_today: number;
      queued_today: number;
      refreshed_today: number;
      yield_pct: number;
      status: 'Healthy' | 'Degraded' | 'Critical';
      note: string;
    }>;
    feature_audits: Array<{ feature: string; ok: boolean; detail: string }>;
    alerts: Array<{ severity: string; area: string; message: string; page: NavPage }>;
    analyzed_at: string;
  };
  freelance_leads?: FreelanceLead[];
  freelance_tasks?: FreelanceTask[];
  freelance_channels?: FreelanceChannel[];
  freelance_portfolio?: FreelancePortfolio;
  freelance_remote_jobs?: FreelanceRemoteJob[];
  telegram_ready?: boolean;
  naukri360_profiles?: Array<{
    id: string;
    name: string;
    active: boolean;
    session_name: string;
    resume_path?: string;
    resume_filename?: string;
    target_roles?: string[];
    skills?: string[];
    preferred_locations?: string[];
    experience_years?: number;
    notice_period?: string;
    daily_target: number;
    match_threshold: number;
    apply_mode: string;
    headline_variant?: number;
    last_optimized_at?: string | null;
    last_overhaul_check_at?: string | null;
    connected?: boolean;
  }>;
  naukri360_report?: {
    score_before: number;
    score_after: number;
    score_disclaimer: string;
    recommended_jobs_available: number;
    inventory: Array<{ section: string; status: string; current: string; recommended: string; priority: string; needs_confirmation: string }>;
    research_blueprint: Array<{ area: string; guidance: string; implementation: string; evidence: string }>;
    recruiter_simulation: { disclaimer: string; avg_before_pct: number; avg_after_pct: number; before: Array<{ query: string; coverage_pct: number }>; after: Array<{ query: string; coverage_pct: number }> };
  };
  naukri360_discovery?: { funnel: any; jobs: any[] };
  naukri360_reports_by_profile?: Record<string, StatusData['naukri360_report']>;
  naukri360_discovery_by_profile?: Record<string, { funnel: any; jobs: any[] }>;
  naukri360_telemetry?: Record<string, {
    latest: any;
    previous: any;
    history: any[];
    overhauls: any[];
    today_applied: number;
    total_logged: number;
    recent_apps: any[];
  }>;
  naukri360_resumes_by_profile?: Record<string, {
    dated: Array<{ filename: string; rel_path: string; size_kb: number; updated_at: string }>;
    tailored: Array<{ filename: string; rel_path: string; size_kb: number; updated_at: string }>;
  }>;
  autoapply_health?: {
    last_run?: any;
    by_profile?: Record<string, any>;
    sessions_by_profile?: Record<string, string>;
    sessions_distinct?: boolean;
  };
  profile: {
    headline?: string;
    target_roles?: string[];
    skills?: string[];
    experience_years?: number;
    notice_period?: string;
    current_ctc?: string | number;
    expected_ctc?: string | number;
    preferred_locations?: string[];
    resume_link?: string;
    linkedin_url?: string;
    github_url?: string;
    portfolio_url?: string;
    gemini_api_key?: string;
    gmail_user?: string;
    gmail_app_password?: string;
    telegram_bot_token?: string;
    telegram_chat_id?: string;
  };
}

export type NavPage = 'overview' | 'analyzer' | 'naukri360' | 'interviews' | 'pipeline' | 'freelance' | 'naukri' | 'linkedin' | 'instahyre' | 'hirist' | 'jobpitch' | 'profile';

export interface FreelanceLead {
  id: string;
  channel: string;
  opportunity_type?: 'Freelance' | 'Remote Job' | 'Onsite / Hybrid';
  stage: string;
  client_name: string;
  contact_handle: string;
  contact_email?: string;
  whatsapp_phone?: string;
  apply_url?: string;
  telegram_post_url?: string;
  project_title: string;
  tech_stack: string[];
  budget_hint: string;
  fit_score: number;
  red_flags: string[];
  summary: string;
  telegram_dm: string;
  email_subject: string;
  email_body: string;
  followup_dm: string;
  suggested_tasks: string[];
  created_at: string;
}

export interface FreelanceTask {
  id: string;
  project: string;
  client: string;
  title: string;
  done: boolean;
  created_at: string;
}

export interface FreelanceChannel {
  id: string;
  username: string;
}

export interface FreelancePortfolio {
  name: string;
  tagline: string;
  bio: string;
  email: string;
  telegram: string;
  github: string;
  linkedin: string;
  offers: Array<{ title: string; timeline: string; deliverables: string }>;
  projects: Array<{ name: string; stack: string; impact: string }>;
}

export interface FreelanceRemoteJob {
  id: string;
  source: string;
  company: string;
  title: string;
  job_type: string;
  location: string;
  url: string;
  posted_at: string;
}

export type CrmStage = 'Applied' | 'Cold Outreach' | 'Replied' | 'Assessment' | 'Interviewing' | 'Offer' | 'Rejected';

export interface ContactItem {
  id: string;
  name: string;
  company: string;
  role: string;
  linkedin_url: string;
  email: string;
}

export interface CrmJobItem {
  key: string;
  portal: string;
  title: string;
  company: string;
  url: string;
  date: string;
  stage: CrmStage;
  recruiter_email: string;
  followup_count: number;
  last_followup_at: string;
  days_since_activity: number;
  needs_followup: boolean;
  referral_contact?: ContactItem | null;
  notes: string;
}

export interface InterviewItem {
  id: string;
  message_id?: string;
  category: 'interview' | 'assessment' | 'reply' | 'rejection';
  status: 'Upcoming' | 'Pending' | 'Completed' | 'Offer' | 'Rejected' | 'Archived';
  company: string;
  role: string;
  round: string;
  scheduled_at: string;
  meeting_url: string;
  assessment_url: string;
  sender_name: string;
  sender_email: string;
  subject: string;
  summary: string;
  notes: string;
  source: 'gmail' | 'manual';
  received_at: string;
  created_at: string;
  prep_pack?: {
    company_focus?: string;
    tech_questions?: string[];
    behavioral_questions?: string[];
    questions_to_ask?: string[];
    research_links?: { glassdoor?: string; ambitionbox?: string; linkedin?: string };
    generated_at?: string;
  };
}

export interface FunnelAnalytics {
  total: number;
  replied: number;
  assessments: number;
  interviews: number;
  offers: number;
  rejected: number;
  reply_rate: number;
  interview_rate: number;
  by_portal: Array<{
    portal: string;
    total: number;
    positive: number;
    interviews: number;
    reply_rate: number;
    interview_rate: number;
  }>;
}

export interface ResumeVariant {
  id: string;
  tag: string;
  filename: string;
  path: string;
  size_kb: number;
  created_at: string;
}

export interface OfferItem {
  id: string;
  company: string;
  role: string;
  work_mode: string;
  location: string;
  joining_bonus_lpa: number;
  recruiter_email: string;
  fixed_lpa: number;
  variable_lpa: number;
  esops_lpa: number;
  total_ctc_lpa: number;
  annual_pf_lpa: number;
  annual_tax_lpa: number;
  monthly_in_hand_inr: number;
  created_at: string;
}

export interface AtsWatchItem {
  id: string;
  name: string;
  ats_type: 'greenhouse' | 'lever' | 'ashby';
  slug: string;
}

export interface AtsRadarJob {
  id: string;
  company: string;
  ats_type: string;
  title: string;
  location: string;
  url: string;
  updated_at: string;
}

export interface InterviewScanMeta {
  last_scan: string | null;
  scanned_count: number;
  new_found: number;
  error?: string;
}
export type PortalKey = 'naukri' | 'linkedin' | 'instahyre' | 'hirist';
export type WorkspaceTab = 'manual' | 'external' | 'applied' | 'tracker' | 'logs' | 'inbox';

export const PORTAL_META: Record<PortalKey, { name: string; accent: string; badge: string }> = {
  naukri: { name: 'Naukri', accent: 'text-sky-400', badge: 'bg-sky-500/15 text-sky-300 border-sky-500/30' },
  linkedin: { name: 'LinkedIn', accent: 'text-blue-400', badge: 'bg-blue-500/15 text-blue-300 border-blue-500/30' },
  instahyre: { name: 'Instahyre', accent: 'text-purple-400', badge: 'bg-purple-500/15 text-purple-300 border-purple-500/30' },
  hirist: { name: 'Hirist', accent: 'text-cyan-400', badge: 'bg-cyan-500/15 text-cyan-300 border-cyan-500/30' },
};
