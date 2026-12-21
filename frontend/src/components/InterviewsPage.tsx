import React, { useState } from 'react';
import { InterviewItem, InterviewScanMeta } from '../types';

interface InterviewsPageProps {
  interviews: InterviewItem[];
  scanMeta?: InterviewScanMeta;
  onRefresh: () => void;
  onOpenPitch: (company: string, role: string, contextText: string) => void;
}

const CAT_BADGE: Record<InterviewItem['category'], string> = {
  interview: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30',
  assessment: 'bg-amber-500/15 text-amber-300 border-amber-500/30',
  reply: 'bg-sky-500/15 text-sky-300 border-sky-500/30',
  rejection: 'bg-rose-500/15 text-rose-300 border-rose-500/30',
};

const STATUS_OPTS: InterviewItem['status'][] = ['Upcoming', 'Pending', 'Completed', 'Offer', 'Rejected', 'Archived'];

export const InterviewsPage: React.FC<InterviewsPageProps> = ({
  interviews,
  scanMeta,
  onRefresh,
  onOpenPitch,
}) => {
  const [filterCat, setFilterCat] = useState<'all' | InterviewItem['category']>('all');
  const [search, setSearch] = useState('');
  const [daysBack, setDaysBack] = useState(1);
  const [scanning, setScanning] = useState(false);
  const [scanMsg, setScanMsg] = useState('');
  const [addOpen, setAddOpen] = useState(false);
  const [prepLoadingId, setPrepLoadingId] = useState('');
  const [expandedPrepId, setExpandedPrepId] = useState('');
  const [notesDraft, setNotesDraft] = useState<Record<string, string>>({});
  const [form, setForm] = useState({
    category: 'interview' as InterviewItem['category'],
    company: '',
    role: '',
    round: '',
    scheduled_at: '',
    meeting_url: '',
    assessment_url: '',
    sender_email: '',
    summary: '',
  });

  const scanNow = async () => {
    setScanning(true);
    setScanMsg('');
    try {
      const res = await fetch('/api/interviews/scan', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ days_back: daysBack }),
      }).then((r) => r.json());
      if (res.ok) {
        setScanMsg(`Scanned ${res.scanned_count} email(s), found ${res.new_found} new update(s).`);
        onRefresh();
      } else {
        setScanMsg(res.error || 'Gmail scan failed');
      }
    } catch (e: any) {
      setScanMsg(e?.message || 'Network error');
    } finally {
      setScanning(false);
    }
  };

  const updateItem = async (id: string, patch: Partial<InterviewItem>) => {
    await fetch('/api/interviews/update', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ id, ...patch }),
    });
    onRefresh();
  };

  const deleteItem = async (id: string) => {
    await fetch('/api/interviews/delete', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ id }),
    });
    onRefresh();
  };

  const buildPrepPack = async (it: InterviewItem) => {
    setPrepLoadingId(it.id);
    try {
      await fetch('/api/interviews/prep', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ id: it.id, company: it.company, role: it.role, round: it.round }),
      });
      setExpandedPrepId(it.id);
      onRefresh();
    } finally {
      setPrepLoadingId('');
    }
  };

  const addManual = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!form.company.trim()) return;
    await fetch('/api/interviews/add', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        ...form,
        status: form.category === 'interview' ? 'Upcoming' : 'Pending',
      }),
    });
    setForm({
      category: 'interview',
      company: '',
      role: '',
      round: '',
      scheduled_at: '',
      meeting_url: '',
      assessment_url: '',
      sender_email: '',
      summary: '',
    });
    setAddOpen(false);
    onRefresh();
  };

  const upcomingCount = interviews.filter((i) => i.category === 'interview' && i.status === 'Upcoming').length;
  const assessCount = interviews.filter((i) => i.category === 'assessment' && i.status === 'Pending').length;
  const replyCount = interviews.filter((i) => i.category === 'reply').length;

  const filtered = interviews.filter((it) => {
    if (filterCat !== 'all' && it.category !== filterCat) return false;
    if (search.trim()) {
      const q = search.toLowerCase();
      return (
        (it.company || '').toLowerCase().includes(q) ||
        (it.role || '').toLowerCase().includes(q) ||
        (it.subject || '').toLowerCase().includes(q) ||
        (it.summary || '').toLowerCase().includes(q)
      );
    }
    return true;
  });

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold">Interviews & Assessments</h1>
          <p className="text-xs text-slate-400">
            Auto-scans your Gmail daily at 20:00 IST for interviewer replies, scheduled rounds, and coding tests.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <select
            value={daysBack}
            onChange={(e) => setDaysBack(Number(e.target.value))}
            className="bg-slate-900 border border-white/10 rounded-lg px-2.5 py-1.5 text-xs text-slate-200"
          >
            <option value={1}>Today / Last 24h</option>
            <option value={3}>Last 3 Days</option>
            <option value={7}>Last 7 Days</option>
          </select>
          <button
            disabled={scanning}
            onClick={scanNow}
            className="px-3.5 py-1.5 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-xs font-semibold disabled:opacity-50"
          >
            {scanning ? 'Scanning Gmail...' : 'Scan Gmail Now'}
          </button>
          <button
            onClick={() => setAddOpen(true)}
            className="px-3 py-1.5 rounded-xl bg-slate-800 hover:bg-slate-700 border border-white/10 text-xs font-medium"
          >
            + Add Manually
          </button>
        </div>
      </div>

      {(scanMsg || scanMeta?.last_scan) && (
        <div className="flex flex-wrap items-center justify-between gap-2 bg-slate-900/70 border border-white/10 rounded-xl px-4 py-2.5 text-xs">
          <div className="text-slate-300">
            {scanMsg || `Last Gmail scan: ${scanMeta?.last_scan} (checked ${scanMeta?.scanned_count ?? 0} emails, ${scanMeta?.new_found ?? 0} new)`}
          </div>
          {scanMeta?.error && <div className="text-rose-400">{scanMeta.error}</div>}
        </div>
      )}

      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
        <div className="bg-slate-900/70 border border-white/10 rounded-xl p-3.5">
          <div className="text-[11px] text-slate-400">Upcoming Interviews</div>
          <div className="text-2xl font-bold text-emerald-400 mt-1">{upcomingCount}</div>
        </div>
        <div className="bg-slate-900/70 border border-white/10 rounded-xl p-3.5">
          <div className="text-[11px] text-slate-400">Pending Assessments</div>
          <div className="text-2xl font-bold text-amber-400 mt-1">{assessCount}</div>
        </div>
        <div className="bg-slate-900/70 border border-white/10 rounded-xl p-3.5">
          <div className="text-[11px] text-slate-400">Recruiter Replies</div>
          <div className="text-2xl font-bold text-sky-400 mt-1">{replyCount}</div>
        </div>
        <div className="bg-slate-900/70 border border-white/10 rounded-xl p-3.5">
          <div className="text-[11px] text-slate-400">Total Tracked</div>
          <div className="text-2xl font-bold text-slate-200 mt-1">{interviews.length}</div>
        </div>
      </div>

      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap gap-1 bg-slate-900 p-1 rounded-xl border border-white/10 text-xs">
          {(['all', 'interview', 'assessment', 'reply', 'rejection'] as const).map((c) => (
            <button
              key={c}
              onClick={() => setFilterCat(c)}
              className={`px-3 py-1.5 rounded-lg capitalize font-medium ${
                filterCat === c ? 'bg-indigo-600 text-white' : 'text-slate-400 hover:text-white'
              }`}
            >
              {c === 'all' ? 'All' : `${c}s`}
            </button>
          ))}
        </div>
        <input
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Search company, role, subject..."
          className="bg-slate-900 border border-white/10 rounded-xl px-3 py-1.5 text-xs w-64"
        />
      </div>

      {filtered.length === 0 ? (
        <div className="bg-slate-900/50 border border-white/10 rounded-xl p-8 text-center text-xs text-slate-400">
          No interview or assessment updates found yet. Click <strong>Scan Gmail Now</strong> or wait for the 20:00 IST daily scan.
        </div>
      ) : (
        <div className="space-y-3">
          {filtered.map((it) => {
            const noteVal = notesDraft[it.id] ?? it.notes ?? '';
            return (
              <div key={it.id} className="bg-slate-900/70 border border-white/10 rounded-xl p-4 space-y-2.5 text-xs">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className={`px-2 py-0.5 rounded border text-[10px] uppercase font-semibold ${CAT_BADGE[it.category]}`}>
                        {it.category}
                      </span>
                      <span className="font-semibold text-sm text-white">{it.company}</span>
                      {it.role && <span className="text-slate-300">— {it.role}</span>}
                      {it.round && (
                        <span className="px-2 py-0.5 rounded bg-slate-800 text-slate-300 text-[10px]">
                          {it.round}
                        </span>
                      )}
                      <span className="text-[10px] text-slate-500 uppercase">{it.source}</span>
                    </div>
                    <div className="text-slate-400">
                      <span className="text-slate-300 font-medium">{it.subject}</span>
                      {it.sender_email && <span> · From: {it.sender_name || it.sender_email} ({it.sender_email})</span>}
                    </div>
                  </div>

                  <div className="flex flex-wrap items-center gap-2">
                    {it.scheduled_at && (
                      <span className="px-2.5 py-1 rounded-lg bg-indigo-500/15 border border-indigo-500/30 text-indigo-200 font-medium">
                        {it.scheduled_at}
                      </span>
                    )}
                    <select
                      value={it.status}
                      onChange={(e) => updateItem(it.id, { status: e.target.value as InterviewItem['status'] })}
                      className="bg-slate-950 border border-white/10 rounded-lg px-2 py-1 text-xs"
                    >
                      {STATUS_OPTS.map((st) => (
                        <option key={st} value={st}>{st}</option>
                      ))}
                    </select>
                    <button
                      onClick={() => deleteItem(it.id)}
                      className="px-2 py-1 rounded-lg bg-slate-800 hover:bg-rose-600/30 text-slate-400 hover:text-rose-300"
                    >
                      ✕
                    </button>
                  </div>
                </div>

                {it.summary && <div className="text-slate-300 bg-slate-950/60 p-2.5 rounded-lg border border-white/5">{it.summary}</div>}

                <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
                  <div className="flex flex-wrap gap-2">
                    {it.meeting_url && (
                      <a
                        href={it.meeting_url}
                        target="_blank"
                        rel="noreferrer"
                        className="px-3 py-1 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white font-semibold"
                      >
                        Join Meeting ↗
                      </a>
                    )}
                    {it.assessment_url && (
                      <a
                        href={it.assessment_url}
                        target="_blank"
                        rel="noreferrer"
                        className="px-3 py-1 rounded-lg bg-amber-500 hover:bg-amber-400 text-slate-950 font-semibold"
                      >
                        Start Assessment ↗
                      </a>
                    )}
                    <button
                      onClick={() =>
                        onOpenPitch(
                          it.company,
                          it.role || 'Frontend / React Developer',
                          `Company: ${it.company}\nRole: ${it.role}\nRound: ${it.round}\nInterviewer Email: ${it.sender_email}\nSubject: ${it.subject}\nContext: ${it.summary}`
                        )
                      }
                      className="px-3 py-1 rounded-lg bg-indigo-600/80 hover:bg-indigo-600 text-white font-medium"
                    >
                      Reply / Prep in JobPitch AI
                    </button>
                    <button
                      disabled={prepLoadingId === it.id}
                      onClick={() => (it.prep_pack && expandedPrepId !== it.id ? setExpandedPrepId(it.id) : buildPrepPack(it))}
                      className="px-3 py-1 rounded-lg bg-purple-600/80 hover:bg-purple-600 text-white font-medium disabled:opacity-50"
                    >
                      {prepLoadingId === it.id ? 'Generating Prep...' : it.prep_pack ? (expandedPrepId === it.id ? 'Refresh Prep Pack' : 'View Prep Vault') : 'Build Prep Pack'}
                    </button>
                  </div>
                  <div className="text-[11px] text-slate-500">{it.received_at || it.created_at}</div>
                </div>

                {expandedPrepId === it.id && it.prep_pack && (
                  <div className="bg-slate-950 border border-purple-500/30 rounded-xl p-3 space-y-2 text-xs">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="font-semibold text-purple-300">Company Prep Vault — {it.company}</span>
                      <div className="flex gap-2 text-[11px]">
                        {it.prep_pack.research_links?.glassdoor && (
                          <a href={it.prep_pack.research_links.glassdoor} target="_blank" rel="noreferrer" className="text-sky-400 hover:underline">Glassdoor ↗</a>
                        )}
                        {it.prep_pack.research_links?.ambitionbox && (
                          <a href={it.prep_pack.research_links.ambitionbox} target="_blank" rel="noreferrer" className="text-amber-400 hover:underline">AmbitionBox ↗</a>
                        )}
                        {it.prep_pack.research_links?.linkedin && (
                          <a href={it.prep_pack.research_links.linkedin} target="_blank" rel="noreferrer" className="text-blue-400 hover:underline">Team on LinkedIn ↗</a>
                        )}
                        <button onClick={() => setExpandedPrepId('')} className="text-slate-400 hover:text-white">Hide</button>
                      </div>
                    </div>
                    {it.prep_pack.company_focus && <p className="text-slate-300">{it.prep_pack.company_focus}</p>}
                    {(it.prep_pack.tech_questions?.length ?? 0) > 0 && (
                      <div>
                        <div className="font-medium text-slate-200 mb-1">Technical / System Design Questions</div>
                        <ul className="list-disc pl-4 space-y-0.5 text-slate-400">
                          {it.prep_pack.tech_questions?.map((q, idx) => <li key={idx}>{q}</li>)}
                        </ul>
                      </div>
                    )}
                    {(it.prep_pack.questions_to_ask?.length ?? 0) > 0 && (
                      <div>
                        <div className="font-medium text-slate-200 mb-1">Smart Questions to Ask</div>
                        <ul className="list-disc pl-4 space-y-0.5 text-slate-400">
                          {it.prep_pack.questions_to_ask?.map((q, idx) => <li key={idx}>{q}</li>)}
                        </ul>
                      </div>
                    )}
                  </div>
                )}

                <div className="flex gap-2 pt-1">
                  <input
                    value={noteVal}
                    onChange={(e) => setNotesDraft((prev) => ({ ...prev, [it.id]: e.target.value }))}
                    placeholder="Add round notes, interviewer name, or prep reminders..."
                    className="flex-1 bg-slate-950 border border-white/10 rounded-lg px-2.5 py-1.5 text-xs"
                  />
                  <button
                    onClick={() => updateItem(it.id, { notes: noteVal })}
                    className="px-3 py-1 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200"
                  >
                    Save Note
                  </button>
                </div>
              </div>
            );
          })}
        </div>
      )}

      {addOpen && (
        <div className="fixed inset-0 bg-black/70 flex items-center justify-center p-4 z-50">
          <form onSubmit={addManual} className="bg-slate-900 border border-white/15 rounded-2xl p-5 w-full max-w-md space-y-3 text-xs">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-semibold">Add Interview / Assessment</h2>
              <button type="button" onClick={() => setAddOpen(false)} className="text-slate-400 hover:text-white">✕</button>
            </div>
            <div className="grid grid-cols-2 gap-2">
              <select
                value={form.category}
                onChange={(e) => setForm({ ...form, category: e.target.value as InterviewItem['category'] })}
                className="bg-slate-950 border border-white/10 rounded-lg p-2"
              >
                <option value="interview">Interview</option>
                <option value="assessment">Assessment</option>
                <option value="reply">Recruiter Reply</option>
              </select>
              <input
                required
                placeholder="Company *"
                value={form.company}
                onChange={(e) => setForm({ ...form, company: e.target.value })}
                className="bg-slate-950 border border-white/10 rounded-lg p-2"
              />
              <input
                placeholder="Role (e.g. React Engineer)"
                value={form.role}
                onChange={(e) => setForm({ ...form, role: e.target.value })}
                className="bg-slate-950 border border-white/10 rounded-lg p-2"
              />
              <input
                placeholder="Round (e.g. Tech Round 1)"
                value={form.round}
                onChange={(e) => setForm({ ...form, round: e.target.value })}
                className="bg-slate-950 border border-white/10 rounded-lg p-2"
              />
            </div>
            <input
              placeholder="Date & Time / Deadline (e.g. 22 Dec 3:00 PM IST)"
              value={form.scheduled_at}
              onChange={(e) => setForm({ ...form, scheduled_at: e.target.value })}
              className="w-full bg-slate-950 border border-white/10 rounded-lg p-2"
            />
            <input
              placeholder="Meeting URL (Google Meet / Zoom)"
              value={form.meeting_url}
              onChange={(e) => setForm({ ...form, meeting_url: e.target.value })}
              className="w-full bg-slate-950 border border-white/10 rounded-lg p-2"
            />
            <input
              placeholder="Assessment URL (optional)"
              value={form.assessment_url}
              onChange={(e) => setForm({ ...form, assessment_url: e.target.value })}
              className="w-full bg-slate-950 border border-white/10 rounded-lg p-2"
            />
            <input
              placeholder="Interviewer / Recruiter Email (optional)"
              value={form.sender_email}
              onChange={(e) => setForm({ ...form, sender_email: e.target.value })}
              className="w-full bg-slate-950 border border-white/10 rounded-lg p-2"
            />
            <textarea
              rows={2}
              placeholder="Notes / summary"
              value={form.summary}
              onChange={(e) => setForm({ ...form, summary: e.target.value })}
              className="w-full bg-slate-950 border border-white/10 rounded-lg p-2"
            />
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
