import React, { useState } from 'react';
import { NavPage, PortalKey, StatusData } from '../types';
import { DeleteBtn, RestoreHiddenBar, useHiddenCards } from './useHiddenCards';

interface AnalyzerPageProps {
  status: StatusData | null;
  onNavigate: (p: NavPage) => void;
  onRefresh: () => void;
  runPortalApply: (p: PortalKey) => void;
  post: (url: string, body?: any) => void;
  copyText: (label: string, text: string) => void;
}

export const AnalyzerPage: React.FC<AnalyzerPageProps> = ({
  status,
  onNavigate,
  onRefresh,
  runPortalApply,
  post,
  copyText,
}) => {
  const sa = status?.system_analyzer;
  const { isHidden, hide, restoreAll, hiddenCount } = useHiddenCards('analyzer');
  const prof = status?.profile || {};
  const [np, setNp] = useState(prof.notice_period || '15 days (Serving / Negotiable)');
  const [currCtc, setCurrCtc] = useState(String(prof.current_ctc || '10'));
  const [expCtc, setExpCtc] = useState(String(prof.expected_ctc || '16'));
  const [hrCompany, setHrCompany] = useState('');
  const [hrRole, setHrRole] = useState('Frontend / React Developer');
  const [hrNotes, setHrNotes] = useState('');
  const [logMsg, setLogMsg] = useState('');

  const hrPitch = [
    `Hi, sharing my quick details for the ${hrRole || 'Frontend / React'} role:`,
    `• Experience: ${prof.experience_years || 3.5}+ years (React.js, Next.js, TypeScript, Node.js)`,
    `• Current CTC: ${currCtc} LPA | Expected CTC: ${expCtc} LPA`,
    `• Notice Period: ${np}`,
    `• Preferred Locations: ${(prof.preferred_locations || ['Bengaluru', 'Remote']).join(', ')}`,
    prof.resume_link ? `• Resume: ${prof.resume_link}` : '',
  ]
    .filter(Boolean)
    .join('\n');

  const logHrCall = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!hrCompany.trim()) return;
    await fetch('/api/interviews/add', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        category: 'reply',
        status: 'Pending',
        company: hrCompany.trim(),
        role: hrRole.trim(),
        round: 'HR Screening Call',
        summary: hrNotes.trim() || `HR Screening — CCTC ${currCtc}L / ECTC ${expCtc}L / NP: ${np}`,
      }),
    });
    setHrCompany('');
    setHrNotes('');
    setLogMsg('HR Screening Call logged to Interviews!');
    onRefresh();
    setTimeout(() => setLogMsg(''), 4000);
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold">System Analyzer & Indian Job Seeker Toolkit</h1>
          <p className="text-xs text-slate-400">
            Audits every portal&apos;s auto-apply yield, detects selector/session breakages, and equips Indian HR screening.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <RestoreHiddenBar count={hiddenCount} onRestore={restoreAll} />
          <div className="bg-slate-900 border border-white/10 rounded-xl px-4 py-2 text-right">
            <div className="text-[10px] uppercase tracking-wider text-slate-400">Readiness Score</div>
            <div className={`text-2xl font-bold ${(sa?.readiness_score ?? 0) >= 80 ? 'text-emerald-400' : (sa?.readiness_score ?? 0) >= 60 ? 'text-amber-400' : 'text-rose-400'}`}>
              {sa?.readiness_score ?? 0} / 100
            </div>
          </div>
        </div>
      </div>

      {(sa?.alerts?.length ?? 0) > 0 && !isHidden('alerts_card') && (
        <div className="bg-slate-900/70 border border-amber-500/30 rounded-xl p-4 space-y-2 text-xs">
          <div className="flex items-center justify-between">
            <div className="font-semibold text-amber-300">Active Diagnostics & Alerts ({sa?.alerts.length})</div>
            <DeleteBtn onClick={() => hide('alerts_card')} title="Hide Alerts card" />
          </div>
          <div className="space-y-1.5">
            {sa?.alerts.map((al, idx) => (
              <div key={idx} className="flex flex-wrap items-center justify-between gap-2 bg-slate-950 border border-white/5 rounded-lg px-3 py-2">
                <div>
                  <span className={`px-1.5 py-0.5 rounded text-[10px] font-semibold mr-2 ${al.severity === 'Critical' ? 'bg-rose-500/20 text-rose-300' : al.severity === 'Warning' ? 'bg-amber-500/20 text-amber-300' : 'bg-sky-500/20 text-sky-300'}`}>
                    {al.severity}
                  </span>
                  <span className="font-semibold text-slate-200 mr-1.5">{al.area}:</span>
                  <span className="text-slate-400">{al.message}</span>
                </div>
                <button
                  onClick={() => onNavigate(al.page)}
                  className="px-2.5 py-1 rounded bg-indigo-600/80 hover:bg-indigo-600 text-white text-[11px]"
                >
                  Open {al.area} →
                </button>
              </div>
            ))}
          </div>
        </div>
      )}

      <div className="bg-slate-900/70 border border-white/10 rounded-xl overflow-x-auto">
        <div className="px-4 py-3 border-b border-white/10 text-xs font-semibold text-slate-200">
          Portal Yield & Breakage Audit (Today)
        </div>
        <table className="w-full text-left text-xs">
          <thead className="bg-slate-950/80 text-slate-400 border-b border-white/10">
            <tr>
              <th className="p-3">Portal</th>
              <th className="p-3">Session</th>
              <th className="p-3">Applied</th>
              <th className="p-3">Queued Manual</th>
              <th className="p-3">Yield %</th>
              <th className="p-3">Status</th>
              <th className="p-3 text-right">Quick Fix</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-white/5">
            {(sa?.portal_audits || []).map((row) => (
              <tr key={row.key} className="hover:bg-white/[0.02]">
                <td className="p-3 font-semibold text-white">{row.portal}</td>
                <td className="p-3">{row.session_ok ? <span className="text-emerald-400">Active</span> : <span className="text-rose-400">Missing</span>}</td>
                <td className="p-3 text-emerald-300 font-semibold">{row.applied_today}</td>
                <td className="p-3 text-amber-300">{row.queued_today}</td>
                <td className="p-3">{row.yield_pct}%</td>
                <td className="p-3">
                  <span className={`px-2 py-0.5 rounded text-[10px] font-semibold ${row.status === 'Healthy' ? 'bg-emerald-500/20 text-emerald-300' : row.status === 'Degraded' ? 'bg-amber-500/20 text-amber-300' : 'bg-rose-500/20 text-rose-300'}`}>
                    {row.status}
                  </span>
                </td>
                <td className="p-3 text-right space-x-1.5">
                  {row.key === 'naukri' && (
                    <button onClick={() => post('/api/naukri/refresh')} className="px-2.5 py-1 rounded bg-slate-800 hover:bg-slate-700">
                      Refresh
                    </button>
                  )}
                  <button onClick={() => runPortalApply(row.key)} className="px-2.5 py-1 rounded bg-emerald-600/80 hover:bg-emerald-600 text-white">
                    Run Apply
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4 text-xs">
        {!isHidden('feature_audit') && (
        <div className="bg-slate-900/70 border border-white/10 rounded-xl p-4 space-y-2.5">
          <div className="flex items-center justify-between">
            <div className="font-semibold text-slate-200">Feature-by-Feature Health Audit</div>
            <DeleteBtn onClick={() => hide('feature_audit')} title="Hide Feature Audit card" />
          </div>
          <div className="space-y-2">
            {(sa?.feature_audits || []).map((f, i) => !isHidden(`feat_${i}`) && (
              <div key={i} className="flex items-center justify-between bg-slate-950 border border-white/5 rounded-lg px-3 py-2 gap-2">
                <span className="text-slate-200 font-medium">{f.feature}</span>
                <div className="flex items-center gap-2">
                  <span className={f.ok ? 'text-emerald-400' : 'text-amber-300'}>{f.detail}</span>
                  <DeleteBtn onClick={() => hide(`feat_${i}`)} title="Hide row" />
                </div>
              </div>
            ))}
          </div>
        </div>
        )}

        {!isHidden('hr_screening') && (
        <div className="bg-slate-900/70 border border-white/10 rounded-xl p-4 space-y-3">
          <div className="flex items-center justify-between">
            <div>
              <div className="font-semibold text-slate-200">Indian HR Call & WhatsApp Screening Card</div>
              <div className="text-[11px] text-slate-400">1-click copyable CTC/Notice Period pitch + HR call logger.</div>
            </div>
            <div className="flex items-center gap-2">
              <button onClick={() => copyText('HR Pitch', hrPitch)} className="px-3 py-1 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white font-semibold">
                Copy Pitch
              </button>
              <DeleteBtn onClick={() => hide('hr_screening')} title="Hide HR Screening Card" />
            </div>
          </div>
          <div className="grid grid-cols-3 gap-2">
            <input value={np} onChange={(e) => setNp(e.target.value)} placeholder="Notice Period" className="bg-slate-950 border border-white/10 rounded-lg p-2" />
            <input value={currCtc} onChange={(e) => setCurrCtc(e.target.value)} placeholder="Current CTC (LPA)" className="bg-slate-950 border border-white/10 rounded-lg p-2" />
            <input value={expCtc} onChange={(e) => setExpCtc(e.target.value)} placeholder="Expected CTC (LPA)" className="bg-slate-950 border border-white/10 rounded-lg p-2" />
          </div>
          <pre className="bg-slate-950 border border-white/5 rounded-lg p-2.5 text-[11px] text-slate-300 whitespace-pre-wrap">{hrPitch}</pre>
          <form onSubmit={logHrCall} className="grid grid-cols-3 gap-2">
            <input required value={hrCompany} onChange={(e) => setHrCompany(e.target.value)} placeholder="HR Call Company *" className="bg-slate-950 border border-white/10 rounded-lg p-2" />
            <input value={hrNotes} onChange={(e) => setHrNotes(e.target.value)} placeholder="Call notes / callback time" className="bg-slate-950 border border-white/10 rounded-lg p-2" />
            <button type="submit" className="px-3 py-2 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white font-semibold">+ Log HR Call</button>
          </form>
          {logMsg && <div className="text-emerald-400">{logMsg}</div>}
        </div>
        )}
      </div>
    </div>
  );
};
