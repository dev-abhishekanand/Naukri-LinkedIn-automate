import React, { useState } from 'react';
import { StatusData } from '../types';

interface Naukri360PageProps {
  status: StatusData | null;
  onRefresh: () => void;
  post: (url: string, body?: any) => void;
}

export const Naukri360Page: React.FC<Naukri360PageProps> = ({ status, onRefresh, post }) => {
  const [tab, setTab] = useState<'audit' | 'sim' | 'discovery' | 'profiles'>('audit');
  const [selectedPid, setSelectedPid] = useState('default');
  const [discovering, setDiscovering] = useState(false);
  const [tailorMsg, setTailorMsg] = useState('');
  const [newName, setNewName] = useState('');
  const [newRoles, setNewRoles] = useState('React Developer, Frontend Engineer');
  const [newTarget, setNewTarget] = useState(30);

  const report = status?.naukri360_report;
  const profiles = status?.naukri360_profiles || [];
  const discovery = status?.naukri360_discovery || { funnel: {}, jobs: [] };

  const runDiscovery = async () => {
    setDiscovering(true);
    try {
      await fetch('/api/naukri360/discover', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ profile_id: selectedPid }),
      });
      onRefresh();
    } finally {
      setDiscovering(false);
    }
  };

  const tailorJobPdf = async (job: any) => {
    setTailorMsg('');
    const res = await fetch('/api/naukri360/tailor-resume', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        profile_id: selectedPid,
        job_title: job.title,
        company: job.company,
        jd_text: job.snippet || '',
      }),
    }).then((r) => r.json());
    if (res.ok) {
      setTailorMsg(`Generated truthful PDF: ${res.filename} (prioritized: ${(res.prioritized_skills || []).join(', ') || 'core stack'})`);
      setTimeout(() => setTailorMsg(''), 5000);
    }
  };

  const addProfile = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newName.trim()) return;
    await fetch('/api/naukri360/profiles/add', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        name: newName,
        target_roles: newRoles.split(',').map((s) => s.trim()).filter(Boolean),
        daily_target: newTarget,
      }),
    });
    setNewName('');
    onRefresh();
  };

  const updateProfileCfg = async (id: string, patch: any) => {
    await fetch('/api/naukri360/profiles/update', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ id, ...patch }),
    });
    onRefresh();
  };

  const deleteProfile = async (id: string) => {
    await fetch('/api/naukri360/profiles/delete', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ id }),
    });
    onRefresh();
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold tracking-tight">Naukri 360 — Complete Overhaul &amp; Discovery</h1>
          <p className="text-xs text-slate-400 mt-0.5">
            Evidence-based 13-section audit, Recruiter Resdex simulation, truthful JD resume tailoring &amp; multi-profile 30/day pipeline.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <select
            value={selectedPid}
            onChange={(e) => setSelectedPid(e.target.value)}
            className="h-9 bg-slate-900 border border-white/10 rounded-xl px-3 text-xs"
          >
            {profiles.map((p) => (
              <option key={p.id} value={p.id}>{p.name}</option>
            ))}
          </select>
          <div className="flex gap-1 bg-slate-900 p-1 rounded-xl border border-white/10 text-xs">
            {[
              { id: 'audit', label: 'Profile Audit (13)' },
              { id: 'sim', label: 'Resdex Simulation & Research' },
              { id: 'discovery', label: '30/Day Discovery' },
              { id: 'profiles', label: `Profiles (${profiles.length})` },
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

      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 text-xs">
        <div className="bg-slate-900/70 border border-white/10 rounded-xl p-3.5">
          <div className="text-slate-400">Profile Score (Before → Target)</div>
          <div className="text-xl font-bold mt-0.5">
            <span className="text-amber-400">{report?.score_before ?? 0}</span> → <span className="text-emerald-400">{report?.score_after ?? 0}/100</span>
          </div>
        </div>
        <div className="bg-slate-900/70 border border-white/10 rounded-xl p-3.5">
          <div className="text-slate-400">Keyword Coverage (Sim)</div>
          <div className="text-xl font-bold text-sky-400 mt-0.5">
            {report?.recruiter_simulation?.avg_before_pct ?? 0}% → {report?.recruiter_simulation?.avg_after_pct ?? 0}%
          </div>
        </div>
        <div className="bg-slate-900/70 border border-white/10 rounded-xl p-3.5">
          <div className="text-slate-400">Recommended Jobs Found</div>
          <div className="text-xl font-bold text-indigo-300 mt-0.5">{report?.recommended_jobs_available ?? 0}</div>
        </div>
        <div className="bg-slate-900/70 border border-white/10 rounded-xl p-3.5">
          <div className="text-slate-400">Active Profiles</div>
          <div className="text-xl font-bold text-emerald-300 mt-0.5">{profiles.filter((p) => p.active).length} / {profiles.length}</div>
        </div>
      </div>

      {tab === 'audit' && report && (
        <div className="space-y-4 text-xs">
          <div className="bg-slate-900/70 border border-indigo-500/30 rounded-xl p-4 flex flex-wrap items-center justify-between gap-3">
            <div>
              <div className="font-semibold text-indigo-200">Complete Account Inventory &amp; Before/After Approval</div>
              <div className="text-slate-400">{report.score_disclaimer}</div>
            </div>
            <button
              onClick={() => post('/api/naukri/refresh')}
              className="h-9 px-4 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white font-semibold"
            >
              Sync Safe Sections (Headline / Summary / Key Skills)
            </button>
          </div>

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
              <div className="font-semibold text-sm">30/Day Job Discovery (Recommended Jobs + Date-Sorted Search)</div>
              <div className="text-slate-400">
                Funnel: Discovered {discovery.funnel?.discovered ?? 0} → Unique {discovery.funnel?.unique ?? 0} → Eligible (70+) {discovery.funnel?.eligible ?? 0} → Manual Review {discovery.funnel?.manual_review ?? 0} → Rejected {discovery.funnel?.rejected ?? 0}
              </div>
            </div>
            <button
              disabled={discovering}
              onClick={runDiscovery}
              className="h-9 px-4 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white font-semibold disabled:opacity-50"
            >
              {discovering ? 'Discovering Jobs...' : 'Discover & Score Jobs Now'}
            </button>
          </div>
          {tailorMsg && <div className="bg-emerald-500/15 border border-emerald-500/30 text-emerald-300 rounded-xl px-4 py-2">{tailorMsg}</div>}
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
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {tab === 'profiles' && (
        <div className="space-y-4 text-xs">
          <form onSubmit={addProfile} className="bg-slate-900/70 border border-white/10 rounded-xl p-4 grid grid-cols-1 sm:grid-cols-4 gap-2.5">
            <input required value={newName} onChange={(e) => setNewName(e.target.value)} placeholder="Profile Name *" className="bg-slate-950 border border-white/10 rounded-lg p-2" />
            <input value={newRoles} onChange={(e) => setNewRoles(e.target.value)} placeholder="Target Roles (comma-separated)" className="bg-slate-950 border border-white/10 rounded-lg p-2 sm:col-span-2" />
            <div className="flex gap-2">
              <input type="number" value={newTarget} onChange={(e) => setNewTarget(Number(e.target.value))} className="bg-slate-950 border border-white/10 rounded-lg p-2 w-20" />
              <button type="submit" className="flex-1 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white font-semibold">+ Add Profile</button>
            </div>
          </form>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            {profiles.map((p) => (
              <div key={p.id} className="bg-slate-900/70 border border-white/10 rounded-xl p-4 space-y-2.5">
                <div className="flex items-center justify-between">
                  <div>
                    <div className="font-semibold text-sm text-white">{p.name}</div>
                    <div className="text-slate-400">Session: <code>sessions/{p.session_name}</code> · Threshold: {p.match_threshold}+</div>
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
                <div className="grid grid-cols-2 gap-2">
                  <select
                    value={p.apply_mode}
                    onChange={(e) => updateProfileCfg(p.id, { apply_mode: e.target.value })}
                    className="bg-slate-950 border border-white/10 rounded-lg p-2"
                  >
                    <option value="discovery_only">Discovery Only</option>
                    <option value="assisted">Assisted Apply</option>
                    <option value="authorized_auto">Authorized Auto-Apply</option>
                  </select>
                  <input
                    type="number"
                    value={p.daily_target}
                    onChange={(e) => updateProfileCfg(p.id, { daily_target: Number(e.target.value) })}
                    className="bg-slate-950 border border-white/10 rounded-lg p-2"
                  />
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
};
