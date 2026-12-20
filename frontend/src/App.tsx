import React, { useEffect, useRef, useState } from 'react';

interface JobItem {
  title: string;
  company: string;
  url: string;
  posted: string;
  score?: number;
  reason?: string;
  added_at?: string;
  applied_at?: string;
}

interface TrackerRow {
  date: string;
  auto_applied: number;
  manual_applied: number;
  manual_queued: number;
  profile_refreshed?: number;
}

interface StatusData {
  is_running: boolean;
  task: string;
  logs: string[];
  last_run: string | null;
  last_exit_code: number | null;
  sessions: Record<'naukri' | 'linkedin' | 'instahyre' | 'hirist', boolean>;
  manual_jobs?: JobItem[];
  applied_jobs?: JobItem[];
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
  profile: {
    headline?: string;
    target_roles?: string[];
    skills?: string[];
    experience_years?: number;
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

type NavPage = 'overview' | 'naukri' | 'linkedin' | 'instahyre' | 'hirist' | 'jobpitch' | 'profile';
type PortalKey = 'naukri' | 'linkedin' | 'instahyre' | 'hirist';
type WorkspaceTab = 'manual' | 'applied' | 'tracker' | 'logs' | 'inbox';

const PORTAL_META: Record<PortalKey, { name: string; accent: string; badge: string }> = {
  naukri: { name: 'Naukri', accent: 'text-sky-400', badge: 'bg-sky-500/15 text-sky-300 border-sky-500/30' },
  linkedin: { name: 'LinkedIn', accent: 'text-blue-400', badge: 'bg-blue-500/15 text-blue-300 border-blue-500/30' },
  instahyre: { name: 'Instahyre', accent: 'text-purple-400', badge: 'bg-purple-500/15 text-purple-300 border-purple-500/30' },
  hirist: { name: 'Hirist', accent: 'text-cyan-400', badge: 'bg-cyan-500/15 text-cyan-300 border-cyan-500/30' },
};

export default function App() {
  const [page, setPage] = useState<NavPage>('overview');
  const [wsTab, setWsTab] = useState<WorkspaceTab>('manual');
  const [scheduleOpen, setScheduleOpen] = useState(false);
  const [status, setStatus] = useState<StatusData | null>(null);

  // Profile & Resume state
  const [headline, setHeadline] = useState('');
  const [roles, setRoles] = useState('');
  const [skills, setSkills] = useState('');
  const [exp, setExp] = useState('');
  const [saveMsg, setSaveMsg] = useState('');
  const [resumeMsg, setResumeMsg] = useState('');
  const [resumeLink, setResumeLink] = useState('');
  const [linkedinUrl, setLinkedinUrl] = useState('');
  const [githubUrl, setGithubUrl] = useState('');
  const [portfolioUrl, setPortfolioUrl] = useState('');
  const [geminiKey, setGeminiKey] = useState('');
  const [gmailUser, setGmailUser] = useState('');
  const [gmailPass, setGmailPass] = useState('');
  const [tgToken, setTgToken] = useState('');
  const [tgChat, setTgChat] = useState('');
  const [draftMsg, setDraftMsg] = useState('');
  const [copiedLink, setCopiedLink] = useState('');

  // JobPitch AI state
  const [jpTab, setJpTab] = useState<'analyzer' | 'templates' | 'history'>('analyzer');
  const [jdText, setJdText] = useState('');
  const [jdImageB64, setJdImageB64] = useState('');
  const [jdImageMime, setJdImageMime] = useState('image/png');
  const [jpLoading, setJpLoading] = useState(false);
  const [jpError, setJpError] = useState('');
  const [jpResult, setJpResult] = useState<any>(null);
  const [tplCompany, setTplCompany] = useState('');
  const [tplRole, setTplRole] = useState('Frontend / React Developer');
  const [tplRecruiter, setTplRecruiter] = useState('');

  // Filters
  const [jobAge, setJobAge] = useState(2);
  const [maxApply, setMaxApply] = useState(25);
  const [locations, setLocations] = useState('Bengaluru, Hyderabad, Pune, Gurugram, Mumbai, Remote');
  const [workMode, setWorkMode] = useState('');
  const [answersDraft, setAnswersDraft] = useState<Record<string, string>>({});

  const profileLoaded = useRef(false);
  const logsEndRef = useRef<HTMLPreElement | null>(null);

  const fetchStatus = async () => {
    try {
      const res = await fetch('/api/status');
      const data: StatusData = await res.json();
      setStatus(data);
      if (!profileLoaded.current && data.profile) {
        profileLoaded.current = true;
        setHeadline(data.profile.headline || '');
        setRoles((data.profile.target_roles || []).join(', '));
        setSkills((data.profile.skills || []).join(', '));
        setExp(data.profile.experience_years ? String(data.profile.experience_years) : '');
        if (data.profile.preferred_locations?.length) {
          setLocations(data.profile.preferred_locations.join(', '));
        }
        setResumeLink(data.profile.resume_link || '');
        setLinkedinUrl(data.profile.linkedin_url || '');
        setGithubUrl(data.profile.github_url || '');
        setPortfolioUrl(data.profile.portfolio_url || '');
        setGeminiKey(data.profile.gemini_api_key || '');
        setGmailUser(data.profile.gmail_user || '');
        setGmailPass(data.profile.gmail_app_password || '');
        setTgToken(data.profile.telegram_bot_token || '');
        setTgChat(data.profile.telegram_chat_id || '');
      }
    } catch (e) {
      console.error(e);
    }
  };

  useEffect(() => {
    fetchStatus();
    const id = setInterval(fetchStatus, 2000);
    return () => clearInterval(id);
  }, []);

  useEffect(() => {
    if (logsEndRef.current) logsEndRef.current.scrollTop = logsEndRef.current.scrollHeight;
  }, [status?.logs]);

  const post = async (url: string, body?: any) => {
    await fetch(url, {
      method: 'POST',
      headers: body ? { 'Content-Type': 'application/json' } : undefined,
      body: body ? JSON.stringify(body) : undefined,
    });
    fetchStatus();
  };

  const runPortalApply = (portal: PortalKey) =>
    post(`/api/apply/${portal}`, { max_apply: maxApply, job_age: jobAge, locations, work_mode: workMode });

  const removeManual = (portal: PortalKey, url: string) => {
    const endpoint = portal === 'naukri' ? '/api/manual-jobs/remove' : `/api/${portal}/manual-jobs/remove`;
    return post(endpoint, { url });
  };

  const submitAnswer = async (question: string) => {
    const ans = (answersDraft[question] || '').trim();
    if (!ans) return;
    await post('/api/questions/answer', { question, answer: ans });
    setAnswersDraft((prev) => {
      const next = { ...prev };
      delete next[question];
      return next;
    });
  };

  const uploadResume = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = async () => {
      const b64 = (reader.result as string).split(',')[1];
      await post('/api/naukri/resume', { filename: file.name, content_base64: b64 });
      setResumeMsg(`Updated to ${file.name}!`);
      setTimeout(() => setResumeMsg(''), 3000);
    };
    reader.readAsDataURL(file);
  };

  const saveProfile = async (e: React.FormEvent) => {
    e.preventDefault();
    const payload: any = {
      target_roles: roles.split(',').map((s) => s.trim()).filter(Boolean),
      skills: skills.split(',').map((s) => s.trim()).filter(Boolean),
      experience_years: parseFloat(exp) || 0,
      resume_link: resumeLink.trim(),
      linkedin_url: linkedinUrl.trim(),
      github_url: githubUrl.trim(),
      portfolio_url: portfolioUrl.trim(),
      gemini_api_key: geminiKey.trim(),
      gmail_user: gmailUser.trim(),
      gmail_app_password: gmailPass.trim(),
      telegram_bot_token: tgToken.trim(),
      telegram_chat_id: tgChat.trim(),
    };
    if (headline.trim()) payload.headline = headline.trim();
    await fetch('/api/profile', {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ profile: payload }),
    });
    setSaveMsg('Saved!');
    setTimeout(() => setSaveMsg(''), 2500);
  };

  const copyText = async (label: string, text: string) => {
    if (!text) return;
    await navigator.clipboard.writeText(text);
    setCopiedLink(label);
    setTimeout(() => setCopiedLink(''), 1500);
  };

  const handleJdImage = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setJdImageMime(file.type || 'image/png');
    const reader = new FileReader();
    reader.onload = () => setJdImageB64((reader.result as string).split(',')[1] || '');
    reader.readAsDataURL(file);
  };

  const runJobPitchAnalyze = async () => {
    setJpLoading(true);
    setJpError('');
    try {
      const res = await fetch('/api/jobpitch/analyze', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ jd_text: jdText, image_base64: jdImageB64, image_mime: jdImageMime }),
      }).then((r) => r.json());
      if (!res.ok) setJpError(res.error || 'Analysis failed');
      else setJpResult(res.result);
      fetchStatus();
    } catch (err: any) {
      setJpError(err?.message || 'Network error');
    } finally {
      setJpLoading(false);
    }
  };

  const createGmailDraft = async (to: string, subject: string, body: string) => {
    setDraftMsg('');
    const res = await fetch('/api/jobpitch/gmail-draft', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ to, subject, body }),
    }).then((r) => r.json());
    setDraftMsg(res.ok ? res.message : res.error || 'Failed to create draft');
    setTimeout(() => setDraftMsg(''), 4000);
  };

  const openPitchForJob = (job: JobItem) => {
    setJdText(`Role: ${job.title}\nCompany: ${job.company}\nLink: ${job.url}`);
    setTplCompany(job.company);
    setTplRole(job.title);
    setJpTab('analyzer');
    setPage('jobpitch');
  };

  const getPortalData = (p: PortalKey) => {
    if (p === 'naukri') {
      return {
        appliedToday: status?.applied_today ?? 0,
        applied: status?.applied_jobs || [],
        manual: status?.manual_jobs || [],
        tracker: status?.daily_tracker || [],
      };
    }
    if (p === 'linkedin') {
      return {
        appliedToday: status?.linkedin_applied_today ?? 0,
        applied: status?.linkedin_applied_jobs || [],
        manual: status?.linkedin_manual_jobs || [],
        tracker: status?.linkedin_daily_tracker || [],
      };
    }
    if (p === 'instahyre') {
      return {
        appliedToday: status?.instahyre_applied_today ?? 0,
        applied: status?.instahyre_applied_jobs || [],
        manual: status?.instahyre_manual_jobs || [],
        tracker: status?.instahyre_daily_tracker || [],
      };
    }
    return {
      appliedToday: status?.hirist_applied_today ?? 0,
      applied: status?.hirist_applied_jobs || [],
      manual: status?.hirist_manual_jobs || [],
      tracker: status?.hirist_daily_tracker || [],
    };
  };

  const isRunning = status?.is_running ?? false;
  const totalToday = (['naukri', 'linkedin', 'instahyre', 'hirist'] as PortalKey[]).reduce(
    (sum, p) => sum + getPortalData(p).appliedToday,
    0
  );
  const totalManual = (['naukri', 'linkedin', 'instahyre', 'hirist'] as PortalKey[]).reduce(
    (sum, p) => sum + getPortalData(p).manual.length,
    0
  );

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 flex flex-col md:flex-row">
      {/* Persistent Sidebar */}
      <aside className="w-full md:w-60 shrink-0 border-b md:border-b-0 md:border-r border-white/10 bg-slate-950 p-4 flex flex-col justify-between">
        <div className="space-y-6">
          <div className="flex items-center gap-2.5 px-2">
            <div className="w-8 h-8 rounded-lg bg-indigo-600 flex items-center justify-center font-bold text-xs">
              JS
            </div>
            <div>
              <div className="font-semibold text-sm leading-tight">Job Command</div>
              <div className="text-[11px] text-slate-400">India Auto-Apply</div>
            </div>
          </div>

          <nav className="space-y-1 text-sm">
            <button
              onClick={() => setPage('overview')}
              className={`w-full flex items-center justify-between px-3 py-2 rounded-lg font-medium transition ${
                page === 'overview' ? 'bg-indigo-600 text-white' : 'text-slate-400 hover:bg-white/5 hover:text-white'
              }`}
            >
              <span>Overview</span>
              <span className="text-xs opacity-80">{totalToday}/100</span>
            </button>

            <div className="pt-3 pb-1 px-3 text-[10px] uppercase tracking-wider text-slate-500 font-semibold">
              Portals
            </div>
            {(['naukri', 'linkedin', 'instahyre', 'hirist'] as PortalKey[]).map((p) => {
              const d = getPortalData(p);
              return (
                <button
                  key={p}
                  onClick={() => {
                    setPage(p);
                    setWsTab('manual');
                  }}
                  className={`w-full flex items-center justify-between px-3 py-2 rounded-lg font-medium transition ${
                    page === p ? 'bg-slate-800 text-white' : 'text-slate-400 hover:bg-white/5 hover:text-white'
                  }`}
                >
                  <span className="flex items-center gap-2">
                    <span
                      className={`w-2 h-2 rounded-full ${
                        status?.sessions?.[p] ? 'bg-emerald-400' : 'bg-slate-600'
                      }`}
                    />
                    {PORTAL_META[p].name}
                  </span>
                  <span className="text-xs text-slate-400">{d.appliedToday}</span>
                </button>
              );
            })}

            <div className="pt-3 pb-1 px-3 text-[10px] uppercase tracking-wider text-slate-500 font-semibold">
              Outreach
            </div>
            <button
              onClick={() => setPage('jobpitch')}
              className={`w-full flex items-center justify-between px-3 py-2 rounded-lg font-medium transition ${
                page === 'jobpitch' ? 'bg-indigo-600 text-white' : 'text-slate-400 hover:bg-white/5 hover:text-white'
              }`}
            >
              <span>JobPitch AI</span>
              <span className="text-[11px] opacity-80">{status?.jobpitch_history?.length ?? 0}</span>
            </button>

            <div className="pt-3 pb-1 px-3 text-[10px] uppercase tracking-wider text-slate-500 font-semibold">
              Settings
            </div>
            <button
              onClick={() => setPage('profile')}
              className={`w-full flex items-center justify-between px-3 py-2 rounded-lg font-medium transition ${
                page === 'profile' ? 'bg-slate-800 text-white' : 'text-slate-400 hover:bg-white/5 hover:text-white'
              }`}
            >
              <span>Profile & Resume</span>
            </button>
          </nav>
        </div>

        <div className="hidden md:block pt-4 border-t border-white/10 text-[11px] text-slate-400 px-2 space-y-2">
          <div className="grid grid-cols-2 gap-1">
            {[
              { label: 'Resume', val: resumeLink },
              { label: 'LinkedIn', val: linkedinUrl },
              { label: 'GitHub', val: githubUrl },
              { label: 'Website', val: portfolioUrl },
            ].map((item) => (
              <button
                key={item.label}
                type="button"
                onClick={() => copyText(item.label, item.val)}
                className="px-2 py-1 rounded bg-slate-900 hover:bg-slate-800 border border-white/10 text-[10px] text-slate-300 truncate"
              >
                {copiedLink === item.label ? 'Copied!' : `Copy ${item.label}`}
              </button>
            ))}
          </div>
          <div className="flex items-center justify-between pt-1">
            <span>Status</span>
            <span className={isRunning ? 'text-amber-400 font-medium' : 'text-emerald-400'}>
              {isRunning ? 'Running' : 'Idle'}
            </span>
          </div>
          {isRunning && <div className="truncate text-slate-300">{status?.task}</div>}
        </div>
      </aside>

      {/* Main Content Area */}
      <main className="flex-1 min-w-0 p-6 max-w-6xl space-y-6">
        {/* OVERVIEW PAGE */}
        {page === 'overview' && (
          <>
            <div className="flex flex-wrap items-center justify-between gap-4">
              <div>
                <h1 className="text-xl font-semibold">Overview & Daily Flow</h1>
                <p className="text-xs text-slate-400">
                  Track daily volume, trigger individual stages, or jump into any portal workspace.
                </p>
              </div>
              <div className="flex gap-2">
                <button
                  onClick={() => post('/api/digest/send')}
                  className="px-3.5 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 border border-white/10 text-xs font-medium"
                >
                  Send Digest Now
                </button>
                <button
                  disabled={isRunning}
                  onClick={() => post('/api/run')}
                  className="px-4 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-sm font-medium disabled:opacity-50"
                >
                  {isRunning ? 'Running...' : 'Run Morning Optimizer'}
                </button>
              </div>
            </div>

            {/* KPI Strip */}
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
              <div className="bg-slate-900/70 border border-white/10 rounded-xl p-4">
                <div className="text-xs text-slate-400">Applied Today</div>
                <div className="text-2xl font-bold text-emerald-400 mt-1">{totalToday} / 100</div>
              </div>
              <div className="bg-slate-900/70 border border-white/10 rounded-xl p-4">
                <div className="text-xs text-slate-400">Manual Apply Queue</div>
                <div className="text-2xl font-bold text-amber-400 mt-1">{totalManual}</div>
              </div>
              <div className="bg-slate-900/70 border border-white/10 rounded-xl p-4">
                <div className="text-xs text-slate-400">Pending Questions</div>
                <div className="text-2xl font-bold text-sky-400 mt-1">
                  {status?.pending_questions?.length ?? 0}
                </div>
              </div>
              <div className="bg-slate-900/70 border border-white/10 rounded-xl p-4">
                <div className="flex items-center justify-between">
                  <span className="text-xs text-slate-400">Auto-Schedule</span>
                  <button
                    onClick={() => setScheduleOpen(true)}
                    className="text-[11px] text-indigo-400 hover:underline"
                  >
                    View Pipeline →
                  </button>
                </div>
                <button
                  onClick={() => post('/api/scheduler/toggle')}
                  className={`mt-1.5 px-3 py-1 rounded-lg text-xs font-semibold ${
                    status?.scheduler?.enabled
                      ? 'bg-emerald-500/20 text-emerald-300 border border-emerald-500/30'
                      : 'bg-slate-800 text-slate-400 border border-white/10'
                  }`}
                >
                  {status?.scheduler?.enabled ? 'ON (8:45 AM IST)' : 'OFF'}
                </button>
              </div>
            </div>

            {/* 4 Portal Cards */}
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
              {(['naukri', 'linkedin', 'instahyre', 'hirist'] as PortalKey[]).map((p) => {
                const d = getPortalData(p);
                const connected = status?.sessions?.[p];
                return (
                  <div
                    key={p}
                    className="bg-slate-900/70 border border-white/10 rounded-xl p-4 flex flex-col justify-between gap-4"
                  >
                    <div className="space-y-2">
                      <div className="flex items-center justify-between">
                        <span className={`font-semibold ${PORTAL_META[p].accent}`}>{PORTAL_META[p].name}</span>
                        <span
                          className={`text-[11px] px-2 py-0.5 rounded-full border ${
                            connected
                              ? 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30'
                              : 'bg-slate-800 text-slate-400 border-white/10'
                          }`}
                        >
                          {connected ? 'Connected' : 'Login needed'}
                        </span>
                      </div>
                      <div className="text-xs text-slate-400 flex justify-between">
                        <span>Applied today: <strong className="text-slate-200">{d.appliedToday}/25</strong></span>
                        <span>Manual: <strong className="text-amber-400">{d.manual.length}</strong></span>
                      </div>
                    </div>

                    <div className="flex flex-col gap-1.5">
                      <button
                        onClick={() => {
                          setPage(p);
                          setWsTab('manual');
                        }}
                        className="w-full py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-xs font-medium border border-white/10"
                      >
                        Open Workspace →
                      </button>
                      <div className="flex gap-1.5">
                        <button
                          disabled={isRunning}
                          onClick={() => runPortalApply(p)}
                          className="flex-1 py-1.5 rounded-lg bg-emerald-600/90 hover:bg-emerald-600 text-xs font-medium disabled:opacity-50"
                        >
                          Auto-Apply
                        </button>
                        <button
                          disabled={isRunning}
                          onClick={() => post(`/api/login/${p}`)}
                          className="px-2.5 py-1.5 rounded-lg bg-slate-900 hover:bg-slate-800 text-xs border border-white/10 disabled:opacity-50"
                        >
                          Login
                        </button>
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>

            {/* Compact Live Activity */}
            <div className="bg-slate-900/70 border border-white/10 rounded-xl p-4 space-y-2">
              <div className="flex items-center justify-between text-xs">
                <span className="font-semibold text-slate-300">Live Activity</span>
                <span className="text-slate-400">
                  {status?.last_run ? `Last run: ${status.last_run} (exit ${status.last_exit_code})` : 'Idle'}
                </span>
              </div>
              <pre
                ref={logsEndRef}
                className="bg-slate-950 border border-white/10 rounded-lg p-3 text-xs text-emerald-300 h-36 overflow-y-auto whitespace-pre-wrap"
              >
                {status?.logs?.length ? status.logs.join('\n') : 'No activity yet.'}
              </pre>
            </div>
          </>
        )}

        {/* PORTAL WORKSPACE (NAUKRI / LINKEDIN / INSTAHYRE / HIRIST) */}
        {(page === 'naukri' || page === 'linkedin' || page === 'instahyre' || page === 'hirist') && (() => {
          const p = page as PortalKey;
          const d = getPortalData(p);
          return (
            <>
              <div className="flex flex-wrap items-center justify-between gap-4">
                <div>
                  <div className="flex items-center gap-2.5">
                    <h1 className="text-xl font-semibold">{PORTAL_META[p].name} Workspace</h1>
                    <span className={`text-xs px-2.5 py-0.5 rounded-full border ${PORTAL_META[p].badge}`}>
                      {d.appliedToday} / {maxApply} Today
                    </span>
                  </div>
                  <p className="text-xs text-slate-400 mt-0.5">
                    Auto-Apply, review Manual Apply links, and track daily progress.
                  </p>
                </div>

                <div className="flex flex-wrap gap-2">
                  <button
                    disabled={isRunning}
                    onClick={() => post(`/api/login/${p}`)}
                    className="px-3 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 border border-white/10 text-xs font-medium disabled:opacity-50"
                  >
                    Connect / Re-login
                  </button>
                  {(p === 'naukri' || p === 'linkedin') && (
                    <button
                      disabled={isRunning}
                      onClick={() => post(`/api/${p}/refresh`)}
                      className="px-3.5 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 border border-white/10 text-xs font-medium disabled:opacity-50"
                    >
                      Refresh {PORTAL_META[p].name} Profile
                    </button>
                  )}
                  <button
                    disabled={isRunning}
                    onClick={() => runPortalApply(p)}
                    className="px-4 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-xs font-semibold disabled:opacity-50"
                  >
                    {isRunning ? 'Running...' : `Auto-Apply ${PORTAL_META[p].name}`}
                  </button>
                </div>
              </div>

              {/* Compact Filter Bar */}
              <div className="bg-slate-900/70 border border-white/10 rounded-xl p-3 grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
                <div>
                  <label className="block text-[11px] text-slate-400 mb-1">Posted Within</label>
                  <select
                    value={jobAge}
                    onChange={(e) => setJobAge(Number(e.target.value))}
                    className="w-full bg-slate-950 border border-white/10 rounded-lg px-2.5 py-1.5"
                  >
                    <option value={1}>1 Day</option>
                    <option value={2}>2 Days</option>
                    <option value={3}>3 Days</option>
                  </select>
                </div>
                <div>
                  <label className="block text-[11px] text-slate-400 mb-1">Daily Limit</label>
                  <select
                    value={maxApply}
                    onChange={(e) => setMaxApply(Number(e.target.value))}
                    className="w-full bg-slate-950 border border-white/10 rounded-lg px-2.5 py-1.5"
                  >
                    <option value={10}>10 Jobs</option>
                    <option value={25}>25 Jobs</option>
                    <option value={50}>50 Jobs</option>
                  </select>
                </div>
                <div>
                  <label className="block text-[11px] text-slate-400 mb-1">Locations</label>
                  <input
                    value={locations}
                    onChange={(e) => setLocations(e.target.value)}
                    className="w-full bg-slate-950 border border-white/10 rounded-lg px-2.5 py-1.5"
                  />
                </div>
                <div>
                  <label className="block text-[11px] text-slate-400 mb-1">Work Mode</label>
                  <select
                    value={workMode}
                    onChange={(e) => setWorkMode(e.target.value)}
                    className="w-full bg-slate-950 border border-white/10 rounded-lg px-2.5 py-1.5"
                  >
                    <option value="">All Modes</option>
                    <option value="remote">Remote</option>
                    <option value="hybrid">Hybrid</option>
                  </select>
                </div>
              </div>

              {/* LinkedIn Pending Questions Banner */}
              {p === 'linkedin' && (status?.pending_questions?.length ?? 0) > 0 && (
                <div className="bg-amber-950/30 border border-amber-500/30 rounded-xl p-4 space-y-2.5">
                  <div className="flex items-center justify-between text-xs">
                    <span className="font-semibold text-amber-300">
                      Pending Questions ({status?.pending_questions?.length})
                    </span>
                    <span className="text-amber-200/70">Answer once — saved to profile.yaml</span>
                  </div>
                  <div className="space-y-2">
                    {status?.pending_questions?.map((q) => (
                      <div key={q} className="flex flex-wrap items-center gap-2 bg-slate-950/80 p-2 rounded-lg border border-white/10">
                        <span className="text-xs text-slate-200 flex-1 min-w-[200px]">{q}</span>
                        <input
                          value={answersDraft[q] || ''}
                          onChange={(e) => setAnswersDraft({ ...answersDraft, [q]: e.target.value })}
                          placeholder="Answer..."
                          className="bg-slate-900 border border-white/10 rounded-lg px-2.5 py-1 text-xs w-44"
                        />
                        <button
                          onClick={() => submitAnswer(q)}
                          className="px-3 py-1 rounded-lg bg-amber-600 hover:bg-amber-500 text-xs font-medium"
                        >
                          Save
                        </button>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {/* Tabbed Workspace */}
              <div className="bg-slate-900/70 border border-white/10 rounded-xl overflow-hidden">
                <div className="flex flex-wrap border-b border-white/10 bg-slate-950/50 px-3 pt-2 gap-1 text-xs">
                  {[
                    { id: 'manual', label: `Manual Apply (${d.manual.length})` },
                    { id: 'applied', label: `Applied Log (${d.applied.length})` },
                    { id: 'tracker', label: 'Daily Tracker' },
                    { id: 'logs', label: 'Live Logs' },
                    ...(p === 'naukri' ? [{ id: 'inbox', label: `Recruiter Inbox (${status?.naukri_inbox?.length ?? 0})` }] : []),
                  ].map((t) => (
                    <button
                      key={t.id}
                      onClick={() => setWsTab(t.id as WorkspaceTab)}
                      className={`px-3.5 py-2 rounded-t-lg font-medium border-b-2 transition ${
                        wsTab === t.id
                          ? 'border-indigo-500 text-white bg-slate-900/80'
                          : 'border-transparent text-slate-400 hover:text-slate-200'
                      }`}
                    >
                      {t.label}
                    </button>
                  ))}
                </div>

                <div className="p-4">
                  {wsTab === 'manual' && (
                    <div className="space-y-2 max-h-[420px] overflow-y-auto">
                      {d.manual.length ? (
                        d.manual.map((job) => (
                          <div
                            key={job.url}
                            className="flex items-center justify-between gap-3 p-3 rounded-lg bg-slate-950 border border-white/5"
                          >
                            <div className="min-w-0">
                              <a
                                href={job.url}
                                target="_blank"
                                rel="noreferrer"
                                className="text-xs font-semibold text-indigo-400 hover:underline block truncate"
                              >
                                {job.company} — {job.title} ↗
                              </a>
                              <div className="text-[11px] text-slate-400">
                                {job.score ? `${job.score}/5 ★ • ` : ''}{job.posted} • {job.reason}
                              </div>
                            </div>
                            <div className="flex items-center gap-1.5 shrink-0">
                              <a
                                href={`https://www.linkedin.com/search/results/people/?keywords=${encodeURIComponent(`Talent Acquisition ${job.company}`)}`}
                                target="_blank"
                                rel="noreferrer"
                                className="px-2.5 py-1 rounded-lg bg-blue-600/20 hover:bg-blue-600/40 text-blue-300 border border-blue-500/30 text-xs"
                              >
                                Recruiter ↗
                              </a>
                              <button
                                onClick={() => openPitchForJob(job)}
                                className="px-2.5 py-1 rounded-lg bg-indigo-600/80 hover:bg-indigo-600 text-xs"
                              >
                                Pitch →
                              </button>
                              <button
                                onClick={() => removeManual(p, job.url)}
                                className="px-2.5 py-1 rounded-lg bg-slate-800 hover:bg-slate-700 text-xs"
                              >
                                Done
                              </button>
                            </div>
                          </div>
                        ))
                      ) : (
                        <div className="text-xs text-slate-500 py-8 text-center">No jobs in Manual Apply queue.</div>
                      )}
                    </div>
                  )}

                  {wsTab === 'applied' && (
                    <div className="space-y-2 max-h-[420px] overflow-y-auto">
                      {d.applied.length ? (
                        d.applied.map((job, i) => (
                          <div key={i} className="p-3 rounded-lg bg-slate-950 border border-white/5">
                            <a
                              href={job.url}
                              target="_blank"
                              rel="noreferrer"
                              className="text-xs font-semibold text-emerald-400 hover:underline block truncate"
                            >
                              {job.company} — {job.title} ↗
                            </a>
                            <div className="text-[11px] text-slate-400">
                              {job.score ? `${job.score}/5 ★ • ` : ''}{job.applied_at}
                            </div>
                          </div>
                        ))
                      ) : (
                        <div className="text-xs text-slate-500 py-8 text-center">No auto-applied jobs logged yet.</div>
                      )}
                    </div>
                  )}

                  {wsTab === 'tracker' && (
                    <div className="overflow-x-auto">
                      <table className="w-full text-left text-xs">
                        <thead className="text-slate-400 border-b border-white/10 uppercase">
                          <tr>
                            <th className="py-2 pr-4">Date</th>
                            <th className="py-2 pr-4">Auto-Applied</th>
                            <th className="py-2 pr-4">Manual Applied</th>
                            <th className="py-2 pr-4">Manual Queued</th>
                            <th className="py-2">Total Applied</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-white/5">
                          {d.tracker.length ? (
                            d.tracker.map((row) => (
                              <tr key={row.date}>
                                <td className="py-2.5 pr-4 font-medium">{row.date}</td>
                                <td className="py-2.5 pr-4 text-emerald-400 font-semibold">{row.auto_applied}</td>
                                <td className="py-2.5 pr-4 text-sky-400 font-semibold">{row.manual_applied}</td>
                                <td className="py-2.5 pr-4 text-amber-400">{row.manual_queued}</td>
                                <td className="py-2.5 font-bold text-indigo-400">
                                  {row.auto_applied + row.manual_applied}
                                </td>
                              </tr>
                            ))
                          ) : (
                            <tr>
                              <td colSpan={5} className="py-6 text-center text-slate-500">
                                No daily activity tracked yet.
                              </td>
                            </tr>
                          )}
                        </tbody>
                      </table>
                    </div>
                  )}

                  {wsTab === 'logs' && (
                    <pre
                      ref={logsEndRef}
                      className="bg-slate-950 border border-white/10 rounded-lg p-3 text-xs text-emerald-300 h-80 overflow-y-auto whitespace-pre-wrap"
                    >
                      {status?.logs?.length ? status.logs.join('\n') : 'No runs yet.'}
                    </pre>
                  )}

                  {wsTab === 'inbox' && p === 'naukri' && (
                    <div className="space-y-3">
                      <button
                        disabled={isRunning}
                        onClick={() => post('/api/naukri/inbox')}
                        className="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-xs border border-white/10 disabled:opacity-50"
                      >
                        Sync Recruiter Inbox
                      </button>
                      <div className="space-y-2 max-h-72 overflow-y-auto">
                        {status?.naukri_inbox?.length ? (
                          status.naukri_inbox.map((m, i) => (
                            <div key={i} className="p-2.5 rounded-lg bg-slate-950 border border-white/5 text-xs">
                              {m.summary}
                            </div>
                          ))
                        ) : (
                          <div className="text-xs text-slate-500 py-4">No messages synced yet.</div>
                        )}
                      </div>
                    </div>
                  )}
                </div>
              </div>
            </>
          );
        })()}

        {/* JOBPITCH AI PAGE */}
        {page === 'jobpitch' && (
          <div className="space-y-5">
            <div className="flex flex-wrap items-center justify-between gap-4">
              <div>
                <h1 className="text-xl font-semibold">JobPitch AI — Outreach & JD Analyzer</h1>
                <p className="text-xs text-slate-400">
                  Paste a JD or upload a job screenshot to extract recruiter contacts and generate tailored pitches.
                </p>
              </div>
              <div className="flex gap-1 bg-slate-900 p-1 rounded-xl border border-white/10 text-xs">
                {(['analyzer', 'templates', 'history'] as const).map((t) => (
                  <button
                    key={t}
                    onClick={() => setJpTab(t)}
                    className={`px-3 py-1.5 rounded-lg capitalize font-medium ${
                      jpTab === t ? 'bg-indigo-600 text-white' : 'text-slate-400 hover:text-white'
                    }`}
                  >
                    {t}
                  </button>
                ))}
              </div>
            </div>

            {jpTab === 'analyzer' && (
              <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
                <div className="bg-slate-900/70 border border-white/10 rounded-xl p-4 space-y-3">
                  <div className="flex items-center justify-between text-xs">
                    <span className="font-semibold text-slate-200">Job Description / Screenshot</span>
                    <label className="cursor-pointer px-2.5 py-1 rounded-lg bg-slate-800 hover:bg-slate-700 border border-white/10">
                      {jdImageB64 ? 'Screenshot Ready ✓' : 'Upload Screenshot'}
                      <input type="file" accept="image/*" onChange={handleJdImage} className="hidden" />
                    </label>
                  </div>
                  <textarea
                    value={jdText}
                    onChange={(e) => setJdText(e.target.value)}
                    rows={8}
                    placeholder="Paste job description, recruiter post, or email here..."
                    className="w-full bg-slate-950 border border-white/10 rounded-lg p-3 text-xs"
                  />
                  {jpError && <div className="text-xs text-rose-400">{jpError}</div>}
                  <div className="flex gap-2">
                    <button
                      disabled={jpLoading || (!jdText.trim() && !jdImageB64)}
                      onClick={runJobPitchAnalyze}
                      className="px-4 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-xs font-semibold disabled:opacity-50"
                    >
                      {jpLoading ? 'Analyzing with Gemini...' : 'Analyze & Generate Pitches'}
                    </button>
                    <button
                      onClick={() => {
                        setJdText('');
                        setJdImageB64('');
                        setJpResult(null);
                      }}
                      className="px-3 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 text-xs"
                    >
                      Clear
                    </button>
                  </div>
                </div>

                <div className="bg-slate-900/70 border border-white/10 rounded-xl p-4 space-y-3">
                  <div className="text-xs font-semibold text-slate-200">Generated Outreach Pitches</div>
                  {jpResult ? (
                    <div className="space-y-3 text-xs max-h-[420px] overflow-y-auto pr-1">
                      <div className="grid grid-cols-2 gap-2 bg-slate-950 p-2.5 rounded-lg border border-white/5">
                        <div><span className="text-slate-400">Company:</span> {jpResult.company || '-'}</div>
                        <div><span className="text-slate-400">Role:</span> {jpResult.role || '-'}</div>
                        <div><span className="text-slate-400">Email:</span> {jpResult.recruiter_email || '-'}</div>
                        <div className="flex items-center justify-between">
                          <span><span className="text-slate-400">ATS:</span> <strong className="text-emerald-400">{jpResult.ats_score ?? 0}%</strong></span>
                          {jpResult.company && (
                            <a
                              href={`https://www.linkedin.com/search/results/people/?keywords=${encodeURIComponent(`Talent Acquisition ${jpResult.company}`)}`}
                              target="_blank"
                              rel="noreferrer"
                              className="text-blue-400 hover:underline"
                            >
                              Find Recruiter ↗
                            </a>
                          )}
                        </div>
                      </div>

                      {((jpResult.matched_keywords?.length ?? 0) > 0 || (jpResult.missing_keywords?.length ?? 0) > 0) && (
                        <div className="bg-slate-950 p-3 rounded-lg border border-white/5 space-y-2">
                          <div className="font-semibold text-slate-300">ATS Resume Gap Check</div>
                          {jpResult.matched_keywords?.length > 0 && (
                            <div className="flex flex-wrap gap-1">
                              {jpResult.matched_keywords.map((k: string) => (
                                <span key={k} className="px-2 py-0.5 rounded bg-emerald-500/15 text-emerald-300 text-[10px]">
                                  ✓ {k}
                                </span>
                              ))}
                            </div>
                          )}
                          {jpResult.missing_keywords?.length > 0 && (
                            <div className="flex flex-wrap gap-1">
                              {jpResult.missing_keywords.map((k: string) => (
                                <span key={k} className="px-2 py-0.5 rounded bg-amber-500/15 text-amber-300 text-[10px]">
                                  Missing: {k}
                                </span>
                              ))}
                            </div>
                          )}
                        </div>
                      )}

                      <div className="bg-slate-950 p-3 rounded-lg border border-white/5 space-y-1.5">
                        <div className="flex items-center justify-between font-semibold text-indigo-300">
                          <span>Direct Email</span>
                          <div className="flex gap-1.5">
                            <button
                              onClick={() => copyText('Direct Email', `Subject: ${jpResult.direct_subject}\n\n${jpResult.direct_body}`)}
                              className="px-2 py-0.5 rounded bg-slate-800 hover:bg-slate-700"
                            >
                              Copy
                            </button>
                            <button
                              onClick={() => createGmailDraft(jpResult.recruiter_email || '', jpResult.direct_subject || '', jpResult.direct_body || '')}
                              className="px-2 py-0.5 rounded bg-emerald-600 hover:bg-emerald-500 text-white"
                            >
                              Save Gmail Draft
                            </button>
                            <a
                              href={`https://mail.google.com/mail/?view=cm&fs=1&to=${encodeURIComponent(jpResult.recruiter_email || '')}&su=${encodeURIComponent(jpResult.direct_subject || '')}&body=${encodeURIComponent(jpResult.direct_body || '')}`}
                              target="_blank"
                              rel="noreferrer"
                              className="px-2 py-0.5 rounded bg-indigo-600 hover:bg-indigo-500 text-white"
                            >
                              Open Gmail ↗
                            </a>
                          </div>
                        </div>
                        {draftMsg && <div className="text-[11px] text-emerald-400">{draftMsg}</div>}
                        <div className="text-slate-300 font-medium">Subject: {jpResult.direct_subject}</div>
                        <div className="text-slate-400 whitespace-pre-wrap">{jpResult.direct_body}</div>
                      </div>

                      <div className="bg-slate-950 p-3 rounded-lg border border-white/5 space-y-1.5">
                        <div className="flex items-center justify-between font-semibold text-sky-300">
                          <span>LinkedIn DM</span>
                          <button
                            onClick={() => copyText('LinkedIn DM', jpResult.linkedin_dm || '')}
                            className="px-2 py-0.5 rounded bg-slate-800 hover:bg-slate-700"
                          >
                            Copy
                          </button>
                        </div>
                        <div className="text-slate-400 whitespace-pre-wrap">{jpResult.linkedin_dm}</div>
                      </div>

                      <div className="bg-slate-950 p-3 rounded-lg border border-white/5 space-y-1.5">
                        <div className="flex items-center justify-between font-semibold text-emerald-300">
                          <span>WhatsApp Pitch</span>
                          <div className="flex gap-1.5">
                            <button
                              onClick={() => copyText('WhatsApp', jpResult.whatsapp_msg || '')}
                              className="px-2 py-0.5 rounded bg-slate-800 hover:bg-slate-700"
                            >
                              Copy
                            </button>
                            <a
                              href={`https://wa.me/${(jpResult.whatsapp_phone || '').replace(/\D/g, '')}?text=${encodeURIComponent(jpResult.whatsapp_msg || '')}`}
                              target="_blank"
                              rel="noreferrer"
                              className="px-2 py-0.5 rounded bg-emerald-600 hover:bg-emerald-500 text-white"
                            >
                              WhatsApp ↗
                            </a>
                          </div>
                        </div>
                        <div className="text-slate-400 whitespace-pre-wrap">{jpResult.whatsapp_msg}</div>
                      </div>

                      {jpResult.followup_body && (
                        <div className="bg-slate-950 p-3 rounded-lg border border-white/5 space-y-1.5">
                          <div className="flex items-center justify-between font-semibold text-amber-300">
                            <span>3-Day Follow-Up Email</span>
                            <div className="flex gap-1.5">
                              <button
                                onClick={() => copyText('Follow-Up', `Subject: ${jpResult.followup_subject}\n\n${jpResult.followup_body}`)}
                                className="px-2 py-0.5 rounded bg-slate-800 hover:bg-slate-700"
                              >
                                Copy
                              </button>
                              <a
                                href={`https://mail.google.com/mail/?view=cm&fs=1&to=${encodeURIComponent(jpResult.recruiter_email || '')}&su=${encodeURIComponent(jpResult.followup_subject || '')}&body=${encodeURIComponent(jpResult.followup_body || '')}`}
                                target="_blank"
                                rel="noreferrer"
                                className="px-2 py-0.5 rounded bg-amber-600 hover:bg-amber-500 text-white"
                              >
                                Open Gmail ↗
                              </a>
                            </div>
                          </div>
                          <div className="text-slate-400 whitespace-pre-wrap">{jpResult.followup_body}</div>
                        </div>
                      )}

                      {jpResult.tailored_bullets?.length > 0 && (
                        <div className="bg-slate-950 p-3 rounded-lg border border-white/5 space-y-2">
                          <div className="flex items-center justify-between font-semibold text-sky-300">
                            <span>Tailored Resume Bullets (ATS-Optimized)</span>
                            <button
                              onClick={() => copyText('Bullets', jpResult.tailored_bullets.map((b: string) => `• ${b}`).join('\n'))}
                              className="px-2 py-0.5 rounded bg-slate-800 hover:bg-slate-700"
                            >
                              Copy All
                            </button>
                          </div>
                          <ul className="space-y-1 text-slate-300 list-disc pl-4">
                            {jpResult.tailored_bullets.map((b: string, idx: number) => (
                              <li key={idx}>{b}</li>
                            ))}
                          </ul>
                        </div>
                      )}

                      {jpResult.interview_prep?.length > 0 && (
                        <div className="bg-slate-950 p-3 rounded-lg border border-white/5 space-y-2">
                          <div className="font-semibold text-purple-300">Interview Prep (Tailored to JD)</div>
                          {jpResult.interview_prep.map((q: any, idx: number) => (
                            <div key={idx} className="border-t border-white/5 pt-1.5">
                              <div className="text-slate-200 font-medium">{idx + 1}. {q.question}</div>
                              <div className="text-slate-400 text-[11px]">{q.tip}</div>
                            </div>
                          ))}
                        </div>
                      )}
                    </div>
                  ) : (
                    <div className="text-xs text-slate-500 py-16 text-center">
                      Paste a JD or upload a screenshot and click Analyze.
                    </div>
                  )}
                </div>
              </div>
            )}

            {jpTab === 'templates' && (
              <div className="bg-slate-900/70 border border-white/10 rounded-xl p-5 space-y-4">
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 text-xs">
                  <input
                    value={tplCompany}
                    onChange={(e) => setTplCompany(e.target.value)}
                    placeholder="Company Name"
                    className="bg-slate-950 border border-white/10 rounded-lg px-3 py-2"
                  />
                  <input
                    value={tplRole}
                    onChange={(e) => setTplRole(e.target.value)}
                    placeholder="Role Title"
                    className="bg-slate-950 border border-white/10 rounded-lg px-3 py-2"
                  />
                  <input
                    value={tplRecruiter}
                    onChange={(e) => setTplRecruiter(e.target.value)}
                    placeholder="Recruiter / Contact Name"
                    className="bg-slate-950 border border-white/10 rounded-lg px-3 py-2"
                  />
                </div>
                {(() => {
                  const hi = tplRecruiter ? `Hi ${tplRecruiter}` : 'Hi';
                  const comp = tplCompany || 'your team';
                  const dm = `${hi}, I noticed ${comp} is hiring for ${tplRole}. With ${exp || '3.5'}+ years in React.js, Next.js & TypeScript, I'd love to be considered.\nResume: ${resumeLink || '[Add Resume Link]'}`;
                  return (
                    <div className="bg-slate-950 border border-white/10 rounded-lg p-3 space-y-2 text-xs">
                      <div className="flex items-center justify-between font-semibold text-indigo-300">
                        <span>Quick LinkedIn DM / WhatsApp Template</span>
                        <button onClick={() => copyText('Template', dm)} className="px-2.5 py-1 rounded bg-slate-800 hover:bg-slate-700">
                          Copy
                        </button>
                      </div>
                      <pre className="text-slate-300 whitespace-pre-wrap font-sans">{dm}</pre>
                    </div>
                  );
                })()}
              </div>
            )}

            {jpTab === 'history' && (
              <div className="bg-slate-900/70 border border-white/10 rounded-xl p-5 space-y-3">
                <div className="flex items-center justify-between">
                  <span className="text-sm font-semibold">Outreach History ({status?.jobpitch_history?.length ?? 0})</span>
                  <button
                    onClick={() => post('/api/jobpitch/clear-history')}
                    className="px-3 py-1 rounded-lg bg-slate-800 hover:bg-slate-700 text-xs"
                  >
                    Clear History
                  </button>
                </div>
                <div className="space-y-2 max-h-80 overflow-y-auto">
                  {status?.jobpitch_history?.length ? (
                    status.jobpitch_history.map((item, i) => (
                      <div
                        key={i}
                        className="p-3 rounded-lg bg-slate-950 border border-white/5 flex items-center justify-between gap-3 text-xs"
                      >
                        <div
                          onClick={() => {
                            setJpResult(item.result);
                            setJpTab('analyzer');
                          }}
                          className="cursor-pointer min-w-0 flex-1"
                        >
                          <div className="font-semibold text-indigo-300 hover:underline truncate">
                            {item.company || 'Company'} — {item.role || 'Role'}
                            {item.ats_score ? ` (${item.ats_score}% ATS)` : ''}
                          </div>
                          <div className="text-[11px] text-slate-400">
                            {item.recruiter_email || item.whatsapp_phone || 'No contact'} • {item.created_at}
                          </div>
                        </div>
                        <select
                          value={item.stage || 'Sent'}
                          onChange={(e) => post('/api/jobpitch/stage', { index: i, stage: e.target.value })}
                          className="bg-slate-900 border border-white/10 rounded-lg px-2 py-1 text-[11px]"
                        >
                          <option value="Sent">Sent</option>
                          <option value="Followed Up">Followed Up</option>
                          <option value="Replied">Replied</option>
                          <option value="Interview">Interview</option>
                        </select>
                      </div>
                    ))
                  ) : (
                    <div className="text-xs text-slate-500 py-6 text-center">No pitches generated yet.</div>
                  )}
                </div>
              </div>
            )}
          </div>
        )}

        {/* PROFILE & RESUME SETTINGS PAGE */}
        {page === 'profile' && (
          <div className="space-y-6 max-w-3xl">
            <div>
              <h1 className="text-xl font-semibold">Profile & Resume Settings</h1>
              <p className="text-xs text-slate-400">Manage your base PDF resume and `profile.yaml` keywords.</p>
            </div>

            <div className="bg-slate-900/70 border border-white/10 rounded-xl p-5 flex flex-wrap items-center justify-between gap-4">
              <div>
                <div className="text-xs text-slate-400">Active Base Resume</div>
                <div className="text-sm font-semibold mt-0.5">
                  {status?.resume_info?.filename || 'Abhishek_Anand_Resume.pdf'}
                </div>
                <div className="text-xs text-slate-400 mt-0.5">
                  {status?.resume_info?.size_kb ? `${status.resume_info.size_kb} KB • ` : ''}
                  Updated: {status?.resume_info?.updated_at || 'Unknown'}
                </div>
              </div>
              <div className="flex items-center gap-3">
                {resumeMsg && <span className="text-xs text-emerald-400">{resumeMsg}</span>}
                <label className="cursor-pointer px-4 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 text-xs font-medium border border-white/10">
                  Replace Base PDF
                  <input type="file" accept=".pdf" onChange={uploadResume} className="hidden" />
                </label>
              </div>
            </div>

            <form onSubmit={saveProfile} className="bg-slate-900/70 border border-white/10 rounded-xl p-5 space-y-4">
              <div className="flex items-center justify-between">
                <h2 className="text-sm font-semibold">Keywords & Roles (profile.yaml)</h2>
                {saveMsg && <span className="text-xs text-emerald-400">{saveMsg}</span>}
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-sm">
                <div className="sm:col-span-2">
                  <label className="block text-xs text-slate-400 mb-1">Custom Headline (optional)</label>
                  <input
                    value={headline}
                    onChange={(e) => setHeadline(e.target.value)}
                    className="w-full bg-slate-950 border border-white/10 rounded-lg px-3 py-2"
                  />
                </div>
                <div>
                  <label className="block text-xs text-slate-400 mb-1">Target Roles (comma-separated)</label>
                  <input
                    value={roles}
                    onChange={(e) => setRoles(e.target.value)}
                    className="w-full bg-slate-950 border border-white/10 rounded-lg px-3 py-2"
                  />
                </div>
                <div>
                  <label className="block text-xs text-slate-400 mb-1">Experience (years)</label>
                  <input
                    type="number"
                    step="0.5"
                    value={exp}
                    onChange={(e) => setExp(e.target.value)}
                    className="w-full bg-slate-950 border border-white/10 rounded-lg px-3 py-2"
                  />
                </div>
                <div className="sm:col-span-2">
                  <label className="block text-xs text-slate-400 mb-1">Core Skills (comma-separated)</label>
                  <input
                    value={skills}
                    onChange={(e) => setSkills(e.target.value)}
                    className="w-full bg-slate-950 border border-white/10 rounded-lg px-3 py-2"
                  />
                </div>
                <div>
                  <label className="block text-xs text-slate-400 mb-1">Resume Drive/Public Link</label>
                  <input
                    value={resumeLink}
                    onChange={(e) => setResumeLink(e.target.value)}
                    className="w-full bg-slate-950 border border-white/10 rounded-lg px-3 py-2"
                  />
                </div>
                <div>
                  <label className="block text-xs text-slate-400 mb-1">LinkedIn URL</label>
                  <input
                    value={linkedinUrl}
                    onChange={(e) => setLinkedinUrl(e.target.value)}
                    className="w-full bg-slate-950 border border-white/10 rounded-lg px-3 py-2"
                  />
                </div>
                <div>
                  <label className="block text-xs text-slate-400 mb-1">GitHub URL</label>
                  <input
                    value={githubUrl}
                    onChange={(e) => setGithubUrl(e.target.value)}
                    className="w-full bg-slate-950 border border-white/10 rounded-lg px-3 py-2"
                  />
                </div>
                <div>
                  <label className="block text-xs text-slate-400 mb-1">Portfolio / Website URL</label>
                  <input
                    value={portfolioUrl}
                    onChange={(e) => setPortfolioUrl(e.target.value)}
                    className="w-full bg-slate-950 border border-white/10 rounded-lg px-3 py-2"
                  />
                </div>
                <div className="sm:col-span-2">
                  <label className="block text-xs text-slate-400 mb-1">Gemini API Key (for JobPitch AI)</label>
                  <input
                    type="password"
                    value={geminiKey}
                    onChange={(e) => setGeminiKey(e.target.value)}
                    placeholder="AIza..."
                    className="w-full bg-slate-950 border border-white/10 rounded-lg px-3 py-2"
                  />
                </div>
                <div>
                  <label className="block text-xs text-slate-400 mb-1">Gmail Address (Drafts & Digest)</label>
                  <input
                    value={gmailUser}
                    onChange={(e) => setGmailUser(e.target.value)}
                    placeholder="you@gmail.com"
                    className="w-full bg-slate-950 border border-white/10 rounded-lg px-3 py-2"
                  />
                </div>
                <div>
                  <label className="block text-xs text-slate-400 mb-1">Gmail App Password (16-char)</label>
                  <input
                    type="password"
                    value={gmailPass}
                    onChange={(e) => setGmailPass(e.target.value)}
                    className="w-full bg-slate-950 border border-white/10 rounded-lg px-3 py-2"
                  />
                </div>
                <div>
                  <label className="block text-xs text-slate-400 mb-1">Telegram Bot Token (Digest)</label>
                  <input
                    type="password"
                    value={tgToken}
                    onChange={(e) => setTgToken(e.target.value)}
                    className="w-full bg-slate-950 border border-white/10 rounded-lg px-3 py-2"
                  />
                </div>
                <div>
                  <label className="block text-xs text-slate-400 mb-1">Telegram Chat ID (Digest)</label>
                  <input
                    value={tgChat}
                    onChange={(e) => setTgChat(e.target.value)}
                    className="w-full bg-slate-950 border border-white/10 rounded-lg px-3 py-2"
                  />
                </div>
              </div>
              <button type="submit" className="px-4 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-sm font-medium">
                Save Profile
              </button>
            </form>
          </div>
        )}
      </main>

      {/* Daily Automation Pipeline Modal */}
      {scheduleOpen && (
        <div
          onClick={() => setScheduleOpen(false)}
          className="fixed inset-0 z-50 bg-black/70 backdrop-blur-sm flex items-center justify-center p-4"
        >
          <div
            onClick={(e) => e.stopPropagation()}
            className="bg-slate-900 border border-white/10 rounded-2xl max-w-lg w-full p-5 space-y-4 shadow-2xl"
          >
            <div className="flex items-center justify-between">
              <div>
                <h2 className="text-base font-semibold">Daily Automation Pipeline (IST)</h2>
                <p className="text-xs text-slate-400">Runs automatically when server is active</p>
              </div>
              <button
                onClick={() => setScheduleOpen(false)}
                className="px-2.5 py-1 rounded-lg bg-slate-800 hover:bg-slate-700 text-xs"
              >
                Close
              </button>
            </div>
            <div className="space-y-2">
              {(status?.scheduler?.slots || []).map((slot, idx) => (
                <div key={slot.time} className="flex items-center justify-between bg-slate-950 border border-white/10 rounded-lg px-3 py-2 text-xs">
                  <span className="font-semibold text-indigo-400">{idx + 1}. {slot.time}</span>
                  <span className="text-slate-200">{slot.label}</span>
                </div>
              ))}
            </div>
            <div className="flex justify-end pt-1">
              <button
                onClick={() => post('/api/scheduler/toggle')}
                className={`px-3.5 py-1.5 rounded-lg text-xs font-semibold ${
                  status?.scheduler?.enabled
                    ? 'bg-emerald-500/20 text-emerald-300 border border-emerald-500/30'
                    : 'bg-slate-800 text-slate-400 border border-white/10'
                }`}
              >
                {status?.scheduler?.enabled ? 'Auto-Schedule: ON' : 'Auto-Schedule: OFF'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
