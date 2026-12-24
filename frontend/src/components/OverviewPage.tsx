import React, { useState } from 'react';
import { JobItem, NavPage, PORTAL_META, PortalKey, StatusData, TrackerRow } from '../types';
import { DeleteBtn, RestoreHiddenBar, useHiddenCards } from './useHiddenCards';

interface OverviewPageProps {
  status: StatusData | null;
  totalToday: number;
  totalManual: number;
  isRunning: boolean;
  post: (url: string, body?: any) => void;
  runPortalApply: (p: PortalKey) => void;
  onOpenPortal: (p: PortalKey) => void;
  onNavigate: (p: NavPage) => void;
  onOpenSchedule: () => void;
  getPortalData: (p: PortalKey) => {
    appliedToday: number;
    applied: JobItem[];
    manual: JobItem[];
    tracker: TrackerRow[];
  };
  logsEndRef: React.RefObject<HTMLPreElement>;
}

export const OverviewPage: React.FC<OverviewPageProps> = ({
  status,
  totalToday,
  totalManual,
  isRunning,
  post,
  runPortalApply,
  onOpenPortal,
  onNavigate,
  onOpenSchedule,
  getPortalData,
  logsEndRef,
}) => {
  const { isHidden, hide, restoreAll, hiddenCount } = useHiddenCards('overview');
  const [logsOpen, setLogsOpen] = useState(false);
  const [funnelOpen, setFunnelOpen] = useState(false);
  const [showMorePortals, setShowMorePortals] = useState(false);
  const pendingInterviews = (status?.interviews || []).filter((i) => i.status === 'Upcoming' || i.status === 'Pending').length;
  const naukriExtCount = status?.naukri_external_jobs?.length ?? 0;
  const linkedinManualCount = status?.linkedin_manual_jobs?.length ?? 0;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold tracking-tight">Today&apos;s Action Center</h1>
          <p className="text-xs text-slate-400 mt-0.5">
            Start with Step 1 → Step 3 below. Analytics and raw logs stay collapsed until you need them.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <RestoreHiddenBar count={hiddenCount} onRestore={restoreAll} />
          <a
            href="/api/backup"
            className="h-9 px-3.5 inline-flex items-center rounded-xl bg-slate-800 hover:bg-slate-700 border border-white/10 text-xs font-medium"
          >
            Backup (.zip)
          </a>
          <button
            onClick={() => post('/api/digest/send')}
            className="h-9 px-3.5 rounded-xl bg-slate-800 hover:bg-slate-700 border border-white/10 text-xs font-medium"
          >
            Send Digest
          </button>
          <button
            disabled={isRunning}
            onClick={() => post('/api/run')}
            className="h-9 px-3.5 rounded-xl bg-slate-800 hover:bg-slate-700 border border-white/10 text-xs font-medium disabled:opacity-50"
          >
            {isRunning ? 'Running...' : 'Run Morning Optimizer'}
          </button>
          <button
            disabled={isRunning}
            onClick={() => post('/api/naukri360/auto-apply-all', {})}
            className="h-9 px-4 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-xs font-semibold disabled:opacity-50"
          >
            ▶ Run Auto-Apply (both Naukri accounts)
          </button>
          {isRunning && (
            <button
              onClick={() => post('/api/stop')}
              className="h-9 px-3.5 rounded-xl bg-rose-600 hover:bg-rose-500 text-white text-xs font-semibold"
            >
              Stop Task
            </button>
          )}
        </div>
      </div>

      {/* Daily flow card: 08:30 watchdog → run both accounts → clear Needs You → evening scan */}
      <div className="bg-slate-900/70 border border-white/10 rounded-2xl p-4">
        <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
          <h2 className="text-sm font-semibold text-white">Your daily flow</h2>
          <span className="text-[11px] text-slate-400">Both Naukri accounts · 40/day each · separate screens</span>
        </div>
        <div className="grid grid-cols-2 lg:grid-cols-5 gap-2 text-xs">
          {(() => {
            const doneToday = (slot: string) => (status?.scheduler?.completed_today || []).some((c) => c.includes(slot));
            const failedToday = (slot: string) => Object.keys(status?.scheduler?.failed || {}).some((k) => k.includes(slot));
            const live = status?.autoapply_health?.live_runs || [];
            const stepCls = (state: 'done' | 'todo' | 'warn') => state === 'done' ? 'border-emerald-500/40 bg-emerald-500/10' : state === 'warn' ? 'border-rose-500/40 bg-rose-500/10' : 'border-white/10 bg-slate-950/60';
            const dotCls = (state: 'done' | 'todo' | 'warn') => state === 'done' ? 'bg-emerald-400' : state === 'warn' ? 'bg-rose-400' : 'bg-slate-600';
            const steps: Array<{ n: string; title: string; sub: string; state: 'done' | 'todo' | 'warn'; action?: { label: string; onClick: () => void } }> = [
              {
                n: '1', title: '08:30 Session check',
                sub: failedToday('08:30') ? 'Login problem — check alerts' : doneToday('08:30') ? 'Both logins verified' : 'Runs automatically 08:30',
                state: failedToday('08:30') ? 'warn' : doneToday('08:30') ? 'done' : 'todo',
              },
              {
                n: '2', title: 'Run auto-apply',
                sub: live.length > 0 ? `Running now (${live.length} account${live.length > 1 ? 's' : ''})…` : 'Applies on both account screens in parallel',
                state: live.length > 0 ? 'done' : 'todo',
                action: live.length === 0 ? { label: '▶ Run both accounts', onClick: () => post('/api/naukri360/auto-apply-all', {}) } : undefined,
              },
              {
                n: '3', title: 'Clear Needs You',
                sub: `${status?.needs_you?.counts?.total ?? 0} waiting (questions, manual, Tier-C)`,
                state: (status?.needs_you?.counts?.total ?? 0) > 0 ? 'warn' : 'done',
                action: { label: 'Open inbox →', onClick: () => onNavigate('naukri360') },
              },
              {
                n: '4', title: 'External queue',
                sub: `${status?.needs_you?.external?.length ?? 0} company-site jobs to visit`,
                state: 'todo',
                action: { label: 'Review →', onClick: () => onNavigate('naukri360') },
              },
              {
                n: '5', title: '20:00 Interview scan',
                sub: doneToday('20:00') ? 'Gmail scanned today' : 'Runs automatically 20:00',
                state: doneToday('20:00') ? 'done' : 'todo',
              },
            ];
            return steps.map((s) => (
              <div key={s.n} className={`rounded-xl border p-3 ${stepCls(s.state)}`}>
                <div className="flex items-center gap-2 font-semibold text-slate-100">
                  <span className={`w-2 h-2 rounded-full ${dotCls(s.state)}`} />
                  <span className="text-slate-500">{s.n}.</span> {s.title}
                </div>
                <div className="text-slate-400 mt-1">{s.sub}</div>
                {s.action && (
                  <button onClick={s.action.onClick} className="mt-2 px-2.5 py-1 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-[11px] font-semibold">
                    {s.action.label}
                  </button>
                )}
              </div>
            ));
          })()}
        </div>
      </div>

      {(status?.health_check?.warnings?.length ?? 0) > 0 && (
        <div className="bg-amber-500/10 border border-amber-500/30 rounded-xl p-3.5 text-xs text-amber-200 flex flex-wrap items-center justify-between gap-2">
          <div className="space-y-0.5">
            <div className="font-semibold">Health Guard Alerts</div>
            {status?.health_check?.warnings.map((w, i) => (
              <div key={i} className="text-amber-200/90">• {w}</div>
            ))}
          </div>
        </div>
      )}

      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
        <div className="bg-slate-900/70 border border-white/10 rounded-xl p-4">
          <div className="text-xs text-slate-400">Applied Today</div>
          <div className="text-2xl font-bold text-emerald-400 mt-1">{totalToday} / 100</div>
        </div>
        <div className="bg-slate-900/70 border border-white/10 rounded-xl p-4">
          <div className="text-xs text-slate-400">Manual Apply Queue</div>
          <div className="text-2xl font-bold text-amber-400 mt-1">{totalManual}</div>
        </div>
        <div className="bg-slate-900/70 border border-white/10 rounded-xl p-4">
          <div className="text-xs text-slate-400">Readiness Score</div>
          <div className="text-2xl font-bold text-sky-400 mt-1">{status?.system_analyzer?.readiness_score ?? 0}%</div>
        </div>
        <div className="bg-slate-900/70 border border-white/10 rounded-xl p-4">
          <div className="flex items-center justify-between">
            <span className="text-xs text-slate-400">Auto-Schedule</span>
            <button onClick={onOpenSchedule} className="text-[11px] text-indigo-400 hover:underline">
              Pipeline →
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
          <div className="text-[10px] text-slate-400 mt-1.5 space-y-0.5">
            <div>Completed today: {(status?.scheduler?.completed_today || []).length}</div>
            {Object.entries(status?.scheduler?.failed || {}).map(([k, v]: [string, any]) => (
              <div key={k} className="text-rose-300">Failed: {k} — {String(v)}</div>
            ))}
          </div>
        </div>
      </div>

      {(status?.daily_focus?.length ?? 0) > 0 && !isHidden('roi_moves') && (
        <div className="bg-slate-900/70 border border-indigo-500/30 rounded-xl p-4 space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-sm font-semibold text-indigo-200">Today&apos;s Top 5 High-ROI Moves</h2>
            <div className="flex items-center gap-2">
              <span className="text-[11px] text-slate-400">Highest-leverage human actions right now</span>
              <DeleteBtn onClick={() => hide('roi_moves')} title="Hide Top 5 ROI Moves" />
            </div>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-2.5 text-xs">
            {status?.daily_focus?.map((mv, idx) => !isHidden(`roi_${idx}`) && (
              <div
                key={idx}
                className="bg-slate-950/90 hover:bg-slate-900 border border-white/10 rounded-xl p-3 space-y-1 transition flex items-start justify-between gap-2"
              >
                <button
                  onClick={() => onNavigate(mv.page)}
                  className="text-left min-w-0 flex-1 space-y-1"
                >
                  <div className="text-[10px] font-semibold text-indigo-400 uppercase">{mv.type}</div>
                  <div className="font-medium text-white truncate">{mv.title}</div>
                  <div className="text-[11px] text-slate-400 truncate">{mv.subtitle}</div>
                </button>
                <DeleteBtn onClick={() => hide(`roi_${idx}`)} title="Hide move" />
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Human-First 3-Step Daily Checklist */}
      {!isHidden('priority_steps') && (
        <div className="grid grid-cols-1 md:grid-cols-3 gap-3 text-xs">
          <div className="bg-emerald-500/10 border border-emerald-500/30 rounded-xl p-4 flex flex-col justify-between gap-2.5">
            <div className="flex items-center justify-between">
              <span className="text-[10px] font-bold uppercase tracking-wider text-emerald-300">Step 1 · Respond First</span>
              <DeleteBtn onClick={() => hide('priority_steps')} title="Hide 3-step strip" />
            </div>
            <div>
              <div className="text-lg font-bold text-white">{pendingInterviews} Interviews / Replies Due</div>
              <div className="text-slate-400 mt-0.5">Concrete recruiter replies, assessments &amp; invites.</div>
            </div>
            <button onClick={() => onNavigate('interviews')} className="h-8 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white font-semibold">
              Open Interviews →
            </button>
          </div>

          <div className="bg-amber-500/10 border border-amber-500/30 rounded-xl p-4 flex flex-col justify-between gap-2.5">
            <span className="text-[10px] font-bold uppercase tracking-wider text-amber-300">Step 2 · Apply Yourself</span>
            <div>
              <div className="text-lg font-bold text-white">{naukriExtCount + linkedinManualCount} Jobs Need Your Click</div>
              <div className="text-slate-400 mt-0.5">LinkedIn ({linkedinManualCount}) · Naukri External ({naukriExtCount})</div>
            </div>
            <div className="flex gap-2">
              <button onClick={() => onOpenPortal('linkedin')} className="flex-1 h-8 rounded-lg bg-amber-500 hover:bg-amber-400 text-slate-950 font-semibold">
                LinkedIn ({linkedinManualCount})
              </button>
              <button onClick={() => onOpenPortal('naukri')} className="flex-1 h-8 rounded-lg bg-slate-800 hover:bg-slate-700 border border-white/10 text-amber-300 font-semibold">
                Naukri ({naukriExtCount})
              </button>
            </div>
          </div>

          <div className="bg-sky-500/10 border border-sky-500/30 rounded-xl p-4 flex flex-col justify-between gap-2.5">
            <span className="text-[10px] font-bold uppercase tracking-wider text-sky-300">Step 3 · Auto-Apply Engines</span>
            <div>
              <div className="text-lg font-bold text-white">{totalToday} Auto-Applied Today</div>
              <div className="text-slate-400 mt-0.5">Naukri 360 (60+30) &amp; LinkedIn (25/day) pipelines.</div>
            </div>
            <div className="flex gap-2">
              <button onClick={() => onNavigate('naukri360')} className="flex-1 h-8 rounded-lg bg-sky-600 hover:bg-sky-500 text-white font-semibold">
                Open Naukri 360 →
              </button>
              <button disabled={isRunning} onClick={() => post('/api/run')} className="px-3 h-8 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white font-semibold disabled:opacity-50">
                Run All
              </button>
            </div>
          </div>
        </div>
      )}

      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
        {(['naukri', 'linkedin'] as PortalKey[]).filter((p) => !isHidden(`portal_${p}`)).map((p) => {
          const d = getPortalData(p);
          const connected = status?.sessions?.[p];
          return (
            <div
              key={p}
              className="bg-slate-900/70 border border-white/10 rounded-xl p-4 flex flex-col justify-between gap-4"
            >
              <div className="space-y-2">
                <div className="flex items-center justify-between gap-2">
                  <span className={`font-semibold ${PORTAL_META[p].accent}`}>{PORTAL_META[p].name}</span>
                  <div className="flex items-center gap-1.5">
                    <span
                      className={`text-[11px] px-2 py-0.5 rounded-full border ${
                        connected
                          ? 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30'
                          : 'bg-slate-800 text-slate-400 border-white/10'
                      }`}
                    >
                      {connected ? 'Connected' : 'Login needed'}
                    </span>
                    <DeleteBtn onClick={() => hide(`portal_${p}`)} title={`Hide ${PORTAL_META[p].name} card`} />
                  </div>
                </div>
                <div className="text-xs text-slate-400 flex justify-between">
                  <span>Applied today: <strong className="text-slate-200">{d.appliedToday}/25</strong></span>
                  <span>Manual: <strong className="text-amber-400">{d.manual.length}</strong></span>
                </div>
              </div>

              <div className="flex flex-col gap-1.5">
                <button
                  onClick={() => onOpenPortal(p)}
                  className="w-full h-8 rounded-lg bg-slate-800 hover:bg-slate-700 text-xs font-medium border border-white/10"
                >
                  Open Workspace →
                </button>
                <div className="flex gap-1.5">
                  <button
                    disabled={isRunning}
                    onClick={() => runPortalApply(p)}
                    className="flex-1 h-8 rounded-lg bg-emerald-600/90 hover:bg-emerald-600 text-xs font-medium disabled:opacity-50"
                  >
                    Auto-Apply
                  </button>
                  <button
                    disabled={isRunning}
                    onClick={() => post(`/api/login/${p}`)}
                    className="px-2.5 h-8 rounded-lg bg-slate-900 hover:bg-slate-800 text-xs border border-white/10 disabled:opacity-50"
                  >
                    Login
                  </button>
                </div>
              </div>
            </div>
          );
        })}
      </div>

      <div>
        <button
          type="button"
          onClick={() => setShowMorePortals(!showMorePortals)}
          className="text-xs text-slate-400 hover:text-white flex items-center gap-1.5"
        >
          <span>{showMorePortals ? '▾' : '▸'} Secondary Portals (Instahyre &amp; Hirist)</span>
        </button>
        {showMorePortals && (
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 mt-3">
            {(['instahyre', 'hirist'] as PortalKey[]).filter((p) => !isHidden(`portal_${p}`)).map((p) => {
              const d = getPortalData(p);
              const connected = status?.sessions?.[p];
              return (
                <div key={p} className="bg-slate-900/50 border border-white/10 rounded-xl p-3.5 flex items-center justify-between gap-3 text-xs">
                  <div>
                    <span className={`font-semibold ${PORTAL_META[p].accent}`}>{PORTAL_META[p].name}</span>
                    <span className="text-slate-400 ml-2">{connected ? 'Connected' : 'Login needed'} · Today: {d.appliedToday}/25</span>
                  </div>
                  <div className="flex items-center gap-1.5">
                    <button onClick={() => onOpenPortal(p)} className="px-2.5 py-1 rounded-lg bg-slate-800 hover:bg-slate-700 border border-white/10">Open</button>
                    <button disabled={isRunning} onClick={() => runPortalApply(p)} className="px-2.5 py-1 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white disabled:opacity-50">Apply</button>
                    <DeleteBtn onClick={() => hide(`portal_${p}`)} title={`Hide ${PORTAL_META[p].name}`} />
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>

      {status?.funnel_analytics && (
        <div className="bg-slate-900/70 border border-white/10 rounded-xl overflow-hidden">
          <button
            type="button"
            onClick={() => setFunnelOpen(!funnelOpen)}
            className="w-full px-4 py-3 flex items-center justify-between text-xs hover:bg-white/[0.02]"
          >
            <span className="font-semibold text-slate-300">
              {funnelOpen ? '▾' : '▸'} Conversion Funnel &amp; Analytics (Reply: {status.funnel_analytics.reply_rate}% · Interview: {status.funnel_analytics.interview_rate}%)
            </span>
            <span className="text-[11px] text-slate-400">Total Pipeline: {status.funnel_analytics.total}</span>
          </button>
          {funnelOpen && (
          <div className="p-4 pt-0 space-y-3">
          <div className="grid grid-cols-2 md:grid-cols-5 gap-2.5 text-xs">
            {[
              { label: 'Total Pipeline', val: status.funnel_analytics.total, cls: 'text-slate-100' },
              { label: 'Replied+', val: status.funnel_analytics.replied, cls: 'text-sky-400' },
              { label: 'Assessments+', val: status.funnel_analytics.assessments, cls: 'text-amber-400' },
              { label: 'Interviewing+', val: status.funnel_analytics.interviews, cls: 'text-emerald-400' },
              { label: 'Offers', val: status.funnel_analytics.offers, cls: 'text-teal-300' },
            ].map((s) => (
              <div key={s.label} className="bg-slate-950 border border-white/5 rounded-lg p-3">
                <div className="text-[11px] text-slate-400">{s.label}</div>
                <div className={`text-lg font-bold ${s.cls}`}>{s.val}</div>
              </div>
            ))}
          </div>
          {status.funnel_analytics.by_portal.length > 0 && (
            <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-2 text-xs">
              {status.funnel_analytics.by_portal.map((row) => (
                <div key={row.portal} className="bg-slate-950/70 border border-white/5 rounded-lg p-2.5 space-y-1">
                  <div className="font-semibold text-slate-200 flex justify-between">
                    <span>{row.portal}</span>
                    <span className="text-slate-400">{row.total}</span>
                  </div>
                  <div className="text-[11px] text-slate-400">
                    Reply: <span className="text-sky-300">{row.reply_rate}%</span> · Int: <span className="text-emerald-300">{row.interview_rate}%</span>
                  </div>
                </div>
              ))}
            </div>
          )}
          {status?.rejection_insights && (
            <div className="bg-slate-950/80 border border-white/5 rounded-lg p-3 text-xs text-slate-300 flex flex-wrap items-center justify-between gap-2">
              <span><strong className="text-rose-300">Rejection &amp; Ghosting Pattern:</strong> {status.rejection_insights.takeaway}</span>
              <span className="text-[11px] text-slate-400">14d+ Silent: {status.rejection_insights.ghosted_count} · Rejected: {status.rejection_insights.rejected_count}</span>
            </div>
          )}
          </div>
          )}
        </div>
      )}

      <div className="bg-slate-900/70 border border-white/10 rounded-xl overflow-hidden">
        <button
          type="button"
          onClick={() => setLogsOpen(!logsOpen)}
          className="w-full px-4 py-3 flex items-center justify-between text-xs hover:bg-white/[0.02]"
        >
          <span className="font-semibold text-slate-200">
            {logsOpen ? '▾' : '▸'} Live Execution Logs {status?.task ? `— ${status.task}` : ''}
          </span>
          <span className="text-[11px] text-slate-400">
            Last run: {status?.last_run || 'Never'} {status?.is_running ? '(Running)' : ''}
          </span>
        </button>
        {logsOpen && (
          <pre
            ref={logsEndRef}
            className="bg-slate-950 border-t border-white/10 p-3 text-xs text-emerald-300 h-48 overflow-y-auto whitespace-pre-wrap"
          >
            {status?.logs?.length ? status.logs.join('\n') : 'No activity yet.'}
          </pre>
        )}
      </div>
    </div>
  );
};
