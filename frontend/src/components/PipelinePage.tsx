import React, { useState } from 'react';
import { AtsRadarJob, AtsWatchItem, ContactItem, CrmJobItem, CrmStage } from '../types';

interface PipelinePageProps {
  crmJobs: CrmJobItem[];
  atsWatchlist: AtsWatchItem[];
  atsJobs: AtsRadarJob[];
  contacts: ContactItem[];
  onRefresh: () => void;
  onOpenPitch: (company: string, role: string, contextText: string) => void;
  copyText: (label: string, text: string) => void;
}

const STAGES: CrmStage[] = ['Applied', 'Cold Outreach', 'Replied', 'Assessment', 'Interviewing', 'Offer', 'Rejected'];

const STAGE_STYLE: Record<CrmStage, string> = {
  Applied: 'bg-slate-800 text-slate-200 border-white/10',
  'Cold Outreach': 'bg-indigo-500/15 text-indigo-300 border-indigo-500/30',
  Replied: 'bg-sky-500/15 text-sky-300 border-sky-500/30',
  Assessment: 'bg-amber-500/15 text-amber-300 border-amber-500/30',
  Interviewing: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30',
  Offer: 'bg-teal-500/20 text-teal-200 border-teal-400/40',
  Rejected: 'bg-rose-500/15 text-rose-300 border-rose-500/30',
};

