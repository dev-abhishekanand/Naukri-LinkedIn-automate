import React, { useState } from 'react';
import { JobItem, PORTAL_META, PortalKey, StatusData, TrackerRow, WorkspaceTab } from '../types';
import { DeleteBtn, RestoreHiddenBar, useHiddenCards } from './useHiddenCards';

interface PortalWorkspaceProps {
  portal: PortalKey;
  status: StatusData | null;
  wsTab: WorkspaceTab;
  setWsTab: (t: WorkspaceTab) => void;
  isRunning: boolean;
  jobAge: number;
  setJobAge: (n: number) => void;
  maxApply: number;
  setMaxApply: (n: number) => void;
  locations: string;
  setLocations: (s: string) => void;
  workMode: string;
  setWorkMode: (s: string) => void;
  answersDraft: Record<string, string>;
  setAnswersDraft: (d: Record<string, string>) => void;
  post: (url: string, body?: any) => void;
  runPortalApply: (p: PortalKey) => void;
  removeManual: (p: PortalKey, url: string) => void;
  openPitchForJob: (job: JobItem) => void;
  submitAnswer: (q: string) => void;
  portalData: {
    appliedToday: number;
    applied: JobItem[];
    manual: JobItem[];
    tracker: TrackerRow[];
  };
  logsEndRef: React.RefObject<HTMLPreElement>;
}

