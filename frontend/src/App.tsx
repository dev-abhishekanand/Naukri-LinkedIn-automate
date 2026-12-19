import React, { useEffect, useRef, useState } from 'react';

interface ManualJob {
  title: string;
  company: string;
  url: string;
  posted: string;
  reason: string;
  added_at: string;
}

interface StatusData {
  is_running: boolean;
  task: string;
  logs: string[];
  last_run: string | null;
  last_exit_code: number | null;
  sessions: { naukri: boolean; linkedin: boolean };
  manual_jobs?: ManualJob[];
  profile: {
    headline?: string;
    target_roles?: string[];
    skills?: string[];
    experience_years?: number;
  };
}

export default function App() {
  const [status, setStatus] = useState<StatusData | null>(null);
  const [headline, setHeadline] = useState('');
  const [roles, setRoles] = useState('');
  const [skills, setSkills] = useState('');
  const [exp, setExp] = useState('');
  const [saveMsg, setSaveMsg] = useState('');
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

  const runNaukriApply = async () => {
    await fetch('/api/apply/naukri', { method: 'POST' });
    fetchStatus();
  };

  const loginPortal = async (portal: 'naukri' | 'linkedin') => {
    await fetch(`/api/login/${portal}`, { method: 'POST' });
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
        <div className="max-w-5xl mx-auto flex items-center justify-between gap-4">
          <div>
            <h1 className="text-lg font-semibold">Naukri & LinkedIn Morning Optimizer</h1>
            <p className="text-xs text-slate-400">Daily Resume Upload, Headline, Summary & Key Skills</p>
          </div>
          <div className="flex flex-wrap gap-2">
            <button
              disabled={isRunning}
              onClick={runNaukriApply}
              className="px-4 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-sm font-medium disabled:opacity-50"
            >
              Auto-Apply Naukri (≤2 Days)
            </button>
            <button
              disabled={isRunning}
              onClick={runOptimizer}
              className="px-4 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-sm font-medium disabled:opacity-50"
            >
              {isRunning ? 'Running...' : 'Run Morning Optimizer'}
            </button>
          </div>
        </div>
      </header>

      <main className="max-w-5xl mx-auto px-6 py-6 space-y-6">
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          {(['naukri', 'linkedin'] as const).map((portal) => (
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
              <button
                disabled={isRunning}
                onClick={() => loginPortal(portal)}
                className="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-xs border border-white/10 disabled:opacity-50"
              >
                Connect / Re-login
              </button>
            </div>
          ))}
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
                <div className="text-xs text-slate-500 p-2">
                  No external/company-site jobs queued yet.
                </div>
              )}
            </div>
          </div>
        </div>

        <form onSubmit={saveProfile} className="bg-slate-900/80 border border-white/10 rounded-xl p-5 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-slate-200">Profile Keywords (profile.yaml)</h2>
            {saveMsg && <span className="text-xs text-emerald-400">{saveMsg}</span>}
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-sm">
            <div className="sm:col-span-2">
              <label className="block text-xs text-slate-400 mb-1">
                Custom Headline (optional, overrides auto-generated)
              </label>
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
          <button
            type="submit"
            className="px-4 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-sm font-medium"
          >
            Save Profile
          </button>
        </form>
      </main>
    </div>
  );
}
