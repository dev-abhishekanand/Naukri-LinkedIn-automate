import React, { useState } from 'react';
import { NavPage, PORTAL_META, PortalKey, StatusData } from '../types';

interface SidebarProps {
  page: NavPage;
  setPage: (p: NavPage) => void;
  onSelectPortal: (p: PortalKey) => void;
  status: StatusData | null;
  totalToday: number;
  getPortalAppliedToday: (p: PortalKey) => number;
  quickLinks: Array<{ label: string; val: string }>;
  copiedLink: string;
  copyText: (label: string, text: string) => void;
}

export const Sidebar: React.FC<SidebarProps> = ({
  page,
  setPage,
  onSelectPortal,
  status,
  totalToday,
  getPortalAppliedToday,
  quickLinks,
  copiedLink,
  copyText,
}) => {
  const isRunning = status?.is_running ?? false;
  const [showOtherPortals, setShowOtherPortals] = useState(false);
  const pendingInterviews = (status?.interviews || []).filter((i) => i.status === 'Upcoming' || i.status === 'Pending').length;
  const applyYourselfCount = (status?.naukri_external_jobs?.length ?? 0) + (status?.linkedin_manual_jobs?.length ?? 0);

  return (
    <aside className="w-full md:w-64 shrink-0 border-b md:border-b-0 md:border-r border-white/10 bg-slate-950/95 p-4 flex flex-col justify-between md:sticky md:top-0 md:h-screen overflow-y-auto">
      <div className="space-y-5">
        <div className="flex items-center gap-2.5 px-2">
          <div className="w-8 h-8 rounded-lg bg-indigo-600 flex items-center justify-center font-bold text-xs shadow-sm shadow-indigo-500/30">
            JS
          </div>
          <div>
            <div className="font-semibold text-sm leading-tight">Job Command</div>
            <div className="text-[11px] text-slate-400">India Career OS</div>
          </div>
        </div>

        <nav className="space-y-1 text-xs">
          <div className="px-3 pb-1 text-[10px] uppercase tracking-wider text-amber-400 font-semibold">
            1 · Do First Today
          </div>
          <button
            onClick={() => setPage('overview')}
            className={`w-full flex items-center justify-between px-3 py-2 rounded-lg font-medium transition ${
              page === 'overview' ? 'bg-indigo-600 text-white' : 'text-slate-300 hover:bg-white/5 hover:text-white'
            }`}
          >
            <span>Today&apos;s Action Center</span>
            <span className="text-[11px] opacity-85">{totalToday}</span>
          </button>

          <button
            onClick={() => setPage('interviews')}
            className={`w-full flex items-center justify-between px-3 py-2 rounded-lg font-medium transition ${
              page === 'interviews' ? 'bg-emerald-600 text-white' : 'text-slate-300 hover:bg-white/5 hover:text-white'
            }`}
          >
            <span>Interviews &amp; Replies</span>
            <span className={`text-[10px] px-1.5 py-0.5 rounded-full font-semibold ${pendingInterviews > 0 ? 'bg-amber-500/20 text-amber-300' : 'text-slate-500'}`}>
              {pendingInterviews}
            </span>
          </button>

          <button
            onClick={() => onSelectPortal((status?.linkedin_manual_jobs?.length ?? 0) > 0 ? 'linkedin' : 'naukri')}
            className="w-full flex items-center justify-between px-3 py-2 rounded-lg font-medium transition text-amber-300 hover:bg-amber-500/10"
          >
            <span>Apply Yourself Queue</span>
            <span className="text-[10px] px-1.5 py-0.5 rounded-full bg-amber-500/20 text-amber-300 font-semibold">
              {applyYourselfCount}
            </span>
          </button>

          <div className="pt-3 pb-1 px-3 text-[10px] uppercase tracking-wider text-sky-400 font-semibold">
            2 · Daily Apply Engines
          </div>
          <button
            onClick={() => setPage('naukri360')}
            className={`w-full flex items-center justify-between px-3 py-2 rounded-lg font-medium transition ${
              page === 'naukri360' ? 'bg-sky-600 text-white' : 'text-slate-300 hover:bg-white/5 hover:text-white'
            }`}
          >
            <span>Naukri 360</span>
            <span className="text-[11px] opacity-85">{status?.naukri360_report?.score_before ?? 0}/100</span>
          </button>

          {(['linkedin', 'naukri'] as PortalKey[]).map((p) => (
            <button
              key={p}
              onClick={() => onSelectPortal(p)}
              className={`w-full flex items-center justify-between px-3 py-2 rounded-lg font-medium transition ${
                page === p ? 'bg-slate-800 text-white' : 'text-slate-300 hover:bg-white/5 hover:text-white'
              }`}
            >
              <span className="flex items-center gap-2">
                <span className={`w-2 h-2 rounded-full ${status?.sessions?.[p] ? 'bg-emerald-400' : 'bg-amber-400'}`} />
                {PORTAL_META[p].name} {p === 'naukri' ? 'Workspace' : ''}
              </span>
              <span className="text-xs text-slate-400">{getPortalAppliedToday(p)}</span>
            </button>
          ))}

          <button
            type="button"
            onClick={() => setShowOtherPortals(!showOtherPortals)}
            className="w-full flex items-center justify-between px-3 py-1.5 rounded-lg text-[11px] text-slate-500 hover:text-slate-300"
          >
            <span>{showOtherPortals ? '▾' : '▸'} Other Portals (Instahyre / Hirist)</span>
          </button>
          {showOtherPortals && (['instahyre', 'hirist'] as PortalKey[]).map((p) => (
            <button
              key={p}
              onClick={() => onSelectPortal(p)}
              className={`w-full flex items-center justify-between px-4 py-1.5 rounded-lg font-medium transition ${
                page === p ? 'bg-slate-800 text-white' : 'text-slate-400 hover:bg-white/5 hover:text-white'
              }`}
            >
              <span className="flex items-center gap-2">
                <span className={`w-2 h-2 rounded-full ${status?.sessions?.[p] ? 'bg-emerald-400' : 'bg-slate-600'}`} />
                {PORTAL_META[p].name}
              </span>
              <span className="text-xs text-slate-500">{getPortalAppliedToday(p)}</span>
            </button>
          ))}

          <div className="pt-3 pb-1 px-3 text-[10px] uppercase tracking-wider text-emerald-400 font-semibold">
            3 · Outreach &amp; Income
          </div>
          <button
            onClick={() => setPage('freelance')}
            className={`w-full flex items-center justify-between px-3 py-2 rounded-lg font-medium transition ${
              page === 'freelance' ? 'bg-emerald-600 text-white' : 'text-slate-300 hover:bg-white/5 hover:text-white'
            }`}
          >
            <span>Freelance Hub</span>
            <span className="text-[11px] opacity-85">{status?.freelance_leads?.length ?? 0}</span>
          </button>

          <button
            onClick={() => setPage('jobpitch')}
            className={`w-full flex items-center justify-between px-3 py-2 rounded-lg font-medium transition ${
              page === 'jobpitch' ? 'bg-indigo-600 text-white' : 'text-slate-300 hover:bg-white/5 hover:text-white'
            }`}
          >
            <span>JobPitch AI</span>
            <span className="text-[11px] opacity-80">{status?.jobpitch_history?.length ?? 0}</span>
          </button>

          <div className="pt-3 pb-1 px-3 text-[10px] uppercase tracking-wider text-slate-500 font-semibold">
            4 · Setup &amp; Diagnostics
          </div>
          <button
            onClick={() => setPage('pipeline')}
            className={`w-full flex items-center justify-between px-3 py-1.5 rounded-lg font-medium transition ${
              page === 'pipeline' ? 'bg-slate-800 text-white' : 'text-slate-500 hover:bg-white/5 hover:text-slate-200'
            }`}
          >
            <span>Pipeline CRM</span>
            <span className="text-[11px]">{status?.crm_followup_due ?? 0} due</span>
          </button>
          <button
            onClick={() => setPage('analyzer')}
            className={`w-full flex items-center justify-between px-3 py-1.5 rounded-lg font-medium transition ${
              page === 'analyzer' ? 'bg-slate-800 text-white' : 'text-slate-500 hover:bg-white/5 hover:text-slate-200'
            }`}
          >
            <span>System Analyzer</span>
            <span className="text-[11px]">{status?.system_analyzer?.readiness_score ?? 0}%</span>
          </button>
          <button
            onClick={() => setPage('profile')}
            className={`w-full flex items-center justify-between px-3 py-1.5 rounded-lg font-medium transition ${
              page === 'profile' ? 'bg-slate-800 text-white' : 'text-slate-500 hover:bg-white/5 hover:text-slate-200'
            }`}
          >
            <span>Profile &amp; Resume</span>
          </button>
        </nav>
      </div>

      <div className="hidden md:block pt-4 border-t border-white/10 text-[11px] text-slate-400 px-2 space-y-2">
        <div className="grid grid-cols-2 gap-1">
          {quickLinks.map((item) => (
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
  );
};