export const PipelinePage: React.FC<PipelinePageProps> = ({
  crmJobs,
  atsWatchlist,
  atsJobs,
  contacts,
  onRefresh,
  onOpenPitch,
  copyText,
}) => {
  const [view, setView] = useState<'kanban' | 'table' | 'followup' | 'radar' | 'network'>('kanban');
  const [portalFilter, setPortalFilter] = useState('All');
  const [search, setSearch] = useState('');
  const [fuMsg, setFuMsg] = useState('');
  const [radarLoading, setRadarLoading] = useState(false);
  const [radarMsg, setRadarMsg] = useState('');
  const [boardForm, setBoardForm] = useState({ name: '', ats_type: 'greenhouse', slug: '' });
  const [contactForm, setContactForm] = useState({ name: '', company: '', role: '', linkedin_url: '', email: '' });
  const [addOpen, setAddOpen] = useState(false);
  const [form, setForm] = useState({
    company: '',
    title: '',
    portal: 'Direct',
    url: '',
    recruiter_email: '',
    stage: 'Applied' as CrmStage,
    notes: '',
  });

  const updateStage = async (key: string, stage: CrmStage) => {
    await fetch('/api/crm/update', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ key, stage }),
    });
    onRefresh();
  };

  const triggerFollowup = async (job: CrmJobItem) => {
    setFuMsg('');
    const res = await fetch('/api/crm/followup', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        key: job.key,
        company: job.company,
        role: job.title,
        to_email: job.recruiter_email,
        mode: job.recruiter_email ? 'gmail_draft' : 'copy',
      }),
    }).then((r) => r.json());
    if (res.ok) {
      if (!job.recruiter_email && res.body) {
        copyText('Follow-up', `Subject: ${res.subject}\n\n${res.body}`);
        setFuMsg(`Follow-up copied to clipboard & logged for ${job.company}`);
      } else {
        setFuMsg(res.message || `Follow-up logged for ${job.company}`);
      }
      onRefresh();
      setTimeout(() => setFuMsg(''), 4000);
    }
  };

  const addExternal = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!form.company.trim()) return;
    await fetch('/api/crm/add', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(form),
    });
    setForm({ company: '', title: '', portal: 'Direct', url: '', recruiter_email: '', stage: 'Applied', notes: '' });
    setAddOpen(false);
    onRefresh();
  };

  const scanAtsBoards = async () => {
    setRadarLoading(true);
    setRadarMsg('');
    try {
      const res = await fetch('/api/ats/scan', { method: 'POST' }).then((r) => r.json());
      setRadarMsg(`Scanned ${res.scanned_boards} boards — found ${res.matched_count} matching roles.`);
      onRefresh();
    } finally {
      setRadarLoading(false);
    }
  };

  const addAtsBoard = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!boardForm.slug.trim()) return;
    await fetch('/api/ats/watchlist/add', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(boardForm),
    });
    setBoardForm({ name: '', ats_type: 'greenhouse', slug: '' });
    onRefresh();
  };

  const removeAtsBoard = async (id: string) => {
    await fetch('/api/ats/watchlist/delete', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ id }),
    });
    onRefresh();
  };

  const addContact = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!contactForm.name.trim() || !contactForm.company.trim()) return;
    await fetch('/api/contacts/add', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(contactForm),
    });
    setContactForm({ name: '', company: '', role: '', linkedin_url: '', email: '' });
    onRefresh();
  };

  const deleteContact = async (id: string) => {
    await fetch('/api/contacts/delete', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ id }),
    });
    onRefresh();
  };

  const filtered = crmJobs.filter((j) => {
    if (portalFilter !== 'All' && j.portal !== portalFilter) return false;
    if (view === 'followup' && !j.needs_followup) return false;
    if (search.trim()) {
      const q = search.toLowerCase();
      return j.company.toLowerCase().includes(q) || j.title.toLowerCase().includes(q);
    }
    return true;
  });

  const staleCount = crmJobs.filter((j) => j.needs_followup).length;
  const interviewingCount = crmJobs.filter((j) => j.stage === 'Interviewing' || j.stage === 'Assessment').length;

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold">Unified Pipeline CRM & Follow-Ups</h1>
          <p className="text-xs text-slate-400">
            All applications across Naukri, LinkedIn, Instahyre, Hirist & JobPitch AI — auto-synced with Gmail replies.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <div className="flex gap-1 bg-slate-900 p-1 rounded-xl border border-white/10 text-xs">
            <button onClick={() => setView('kanban')} className={`px-3 py-1.5 rounded-lg font-medium ${view === 'kanban' ? 'bg-indigo-600 text-white' : 'text-slate-400'}`}>Kanban</button>
            <button onClick={() => setView('table')} className={`px-3 py-1.5 rounded-lg font-medium ${view === 'table' ? 'bg-indigo-600 text-white' : 'text-slate-400'}`}>Master Table</button>
            <button onClick={() => setView('followup')} className={`px-3 py-1.5 rounded-lg font-medium ${view === 'followup' ? 'bg-amber-500 text-slate-950' : 'text-slate-400'}`}>
              Follow-Ups Due ({staleCount})
            </button>
            <button onClick={() => setView('radar')} className={`px-3 py-1.5 rounded-lg font-medium ${view === 'radar' ? 'bg-emerald-600 text-white' : 'text-slate-400'}`}>
              ATS Radar ({atsJobs.length})
            </button>
            <button onClick={() => setView('network')} className={`px-3 py-1.5 rounded-lg font-medium ${view === 'network' ? 'bg-purple-600 text-white' : 'text-slate-400'}`}>
              Referrals ({contacts.length})
            </button>
          </div>
          <button
            onClick={() => setAddOpen(true)}
            className="px-3 py-1.5 rounded-xl bg-slate-800 hover:bg-slate-700 border border-white/10 text-xs font-medium"
          >
            + Add External
          </button>
        </div>
      </div>

      {fuMsg && <div className="bg-emerald-500/15 border border-emerald-500/30 text-emerald-300 rounded-xl px-4 py-2 text-xs">{fuMsg}</div>}

      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 text-xs">
        <div className="bg-slate-900/70 border border-white/10 rounded-xl p-3">
          <div className="text-slate-400">Total Pipeline</div>
          <div className="text-xl font-bold mt-0.5">{crmJobs.length}</div>
        </div>
        <div className="bg-slate-900/70 border border-white/10 rounded-xl p-3">
          <div className="text-slate-400">Active Interviews / Tests</div>
          <div className="text-xl font-bold text-emerald-400 mt-0.5">{interviewingCount}</div>
        </div>
        <div className="bg-slate-900/70 border border-white/10 rounded-xl p-3">
          <div className="text-slate-400">Follow-Ups Due (7+ Days)</div>
          <div className="text-xl font-bold text-amber-400 mt-0.5">{staleCount}</div>
        </div>
        <div className="bg-slate-900/70 border border-white/10 rounded-xl p-3">
          <div className="text-slate-400">Offers</div>
          <div className="text-xl font-bold text-teal-300 mt-0.5">{crmJobs.filter((j) => j.stage === 'Offer').length}</div>
        </div>
      </div>

      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap gap-1.5 text-xs">
          {['All', 'Naukri', 'LinkedIn', 'Instahyre', 'Hirist', 'JobPitch', 'Direct'].map((p) => (
            <button
              key={p}
              onClick={() => setPortalFilter(p)}
              className={`px-2.5 py-1 rounded-lg border ${
                portalFilter === p ? 'bg-indigo-600 border-indigo-500 text-white' : 'bg-slate-900 border-white/10 text-slate-400'
              }`}
            >
              {p}
            </button>
          ))}
        </div>
        <input
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Search company or role..."
          className="bg-slate-900 border border-white/10 rounded-xl px-3 py-1.5 text-xs w-60"
        />
      </div>

      {view === 'network' && (
        <div className="space-y-4 text-xs">
          <form onSubmit={addContact} className="bg-slate-900/70 border border-white/10 rounded-xl p-4 grid grid-cols-2 sm:grid-cols-6 gap-2">
            <input required placeholder="Name *" value={contactForm.name} onChange={(e) => setContactForm({ ...contactForm, name: e.target.value })} className="bg-slate-950 border border-white/10 rounded-lg p-2" />
            <input required placeholder="Company *" value={contactForm.company} onChange={(e) => setContactForm({ ...contactForm, company: e.target.value })} className="bg-slate-950 border border-white/10 rounded-lg p-2" />
            <input placeholder="Role (e.g. SDE-2)" value={contactForm.role} onChange={(e) => setContactForm({ ...contactForm, role: e.target.value })} className="bg-slate-950 border border-white/10 rounded-lg p-2" />
            <input placeholder="LinkedIn URL" value={contactForm.linkedin_url} onChange={(e) => setContactForm({ ...contactForm, linkedin_url: e.target.value })} className="bg-slate-950 border border-white/10 rounded-lg p-2" />
            <input placeholder="Email" value={contactForm.email} onChange={(e) => setContactForm({ ...contactForm, email: e.target.value })} className="bg-slate-950 border border-white/10 rounded-lg p-2" />
            <button type="submit" className="px-3 py-2 rounded-lg bg-purple-600 hover:bg-purple-500 text-white font-semibold">+ Add Contact</button>
          </form>
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
            {contacts.map((c) => (
              <div key={c.id} className="bg-slate-900/70 border border-white/10 rounded-xl p-3 flex items-start justify-between gap-2">
                <div className="space-y-1">
                  <div className="font-semibold text-white">{c.name} <span className="text-purple-300">@ {c.company}</span></div>
                  <div className="text-slate-400">{c.role || 'Team Member'} {c.email ? `· ${c.email}` : ''}</div>
                  {c.linkedin_url && <a href={c.linkedin_url} target="_blank" rel="noreferrer" className="text-sky-400 hover:underline inline-block">LinkedIn ↗</a>}
                </div>
                <button onClick={() => deleteContact(c.id)} className="text-slate-500 hover:text-rose-400">✕</button>
              </div>
            ))}
            {contacts.length === 0 && (
              <div className="col-span-full bg-slate-900/50 border border-white/10 rounded-xl p-6 text-center text-slate-400">
                Add past colleagues, alumni, or recruiters here — matching companies in your Pipeline CRM will automatically highlight your referral contact!
              </div>
            )}
          </div>
        </div>
      )}

      {view === 'radar' && (
        <div className="space-y-4 text-xs">
          <div className="bg-slate-900/70 border border-white/10 rounded-xl p-4 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <div className="text-sm font-semibold">Direct Company Career-Page Radar (Greenhouse / Lever / Ashby)</div>
                <div className="text-slate-400">Bypass crowded job boards by pulling matching roles straight from company ATS APIs.</div>
              </div>
              <button
                disabled={radarLoading}
                onClick={scanAtsBoards}
                className="px-4 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white font-semibold disabled:opacity-50"
              >
                {radarLoading ? 'Scanning Boards...' : 'Scan Career Boards Now'}
              </button>
            </div>
            {radarMsg && <div className="text-emerald-300">{radarMsg}</div>}
            <form onSubmit={addAtsBoard} className="flex flex-wrap gap-2">
              <input placeholder="Company Name" value={boardForm.name} onChange={(e) => setBoardForm({ ...boardForm, name: e.target.value })} className="bg-slate-950 border border-white/10 rounded-lg px-2.5 py-1.5" />
              <select value={boardForm.ats_type} onChange={(e) => setBoardForm({ ...boardForm, ats_type: e.target.value })} className="bg-slate-950 border border-white/10 rounded-lg px-2.5 py-1.5">
                <option value="greenhouse">Greenhouse</option>
                <option value="lever">Lever</option>
                <option value="ashby">Ashby</option>
              </select>
              <input required placeholder="Board slug (e.g. postman)" value={boardForm.slug} onChange={(e) => setBoardForm({ ...boardForm, slug: e.target.value })} className="bg-slate-950 border border-white/10 rounded-lg px-2.5 py-1.5" />
              <button type="submit" className="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 border border-white/10">+ Watch Board</button>
            </form>
            <div className="flex flex-wrap gap-1.5">
              {atsWatchlist.map((b) => (
                <span key={b.id} className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg bg-slate-950 border border-white/10">
                  <span className="font-medium text-slate-200">{b.name}</span>
                  <span className="text-[10px] text-slate-400 uppercase">{b.ats_type}</span>
                  <button onClick={() => removeAtsBoard(b.id)} className="text-slate-500 hover:text-rose-400">✕</button>
                </span>
              ))}
            </div>
          </div>

          <div className="space-y-2 max-h-[420px] overflow-y-auto">
            {atsJobs.map((j) => (
              <div key={j.id} className="flex flex-wrap items-center justify-between gap-3 bg-slate-900/70 border border-white/10 rounded-xl p-3">
                <div>
                  <div className="font-semibold text-white">{j.company} — {j.title}</div>
                  <div className="text-slate-400">{j.ats_type} · {j.location} {j.updated_at ? `· ${j.updated_at}` : ''}</div>
                </div>
                <div className="flex gap-2">
                  <button
                    onClick={() => onOpenPitch(j.company, j.title, `Company: ${j.company}\nRole: ${j.title}\nLocation: ${j.location}\nApply Link: ${j.url}`)}
                    className="px-2.5 py-1 rounded-lg bg-indigo-600/80 hover:bg-indigo-600 text-white"
                  >
                    Pitch
                  </button>
                  <a href={j.url} target="_blank" rel="noreferrer" className="px-3 py-1 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white font-semibold">
                    Apply Direct ↗
                  </a>
                </div>
              </div>
            ))}
            {atsJobs.length === 0 && (
              <div className="bg-slate-900/50 border border-white/10 rounded-xl p-6 text-center text-slate-400">
                Click <strong>Scan Career Boards Now</strong> to fetch live frontend/React openings directly from Greenhouse, Lever & Ashby.
              </div>
            )}
          </div>
        </div>
      )}

      {view === 'kanban' && (
        <div className="grid grid-cols-1 md:grid-cols-3 xl:grid-cols-4 gap-3">
          {STAGES.map((st) => {
            const col = filtered.filter((j) => j.stage === st);
            return (
              <div key={st} className="bg-slate-900/60 border border-white/10 rounded-xl p-3 space-y-2.5 min-h-[220px]">
                <div className="flex items-center justify-between text-xs font-semibold">
                  <span className={`px-2 py-0.5 rounded border ${STAGE_STYLE[st]}`}>{st}</span>
                  <span className="text-slate-400">{col.length}</span>
                </div>
                <div className="space-y-2 max-h-[380px] overflow-y-auto pr-1">
                  {col.slice(0, 40).map((j) => (
                    <div key={j.key} className="bg-slate-950 border border-white/10 rounded-lg p-2.5 text-xs space-y-1.5">
                      <div className="flex items-center justify-between gap-1">
                        <span className="font-semibold text-white truncate">{j.company}</span>
                        <span className="text-[10px] px-1.5 py-0.5 rounded bg-slate-800 text-slate-300 shrink-0">{j.portal}</span>
                      </div>
                      <div className="text-slate-300 truncate">{j.title}</div>
                      {j.referral_contact && (
                        <div className="text-[10px] px-1.5 py-0.5 rounded bg-purple-500/20 text-purple-200 truncate">
                          Referral: {j.referral_contact.name}
                        </div>
                      )}
                      <div className="flex items-center justify-between text-[10px] text-slate-500">
                        <span>{j.date || '-'}</span>
                        {j.needs_followup && <span className="text-amber-400 font-medium">{j.days_since_activity}d stale</span>}
                      </div>
                      <div className="flex items-center gap-1.5 pt-1">
                        <select
                          value={j.stage}
                          onChange={(e) => updateStage(j.key, e.target.value as CrmStage)}
                          className="flex-1 bg-slate-900 border border-white/10 rounded px-1.5 py-0.5 text-[10px]"
                        >
                          {STAGES.map((opt) => <option key={opt} value={opt}>{opt}</option>)}
                        </select>
                        {j.url && (
                          <a href={j.url} target="_blank" rel="noreferrer" className="px-1.5 py-0.5 rounded bg-slate-800 hover:bg-slate-700 text-[10px]">↗</a>
                        )}
                      </div>
                    </div>
                  ))}
                  {col.length === 0 && <div className="text-[11px] text-slate-600 text-center py-4">Empty</div>}
                </div>
              </div>
            );
          })}
        </div>
      )}

      {(view === 'table' || view === 'followup') && (
        <div className="bg-slate-900/70 border border-white/10 rounded-xl overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-950/80 text-slate-400 border-b border-white/10">
              <tr>
                <th className="p-3">Company</th>
                <th className="p-3">Role</th>
                <th className="p-3">Portal</th>
                <th className="p-3">Date</th>
                <th className="p-3">Stage</th>
                <th className="p-3">Follow-Ups</th>
                <th className="p-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-white/5">
              {filtered.slice(0, 120).map((j) => (
                <tr key={j.key} className="hover:bg-white/[0.02]">
                  <td className="p-3 font-medium text-white">{j.company}</td>
                  <td className="p-3 text-slate-300">{j.title}</td>
                  <td className="p-3"><span className="px-2 py-0.5 rounded bg-slate-800 text-[10px]">{j.portal}</span></td>
                  <td className="p-3 text-slate-400">{j.date || '-'}</td>
                  <td className="p-3">
                    <select
                      value={j.stage}
                      onChange={(e) => updateStage(j.key, e.target.value as CrmStage)}
                      className="bg-slate-950 border border-white/10 rounded px-2 py-1 text-xs"
                    >
                      {STAGES.map((opt) => <option key={opt} value={opt}>{opt}</option>)}
                    </select>
                  </td>
                  <td className="p-3 text-slate-400">
                    #{j.followup_count}
                    {j.needs_followup && <span className="ml-1.5 text-amber-400">({j.days_since_activity}d)</span>}
                  </td>
                  <td className="p-3 text-right space-x-1.5">
                    <button
                      onClick={() => triggerFollowup(j)}
                      className="px-2.5 py-1 rounded bg-amber-500/20 hover:bg-amber-500/30 text-amber-300 font-medium"
                    >
                      Follow-Up
                    </button>
                    <button
                      onClick={() => onOpenPitch(j.company, j.title, `Company: ${j.company}\nRole: ${j.title}\nLink: ${j.url}`)}
                      className="px-2.5 py-1 rounded bg-indigo-600/80 hover:bg-indigo-600 text-white"
                    >
                      Pitch
                    </button>
                    {j.url && (
                      <a href={j.url} target="_blank" rel="noreferrer" className="px-2 py-1 rounded bg-slate-800 hover:bg-slate-700 inline-block">↗</a>
                    )}
                  </td>
                </tr>
              ))}
              {filtered.length === 0 && (
                <tr>
                  <td colSpan={7} className="p-6 text-center text-slate-500">
                    {view === 'followup' ? 'No applications are 7+ days stale right now.' : 'No matching applications.'}
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      )}

      {addOpen && (
        <div className="fixed inset-0 bg-black/70 flex items-center justify-center p-4 z-50">
          <form onSubmit={addExternal} className="bg-slate-900 border border-white/15 rounded-2xl p-5 w-full max-w-md space-y-3 text-xs">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-semibold">Add External / Referral Application</h2>
              <button type="button" onClick={() => setAddOpen(false)} className="text-slate-400 hover:text-white">✕</button>
            </div>
            <div className="grid grid-cols-2 gap-2">
              <input required placeholder="Company *" value={form.company} onChange={(e) => setForm({ ...form, company: e.target.value })} className="bg-slate-950 border border-white/10 rounded-lg p-2" />
              <input required placeholder="Role *" value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} className="bg-slate-950 border border-white/10 rounded-lg p-2" />
              <select value={form.portal} onChange={(e) => setForm({ ...form, portal: e.target.value })} className="bg-slate-950 border border-white/10 rounded-lg p-2">
                <option value="Direct">Direct / Career Page</option>
                <option value="Referral">Referral</option>
                <option value="Wellfound">Wellfound</option>
                <option value="Cutshort">Cutshort</option>
              </select>
              <select value={form.stage} onChange={(e) => setForm({ ...form, stage: e.target.value as CrmStage })} className="bg-slate-950 border border-white/10 rounded-lg p-2">
                {STAGES.map((st) => <option key={st} value={st}>{st}</option>)}
              </select>
            </div>
            <input placeholder="Job URL (optional)" value={form.url} onChange={(e) => setForm({ ...form, url: e.target.value })} className="w-full bg-slate-950 border border-white/10 rounded-lg p-2" />
            <input placeholder="Recruiter Email (optional)" value={form.recruiter_email} onChange={(e) => setForm({ ...form, recruiter_email: e.target.value })} className="w-full bg-slate-950 border border-white/10 rounded-lg p-2" />
            <div className="flex justify-end gap-2 pt-1">
              <button type="button" onClick={() => setAddOpen(false)} className="px-3 py-1.5 rounded-lg bg-slate-800">Cancel</button>
              <button type="submit" className="px-4 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white font-semibold">Save</button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
};
