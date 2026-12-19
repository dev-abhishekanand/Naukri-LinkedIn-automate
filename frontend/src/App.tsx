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

interface StatusData {
  is_running: boolean;
  task: string;
  logs: string[];
  last_run: string | null;
  last_exit_code: number | null;
  sessions: { naukri: boolean; linkedin: boolean; instahyre?: boolean; hirist?: boolean };
  manual_jobs?: JobItem[];
  applied_jobs?: JobItem[];
  applied_today?: number;
  naukri_inbox?: Array<{ summary: string; fetched_at: string }>;
  daily_tracker?: Array<{
    date: string;
    auto_applied: number;
    manual_applied: number;
    manual_queued: number;
    profile_refreshed: number;
  }>;
  linkedin_manual_jobs?: JobItem[];
  linkedin_applied_jobs?: JobItem[];
  linkedin_applied_today?: number;
  linkedin_daily_tracker?: Array<{
    date: string;
    auto_applied: number;
    manual_applied: number;
    manual_queued: number;
    profile_refreshed: number;
  }>;
  instahyre_manual_jobs?: JobItem[];
  instahyre_applied_jobs?: JobItem[];
  instahyre_applied_today?: number;
  instahyre_daily_tracker?: Array<{
    date: string;
    auto_applied: number;
    manual_applied: number;
    manual_queued: number;
    profile_refreshed: number;
  }>;
  hirist_manual_jobs?: JobItem[];
  hirist_applied_jobs?: JobItem[];
  hirist_applied_today?: number;
  hirist_daily_tracker?: Array<{
    date: string;
    auto_applied: number;
    manual_applied: number;
    manual_queued: number;
    profile_refreshed: number;
  }>;
  pending_questions?: string[];
  learned_answers?: Record<string, string>;
  scheduler?: {
    enabled: boolean;
    last_slot: string;
    slots: Array<{ time: string; label: string }>;
  };
  resume_info?: { filename: string; exists: boolean; size_kb?: number; updated_at: string | null };
  profile: {
    headline?: string;
    target_roles?: string[];
    skills?: string[];
    experience_years?: number;
    preferred_locations?: string[];
  };
}

