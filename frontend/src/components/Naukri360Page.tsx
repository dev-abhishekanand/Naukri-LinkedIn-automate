import React, { useEffect, useState } from 'react';
import { StatusData } from '../types';
import { DeleteBtn, RestoreHiddenBar, useHiddenCards } from './useHiddenCards';

interface Naukri360PageProps {
  status: StatusData | null;
  onRefresh: () => void;
  post: (url: string, body?: any) => void;
  pitchSeed?: { jd_text: string; company: string; role: string; nonce: number } | null;
}

export const Naukri360Page: React.FC<Naukri360PageProps> = ({ status, onRefresh, post, pitchSeed }) => {
  const { isHidden, hide, restoreAll, hiddenCount } = useHiddenCards('naukri360');
  const [tab, setTab] = useState<'audit' | 'sim' | 'discovery' | 'profiles' | 'act'>('discovery');
  const [selectedPid, setSelectedPid] = useState('default');
  const [busyAction, setBusyAction] = useState<string>('');
  const [actionMsg, setActionMsg] = useState('');
  const [appFilter, setAppFilter] = useState<'all' | 'applied' | 'external_apply' | 'manual_review'>('all');
  const [jdText, setJdText] = useState('');
  const [jdCompany, setJdCompany] = useState('');
  const [jdRole, setJdRole] = useState('');
  const [jdResult, setJdResult] = useState<any>(null);
  const [inboxAnswers, setInboxAnswers] = useState<Record<string, string>>({});

  useEffect(() => {
    if (pitchSeed) {
      setTab('act');
      setJdText(pitchSeed.jd_text);
      setJdCompany(pitchSeed.company || '');
      setJdRole(pitchSeed.role || '');
    }
  }, [pitchSeed]);

  // Full multi-profile onboarding form state
  const [newName, setNewName] = useState('');
  const [newRoles, setNewRoles] = useState('React Developer, Frontend Engineer, Next.js Developer');
  const [newSkills, setNewSkills] = useState('React.js, Next.js, TypeScript, JavaScript, Redux, Tailwind CSS');
  const [newLocations, setNewLocations] = useState('Bengaluru, Delhi NCR, Pune, Hyderabad, Remote');
  const [newExp, setNewExp] = useState(3.8);
  const [newNotice, setNewNotice] = useState('15 days');
  const [newTarget, setNewTarget] = useState(30);
  const [newThreshold, setNewThreshold] = useState(70);
  const [newMode, setNewMode] = useState('authorized_auto');
  const [headerNameInput, setHeaderNameInput] = useState('Abhishek Anand');

  const report = status?.naukri360_reports_by_profile?.[selectedPid] || status?.naukri360_report;
  const profiles = status?.naukri360_profiles || [];
  const discovery = status?.naukri360_discovery_by_profile?.[selectedPid] || status?.naukri360_discovery || { funnel: {}, jobs: [] };
  const telemetry = status?.naukri360_telemetry?.[selectedPid];
  const latestPerf = telemetry?.latest;
  const prevPerf = telemetry?.previous;

  const callJson = async (url: string, body: any, label: string, msgBuilder?: (res: any) => string) => {
    setBusyAction(label);
    setActionMsg('');
    try {
      const res = await fetch(url, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
      }).then((r) => r.json());
      onRefresh();
      if (msgBuilder) {
        setActionMsg(msgBuilder(res));
      } else if (res?.error) {
        setActionMsg(`Error: ${res.error}`);
      }
      return res;
    } finally {
      setBusyAction('');
    }
  };

  const runDiscovery = () =>
    callJson('/api/naukri360/discover', { profile_id: selectedPid }, 'discover', (r) =>
      `Discovered ${r?.funnel?.unique ?? 0} unique jobs across Recommended tabs & Fresh Search.`
    );

  const runTelemetry = () =>
    callJson('/api/naukri360/telemetry', { profile_id: selectedPid }, 'telemetry', (r) =>
      r.ok
        ? `Telemetry updated: ${r.search_appearances} Search Appearances · ${r.recruiter_actions} Recruiter Actions · 7d Apply Match: ${r.apply_match_7d_pct}% (${r.matched_applies_7d}/${r.total_applies_7d}).`
        : `Telemetry failed: ${r.error || 'Unknown error'}`
    );

  const runRefreshResume = () =>
    callJson('/api/naukri360/refresh-resume', { profile_id: selectedPid }, 'refresh_resume', (r) =>
      r.ok ? `Resume timestamp refreshed on Naukri (${r.resume}).` : `Resume refresh failed: ${r.error || 'Unknown'}`
    );

  const runLiveOverhaul = () =>
    callJson(
      '/api/naukri360/overhaul',
      { profile_id: selectedPid, update_experience: true, update_visibility: true, header_name: headerNameInput },
      'overhaul',
      (r) =>
        r.ok
          ? `Live Overhaul applied (${r.variant}): ${(r.updated_sections || []).join(', ') || 'Synced'}`
          : `Overhaul failed: ${r.error || 'Session not connected'}`
    );

  const runRefreshAudit = () =>
    callJson('/api/naukri360/refresh-audit', { profile_id: selectedPid }, 'refresh_audit', (r) =>
      r.ok ? `Captured live 13-section audit for "${selectedPid}" (${r.sections} sections, ${r.recommended_count} recommended jobs).` : `Audit failed: ${r.error}`
    );

  const run3DayCheck = () =>
    callJson('/api/naukri360/overhaul-3day', { profile_id: selectedPid, force: true }, '3day', (r) =>
      r.ok ? `3-Day Check: ${r.action}` : `3-Day Check failed: ${r.error}`
    );

  const runAutoApply = () =>
    callJson('/api/naukri360/auto-apply', { profile_id: selectedPid }, 'apply', (r) =>
      r.started
        ? `Auto-Apply started on ${selectedPid} screen (run ${r.run_id}) — live progress shows on the account card above.`
        : `Auto-Apply failed to start: ${r.error || r.message || 'Unknown'}`
    );

  const runAutoApplyAll = () =>
    callJson('/api/naukri360/auto-apply-all', {}, 'apply_all', (r) =>
      r.started
        ? `Multi-profile run started (run ${r.run_id}) — both account screens run in parallel; progress shows on the account cards.`
        : `Multi-Profile Apply failed to start: ${r.error || r.message || 'Unknown'}`
    );

  const runTelemetryAll = () =>
    callJson('/api/naukri360/telemetry-all', {}, 'telemetry_all', (r) =>
      r.ok
        ? `Live Telemetry refreshed for ${(r.results || []).length} connected profiles.`
        : `Telemetry All failed: ${r.error || 'Unknown'}`
    );

  const tailorJobPdf = (job: any) =>
    callJson(
      '/api/naukri360/tailor-resume',
      { profile_id: selectedPid, job_title: job.title, company: job.company, jd_text: job.snippet || '' },
      'tailor',
      (r) =>
        r.ok
          ? `Generated truthful PDF: ${r.filename} (prioritized: ${(r.prioritized_skills || []).join(', ') || 'core stack'})`
          : `PDF error: ${r.error}`
    );

  const runJdAnalyze = () =>
    callJson('/api/jobpitch/analyze', { jd_text: jdText, auto_draft: false }, 'jd_analyze', (r) => {
      if (r?.ok) setJdResult(r.result);
      return r?.ok
        ? `JD analyzed: ATS ${r.result?.ats_score ?? '—'}% · ${r.result?.recommended_action || ''}`
        : `JD analysis failed: ${r?.error || 'Unknown'}`;
    });

  const runJdDraft = () =>
    callJson('/api/jobpitch/gmail-draft', { to: jdResult?.recruiter_email || '', subject: jdResult?.direct_subject || '', body: jdResult?.direct_body || '' }, 'jd_draft', (r) =>
      r?.ok ? (r.message || 'Gmail draft created') : `Draft failed: ${r?.error || 'Unknown'}`
    );

  const addProfile = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newName.trim()) return;
    await callJson(
      '/api/naukri360/profiles/add',
      {
        name: newName,
        target_roles: newRoles.split(',').map((s) => s.trim()).filter(Boolean),
        skills: newSkills.split(',').map((s) => s.trim()).filter(Boolean),
        preferred_locations: newLocations.split(',').map((s) => s.trim()).filter(Boolean),
        experience_years: newExp,
        notice_period: newNotice,
        daily_target: newTarget,
        match_threshold: newThreshold,
        apply_mode: newMode,
      },
      'add_profile',
      (res) => {
        const created = (res?.naukri360_profiles || []).slice(-1)[0];
        if (created?.id) setSelectedPid(created.id);
        return `Profile "${newName}" created with isolated storage & browser session. Click Connect Naukri Login on its card to sign in.`;
      }
    );
    setNewName('');
  };

  const updateProfileCfg = (id: string, patch: any) =>
    callJson('/api/naukri360/profiles/update', { id, ...patch }, `upd_${id}`);

  const deleteProfile = (id: string) =>
    callJson('/api/naukri360/profiles/delete', { id }, `del_${id}`);

  const connectNaukriSession = (id: string) =>
    callJson('/api/naukri360/profiles/connect', { profile_id: id }, `conn_${id}`, (r) =>
      r.connected
        ? `Naukri session connected for profile "${id}"!`
        : `Browser opened for "${id}" — log in on Naukri if not already signed in, then retry.`
    );

  const handleResumeUpload = (id: string, file?: File) => {
    if (!file) return;
    const reader = new FileReader();
    reader.onload = () => {
      const b64 = String(reader.result || '');
      callJson(
        '/api/naukri360/profiles/upload-resume',
        { profile_id: id, filename: file.name, content_base64: b64 },
        `up_${id}`,
        (r) => `Uploaded isolated resume for "${id}": ${r.filename} (${Math.round((r.bytes || 0) / 1024)} KB)`
      );
    };
    reader.readAsDataURL(file);
  };

  const saDelta = latestPerf && prevPerf ? latestPerf.search_appearances - prevPerf.search_appearances : null;
  const raDelta = latestPerf && prevPerf ? latestPerf.recruiter_actions - prevPerf.recruiter_actions : null;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold tracking-tight">Naukri 360 — Overhaul, 3-Day Momentum &amp; Per-Account Auto-Apply</h1>
          <p className="text-xs text-slate-400 mt-0.5">
            Live profile overhaul (CTC untouched, 3.8y exp), 3-day Search Appearance / Recruiter Action rotation, 100% apply-match guard &amp; multi-profile isolation.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <RestoreHiddenBar count={hiddenCount} onRestore={restoreAll} />
          <div className="flex gap-1 bg-slate-900 p-1 rounded-xl border border-white/10 text-xs">
            {[
              { id: 'discovery', label: 'Jobs & Auto-Apply' },
              { id: 'audit', label: 'Profile Overhaul' },
              { id: 'sim', label: 'Resdex Sim' },
              { id: 'profiles', label: `Accounts (${profiles.length})` },
              { id: 'act', label: `Act · Needs You (${status?.needs_you?.counts?.total ?? 0})` },
            ].map((t) => (
              <button
                key={t.id}
                onClick={() => setTab(t.id as any)}
                className={`px-3 py-1.5 rounded-lg font-medium ${tab === t.id ? 'bg-indigo-600 text-white' : 'text-slate-400 hover:text-white'}`}
              >
                {t.label}
              </button>
            ))}
          </div>
        </div>
      </div>

      {/* One screen per Naukri account: click an account card to open its screen */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
        {profiles.map((p) => {
          const pt = status?.naukri360_telemetry?.[p.id];
          const lastRun = status?.autoapply_health?.by_profile?.[p.id];
          const liveRun = status?.autoapply_health?.live_by_profile?.[p.id];
          const selected = p.id === selectedPid;
          return (
            <div
              key={p.id}
              onClick={() => setSelectedPid(p.id)}
              className={`cursor-pointer text-left rounded-2xl border p-4 transition ${selected ? 'bg-indigo-600/20 border-indigo-400 ring-1 ring-indigo-400' : 'bg-slate-900/70 border-white/10 hover:border-white/25'}`}
            >
              <div className="flex items-center justify-between gap-2">
                <span className="font-semibold text-sm text-white">{p.name}</span>
                <span className={`text-[10px] px-2 py-0.5 rounded-full ${p.connected ? 'bg-emerald-500/20 text-emerald-300' : 'bg-rose-500/20 text-rose-300'}`}>
                  {p.connected ? 'Connected' : 'Not connected'}
                </span>
              </div>
              <div className="text-[11px] text-slate-400 mt-1 space-y-0.5">
                <div>Account ID: <span className="text-slate-200">{p.id}</span> · Session/screen: <span className="text-slate-200">{p.session_name}</span></div>
                <div>Today: <span className="text-emerald-300 font-semibold">{pt?.today_applied ?? 0} / {p.daily_target ?? 30}</span> applied</div>
                <div>
                  Last auto-apply run:{' '}
                  {lastRun
                    ? <span className="text-slate-200">{lastRun.ts || '—'} · applied {lastRun.applied ?? 0}{lastRun.reason ? ` · ${lastRun.reason}` : ''}</span>
                    : <span className="text-slate-500">no runs recorded yet</span>}
                </div>
                <div>
                  Profile score: <span className="text-slate-200">{status?.naukri360_reports_by_profile?.[p.id]?.score_after ?? '—'}/100</span>
                </div>
                {(status?.autoapply_health?.history_by_profile?.[p.id] || []).slice(0, 3).map((h: any, hi: number) => (
                  <div key={hi} className="text-slate-500">
                    {h.ts || ''} · applied {h.applied ?? 0} · external {h.external ?? 0} · failed {h.failed ?? 0}{h.reason ? ` · ${h.reason}` : ''}
                  </div>
                ))}
              </div>
              <div className="mt-2 flex flex-wrap gap-1.5">
                <button
                  onClick={(e) => { e.stopPropagation(); callJson('/api/naukri360/profiles/sync-from-yaml', { profile_id: p.id }, 'sync_yaml', (r) => r?.ok ? `Synced profile.yaml into ${p.id}.` : `Sync failed: ${r?.error || 'Unknown'}`); }}
                  className="px-2 py-1 rounded-md bg-slate-800 hover:bg-slate-700 border border-white/10 text-[10px] font-medium"
                >
                  Sync from profile.yaml
                </button>
                <button
                  onClick={(e) => { e.stopPropagation(); callJson('/api/naukri360/sessions/check', {}, 'session_check', (r) => { const mine = (r?.results || []).find((x: any) => x.profile_id === p.id); return mine ? (mine.valid ? `${p.id} session OK` : `${p.id} session EXPIRED — reconnect it`) : 'Session check failed'; }); }}
                  className="px-2 py-1 rounded-md bg-slate-800 hover:bg-slate-700 border border-white/10 text-[10px] font-medium"
                >
                  Check session
                </button>
              </div>
              {liveRun && (
                <div className="mt-2 space-y-1.5">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-emerald-300 font-medium">
                      ● Running {liveRun.run_id} — {liveRun.outcomes_total ?? 0} checked · applied {liveRun.applied ?? 0} · failed {liveRun.failed ?? 0}
                    </span>
                    <button
                      onClick={(e) => { e.stopPropagation(); fetch(`/api/runs/${liveRun.run_id}/stop`, { method: 'POST' }).then(() => onRefresh()); }}
                      className="px-2 py-1 rounded-md bg-rose-600/80 hover:bg-rose-500 text-white text-[10px] font-semibold"
                    >
                      Stop
                    </button>
                  </div>
                  <div className="h-1.5 rounded bg-slate-800 overflow-hidden">
                    <div className="h-full bg-emerald-400 transition-all" style={{ width: `${liveRun.target ? Math.min(100, Math.round(((liveRun.outcomes_total ?? 0) / liveRun.target) * 100)) : 0}%` }} />
                  </div>
                </div>
              )}
              <div className={`text-[11px] mt-2 font-medium ${selected ? 'text-indigo-300' : 'text-slate-500'}`}>
                {selected ? '● Viewing this account screen' : '○ Click to open this account screen'}
              </div>
            </div>
          );
        })}
      </div>

      {/* Live Telemetry & Score Strip */}
      <div className="grid grid-cols-2 lg:grid-cols-5 gap-3 text-xs">
        {!isHidden('kpi_score') && (
        <div className="bg-slate-900/70 border border-white/10 rounded-xl p-3.5">
          <div className="flex items-center justify-between text-slate-400">
            <span>Internal Profile Score</span>
            <DeleteBtn onClick={() => hide('kpi_score')} />
          </div>
          <div className="text-xl font-bold mt-0.5">
            <span className="text-amber-400">{report?.score_before ?? 0}</span> → <span className="text-emerald-400">{report?.score_after ?? 0}/100</span>
          </div>
        </div>
        )}
        {!isHidden('kpi_sa') && (
        <div className="bg-slate-900/70 border border-white/10 rounded-xl p-3.5">
          <div className="flex items-center justify-between text-slate-400">
            <span>Search Appearances</span>
            <DeleteBtn onClick={() => hide('kpi_sa')} />
          </div>
          <div className="text-xl font-bold text-sky-400 mt-0.5">
            {latestPerf?.search_appearances ?? '—'}
            {saDelta !== null && (
              <span className={`text-xs ml-1.5 ${saDelta >= 0 ? 'text-emerald-400' : 'text-rose-400'}`}>
                ({saDelta >= 0 ? `+${saDelta}` : saDelta})
              </span>
            )}
          </div>
        </div>
        )}
        {!isHidden('kpi_ra') && (
        <div className="bg-slate-900/70 border border-white/10 rounded-xl p-3.5">
          <div className="flex items-center justify-between text-slate-400">
            <span>Recruiter Actions</span>
            <DeleteBtn onClick={() => hide('kpi_ra')} />
          </div>
          <div className="text-xl font-bold text-indigo-300 mt-0.5">
            {latestPerf?.recruiter_actions ?? '—'}
            {raDelta !== null && (
              <span className={`text-xs ml-1.5 ${raDelta >= 0 ? 'text-emerald-400' : 'text-rose-400'}`}>
                ({raDelta >= 0 ? `+${raDelta}` : raDelta})
              </span>
            )}
          </div>
        </div>
        )}
        {!isHidden('kpi_match') && (
        <div className="bg-slate-900/70 border border-white/10 rounded-xl p-3.5">
          <div className="flex items-center justify-between text-slate-400">
            <span>7-Day Apply Match (Target 100%)</span>
            <DeleteBtn onClick={() => hide('kpi_match')} />
          </div>
          <div className="text-xl font-bold text-amber-300 mt-0.5">
            {latestPerf ? `${latestPerf.apply_match_7d_pct}%` : '—'}
            {latestPerf && <span className="text-[11px] text-slate-400 font-normal ml-1.5">({latestPerf.matched_applies_7d}/{latestPerf.total_applies_7d})</span>}
          </div>
        </div>
        )}
        {!isHidden('kpi_applied') && (
        <div className="bg-slate-900/70 border border-white/10 rounded-xl p-3.5">
          <div className="flex items-center justify-between text-slate-400">
            <span>Today Applied ({selectedPid})</span>
            <DeleteBtn onClick={() => hide('kpi_applied')} />
          </div>
          <div className="text-xl font-bold text-emerald-300 mt-0.5">
            {telemetry?.today_applied ?? 0} / {profiles.find((p) => p.id === selectedPid)?.daily_target ?? 30}
            <span className="text-[11px] text-slate-400 font-normal ml-2">
              ({profiles.filter((p) => p.active).length}/{profiles.length} active profiles)
            </span>
          </div>
        </div>
        )}
      </div>

      {actionMsg && (
        <div className="bg-indigo-500/15 border border-indigo-500/30 text-indigo-200 rounded-xl px-4 py-2.5 text-xs">
          {actionMsg}
        </div>
      )}

      {tab === 'act' && (
        <div className="space-y-4 text-xs">
          <div className="bg-slate-900/70 border border-amber-500/30 rounded-xl p-4">
            <div className="font-semibold text-amber-200 mb-2">Pending screening questions ({status?.needs_you?.pending_questions?.length ?? 0})</div>
            {(status?.needs_you?.pending_questions || []).length === 0 && <div className="text-slate-500">No pending questions.</div>}
            {(status?.needs_you?.pending_questions || []).map((q: any, i: number) => (
              <div key={i} className="flex flex-wrap items-center gap-2 py-1.5 border-b border-white/5">
                <span className="text-slate-200 flex-1 min-w-[220px]">{q.question}</span>
                <input value={inboxAnswers[q.question] || ''} onChange={(e) => setInboxAnswers({ ...inboxAnswers, [q.question]: e.target.value })} placeholder="Your answer (remembered for future runs)" className="h-8 px-2 rounded-lg bg-slate-950 border border-white/10 text-white w-64" />
                <button disabled={!(inboxAnswers[q.question] || '').trim()} onClick={() => post('/api/questions/answer', { question: q.question, answer: inboxAnswers[q.question] })} className="px-3 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white font-semibold disabled:opacity-50">Save answer</button>
              </div>
            ))}
          </div>

          <div className="bg-slate-900/70 border border-white/10 rounded-xl p-4">
            <div className="font-semibold text-rose-200 mb-2">Clicked but not confirmed — verify on Naukri, then Mark applied ({status?.needs_you?.manual_review?.length ?? 0})</div>
            {(status?.needs_you?.manual_review || []).length === 0 && <div className="text-slate-500">Nothing needs manual review.</div>}
            {(status?.needs_you?.manual_review || []).map((a: any, i: number) => (
              <div key={i} className="flex flex-wrap items-center gap-2 py-1.5 border-b border-white/5">
                <span className="font-medium text-slate-100">{a.title}</span>
                <span className="text-slate-400">{a.company} · {a.profile_id} · {a.reason || 'manual'}</span>
                <a href={a.url} target="_blank" rel="noreferrer" className="ml-auto text-sky-400 hover:underline">Open job ↗</a>
                <button onClick={() => callJson('/api/naukri360/apps/mark-applied', { profile_id: a.profile_id, url: a.url }, 'mark_applied', (r) => r?.ok ? 'Marked applied.' : `Failed: ${r?.error || 'Unknown'}`)} className="px-2.5 py-1 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white font-semibold">Mark applied</button>
              </div>
            ))}
          </div>

          <div className="bg-slate-900/70 border border-white/10 rounded-xl p-4">
            <div className="font-semibold text-amber-200 mb-2">External queue — apply on company site ({status?.needs_you?.external?.length ?? 0})</div>
            {(status?.needs_you?.external || []).length === 0 && <div className="text-slate-500">External queue is empty.</div>}
            {(status?.needs_you?.external || []).map((a: any, i: number) => (
              <div key={i} className="flex flex-wrap items-center gap-2 py-1.5 border-b border-white/5">
                <span className="font-medium text-slate-100">{a.title}</span>
                <span className="text-slate-400">{a.company} · {a.profile_id} · score {a.score ?? '—'}</span>
                <a href={a.url} target="_blank" rel="noreferrer" className="ml-auto text-sky-400 hover:underline">Open company site ↗</a>
                <button onClick={() => callJson('/api/naukri360/apps/mark-applied', { profile_id: a.profile_id, url: a.url }, 'mark_applied_ext', (r) => r?.ok ? 'Marked applied.' : `Failed: ${r?.error || 'Unknown'}`)} className="px-2.5 py-1 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white font-semibold">Mark applied</button>
              </div>
            ))}
          </div>

          <div className="bg-slate-900/70 border border-white/10 rounded-xl p-4">
            <div className="font-semibold text-indigo-200 mb-2">Tier-C candidates (score 60–64) — approve for next run ({status?.needs_you?.tier_c?.length ?? 0})</div>
            {(status?.needs_you?.tier_c || []).length === 0 && <div className="text-slate-500">No Tier-C candidates in current discovery.</div>}
            {(status?.needs_you?.tier_c || []).map((j: any, i: number) => (
              <div key={i} className="flex flex-wrap items-center gap-2 py-1.5 border-b border-white/5">
                <span className="font-medium text-slate-100">{j.title}</span>
                <span className="text-slate-400">{j.company} · score {j.score} · {j.profile_id}</span>
                <a href={j.url} target="_blank" rel="noreferrer" className="ml-auto text-sky-400 hover:underline">Open ↗</a>
                <button disabled={j.approved} onClick={() => callJson('/api/naukri360/tier-c/approve', { profile_id: j.profile_id, url: j.url }, 'tierc', (r) => r?.ok ? 'Approved for next run.' : `Failed: ${r?.error || 'Unknown'}`)} className="px-2.5 py-1 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white font-semibold disabled:opacity-50">
                  {j.approved ? 'Approved ✓' : 'Approve for next run'}
                </button>
              </div>
            ))}
          </div>
        </div>
      )}

      {tab === 'act' && (
        <div className="space-y-4 text-xs">
          <div className="bg-slate-900/70 border border-white/10 rounded-xl p-4 space-y-3">
            <div className="font-semibold text-indigo-200">JD Analyzer — paste a job description, get ATS score, keyword gaps, tailored bullets &amp; outreach draft</div>
            <div className="flex flex-wrap gap-2">
              <input value={jdCompany} onChange={(e) => setJdCompany(e.target.value)} placeholder="Company" className="h-9 px-3 rounded-xl bg-slate-950 border border-white/10 text-white w-44" />
              <input value={jdRole} onChange={(e) => setJdRole(e.target.value)} placeholder="Role" className="h-9 px-3 rounded-xl bg-slate-950 border border-white/10 text-white w-56" />
            </div>
            <textarea rows={10} value={jdText} onChange={(e) => setJdText(e.target.value)} placeholder="Paste the full job description here..." className="w-full bg-slate-950 border border-white/10 rounded-xl p-3 text-slate-200" />
            <button disabled={busyAction === 'jd_analyze' || !jdText.trim()} onClick={runJdAnalyze} className="px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white font-semibold disabled:opacity-50">
              {busyAction === 'jd_analyze' ? 'Analyzing...' : 'Analyze JD'}
            </button>
          </div>

          {jdResult && (
            <div className="space-y-3">
              <div className="bg-slate-900/70 border border-emerald-500/30 rounded-xl p-4 flex flex-wrap gap-4">
                <div><div className="text-slate-400">ATS Score</div><div className="text-xl font-bold text-emerald-400">{jdResult.ats_score ?? '—'}%</div></div>
                {jdResult.recommended_action && <div><div className="text-slate-400">Recommended</div><div className="font-semibold text-slate-100">{jdResult.recommended_action}</div></div>}
                {jdResult.ghost_risk && <div><div className="text-slate-400">Ghost Risk</div><div className="font-semibold text-amber-300">{jdResult.ghost_risk}</div></div>}
                {(jdResult.company || jdResult.role) && <div><div className="text-slate-400">Role</div><div className="font-semibold text-slate-100">{jdResult.role || jdRole} · {jdResult.company || jdCompany}</div></div>}
              </div>
              {Array.isArray(jdResult.ghost_reasons) && jdResult.ghost_reasons.length > 0 && (
                <div className="bg-slate-900/70 border border-white/10 rounded-xl p-4">
                  <div className="font-semibold text-amber-300 mb-1">Ghost-job signals</div>
                  {jdResult.ghost_reasons.map((r: string, i: number) => <div key={i} className="text-slate-300">• {r}</div>)}
                </div>
              )}
              <div className="grid md:grid-cols-2 gap-3">
                <div className="bg-slate-900/70 border border-white/10 rounded-xl p-4">
                  <div className="font-semibold text-emerald-300 mb-1">Matched keywords</div>
                  {(jdResult.matched_keywords || []).map((k: string, i: number) => <span key={i} className="inline-block bg-emerald-500/15 text-emerald-200 rounded px-1.5 py-0.5 mr-1 mb-1">{k}</span>)}
                  {(jdResult.matched_keywords || []).length === 0 && <span className="text-slate-500">—</span>}
                </div>
                <div className="bg-slate-900/70 border border-white/10 rounded-xl p-4">
                  <div className="font-semibold text-rose-300 mb-1">Missing keywords</div>
                  {(jdResult.missing_keywords || []).map((k: string, i: number) => <span key={i} className="inline-block bg-rose-500/15 text-rose-200 rounded px-1.5 py-0.5 mr-1 mb-1">{k}</span>)}
                  {(jdResult.missing_keywords || []).length === 0 && <span className="text-slate-500">—</span>}
                </div>
              </div>
              {Array.isArray(jdResult.tailored_bullets) && jdResult.tailored_bullets.length > 0 && (
                <div className="bg-slate-900/70 border border-white/10 rounded-xl p-4">
                  <div className="font-semibold text-indigo-200 mb-1">Tailored resume bullets</div>
                  {jdResult.tailored_bullets.map((b: string, i: number) => <div key={i} className="text-slate-200">• {b}</div>)}
                </div>
              )}
              {jdResult.direct_body && (
                <div className="bg-slate-900/70 border border-white/10 rounded-xl p-4 space-y-2">
                  <div className="flex items-center justify-between">
                    <div className="font-semibold text-indigo-200">Outreach email draft</div>
                    <button disabled={busyAction === 'jd_draft'} onClick={runJdDraft} className="px-3 py-1.5 rounded-lg bg-teal-600 hover:bg-teal-500 text-white font-semibold disabled:opacity-50">Create Gmail Draft</button>
                  </div>
                  {jdResult.direct_subject && <div className="text-slate-300"><span className="text-slate-500">Subject:</span> {jdResult.direct_subject}</div>}
                  <pre className="whitespace-pre-wrap text-slate-200">{jdResult.direct_body}</pre>
                </div>
              )}
              {jdResult.linkedin_dm && <div className="bg-slate-900/70 border border-white/10 rounded-xl p-4"><div className="font-semibold text-indigo-200 mb-1">LinkedIn DM</div><pre className="whitespace-pre-wrap text-slate-200">{jdResult.linkedin_dm}</pre></div>}
              {jdResult.followup_body && <div className="bg-slate-900/70 border border-white/10 rounded-xl p-4"><div className="font-semibold text-indigo-200 mb-1">Follow-up</div><pre className="whitespace-pre-wrap text-slate-200">{jdResult.followup_subject ? `${jdResult.followup_subject}\n\n` : ''}{jdResult.followup_body}</pre></div>}
            </div>
          )}

          <div className="bg-slate-900/70 border border-white/10 rounded-xl p-4">
            <div className="flex items-center justify-between mb-2">
              <span className="font-semibold">Outreach History ({status?.jobpitch_history?.length ?? 0})</span>
              <button onClick={() => post('/api/jobpitch/clear-history', {})} className="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-xs font-medium">Clear History</button>
            </div>
            {(status?.jobpitch_history || []).length === 0 && <div className="text-slate-500">No analyses yet — paste a JD above.</div>}
            {(status?.jobpitch_history || []).map((item: any, i: number) => (
              <div key={i} className="flex flex-wrap items-center gap-2 py-1.5 border-b border-white/5">
                <span className="font-medium text-slate-200">{item.company || 'Company'}</span>
                <span className="text-slate-400">{item.role || ''}</span>
                {item.ats_score ? <span className="text-emerald-300">{item.ats_score}% ATS</span> : null}
                <select value={item.stage || 'New'} onChange={(e) => post('/api/jobpitch/stage', { index: i, stage: e.target.value })} className="ml-auto bg-slate-950 border border-white/10 rounded-lg px-2 py-1 text-xs">
                  {['New', 'Draft Sent', 'Replied', 'Interview', 'Rejected', 'Archived'].map((s) => <option key={s} value={s}>{s}</option>)}
                </select>
              </div>
            ))}
          </div>
        </div>
      )}

      {tab === 'audit' && report && (
        <div className="space-y-4 text-xs">
          <div className="bg-slate-900/70 border border-indigo-500/30 rounded-xl p-4 flex flex-wrap items-center justify-between gap-3">
            <div>
              <div className="font-semibold text-indigo-200">Automated Live Overhaul &amp; 3-Day Momentum Loop</div>
              <div className="text-slate-400">
                Updates Resume PDF, Headline, Summary, Standardized Key Skills, IT Skills (2026), Standalone Projects (CarePulse, Omniful, CoolAnt), 3.8y Exp &amp; Visibility (CTC untouched). Daily resume refresh at 08:45 AM; momentum check every 3 days.
              </div>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <input
                value={headerNameInput}
                onChange={(e) => setHeaderNameInput(e.target.value)}
                placeholder="Clean Display Name (e.g. Abhishek Anand)"
                title="Confirmed Basic Header Display Name"
                className="h-9 px-3 rounded-xl bg-slate-950 border border-white/10 text-xs text-white w-44"
              />
              <button
                disabled={!!busyAction}
                onClick={runRefreshAudit}
                className="h-9 px-3.5 rounded-xl bg-slate-800 hover:bg-slate-700 border border-white/10 text-white font-medium disabled:opacity-50"
              >
                {busyAction === 'refresh_audit' ? 'Capturing Audit...' : 'Refresh Audit'}
              </button>
              <button
                disabled={!!busyAction}
                onClick={runTelemetry}
                className="h-9 px-3.5 rounded-xl bg-slate-800 hover:bg-slate-700 border border-white/10 text-white font-medium disabled:opacity-50"
              >
                {busyAction === 'telemetry' ? 'Fetching Telemetry...' : 'Refresh Naukri Metrics'}
              </button>
              <button
                disabled={!!busyAction}
                onClick={runRefreshResume}
                className="h-9 px-3.5 rounded-xl bg-slate-800 hover:bg-slate-700 border border-white/10 text-white font-medium disabled:opacity-50"
              >
                {busyAction === 'refresh_resume' ? 'Refreshing PDF...' : 'Refresh Resume Timestamp'}
              </button>
              <button
                disabled={!!busyAction}
                onClick={run3DayCheck}
                className="h-9 px-3.5 rounded-xl bg-amber-600 hover:bg-amber-500 text-white font-semibold disabled:opacity-50"
              >
                {busyAction === '3day' ? 'Checking Momentum...' : 'Run 3-Day Check Now'}
              </button>
              <button
                disabled={!!busyAction}
                onClick={runLiveOverhaul}
                className="h-9 px-4 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white font-semibold disabled:opacity-50"
              >
                {busyAction === 'overhaul' ? 'Applying Overhaul...' : 'Apply Live Overhaul Now'}
              </button>
            </div>
          </div>

          {(telemetry?.overhauls?.length ?? 0) > 0 && (
            <div className="bg-slate-900/70 border border-white/10 rounded-xl p-3.5 space-y-1.5">
              <div className="font-semibold text-slate-200">Recent Overhaul History</div>
              {telemetry!.overhauls.slice().reverse().slice(0, 4).map((ov: any, idx: number) => (
                <div key={idx} className="flex flex-wrap justify-between text-slate-400 border-t border-white/5 pt-1.5">
                  <span>{ov.timestamp} · <strong className="text-slate-200">{ov.variant_name}</strong></span>
                  <span>{(ov.updated_sections || []).join(', ')}</span>
                </div>
              ))}
            </div>
          )}

          <div className="bg-slate-900/70 border border-white/10 rounded-xl overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-950/80 text-slate-400 border-b border-white/10">
                <tr>
                  <th className="p-3">Section</th>
                  <th className="p-3">Status</th>
                  <th className="p-3">Current Captured Info</th>
                  <th className="p-3">Recommended Change</th>
                  <th className="p-3">Confirmation Needed</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-white/5">
                {report.inventory.map((row, idx) => (
                  <tr key={idx} className="hover:bg-white/[0.02] align-top">
                    <td className="p-3 font-semibold text-white whitespace-nowrap">
                      {row.section}
                      <div className="text-[10px] text-slate-400 font-normal mt-0.5">Priority: {row.priority}</div>
                    </td>
                    <td className="p-3 whitespace-nowrap">
                      <span className={`px-2 py-0.5 rounded text-[10px] font-semibold ${row.status === 'Optimized' || row.status === 'Already good' ? 'bg-emerald-500/20 text-emerald-300' : row.status === 'Missing information' ? 'bg-rose-500/20 text-rose-300' : 'bg-amber-500/20 text-amber-300'}`}>
                        {row.status}
                      </span>
                    </td>
                    <td className="p-3 text-slate-400 max-w-xs">{row.current}</td>
                    <td className="p-3 text-slate-200 max-w-sm">{row.recommended}</td>
                    <td className="p-3 text-amber-200/90 max-w-xs">{row.needs_confirmation || 'None'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {tab === 'sim' && report && (
        <div className="space-y-4 text-xs">
          <div className="bg-slate-900/70 border border-white/10 rounded-xl p-4 space-y-3">
            <div>
              <div className="font-semibold text-sm text-white">Internal Recruiter-Search Keyword Simulation</div>
              <div className="text-slate-400">{report.recruiter_simulation.disclaimer}</div>
            </div>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5">
              {report.recruiter_simulation.before.map((b, i) => {
                const a = report.recruiter_simulation.after[i];
                return (
                  <div key={b.query} className="bg-slate-950 border border-white/5 rounded-lg p-2.5 flex items-center justify-between">
                    <span className="font-medium text-slate-200">{b.query}</span>
                    <span>
                      <span className="text-amber-400">{b.coverage_pct}%</span> → <span className="text-emerald-400 font-semibold">{a?.coverage_pct ?? 100}%</span>
                    </span>
                  </div>
                );
              })}
            </div>
          </div>

          <div className="bg-slate-900/70 border border-white/10 rounded-xl overflow-x-auto">
            <div className="px-4 py-3 border-b border-white/10 font-semibold">Research-Backed Optimization Blueprint</div>
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-950/80 text-slate-400 border-b border-white/10">
                <tr>
                  <th className="p-3">Area</th>
                  <th className="p-3">Guidance</th>
                  <th className="p-3">Implementation</th>
                  <th className="p-3">Evidence</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-white/5">
                {report.research_blueprint.map((r, i) => (
                  <tr key={i} className="align-top">
                    <td className="p-3 font-semibold text-white whitespace-nowrap">{r.area}</td>
                    <td className="p-3 text-slate-400">{r.guidance}</td>
                    <td className="p-3 text-slate-200">{r.implementation}</td>
                    <td className="p-3 text-sky-300">{r.evidence}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {tab === 'discovery' && (
        <div className="space-y-4 text-xs">
          <div className="bg-slate-900/70 border border-white/10 rounded-xl p-4 flex flex-wrap items-center justify-between gap-3">
            <div>
              <div className="font-semibold text-sm">Job Discovery &amp; Match-Guarded Auto-Apply</div>
              <div className="text-slate-400">
                Funnel: Discovered {discovery.funnel?.discovered ?? 0} → Unique {discovery.funnel?.unique ?? 0} → Eligible (65+) {discovery.funnel?.eligible ?? 0} → Manual Review {discovery.funnel?.manual_review ?? 0} → Rejected {discovery.funnel?.rejected ?? 0}
              </div>
              {discovery.funnel?.score_histogram && (
                <div className="text-slate-500 mt-0.5">
                  Score bands: 85+ {discovery.funnel.score_histogram['85_plus'] ?? 0} · 70–84 {discovery.funnel.score_histogram['70_84'] ?? 0} · 65–69 {discovery.funnel.score_histogram['65_69'] ?? 0} · 60–64 {discovery.funnel.score_histogram['60_64'] ?? 0} · &lt;60 {discovery.funnel.score_histogram['below_60'] ?? 0}
                </div>
              )}
            </div>
            <div className="flex gap-2">
              <button
                disabled={!!busyAction}
                onClick={runDiscovery}
                className="h-9 px-4 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white font-semibold disabled:opacity-50"
              >
                {busyAction === 'discover' ? 'Discovering Jobs...' : 'Discover & Score Jobs'}
              </button>
              <button
                disabled={!!busyAction}
                onClick={runAutoApply}
                className="h-9 px-4 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white font-semibold disabled:opacity-50"
              >
                {busyAction === 'apply' ? 'Auto-Applying...' : 'Run Auto-Apply (this account)'}
              </button>
              <button
                disabled={!!busyAction}
                onClick={runAutoApplyAll}
                className="h-9 px-4 rounded-xl bg-sky-600 hover:bg-sky-500 text-white font-semibold disabled:opacity-50"
              >
                {busyAction === 'apply_all' ? 'Starting...' : 'Run All Accounts'}
              </button>
            </div>
          </div>

          {(() => {
            const pRes = status?.naukri360_resumes_by_profile?.[selectedPid];
            const dated = pRes?.dated || [];
            const tailored = pRes?.tailored || [];
            return (
              <div className="bg-slate-900/70 border border-white/10 rounded-xl p-4 space-y-2.5">
                <div className="flex items-center justify-between">
                  <div className="font-semibold text-sm text-white">Generated &amp; Updated Resumes ({selectedPid})</div>
                  <button
                    disabled={!!busyAction}
                    onClick={runTelemetryAll}
                    className="px-3 py-1 rounded-lg bg-slate-800 hover:bg-slate-700 border border-white/10 text-slate-200 font-medium"
                  >
                    {busyAction === 'telemetry_all' ? 'Refreshing All...' : 'Refresh All Profiles Telemetry'}
                  </button>
                </div>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                  <div>
                    <div className="text-slate-400 mb-1">Daily Dated Resumes (Uploaded to Naukri)</div>
                    {dated.length === 0 && <div className="text-slate-500">No dated resume generated yet — click Refresh Resume Timestamp.</div>}
                    {dated.map((f) => (
                      <div key={f.rel_path} className="flex items-center justify-between bg-slate-950 border border-white/5 rounded-lg px-2.5 py-1.5 mb-1">
                        <span className="truncate text-slate-200">{f.filename} <span className="text-slate-500">({f.size_kb} KB)</span></span>
                        <div className="flex items-center gap-2 ml-2 shrink-0">
                          <a href={`/api/naukri360/resumes/download?rel=${encodeURIComponent(f.rel_path)}`} target="_blank" rel="noreferrer" className="text-sky-400 hover:underline">Download ↗</a>
                          <button onClick={() => callJson('/api/naukri360/resumes/delete', { rel_path: f.rel_path }, 'del_res')} title="Delete resume" className="text-slate-500 hover:text-rose-400">✕</button>
                        </div>
                      </div>
                    ))}
                  </div>
                  <div>
                    <div className="text-slate-400 mb-1">JD-Tailored Resumes (From Scraped Jobs)</div>
                    {tailored.length === 0 && <div className="text-slate-500">Click Tailor PDF on any discovered job below to generate.</div>}
                    {tailored.map((f) => (
                      <div key={f.rel_path} className="flex items-center justify-between bg-slate-950 border border-white/5 rounded-lg px-2.5 py-1.5 mb-1">
                        <span className="truncate text-slate-200">{f.filename} <span className="text-slate-500">({f.size_kb} KB)</span></span>
                        <div className="flex items-center gap-2 ml-2 shrink-0">
                          <a href={`/api/naukri360/resumes/download?rel=${encodeURIComponent(f.rel_path)}`} target="_blank" rel="noreferrer" className="text-purple-400 hover:underline">Download ↗</a>
                          <button onClick={() => callJson('/api/naukri360/resumes/delete', { rel_path: f.rel_path }, 'del_res')} title="Delete resume" className="text-slate-500 hover:text-rose-400">✕</button>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            );
          })()}

          <div className="bg-slate-900/70 border border-white/10 rounded-xl p-4 space-y-2.5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="font-semibold text-sm text-white">
                Applications Sheet — {profiles.find((p) => p.id === selectedPid)?.name || selectedPid} ({(telemetry?.recent_apps || []).length})
              </div>
              <div className="flex gap-1 text-[11px]">
                {(['all', 'applied', 'external_apply', 'manual_review'] as const).map((st) => (
                  <button
                    key={st}
                    onClick={() => setAppFilter(st)}
                    className={`px-2.5 py-1 rounded-lg capitalize ${appFilter === st ? 'bg-indigo-600 text-white' : 'bg-slate-800 text-slate-400 hover:text-white'}`}
                  >
                    {st.replace('_', ' ')}
                  </button>
                ))}
              </div>
            </div>
            {(telemetry?.recent_apps || []).filter((a: any) => appFilter === 'all' || a.status === appFilter).length === 0 ? (
              <div className="text-slate-500 py-3">No records in this filter for profile &quot;{selectedPid}&quot;.</div>
            ) : (
              <div className="overflow-x-auto max-h-72 overflow-y-auto">
                <table className="w-full text-left text-xs">
                  <thead className="text-slate-400 border-b border-white/10">
                    <tr>
                      <th className="py-1.5 pr-3">Date</th>
                      <th className="py-1.5 pr-3">Company — Role</th>
                      <th className="py-1.5 pr-3">Score</th>
                      <th className="py-1.5 pr-3">Status</th>
                      <th className="py-1.5 text-right"></th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-white/5">
                    {(telemetry?.recent_apps || [])
                      .filter((a: any) => appFilter === 'all' || a.status === appFilter)
                      .map((a: any, idx: number) => (
                        <tr key={idx}>
                          <td className="py-2 pr-3 text-slate-400 whitespace-nowrap">{a.date}</td>
                          <td className="py-2 pr-3">
                            <a href={a.url} target="_blank" rel="noreferrer" className="text-sky-300 hover:underline font-medium">
                              {a.company} — {a.title} ↗
                            </a>
                          </td>
                          <td className="py-2 pr-3 text-emerald-300 font-semibold">{a.score}/100</td>
                          <td className="py-2 pr-3">
                            <span className={`px-2 py-0.5 rounded text-[10px] font-semibold ${a.status === 'applied' ? 'bg-emerald-500/20 text-emerald-300' : a.status === 'external_apply' ? 'bg-amber-500/20 text-amber-300' : 'bg-slate-800 text-slate-300'}`}>
                              {a.status}
                            </span>
                          </td>
                          <td className="py-2 text-right">
                            <DeleteBtn onClick={() => callJson('/api/naukri360/apps/delete', { profile_id: selectedPid, url: a.url }, 'del_app')} title="Delete record" />
                          </td>
                        </tr>
                      ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>

          <div className="space-y-2">
            {(discovery.jobs || []).map((j: any, i: number) => (
              <div key={i} className="bg-slate-900/70 border border-white/10 rounded-xl p-3 flex flex-wrap items-center justify-between gap-3">
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-semibold text-white">{j.company} — {j.title}</span>
                    <span className={`px-2 py-0.5 rounded text-[10px] font-semibold ${j.score >= 80 ? 'bg-emerald-500/20 text-emerald-300' : j.score >= 70 ? 'bg-sky-500/20 text-sky-300' : 'bg-amber-500/20 text-amber-300'}`}>
                      {j.score}/100 · {j.tier}
                    </span>
                    <span className="px-2 py-0.5 rounded bg-slate-800 text-slate-300 text-[10px]">{j.source}</span>
                  </div>
                  <div className="text-slate-400 mt-0.5">Matched: {(j.matched_skills || []).join(', ') || 'Role match'}</div>
                </div>
                <div className="flex gap-2">
                  <button onClick={() => tailorJobPdf(j)} className="px-3 py-1 rounded-lg bg-purple-600/80 hover:bg-purple-600 text-white font-medium">
                    Tailor PDF
                  </button>
                  <a href={j.url} target="_blank" rel="noreferrer" className="px-3 py-1 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white font-semibold">
                    Apply ↗
                  </a>
                  <button
                    onClick={() => callJson('/api/naukri360/discover/remove', { profile_id: selectedPid, url: j.url }, 'del_disc')}
                    title="Delete job"
                    className="px-2 py-1 rounded-lg text-slate-500 hover:text-rose-400 hover:bg-rose-500/10"
                  >
                    ✕
                  </button>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {tab === 'profiles' && (
        <div className="space-y-4 text-xs">
          <form onSubmit={addProfile} className="bg-slate-900/70 border border-white/10 rounded-xl p-4 space-y-3">
            <div className="font-semibold text-sm text-white">Add New Isolated Naukri Candidate Profile</div>
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5">
              <input required value={newName} onChange={(e) => setNewName(e.target.value)} placeholder="Candidate / Profile Name *" className="bg-slate-950 border border-white/10 rounded-lg p-2" />
              <input value={newRoles} onChange={(e) => setNewRoles(e.target.value)} placeholder="Target Roles (comma-separated)" className="bg-slate-950 border border-white/10 rounded-lg p-2 sm:col-span-2" />
              <input value={newSkills} onChange={(e) => setNewSkills(e.target.value)} placeholder="Core Skills (comma-separated)" className="bg-slate-950 border border-white/10 rounded-lg p-2 sm:col-span-2" />
              <input value={newLocations} onChange={(e) => setNewLocations(e.target.value)} placeholder="Preferred Locations" className="bg-slate-950 border border-white/10 rounded-lg p-2" />
              <div className="flex items-center gap-2 bg-slate-950 border border-white/10 rounded-lg px-2">
                <span className="text-slate-400 whitespace-nowrap">Exp (yrs):</span>
                <input type="number" step="0.1" value={newExp} onChange={(e) => setNewExp(Number(e.target.value))} className="bg-transparent p-1.5 w-full outline-none" />
              </div>
              <input value={newNotice} onChange={(e) => setNewNotice(e.target.value)} placeholder="Notice Period (e.g. 15 days)" className="bg-slate-950 border border-white/10 rounded-lg p-2" />
              <div className="flex gap-2">
                <input type="number" value={newTarget} onChange={(e) => setNewTarget(Number(e.target.value))} title="Daily Target" className="bg-slate-950 border border-white/10 rounded-lg p-2 w-20" />
                <input type="number" value={newThreshold} onChange={(e) => setNewThreshold(Number(e.target.value))} title="Min Match Score" className="bg-slate-950 border border-white/10 rounded-lg p-2 w-20" />
                <select value={newMode} onChange={(e) => setNewMode(e.target.value)} className="bg-slate-950 border border-white/10 rounded-lg p-2 flex-1">
                  <option value="discovery_only">Discovery Only</option>
                  <option value="assisted">Assisted Apply</option>
                  <option value="authorized_auto">Auto-Apply</option>
                </select>
              </div>
            </div>
            <button type="submit" disabled={!!busyAction} className="h-9 px-5 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white font-semibold disabled:opacity-50">
              + Create Isolated Profile
            </button>
          </form>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            {profiles.map((p) => {
              const pTel = status?.naukri360_telemetry?.[p.id];
              return (
                <div key={p.id} className="bg-slate-900/70 border border-white/10 rounded-xl p-4 space-y-3">
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <div className="flex items-center gap-2">
                        <span className="font-semibold text-sm text-white">{p.name}</span>
                        <span className={`px-2 py-0.5 rounded text-[10px] font-semibold ${p.connected ? 'bg-emerald-500/20 text-emerald-300' : 'bg-amber-500/20 text-amber-300'}`}>
                          {p.connected ? 'Naukri Connected' : 'Login Required'}
                        </span>
                      </div>
                      <div className="text-slate-400 mt-0.5">
                        Session: <code>sessions/{p.session_name}</code> · Exp: {p.experience_years ?? 3.8}y · Threshold: {p.match_threshold}+
                      </div>
                      <div className="text-slate-400">
                        Resume: <span className="text-slate-200">{p.resume_filename || p.resume_path || 'Default base PDF'}</span>
                      </div>
                      {pTel?.latest && (
                        <div className="text-sky-300 mt-0.5">
                          Search Appearances: {pTel.latest.search_appearances} · Recruiter Actions: {pTel.latest.recruiter_actions} · 7d Match: {pTel.latest.apply_match_7d_pct}%
                        </div>
                      )}
                    </div>
                    <div className="flex items-center gap-2">
                      <button
                        onClick={() => updateProfileCfg(p.id, { active: !p.active })}
                        className={`px-2.5 py-1 rounded-lg font-semibold ${p.active ? 'bg-emerald-500/20 text-emerald-300' : 'bg-slate-800 text-slate-400'}`}
                      >
                        {p.active ? 'Active' : 'Paused'}
                      </button>
                      {p.id !== 'default' && (
                        <button onClick={() => deleteProfile(p.id)} className="text-slate-500 hover:text-rose-400">✕</button>
                      )}
                    </div>
                  </div>

                  <div className="grid grid-cols-3 gap-2">
                    <select
                      value={p.apply_mode}
                      onChange={(e) => updateProfileCfg(p.id, { apply_mode: e.target.value })}
                      className="bg-slate-950 border border-white/10 rounded-lg p-2"
                    >
                      <option value="discovery_only">Discovery Only</option>
                      <option value="assisted">Assisted Apply</option>
                      <option value="authorized_auto">Auto-Apply</option>
                    </select>
                    <input
                      type="number"
                      value={p.daily_target}
                      onChange={(e) => updateProfileCfg(p.id, { daily_target: Number(e.target.value) })}
                      title="Daily Target"
                      className="bg-slate-950 border border-white/10 rounded-lg p-2"
                    />
                    <input
                      type="number"
                      step="0.1"
                      value={p.experience_years ?? 3.8}
                      onChange={(e) => updateProfileCfg(p.id, { experience_years: Number(e.target.value) })}
                      title="Experience Years"
                      className="bg-slate-950 border border-white/10 rounded-lg p-2"
                    />
                  </div>

                  <div className="flex flex-wrap gap-2 pt-1">
                    <button
                      disabled={!!busyAction}
                      onClick={() => connectNaukriSession(p.id)}
                      className="px-3 py-1.5 rounded-lg bg-sky-600 hover:bg-sky-500 text-white font-semibold disabled:opacity-50"
                    >
                      {busyAction === `conn_${p.id}` ? 'Waiting for Login...' : 'Connect Naukri Login'}
                    </button>
                    <label className="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 border border-white/10 text-slate-200 font-medium cursor-pointer">
                      Upload Resume PDF
                      <input
                        type="file"
                        accept=".pdf"
                        className="hidden"
                        onChange={(e) => handleResumeUpload(p.id, e.target.files?.[0])}
                      />
                    </label>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
};