export const PortalWorkspace: React.FC<PortalWorkspaceProps> = ({
  portal: p,
  status,
  wsTab,
  setWsTab,
  isRunning,
  jobAge,
  setJobAge,
  maxApply,
  setMaxApply,
  locations,
  setLocations,
  workMode,
  setWorkMode,
  answersDraft,
  setAnswersDraft,
  post,
  runPortalApply,
  removeManual,
  openPitchForJob,
  submitAnswer,
  portalData: d,
  logsEndRef,
}) => {
  const { isHidden, hide, restoreAll, hiddenCount } = useHiddenCards(`ws_${p}`);
  const [naukriProfileFilter, setNaukriProfileFilter] = useState<'all' | 'primary' | 'secondary'>('all');
  const matchesProfileFilter = (text: string) => {
    if (p !== 'naukri' || naukriProfileFilter === 'all') return true;
    const isSec = /\[abhishek_anand\]/i.test(text || '');
    return naukriProfileFilter === 'secondary' ? isSec : !isSec;
  };
  return (
  <>
    <div className="flex flex-wrap items-center justify-between gap-4">
      <div>
        <div className="flex items-center gap-2.5">
          <h1 className="text-xl font-semibold">{PORTAL_META[p].name} Workspace</h1>
          <span className={`text-xs px-2.5 py-0.5 rounded-full border ${PORTAL_META[p].badge}`}>
            {d.appliedToday} / {p === 'naukri' ? 60 : maxApply} Today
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
        {isRunning && (
          <button
            onClick={() => post('/api/stop')}
            className="px-3.5 py-2 rounded-xl bg-rose-600 hover:bg-rose-500 text-white text-xs font-semibold"
          >
            Stop
          </button>
        )}
      </div>
    </div>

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
        <label className="block text-[11px] text-slate-400 mb-1">Locations (blank = All India)</label>
        <input
          value={locations}
          onChange={(e) => setLocations(e.target.value)}
          placeholder="All India (relocate anywhere)"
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

    <div className="bg-slate-900/70 border border-white/10 rounded-xl overflow-hidden">
      <div className="flex flex-wrap border-b border-white/10 bg-slate-950/50 px-3 pt-2 gap-1 text-xs">
        {[
          { id: 'manual', label: p === 'linkedin' ? `Apply Yourself (${d.manual.length})` : `Manual Apply (${d.manual.length})` },
          ...(p === 'naukri' ? [{ id: 'external', label: `Apply on Company Site (${status?.naukri_external_jobs?.length ?? 0})` }] : []),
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
          <div className="space-y-2.5">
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
                    <div className="text-[11px] text-slate-400 flex flex-wrap items-center gap-1.5">
                      <span>{job.score ? `${job.score}/5 ★ • ` : ''}{job.posted} • {job.reason}</span>
                      {job.company_type === 'Consultancy / Staffing' && (
                        <span className="px-1.5 py-0.5 rounded text-[10px] font-medium bg-slate-800 text-slate-300">
                          Consultancy
                        </span>
                      )}
                      {job.ghost_risk && job.ghost_risk !== 'Low' && (
                        <span
                          title={(job.ghost_reasons || []).join('; ')}
                          className={`px-1.5 py-0.5 rounded text-[10px] font-medium ${
                            job.ghost_risk === 'High'
                              ? 'bg-rose-500/20 text-rose-300'
                              : 'bg-amber-500/20 text-amber-300'
                          }`}
                        >
                          Ghost Risk: {job.ghost_risk}
                        </span>
                      )}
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
                    <a
                      href={`https://www.linkedin.com/search/results/people/?keywords=${encodeURIComponent(`Engineering Manager Frontend ${job.company}`)}`}
                      target="_blank"
                      rel="noreferrer"
                      className="px-2.5 py-1 rounded-lg bg-purple-600/20 hover:bg-purple-600/40 text-purple-300 border border-purple-500/30 text-xs"
                    >
                      Eng Lead ↗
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
                    <DeleteBtn onClick={() => removeManual(p, job.url)} title="Delete job" />
                  </div>
                </div>
              ))
            ) : (
              <div className="text-xs text-slate-500 py-8 text-center">
                {p === 'linkedin' ? 'No jobs in Apply Yourself queue.' : 'No jobs in Manual Apply queue.'}
              </div>
            )}
          </div>
        )}

        {wsTab === 'external' && p === 'naukri' && (
          <div className="space-y-2.5">
            <div className="flex items-center justify-between gap-2 pb-1">
              <div className="text-xs text-slate-400">Jobs redirecting to external company career sites (direct apply links):</div>
              <div className="flex gap-1 text-[11px]">
                {(['all', 'primary', 'secondary'] as const).map((pf) => (
                  <button
                    key={pf}
                    onClick={() => setNaukriProfileFilter(pf)}
                    className={`px-2.5 py-1 rounded-lg capitalize ${naukriProfileFilter === pf ? 'bg-indigo-600 text-white' : 'bg-slate-800 text-slate-400 hover:text-white'}`}
                  >
                    {pf === 'all' ? 'All Profiles' : pf}
                  </button>
                ))}
              </div>
            </div>
            {(status?.naukri_external_jobs?.filter((j) => matchesProfileFilter(j.reason || ''))?.length ?? 0) > 0 ? (
              status?.naukri_external_jobs?.filter((j) => matchesProfileFilter(j.reason || ''))?.map((job) => (
                <div
                  key={job.url}
                  className="flex items-center justify-between gap-3 p-3 rounded-lg bg-slate-950 border border-amber-500/20"
                >
                  <div className="min-w-0">
                    <a
                      href={job.url}
                      target="_blank"
                      rel="noreferrer"
                      className="text-xs font-semibold text-amber-300 hover:underline block truncate"
                    >
                      {job.company} — {job.title} ↗
                    </a>
                    <div className="text-[11px] text-slate-400 flex flex-wrap items-center gap-1.5">
                      <span>{job.score ? `${job.score}/5 ★ • ` : ''}{job.posted} • {job.reason}</span>
                      {job.company_type === 'Consultancy / Staffing' && (
                        <span className="px-1.5 py-0.5 rounded text-[10px] font-medium bg-slate-800 text-slate-300">Consultancy</span>
                      )}
                    </div>
                  </div>
                  <div className="flex items-center gap-1.5 shrink-0">
                    <a
                      href={job.url}
                      target="_blank"
                      rel="noreferrer"
                      className="px-2.5 py-1 rounded-lg bg-amber-500 hover:bg-amber-400 text-slate-950 font-semibold text-xs"
                    >
                      Apply on Company Site ↗
                    </a>
                    <button
                      onClick={() => openPitchForJob(job)}
                      className="px-2.5 py-1 rounded-lg bg-indigo-600/80 hover:bg-indigo-600 text-xs"
                    >
                      Pitch →
                    </button>
                    <button
                      onClick={() => post('/api/naukri/external-jobs/remove', { url: job.url })}
                      className="px-2.5 py-1 rounded-lg bg-slate-800 hover:bg-slate-700 text-xs"
                    >
                      Done
                    </button>
                    <DeleteBtn onClick={() => post('/api/naukri/external-jobs/remove', { url: job.url })} title="Delete external job" />
                  </div>
                </div>
              ))
            ) : (
              <div className="text-xs text-slate-500 py-8 text-center">No external company-site Naukri jobs queued yet.</div>
            )}
          </div>
        )}

        {wsTab === 'applied' && (
          <div className="space-y-2">
            {p === 'naukri' && (
              <div className="flex items-center justify-between gap-2 pb-1">
                <div className="text-xs text-slate-400">Filter by Naukri profile:</div>
                <div className="flex gap-1 text-[11px]">
                  {(['all', 'primary', 'secondary'] as const).map((pf) => (
                    <button
                      key={pf}
                      onClick={() => setNaukriProfileFilter(pf)}
                      className={`px-2.5 py-1 rounded-lg capitalize ${naukriProfileFilter === pf ? 'bg-indigo-600 text-white' : 'bg-slate-800 text-slate-400 hover:text-white'}`}
                    >
                      {pf === 'all' ? 'All Profiles' : pf}
                    </button>
                  ))}
                </div>
              </div>
            )}
            {d.applied.filter((job) => matchesProfileFilter(job.company || '')).length ? (
              d.applied.filter((job) => matchesProfileFilter(job.company || '')).map((job, i) => (
                <div key={i} className="p-3 rounded-lg bg-slate-950 border border-white/5 flex items-center justify-between gap-3">
                  <div className="min-w-0">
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
                  <button
                    onClick={() => post('/api/applied-jobs/remove', { portal: p, url: job.url })}
                    title="Delete entry"
                    className="px-2 py-1 rounded text-slate-500 hover:text-rose-400 hover:bg-rose-500/10 text-xs shrink-0"
                  >
                    ✕
                  </button>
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
                  <th className="py-2 pr-4">Total Applied</th>
                  <th className="py-2 text-right">
                    <RestoreHiddenBar count={hiddenCount} onRestore={restoreAll} />
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-white/5">
                {d.tracker.length ? (
                  d.tracker.filter((row) => !isHidden(`tracker_${row.date}`)).map((row) => (
                    <tr key={row.date}>
                      <td className="py-2.5 pr-4 font-medium">{row.date}</td>
                      <td className="py-2.5 pr-4 text-emerald-400 font-semibold">{row.auto_applied}</td>
                      <td className="py-2.5 pr-4 text-sky-400 font-semibold">{row.manual_applied}</td>
                      <td className="py-2.5 pr-4 text-amber-400">{row.manual_queued}</td>
                      <td className="py-2.5 font-bold text-indigo-400">{row.auto_applied + row.manual_applied}</td>
                      <td className="py-2.5 text-right">
                        <DeleteBtn onClick={() => hide(`tracker_${row.date}`)} title="Hide tracker row" />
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
            {status?.portal_logs?.[p]?.length
              ? status.portal_logs[p].join('\n')
              : status?.logs?.length
              ? status.logs.join('\n')
              : 'No runs yet.'}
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
                status.naukri_inbox.map((m, i) => !isHidden(`inbox_${i}`) && (
                  <div key={i} className="p-2.5 rounded-lg bg-slate-950 border border-white/5 text-xs flex items-center justify-between gap-2">
                    <span className="min-w-0">{m.summary}</span>
                    <DeleteBtn onClick={() => hide(`inbox_${i}`)} title="Hide inbox message" />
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
};