export default function App() {
  const [page, setPage] = useState<'analytics' | 'naukri' | 'linkedin' | 'instahyre' | 'hirist'>('analytics');
  const [status, setStatus] = useState<StatusData | null>(null);

  // Profile editor state
  const [headline, setHeadline] = useState('');
  const [roles, setRoles] = useState('');
  const [skills, setSkills] = useState('');
  const [exp, setExp] = useState('');
  const [saveMsg, setSaveMsg] = useState('');

  // Naukri Auto-Apply filter state
  const [jobAge, setJobAge] = useState(2);
  const [maxApply, setMaxApply] = useState(25);
  const [locations, setLocations] = useState('Bengaluru');
  const [workMode, setWorkMode] = useState('');
  const [resumeMsg, setResumeMsg] = useState('');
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
    if (logsEndRef.current) {
      logsEndRef.current.scrollTop = logsEndRef.current.scrollHeight;
    }
  }, [status?.logs]);

  const runOptimizer = async () => {
    await fetch('/api/run', { method: 'POST' });
    fetchStatus();
  };

  const toggleScheduler = async () => {
    await fetch('/api/scheduler/toggle', { method: 'POST' });
    fetchStatus();
  };

  const refreshNaukriOnly = async () => {
    await fetch('/api/naukri/refresh', { method: 'POST' });
    fetchStatus();
  };

  const refreshLinkedInOnly = async () => {
    await fetch('/api/linkedin/refresh', { method: 'POST' });
    fetchStatus();
  };

  const runLinkedInApply = async () => {
    await fetch('/api/apply/linkedin', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        max_apply: maxApply,
        job_age: jobAge,
        locations,
        work_mode: workMode,
      }),
    });
    fetchStatus();
  };

  const removeLinkedInManualJob = async (url: string) => {
    await fetch('/api/linkedin/manual-jobs/remove', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ url }),
    });
    fetchStatus();
  };

  const submitQuestionAnswer = async (question: string) => {
    const ans = (answersDraft[question] || '').trim();
    if (!ans) return;
    await fetch('/api/questions/answer', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ question, answer: ans }),
    });
    setAnswersDraft((prev) => {
      const next = { ...prev };
      delete next[question];
      return next;
    });
    fetchStatus();
  };

  const fetchInbox = async () => {
    await fetch('/api/naukri/inbox', { method: 'POST' });
    fetchStatus();
  };

  const runNaukriApply = async () => {
    await fetch('/api/apply/naukri', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        max_apply: maxApply,
        job_age: jobAge,
        locations,
        work_mode: workMode,
      }),
    });
    fetchStatus();
  };

  const loginPortal = async (portal: 'naukri' | 'linkedin' | 'instahyre' | 'hirist') => {
    await fetch(`/api/login/${portal}`, { method: 'POST' });
    fetchStatus();
  };

  const runPortalApply = async (portal: 'instahyre' | 'hirist') => {
    await fetch(`/api/apply/${portal}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ max_apply: maxApply, job_age: jobAge, locations, work_mode: workMode }),
    });
    fetchStatus();
  };

  const removePortalManualJob = async (portal: 'instahyre' | 'hirist', url: string) => {
    await fetch(`/api/${portal}/manual-jobs/remove`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ url }),
    });
    fetchStatus();
  };

  const removeManualJob = async (url: string) => {
    await fetch('/api/manual-jobs/remove', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ url }),
    });
    fetchStatus();
  };

  const uploadResume = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = async () => {
      const b64 = (reader.result as string).split(',')[1];
      await fetch('/api/naukri/resume', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ content_base64: b64 }),
      });
      setResumeMsg('Base resume updated!');
      setTimeout(() => setResumeMsg(''), 2500);
      fetchStatus();
    };
    reader.readAsDataURL(file);
  };

  const saveProfile = async (e: React.FormEvent) => {
    e.preventDefault();
    const payload: any = {
      target_roles: roles.split(',').map((s) => s.trim()).filter(Boolean),
      skills: skills.split(',').map((s) => s.trim()).filter(Boolean),
      experience_years: parseFloat(exp) || 0,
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

  const isRunning = status?.is_running ?? false;
  const runMeta = isRunning
    ? `Running: ${status?.task}`
    : status?.last_run
      ? `Last run: ${status.last_run} (exit ${status.last_exit_code})`
      : 'Idle';

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100">
      <header className="border-b border-white/10 bg-slate-950/90 sticky top-0 z-20 px-6 py-4">
        <div className="max-w-6xl mx-auto flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            {page !== 'analytics' && (
              <button
                onClick={() => setPage('analytics')}
                className="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-xs font-medium border border-white/10"
              >
                ← Analytics
              </button>
            )}
            <div>
              <h1 className="text-lg font-semibold">
                {page === 'analytics'
                  ? 'Job Search Analytics'
                  : `${page.charAt(0).toUpperCase() + page.slice(1)} Command Dashboard`}
              </h1>
              <p className="text-xs text-slate-400">
                {page === 'analytics'
                  ? 'Daily Optimizer Overview & Portal Connections'
                  : `${page.charAt(0).toUpperCase() + page.slice(1)} Auto-Apply, Manual Queue & Daily Tracker`}
              </p>
            </div>
          </div>

          <div className="flex flex-wrap gap-2">
            {page === 'analytics' ? (
              <>
                <button
                  onClick={() => setPage('naukri')}
                  className="px-3.5 py-2 rounded-xl bg-sky-600 hover:bg-sky-500 text-sm font-medium"
                >
                  Naukri →
                </button>
                <button
                  onClick={() => setPage('linkedin')}
                  className="px-3.5 py-2 rounded-xl bg-blue-600 hover:bg-blue-500 text-sm font-medium"
                >
                  LinkedIn →
                </button>
                <button
                  onClick={() => setPage('instahyre')}
                  className="px-3.5 py-2 rounded-xl bg-purple-600 hover:bg-purple-500 text-sm font-medium"
                >
                  Instahyre →
                </button>
                <button
                  onClick={() => setPage('hirist')}
                  className="px-3.5 py-2 rounded-xl bg-cyan-600 hover:bg-cyan-500 text-sm font-medium"
                >
                  Hirist →
                </button>
                <button
                  disabled={isRunning}
                  onClick={runOptimizer}
                  className="px-3.5 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-sm font-medium disabled:opacity-50"
                >
                  {isRunning ? 'Running...' : 'Run Morning Optimizer'}
                </button>
                <button
                  disabled={isRunning}
                  onClick={runNaukriApply}
                  className="px-3.5 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-sm font-medium disabled:opacity-50"
                >
                  Auto-Apply Naukri (25)
                </button>
                <button
                  disabled={isRunning}
                  onClick={runLinkedInApply}
                  className="px-3.5 py-2 rounded-xl bg-teal-600 hover:bg-teal-500 text-sm font-medium disabled:opacity-50"
                >
                  Easy Apply LinkedIn (25)
                </button>
              </>
            ) : page === 'naukri' ? (
              <>
                <button
                  disabled={isRunning}
                  onClick={refreshNaukriOnly}
                  className="px-4 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 border border-white/10 text-sm font-medium disabled:opacity-50"
                >
                  Refresh Naukri Only
                </button>
                <button
                  disabled={isRunning}
                  onClick={runNaukriApply}
                  className="px-4 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-sm font-medium disabled:opacity-50"
                >
                  {isRunning ? 'Running...' : `Auto-Apply Naukri (≤${jobAge}d)`}
                </button>
              </>
            ) : page === 'linkedin' ? (
              <>
                <button
                  disabled={isRunning}
                  onClick={refreshLinkedInOnly}
                  className="px-4 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 border border-white/10 text-sm font-medium disabled:opacity-50"
                >
                  Refresh LinkedIn Only
                </button>
                <button
                  disabled={isRunning}
                  onClick={runLinkedInApply}
                  className="px-4 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-sm font-medium disabled:opacity-50"
                >
                  {isRunning ? 'Running...' : `Easy Apply LinkedIn (≤${jobAge}d)`}
                </button>
              </>
            ) : (
              <button
                disabled={isRunning}
                onClick={() => runPortalApply(page as 'instahyre' | 'hirist')}
                className="px-4 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-sm font-medium disabled:opacity-50 capitalize"
              >
                {isRunning ? 'Running...' : `Auto-Apply ${page} (25)`}
              </button>
            )}
          </div>
        </div>
      </header>

      <main className="max-w-6xl mx-auto px-6 py-6 space-y-6">
        {/* MAIN PAGE: ANALYTICS ONLY */}
        {page === 'analytics' && (
          <>
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
              <div className="bg-slate-900/80 border border-white/10 rounded-xl p-4">
                <div className="text-xs text-slate-400">Naukri Applied Today</div>
                <div className="text-2xl font-bold text-emerald-400 mt-1">
                  {status?.applied_today ?? 0} / {maxApply}
                </div>
              </div>
              <div className="bg-slate-900/80 border border-white/10 rounded-xl p-4">
                <div className="text-xs text-slate-400">Total Applied</div>
                <div className="text-2xl font-bold text-indigo-400 mt-1">
                  {status?.applied_jobs?.length ?? 0}
                </div>
              </div>
              <div className="bg-slate-900/80 border border-white/10 rounded-xl p-4">
                <div className="text-xs text-slate-400">Manual Apply Queue</div>
                <div className="text-2xl font-bold text-amber-400 mt-1">
                  {status?.manual_jobs?.length ?? 0}
                </div>
              </div>
              <div className="bg-slate-900/80 border border-white/10 rounded-xl p-4">
                <div className="text-xs text-slate-400">Recruiter Messages</div>
                <div className="text-2xl font-bold text-sky-400 mt-1">
                  {status?.naukri_inbox?.length ?? 0}
                </div>
              </div>
            </div>

            <div className="bg-slate-900/80 border border-white/10 rounded-xl p-4 space-y-3">
              <div className="flex items-center justify-between">
                <h2 className="text-sm font-semibold text-slate-200">3-Stage Daily Schedule (IST)</h2>
                <button
                  onClick={toggleScheduler}
                  className={`px-3 py-1 rounded-lg text-xs font-medium ${
                    status?.scheduler?.enabled
                      ? 'bg-emerald-600/20 text-emerald-300 border border-emerald-500/30'
                      : 'bg-slate-800 text-slate-400 border border-white/10'
                  }`}
                >
                  {status?.scheduler?.enabled ? 'Auto-Schedule: ON' : 'Auto-Schedule: OFF'}
                </button>
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 text-xs">
                {(status?.scheduler?.slots || []).map((slot) => (
                  <div key={slot.time} className="bg-slate-950 border border-white/10 rounded-lg p-3">
                    <div className="font-semibold text-indigo-400">{slot.time}</div>
                    <div className="text-slate-300 mt-0.5">{slot.label}</div>
                  </div>
                ))}
              </div>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
              {(['naukri', 'linkedin', 'instahyre', 'hirist'] as const).map((portal) => (
                <div
                  key={portal}
                  className="bg-slate-900/80 border border-white/10 rounded-xl p-4 flex items-center justify-between"
                >
                  <div>
                    <div className="font-semibold capitalize">{portal}</div>
                    <div className="text-xs text-slate-400">
                      {status?.sessions?.[portal] ? 'Session saved' : 'Not connected'}
                    </div>
                  </div>
                  <div className="flex gap-2">
                    <button
                      onClick={() => setPage(portal)}
                      className="px-3 py-1.5 rounded-lg bg-sky-600/80 hover:bg-sky-600 text-xs font-medium capitalize"
                    >
                      Open {portal}
                    </button>
                    <button
                      disabled={isRunning}
                      onClick={() => loginPortal(portal)}
                      className="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-xs border border-white/10 disabled:opacity-50"
                    >
                      Connect / Re-login
                    </button>
                  </div>
                </div>
              ))}
            </div>

            <div className="bg-slate-900/80 border border-white/10 rounded-xl p-5 space-y-3">
              <div className="flex items-center justify-between">
                <h2 className="text-sm font-semibold text-slate-200">Last Optimizer Run</h2>
                <span className="text-xs text-slate-400">{runMeta}</span>
              </div>
              <pre
                ref={logsEndRef}
                className="bg-slate-950 border border-white/10 rounded-lg p-3 text-xs text-emerald-300 h-44 overflow-y-auto whitespace-pre-wrap"
              >
                {status?.logs?.length ? status.logs.join('\n') : 'No runs yet.'}
              </pre>
            </div>

            <form onSubmit={saveProfile} className="bg-slate-900/80 border border-white/10 rounded-xl p-5 space-y-4">
              <div className="flex items-center justify-between">
                <h2 className="text-sm font-semibold text-slate-200">Profile Keywords (profile.yaml)</h2>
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
              </div>
              <button type="submit" className="px-4 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-sm font-medium">
                Save Profile
              </button>
            </form>
          </>
        )}

        {/* DEDICATED NAUKRI PAGE */}
        {page === 'naukri' && (
          <>
            {/* Top Stats + Profile Health + Resume Manager */}
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              <div className="bg-slate-900/80 border border-white/10 rounded-xl p-4 space-y-1">
                <div className="text-xs text-slate-400">Daily Quota</div>
                <div className="text-2xl font-bold text-emerald-400">
                  {status?.applied_today ?? 0} / {maxApply} Applied Today
                </div>
                <div className="text-xs text-slate-400">Total logged: {status?.applied_jobs?.length ?? 0}</div>
              </div>

              <div className="bg-slate-900/80 border border-white/10 rounded-xl p-4 space-y-2">
                <div className="text-xs text-slate-400">Naukri Profile Status</div>
                <div className="text-sm font-semibold">
                  {status?.sessions?.naukri ? 'Connected & Ready' : 'Not Connected'}
                </div>
                <div className="text-xs text-slate-400">
                  Last run: {status?.last_run || 'Never'}
                </div>
              </div>

              <div className="bg-slate-900/80 border border-white/10 rounded-xl p-4 space-y-2">
                <div className="flex items-center justify-between">
                  <span className="text-xs text-slate-400">Resume Manager</span>
                  {resumeMsg && <span className="text-xs text-emerald-400">{resumeMsg}</span>}
                </div>
                <div className="text-xs font-medium text-slate-200 truncate">
                  {status?.resume_info?.filename || 'Abhishek_Anand_Resume.pdf'}
                </div>
                <div className="text-[11px] text-slate-400">
                  {status?.resume_info?.size_kb ? `${status.resume_info.size_kb} KB • ` : ''}
                  Updated: {status?.resume_info?.updated_at || 'Unknown'}
                </div>
                <label className="inline-block cursor-pointer px-3 py-1 rounded-lg bg-slate-800 hover:bg-slate-700 text-xs border border-white/10">
                  Replace Base PDF
                  <input type="file" accept=".pdf" onChange={uploadResume} className="hidden" />
                </label>
              </div>
            </div>

            {/* Auto-Apply Filter Controls */}
            <div className="bg-slate-900/80 border border-white/10 rounded-xl p-4">
              <h2 className="text-sm font-semibold text-slate-200 mb-3">Auto-Apply Filters</h2>
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-sm">
                <div>
                  <label className="block text-xs text-slate-400 mb-1">Posted Within</label>
                  <select
                    value={jobAge}
                    onChange={(e) => setJobAge(Number(e.target.value))}
                    className="w-full bg-slate-950 border border-white/10 rounded-lg px-2.5 py-1.5 text-xs"
                  >
                    <option value={1}>1 Day</option>
                    <option value={2}>2 Days</option>
                    <option value={3}>3 Days</option>
                  </select>
                </div>
                <div>
                  <label className="block text-xs text-slate-400 mb-1">Daily Limit</label>
                  <select
                    value={maxApply}
                    onChange={(e) => setMaxApply(Number(e.target.value))}
                    className="w-full bg-slate-950 border border-white/10 rounded-lg px-2.5 py-1.5 text-xs"
                  >
                    <option value={10}>10 Jobs</option>
                    <option value={25}>25 Jobs</option>
                    <option value={50}>50 Jobs</option>
                  </select>
                </div>
                <div>
                  <label className="block text-xs text-slate-400 mb-1">Locations (comma-separated)</label>
                  <input
                    value={locations}
                    onChange={(e) => setLocations(e.target.value)}
                    placeholder="Bengaluru, Hyderabad, Pune, Remote"
                    className="w-full bg-slate-950 border border-white/10 rounded-lg px-2.5 py-1.5 text-xs"
                  />
                </div>
                <div>
                  <label className="block text-xs text-slate-400 mb-1">Work Mode</label>
                  <select
                    value={workMode}
                    onChange={(e) => setWorkMode(e.target.value)}
                    className="w-full bg-slate-950 border border-white/10 rounded-lg px-2.5 py-1.5 text-xs"
                  >
                    <option value="">All Modes</option>
                    <option value="remote">Remote / WFH</option>
                    <option value="hybrid">Hybrid</option>
                  </select>
                </div>
              </div>
            </div>

            {/* Live Logs + Manual Apply Side-by-Side */}
            {/* Pending Questions (Answer Once -> Saved to profile.yaml & learned_answers.json) */}
            {(status?.pending_questions?.length ?? 0) > 0 && (
              <div className="bg-amber-950/30 border border-amber-500/30 rounded-xl p-5 space-y-3">
                <div className="flex items-center justify-between">
                  <h2 className="text-sm font-semibold text-amber-300">
                    Pending Easy Apply Questions ({status?.pending_questions?.length})
                  </h2>
                  <span className="text-xs text-amber-200/70">Answer once — auto-reused on all future runs</span>
                </div>
                <div className="space-y-2">
                  {status?.pending_questions?.map((q) => (
                    <div key={q} className="flex flex-wrap items-center gap-2 bg-slate-950/80 p-2.5 rounded-lg border border-white/10">
                      <span className="text-xs text-slate-200 flex-1 min-w-[200px]">{q}</span>
                      <input
                        value={answersDraft[q] || ''}
                        onChange={(e) => setAnswersDraft({ ...answersDraft, [q]: e.target.value })}
                        placeholder="Your answer..."
                        className="bg-slate-900 border border-white/10 rounded-lg px-2.5 py-1 text-xs w-48"
                      />
                      <button
                        onClick={() => submitQuestionAnswer(q)}
                        className="px-3 py-1 rounded-lg bg-amber-600 hover:bg-amber-500 text-xs font-medium text-white"
                      >
                        Save Answer
                      </button>
                    </div>
                  ))}
                </div>
              </div>
            )}

            <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
              <div className="bg-slate-900/80 border border-white/10 rounded-xl p-5 space-y-3">
                <div className="flex items-center justify-between">
                  <h2 className="text-sm font-semibold text-slate-200">Live Execution Logs</h2>
                  <span className="text-xs text-slate-400">{runMeta}</span>
                </div>
                <pre
                  ref={logsEndRef}
                  className="bg-slate-950 border border-white/10 rounded-lg p-3 text-xs text-emerald-300 h-64 overflow-y-auto whitespace-pre-wrap"
                >
                  {status?.logs?.length ? status.logs.join('\n') : 'No runs yet.'}
                </pre>
              </div>

              <div className="bg-slate-900/80 border border-white/10 rounded-xl p-5 space-y-3">
                <div className="flex items-center justify-between">
                  <h2 className="text-sm font-semibold text-slate-200">
                    Manual Apply ({status?.manual_jobs?.length || 0})
                  </h2>
                  <span className="text-xs text-slate-400">Company / 3rd-party links</span>
                </div>
                <div className="bg-slate-950 border border-white/10 rounded-lg p-2.5 h-64 overflow-y-auto space-y-2">
                  {status?.manual_jobs?.length ? (
                    status.manual_jobs.map((job) => (
                      <div
                        key={job.url}
                        className="flex items-center justify-between gap-2 p-2.5 rounded-lg bg-slate-900/90 border border-white/5"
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
                          <div className="text-[11px] text-slate-400 truncate">
                            {job.score ? `${job.score}/5 ★ • ` : ''}
                            {job.posted} • {job.reason}
                          </div>
                        </div>
                        <button
                          onClick={() => removeManualJob(job.url)}
                          className="px-2 py-1 rounded bg-slate-800 hover:bg-slate-700 text-[11px] text-slate-300 shrink-0"
                        >
                          Done
                        </button>
                      </div>
                    ))
                  ) : (
                    <div className="text-xs text-slate-500 p-2">No external/company-site jobs queued yet.</div>
                  )}
                </div>
              </div>
            </div>

            {/* Daily Application Tracker */}
            <div className="bg-slate-900/80 border border-white/10 rounded-xl p-5 space-y-3">
              <h2 className="text-sm font-semibold text-slate-200">Daily Application Tracker</h2>
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="text-slate-400 border-b border-white/10 uppercase">
                    <tr>
                      <th className="py-2 pr-4">Date</th>
                      <th className="py-2 pr-4">Auto-Applied</th>
                      <th className="py-2 pr-4">Manual Applied</th>
                      <th className="py-2 pr-4">Manual Queued</th>
                      <th className="py-2 pr-4">Profile Refreshed</th>
                      <th className="py-2">Total Applied</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-white/5">
                    {status?.daily_tracker?.length ? (
                      status.daily_tracker.map((row) => (
                        <tr key={row.date}>
                          <td className="py-2 pr-4 font-medium text-slate-200">{row.date}</td>
                          <td className="py-2 pr-4 text-emerald-400 font-semibold">{row.auto_applied}</td>
                          <td className="py-2 pr-4 text-sky-400 font-semibold">{row.manual_applied}</td>
                          <td className="py-2 pr-4 text-amber-400">{row.manual_queued}</td>
                          <td className="py-2 pr-4 text-slate-300">{row.profile_refreshed}x</td>
                          <td className="py-2 font-bold text-indigo-400">
                            {row.auto_applied + row.manual_applied}
                          </td>
                        </tr>
                      ))
                    ) : (
                      <tr>
                        <td colSpan={6} className="py-4 text-center text-slate-500">
                          No daily activity tracked yet.
                        </td>
                      </tr>
                    )}
                  </tbody>
                </table>
              </div>
            </div>

            {/* Applied Jobs Log + Recruiter Inbox */}
            {/* Pending Questions (Answer Once -> Saved to profile.yaml & learned_answers.json) */}
            {(status?.pending_questions?.length ?? 0) > 0 && (
              <div className="bg-amber-950/30 border border-amber-500/30 rounded-xl p-5 space-y-3">
                <div className="flex items-center justify-between">
                  <h2 className="text-sm font-semibold text-amber-300">
                    Pending Easy Apply Questions ({status?.pending_questions?.length})
                  </h2>
                  <span className="text-xs text-amber-200/70">Answer once — auto-reused on all future runs</span>
                </div>
                <div className="space-y-2">
                  {status?.pending_questions?.map((q) => (
                    <div key={q} className="flex flex-wrap items-center gap-2 bg-slate-950/80 p-2.5 rounded-lg border border-white/10">
                      <span className="text-xs text-slate-200 flex-1 min-w-[200px]">{q}</span>
                      <input
                        value={answersDraft[q] || ''}
                        onChange={(e) => setAnswersDraft({ ...answersDraft, [q]: e.target.value })}
                        placeholder="Your answer..."
                        className="bg-slate-900 border border-white/10 rounded-lg px-2.5 py-1 text-xs w-48"
                      />
                      <button
                        onClick={() => submitQuestionAnswer(q)}
                        className="px-3 py-1 rounded-lg bg-amber-600 hover:bg-amber-500 text-xs font-medium text-white"
                      >
                        Save Answer
                      </button>
                    </div>
                  ))}
                </div>
              </div>
            )}

            <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
              <div className="bg-slate-900/80 border border-white/10 rounded-xl p-5 space-y-3">
                <h2 className="text-sm font-semibold text-slate-200">
                  Applied Jobs Log ({status?.applied_jobs?.length || 0})
                </h2>
                <div className="bg-slate-950 border border-white/10 rounded-lg p-2.5 h-56 overflow-y-auto space-y-2">
                  {status?.applied_jobs?.length ? (
                    status.applied_jobs.map((job, i) => (
                      <div key={i} className="p-2 rounded-lg bg-slate-900/80 border border-white/5">
                        <a
                          href={job.url}
                          target="_blank"
                          rel="noreferrer"
                          className="text-xs font-semibold text-emerald-400 hover:underline block truncate"
                        >
                          {job.company} — {job.title} ↗
                        </a>
                        <div className="text-[11px] text-slate-400">
                          {job.score ? `${job.score}/5 ★ • ` : ''}
                          {job.applied_at}
                        </div>
                      </div>
                    ))
                  ) : (
                    <div className="text-xs text-slate-500 p-2">No auto-applied jobs logged yet.</div>
                  )}
                </div>
              </div>

              <div className="bg-slate-900/80 border border-white/10 rounded-xl p-5 space-y-3">
                <div className="flex items-center justify-between">
                  <h2 className="text-sm font-semibold text-slate-200">
                    Recruiter Inbox / NVites ({status?.naukri_inbox?.length || 0})
                  </h2>
                  <button
                    disabled={isRunning}
                    onClick={fetchInbox}
                    className="px-3 py-1 rounded-lg bg-slate-800 hover:bg-slate-700 text-xs border border-white/10 disabled:opacity-50"
                  >
                    Sync Inbox
                  </button>
                </div>
                <div className="bg-slate-950 border border-white/10 rounded-lg p-2.5 h-56 overflow-y-auto space-y-2">
                  {status?.naukri_inbox?.length ? (
                    status.naukri_inbox.map((m, i) => (
                      <div key={i} className="p-2 rounded-lg bg-slate-900/80 border border-white/5 text-xs text-slate-200">
                        {m.summary}
                      </div>
                    ))
                  ) : (
                    <div className="text-xs text-slate-500 p-2">Click "Sync Inbox" to fetch recruiter messages.</div>
                  )}
                </div>
              </div>
            </div>
          </>
        )}

        {/* DEDICATED LINKEDIN PAGE */}
        {page === 'linkedin' && (
          <>
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              <div className="bg-slate-900/80 border border-white/10 rounded-xl p-4 space-y-1">
                <div className="text-xs text-slate-400">Daily Quota (LinkedIn)</div>
                <div className="text-2xl font-bold text-emerald-400">
                  {status?.linkedin_applied_today ?? 0} / {maxApply} Applied Today
                </div>
                <div className="text-xs text-slate-400">
                  Total logged: {status?.linkedin_applied_jobs?.length ?? 0}
                </div>
              </div>

              <div className="bg-slate-900/80 border border-white/10 rounded-xl p-4 space-y-2">
                <div className="text-xs text-slate-400">LinkedIn Profile Status</div>
                <div className="text-sm font-semibold">
                  {status?.sessions?.linkedin ? 'Connected & Ready' : 'Not Connected'}
                </div>
                <div className="text-xs text-slate-400">Last run: {status?.last_run || 'Never'}</div>
              </div>

              <div className="bg-slate-900/80 border border-white/10 rounded-xl p-4 space-y-1">
                <div className="text-xs text-slate-400">Manual Apply Queue</div>
                <div className="text-2xl font-bold text-amber-400">
                  {status?.linkedin_manual_jobs?.length ?? 0}
                </div>
                <div className="text-xs text-slate-400">Non-Easy-Apply / Low-match / Needs input</div>
              </div>
            </div>

            <div className="bg-slate-900/80 border border-white/10 rounded-xl p-4">
              <h2 className="text-sm font-semibold text-slate-200 mb-3">Easy Apply Filters</h2>
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-sm">
                <div>
                  <label className="block text-xs text-slate-400 mb-1">Posted Within</label>
                  <select
                    value={jobAge}
                    onChange={(e) => setJobAge(Number(e.target.value))}
                    className="w-full bg-slate-950 border border-white/10 rounded-lg px-2.5 py-1.5 text-xs"
                  >
                    <option value={1}>1 Day</option>
                    <option value={2}>2 Days</option>
                    <option value={3}>3 Days</option>
                  </select>
                </div>
                <div>
                  <label className="block text-xs text-slate-400 mb-1">Daily Limit</label>
                  <select
                    value={maxApply}
                    onChange={(e) => setMaxApply(Number(e.target.value))}
                    className="w-full bg-slate-950 border border-white/10 rounded-lg px-2.5 py-1.5 text-xs"
                  >
                    <option value={10}>10 Jobs</option>
                    <option value={25}>25 Jobs</option>
                    <option value={50}>50 Jobs</option>
                  </select>
                </div>
                <div>
                  <label className="block text-xs text-slate-400 mb-1">Locations (comma-separated)</label>
                  <input
                    value={locations}
                    onChange={(e) => setLocations(e.target.value)}
                    className="w-full bg-slate-950 border border-white/10 rounded-lg px-2.5 py-1.5 text-xs"
                  />
                </div>
                <div>
                  <label className="block text-xs text-slate-400 mb-1">Work Mode</label>
                  <select
                    value={workMode}
                    onChange={(e) => setWorkMode(e.target.value)}
                    className="w-full bg-slate-950 border border-white/10 rounded-lg px-2.5 py-1.5 text-xs"
                  >
                    <option value="">All Modes</option>
                    <option value="remote">Remote</option>
                    <option value="hybrid">Hybrid</option>
                  </select>
                </div>
              </div>
            </div>

            {/* Pending Questions (Answer Once -> Saved to profile.yaml & learned_answers.json) */}
            {(status?.pending_questions?.length ?? 0) > 0 && (
              <div className="bg-amber-950/30 border border-amber-500/30 rounded-xl p-5 space-y-3">
                <div className="flex items-center justify-between">
                  <h2 className="text-sm font-semibold text-amber-300">
                    Pending Easy Apply Questions ({status?.pending_questions?.length})
                  </h2>
                  <span className="text-xs text-amber-200/70">Answer once — auto-reused on all future runs</span>
                </div>
                <div className="space-y-2">
                  {status?.pending_questions?.map((q) => (
                    <div key={q} className="flex flex-wrap items-center gap-2 bg-slate-950/80 p-2.5 rounded-lg border border-white/10">
                      <span className="text-xs text-slate-200 flex-1 min-w-[200px]">{q}</span>
                      <input
                        value={answersDraft[q] || ''}
                        onChange={(e) => setAnswersDraft({ ...answersDraft, [q]: e.target.value })}
                        placeholder="Your answer..."
                        className="bg-slate-900 border border-white/10 rounded-lg px-2.5 py-1 text-xs w-48"
                      />
                      <button
                        onClick={() => submitQuestionAnswer(q)}
                        className="px-3 py-1 rounded-lg bg-amber-600 hover:bg-amber-500 text-xs font-medium text-white"
                      >
                        Save Answer
                      </button>
                    </div>
                  ))}
                </div>
              </div>
            )}

            <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
              <div className="bg-slate-900/80 border border-white/10 rounded-xl p-5 space-y-3">
                <div className="flex items-center justify-between">
                  <h2 className="text-sm font-semibold text-slate-200">Live Execution Logs</h2>
                  <span className="text-xs text-slate-400">{runMeta}</span>
                </div>
                <pre
                  ref={logsEndRef}
                  className="bg-slate-950 border border-white/10 rounded-lg p-3 text-xs text-emerald-300 h-64 overflow-y-auto whitespace-pre-wrap"
                >
                  {status?.logs?.length ? status.logs.join('\n') : 'No runs yet.'}
                </pre>
              </div>

              <div className="bg-slate-900/80 border border-white/10 rounded-xl p-5 space-y-3">
                <div className="flex items-center justify-between">
                  <h2 className="text-sm font-semibold text-slate-200">
                    Manual Apply ({status?.linkedin_manual_jobs?.length || 0})
                  </h2>
                  <span className="text-xs text-slate-400">External / Manual input</span>
                </div>
                <div className="bg-slate-950 border border-white/10 rounded-lg p-2.5 h-64 overflow-y-auto space-y-2">
                  {status?.linkedin_manual_jobs?.length ? (
                    status.linkedin_manual_jobs.map((job) => (
                      <div
                        key={job.url}
                        className="flex items-center justify-between gap-2 p-2.5 rounded-lg bg-slate-900/90 border border-white/5"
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
                          <div className="text-[11px] text-slate-400 truncate">
                            {job.score ? `${job.score}/5 ★ • ` : ''}
                            {job.posted} • {job.reason}
                          </div>
                        </div>
                        <button
                          onClick={() => removeLinkedInManualJob(job.url)}
                          className="px-2 py-1 rounded bg-slate-800 hover:bg-slate-700 text-[11px] text-slate-300 shrink-0"
                        >
                          Done
                        </button>
                      </div>
                    ))
                  ) : (
                    <div className="text-xs text-slate-500 p-2">No LinkedIn manual-apply jobs queued yet.</div>
                  )}
                </div>
              </div>
            </div>

            <div className="bg-slate-900/80 border border-white/10 rounded-xl p-5 space-y-3">
              <h2 className="text-sm font-semibold text-slate-200">Daily Application Tracker (LinkedIn)</h2>
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="text-slate-400 border-b border-white/10 uppercase">
                    <tr>
                      <th className="py-2 pr-4">Date</th>
                      <th className="py-2 pr-4">Auto-Applied</th>
                      <th className="py-2 pr-4">Manual Applied</th>
                      <th className="py-2 pr-4">Manual Queued</th>
                      <th className="py-2 pr-4">Profile Refreshed</th>
                      <th className="py-2">Total Applied</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-white/5">
                    {status?.linkedin_daily_tracker?.length ? (
                      status.linkedin_daily_tracker.map((row) => (
                        <tr key={row.date}>
                          <td className="py-2 pr-4 font-medium text-slate-200">{row.date}</td>
                          <td className="py-2 pr-4 text-emerald-400 font-semibold">{row.auto_applied}</td>
                          <td className="py-2 pr-4 text-sky-400 font-semibold">{row.manual_applied}</td>
                          <td className="py-2 pr-4 text-amber-400">{row.manual_queued}</td>
                          <td className="py-2 pr-4 text-slate-300">{row.profile_refreshed}x</td>
                          <td className="py-2 font-bold text-indigo-400">
                            {row.auto_applied + row.manual_applied}
                          </td>
                        </tr>
                      ))
                    ) : (
                      <tr>
                        <td colSpan={6} className="py-4 text-center text-slate-500">
                          No LinkedIn daily activity tracked yet.
                        </td>
                      </tr>
                    )}
                  </tbody>
                </table>
              </div>
            </div>

            <div className="bg-slate-900/80 border border-white/10 rounded-xl p-5 space-y-3">
              <h2 className="text-sm font-semibold text-slate-200">
                Applied Jobs Log ({status?.linkedin_applied_jobs?.length || 0})
              </h2>
              <div className="bg-slate-950 border border-white/10 rounded-lg p-2.5 h-56 overflow-y-auto space-y-2">
                {status?.linkedin_applied_jobs?.length ? (
                  status.linkedin_applied_jobs.map((job, i) => (
                    <div key={i} className="p-2 rounded-lg bg-slate-900/80 border border-white/5">
                      <a
                        href={job.url}
                        target="_blank"
                        rel="noreferrer"
                        className="text-xs font-semibold text-emerald-400 hover:underline block truncate"
                      >
                        {job.company} — {job.title} ↗
                      </a>
                      <div className="text-[11px] text-slate-400">
                        {job.score ? `${job.score}/5 ★ • ` : ''}
                        {job.applied_at}
                      </div>
                    </div>
                  ))
                ) : (
                  <div className="text-xs text-slate-500 p-2">No LinkedIn Easy-Applied jobs logged yet.</div>
                )}
              </div>
            </div>
          </>
        )}

        {/* DEDICATED INSTAHYRE / HIRIST PAGE */}
        {(page === 'instahyre' || page === 'hirist') && (() => {
          const pName = page;
          const appliedToday = pName === 'instahyre' ? status?.instahyre_applied_today : status?.hirist_applied_today;
          const appliedList = (pName === 'instahyre' ? status?.instahyre_applied_jobs : status?.hirist_applied_jobs) || [];
          const manualList = (pName === 'instahyre' ? status?.instahyre_manual_jobs : status?.hirist_manual_jobs) || [];
          const trackerRows = (pName === 'instahyre' ? status?.instahyre_daily_tracker : status?.hirist_daily_tracker) || [];
          return (
            <>
              <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                <div className="bg-slate-900/80 border border-white/10 rounded-xl p-4 space-y-1">
                  <div className="text-xs text-slate-400 capitalize">Daily Quota ({pName})</div>
                  <div className="text-2xl font-bold text-emerald-400">
                    {appliedToday ?? 0} / {maxApply} Applied Today
                  </div>
                  <div className="text-xs text-slate-400">Total logged: {appliedList.length}</div>
                </div>
                <div className="bg-slate-900/80 border border-white/10 rounded-xl p-4 space-y-2">
                  <div className="text-xs text-slate-400 capitalize">{pName} Status</div>
                  <div className="text-sm font-semibold">
                    {status?.sessions?.[pName] ? 'Connected & Ready' : 'Not Connected'}
                  </div>
                  <div className="text-xs text-slate-400">Last run: {status?.last_run || 'Never'}</div>
                </div>
                <div className="bg-slate-900/80 border border-white/10 rounded-xl p-4 space-y-1">
                  <div className="text-xs text-slate-400">Manual Apply Queue</div>
                  <div className="text-2xl font-bold text-amber-400">{manualList.length}</div>
                  <div className="text-xs text-slate-400">Low-match / Manual apply</div>
                </div>
              </div>

              <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
                <div className="bg-slate-900/80 border border-white/10 rounded-xl p-5 space-y-3">
                  <div className="flex items-center justify-between">
                    <h2 className="text-sm font-semibold text-slate-200">Live Execution Logs</h2>
                    <span className="text-xs text-slate-400">{runMeta}</span>
                  </div>
                  <pre
                    ref={logsEndRef}
                    className="bg-slate-950 border border-white/10 rounded-lg p-3 text-xs text-emerald-300 h-64 overflow-y-auto whitespace-pre-wrap"
                  >
                    {status?.logs?.length ? status.logs.join('\n') : 'No runs yet.'}
                  </pre>
                </div>

                <div className="bg-slate-900/80 border border-white/10 rounded-xl p-5 space-y-3">
                  <h2 className="text-sm font-semibold text-slate-200">Manual Apply ({manualList.length})</h2>
                  <div className="bg-slate-950 border border-white/10 rounded-lg p-2.5 h-64 overflow-y-auto space-y-2">
                    {manualList.length ? (
                      manualList.map((job) => (
                        <div key={job.url} className="flex items-center justify-between gap-2 p-2.5 rounded-lg bg-slate-900/90 border border-white/5">
                          <div className="min-w-0">
                            <a href={job.url} target="_blank" rel="noreferrer" className="text-xs font-semibold text-indigo-400 hover:underline block truncate">
                              {job.company} — {job.title} ↗
                            </a>
                            <div className="text-[11px] text-slate-400 truncate">
                              {job.score ? `${job.score}/5 ★ • ` : ''}{job.posted} • {job.reason}
                            </div>
                          </div>
                          <button
                            onClick={() => removePortalManualJob(pName, job.url)}
                            className="px-2 py-1 rounded bg-slate-800 hover:bg-slate-700 text-[11px] text-slate-300 shrink-0"
                          >
                            Done
                          </button>
                        </div>
                      ))
                    ) : (
                      <div className="text-xs text-slate-500 p-2">No manual-apply jobs queued yet.</div>
                    )}
                  </div>
                </div>
              </div>

              <div className="bg-slate-900/80 border border-white/10 rounded-xl p-5 space-y-3">
                <h2 className="text-sm font-semibold text-slate-200 capitalize">Daily Application Tracker ({pName})</h2>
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
                      {trackerRows.length ? (
                        trackerRows.map((row) => (
                          <tr key={row.date}>
                            <td className="py-2 pr-4 font-medium text-slate-200">{row.date}</td>
                            <td className="py-2 pr-4 text-emerald-400 font-semibold">{row.auto_applied}</td>
                            <td className="py-2 pr-4 text-sky-400 font-semibold">{row.manual_applied}</td>
                            <td className="py-2 pr-4 text-amber-400">{row.manual_queued}</td>
                            <td className="py-2 font-bold text-indigo-400">{row.auto_applied + row.manual_applied}</td>
                          </tr>
                        ))
                      ) : (
                        <tr><td colSpan={5} className="py-4 text-center text-slate-500">No daily activity tracked yet.</td></tr>
                      )}
                    </tbody>
                  </table>
                </div>
              </div>

              <div className="bg-slate-900/80 border border-white/10 rounded-xl p-5 space-y-3">
                <h2 className="text-sm font-semibold text-slate-200">Applied Jobs Log ({appliedList.length})</h2>
                <div className="bg-slate-950 border border-white/10 rounded-lg p-2.5 h-56 overflow-y-auto space-y-2">
                  {appliedList.length ? (
                    appliedList.map((job, i) => (
                      <div key={i} className="p-2 rounded-lg bg-slate-900/80 border border-white/5">
                        <a href={job.url} target="_blank" rel="noreferrer" className="text-xs font-semibold text-emerald-400 hover:underline block truncate">
                          {job.company} — {job.title} ↗
                        </a>
                        <div className="text-[11px] text-slate-400">
                          {job.score ? `${job.score}/5 ★ • ` : ''}{job.applied_at}
                        </div>
                      </div>
                    ))
                  ) : (
                    <div className="text-xs text-slate-500 p-2">No auto-applied jobs logged yet.</div>
                  )}
                </div>
              </div>
            </>
          );
        })()}
      </main>
    </div>
  );
}
