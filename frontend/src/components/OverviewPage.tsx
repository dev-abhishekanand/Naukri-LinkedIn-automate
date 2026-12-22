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

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold tracking-tight">Overview &amp; Daily Flow</h1>
          <p className="text-xs text-slate-400 mt-0.5">
            Focus on high-ROI actions first, track portal progress, and monitor your funnel.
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
            className="h-9 px-4 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-xs font-semibold disabled:opacity-50"
          >
            {isRunning ? 'Running...' : 'Run Morning Optimizer'}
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

      {(status?.health_check?.warnings?.length ?? 0) > 0 && (
        <div className="bg-amber-500/10 border border-amber-500/30 rounded-xl p-3.5 text-xs text-amber-200 flex flex-wrap items-center justify-between gap-2">
          <div className="space-y-0.5">
            <div className="font-semibold">Health Guard Alerts</div>
            {status?.health_check?.warnings.map((w, i) => (
              <div key={i} className="text-amber-200/90">• {w}</div>
            ))}
          </div>
          <button
            onClick={() => onNavigate('analyzer')}
            className="h-8 px-3 rounded-lg bg-amber-500/20 hover:bg-amber-500/30 text-amber-100 font-medium"
          >
            Open Analyzer →
          </button>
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

      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        {(['naukri', 'linkedin', 'instahyre', 'hirist'] as PortalKey[]).filter((p) => !isHidden(`portal_${p}`)).map((p) => {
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

      {status?.funnel_analytics && (
        <div className="bg-slate-900/70 border border-white/10 rounded-xl p-4 space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-sm font-semibold">Conversion Funnel &amp; Portal ROI</h2>
              <p className="text-[11px] text-slate-400">
                End-to-end conversion across applications, replies, assessments, interviews, and offers.
              </p>
            </div>
            <div className="text-xs text-slate-300">
              Reply Rate: <strong className="text-sky-400">{status.funnel_analytics.reply_rate}%</strong> · Interview Rate:{' '}
              <strong className="text-emerald-400">{status.funnel_analytics.interview_rate}%</strong>
            </div>
          </div>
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
