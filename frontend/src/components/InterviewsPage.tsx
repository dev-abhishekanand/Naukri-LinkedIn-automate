import React, { useState } from 'react';
import { InterviewItem, InterviewScanMeta, OfferItem } from '../types';
import { RestoreHiddenBar, useHiddenCards } from './useHiddenCards';

interface InterviewsPageProps {
  interviews: InterviewItem[];
  offers: OfferItem[];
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
  offers,
  scanMeta,
  onRefresh,
  onOpenPitch,
}) => {
  const { restoreAll, hiddenCount } = useHiddenCards('interviews');
  const [sectionTab, setSectionTab] = useState<'interviews' | 'offers' | 'mock'>('interviews');
  const [filterCat, setFilterCat] = useState<'all' | InterviewItem['category']>('all');
  const [search, setSearch] = useState('');
  const [daysBack, setDaysBack] = useState(1);
  const [scanning, setScanning] = useState(false);
  const [scanMsg, setScanMsg] = useState('');
  const [addOpen, setAddOpen] = useState(false);
  const [prepLoadingId, setPrepLoadingId] = useState('');
  const [expandedPrepId, setExpandedPrepId] = useState('');
  const [notesDraft, setNotesDraft] = useState<Record<string, string>>({});
  const [offerForm, setOfferForm] = useState({
    company: '',
    role: 'Frontend Engineer',
    fixed_lpa: '18',
    variable_lpa: '2',
    esops_lpa: '0',
    joining_bonus_lpa: '1',
    work_mode: 'Hybrid',
    location: 'Bengaluru',
    recruiter_email: '',
  });
  const [negMsg, setNegMsg] = useState('');
  const [mockCompany, setMockCompany] = useState('Razorpay');
  const [mockRole, setMockRole] = useState('Senior Frontend Engineer');
  const [mockMode, setMockMode] = useState<'technical' | 'defend_resume' | 'behavioral'>('defend_resume');
  const [mockHistory, setMockHistory] = useState<Array<{ role: string; content: string; score?: number; feedback?: string }>>([]);
  const [mockAnswer, setMockAnswer] = useState('');
  const [mockLoading, setMockLoading] = useState(false);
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

  const addOffer = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!offerForm.company.trim()) return;
    await fetch('/api/offers/add', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        ...offerForm,
        fixed_lpa: Number(offerForm.fixed_lpa || 0),
        variable_lpa: Number(offerForm.variable_lpa || 0),
        esops_lpa: Number(offerForm.esops_lpa || 0),
        joining_bonus_lpa: Number(offerForm.joining_bonus_lpa || 0),
      }),
    });
    setOfferForm({ ...offerForm, company: '', recruiter_email: '' });
    onRefresh();
  };

  const deleteOffer = async (id: string) => {
    await fetch('/api/offers/delete', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ id }),
    });
    onRefresh();
  };

  const draftNegotiation = async (o: OfferItem) => {
    setNegMsg('');
    const target = (o.fixed_lpa * 1.15).toFixed(1);
    const res = await fetch('/api/offers/negotiate', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        company: o.company,
        role: o.role,
        current_ctc_lpa: o.fixed_lpa,
        target_ctc_lpa: target,
        recruiter_email: o.recruiter_email,
      }),
    }).then((r) => r.json());
    if (res.ok) {
      setNegMsg(res.message || `Negotiation draft generated for ${o.company}`);
      setTimeout(() => setNegMsg(''), 5000);
    }
  };

  const runMockTurn = async (answerText: string) => {
    setMockLoading(true);
    try {
      const nextHist = answerText.trim()
        ? [...mockHistory, { role: 'candidate', content: answerText.trim() }]
        : mockHistory;
      const res = await fetch('/api/mock-interview/turn', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          company: mockCompany,
          role: mockRole,
          mode: mockMode,
          history: nextHist,
          user_answer: answerText.trim(),
        }),
      }).then((r) => r.json());
      if (res.ok) {
        setMockHistory([
          ...nextHist,
          { role: 'interviewer', content: res.next_question, score: res.score, feedback: res.feedback },
        ]);
        setMockAnswer('');
      }
    } finally {
      setMockLoading(false);
    }
  };

  const startVoiceAnswer = () => {
    const SR = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
    if (!SR) return;
    const rec = new SR();
    rec.lang = 'en-IN';
    rec.onresult = (ev: any) => {
      const txt = ev.results?.[0]?.[0]?.transcript || '';
      if (txt) setMockAnswer((prev) => (prev ? `${prev} ${txt}` : txt));
    };
    rec.start();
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
          <h1 className="text-xl font-semibold">Interviews & Offers</h1>
          <p className="text-xs text-slate-400">
            Auto-scans Gmail daily at 20:00 IST for interviews & tests, plus Indian CTC offer comparison.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <div className="flex gap-1 bg-slate-900 p-1 rounded-xl border border-white/10 text-xs mr-2">
            <button
              onClick={() => setSectionTab('interviews')}
              className={`px-3 py-1.5 rounded-lg font-medium ${sectionTab === 'interviews' ? 'bg-indigo-600 text-white' : 'text-slate-400'}`}
            >
              Interviews ({interviews.length})
            </button>
            <button
              onClick={() => setSectionTab('offers')}
              className={`px-3 py-1.5 rounded-lg font-medium ${sectionTab === 'offers' ? 'bg-teal-600 text-white' : 'text-slate-400'}`}
            >
              Offers & CTC ({offers.length})
            </button>
            <button
              onClick={() => setSectionTab('mock')}
              className={`px-3 py-1.5 rounded-lg font-medium ${sectionTab === 'mock' ? 'bg-purple-600 text-white' : 'text-slate-400'}`}
            >
              Mock Interview
            </button>
          </div>
          {sectionTab === 'interviews' && (
            <>
              <RestoreHiddenBar count={hiddenCount} onRestore={restoreAll} />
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
                onClick={async () => {
                  const r = await fetch('/api/interviews/clean', { method: 'POST' }).then((x) => x.json());
                  setScanMsg(`Cleaned ${r.removed ?? 0} false-positive email(s); kept ${r.kept ?? 0} concrete item(s).`);
                  onRefresh();
                }}
                className="px-3 py-1.5 rounded-xl bg-amber-600/80 hover:bg-amber-600 text-xs font-semibold"
              >
                Clean Noise
              </button>
              <button
                onClick={() => setAddOpen(true)}
                className="px-3 py-1.5 rounded-xl bg-slate-800 hover:bg-slate-700 border border-white/10 text-xs font-medium"
              >
                + Add Manually
              </button>
            </>
          )}
        </div>
      </div>

      {sectionTab === 'mock' ? (
        <div className="space-y-4 text-xs">
          <div className="bg-slate-900/70 border border-white/10 rounded-xl p-4 flex flex-wrap items-center gap-2.5">
            <input value={mockCompany} onChange={(e) => setMockCompany(e.target.value)} placeholder="Company" className="bg-slate-950 border border-white/10 rounded-lg p-2 w-36" />
            <input value={mockRole} onChange={(e) => setMockRole(e.target.value)} placeholder="Role" className="bg-slate-950 border border-white/10 rounded-lg p-2 w-48" />
            <select value={mockMode} onChange={(e) => setMockMode(e.target.value as any)} className="bg-slate-950 border border-white/10 rounded-lg p-2">
              <option value="defend_resume">Defend Your Resume</option>
              <option value="technical">Technical / System Design</option>
              <option value="behavioral">Behavioral (STAR)</option>
            </select>
            <button
              disabled={mockLoading}
              onClick={() => { setMockHistory([]); runMockTurn(''); }}
              className="px-4 py-2 rounded-lg bg-purple-600 hover:bg-purple-500 text-white font-semibold disabled:opacity-50"
            >
              {mockLoading ? 'Starting...' : 'Start / Reset Session'}
            </button>
          </div>

          <div className="bg-slate-900/70 border border-white/10 rounded-xl p-4 space-y-3 max-h-[380px] overflow-y-auto">
            {mockHistory.length === 0 ? (
              <div className="text-slate-400 text-center py-6">
                Click <strong>Start / Reset Session</strong> to launch an adaptive mock interview grounded in your active resume.
              </div>
            ) : (
              mockHistory.map((m, idx) => (
                <div key={idx} className={`p-3 rounded-lg border ${m.role === 'interviewer' ? 'bg-slate-950 border-purple-500/20' : 'bg-indigo-950/40 border-indigo-500/20'}`}>
                  <div className="flex items-center justify-between mb-1">
                    <span className="font-semibold uppercase text-[10px] text-slate-400">{m.role}</span>
                    {typeof m.score === 'number' && m.score > 0 && (
                      <span className="px-2 py-0.5 rounded bg-emerald-500/20 text-emerald-300 text-[10px] font-semibold">Score: {m.score}/10</span>
                    )}
                  </div>
                  {m.feedback && <div className="text-amber-300/90 text-[11px] mb-1.5">Feedback: {m.feedback}</div>}
                  <div className="text-slate-200 whitespace-pre-wrap">{m.content}</div>
                </div>
              ))
            )}
          </div>

          <div className="flex gap-2">
            <textarea
              rows={2}
              value={mockAnswer}
              onChange={(e) => setMockAnswer(e.target.value)}
              placeholder="Type your answer (or click Mic to dictate)..."
              className="flex-1 bg-slate-950 border border-white/10 rounded-xl p-2.5 text-xs"
            />
            <div className="flex flex-col gap-1.5">
              <button
                type="button"
                onClick={startVoiceAnswer}
                className="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 border border-white/10"
              >
                Mic
              </button>
              <button
                disabled={mockLoading || !mockAnswer.trim()}
                onClick={() => runMockTurn(mockAnswer)}
                className="px-4 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white font-semibold disabled:opacity-50"
              >
                Send
              </button>
            </div>
          </div>
        </div>
      ) : sectionTab === 'offers' ? (
        <div className="space-y-4 text-xs">
          {negMsg && <div className="bg-emerald-500/15 border border-emerald-500/30 text-emerald-300 rounded-xl px-4 py-2">{negMsg}</div>}
          <form onSubmit={addOffer} className="bg-slate-900/70 border border-white/10 rounded-xl p-4 grid grid-cols-2 sm:grid-cols-5 gap-2.5">
            <input required placeholder="Company *" value={offerForm.company} onChange={(e) => setOfferForm({ ...offerForm, company: e.target.value })} className="bg-slate-950 border border-white/10 rounded-lg p-2" />
            <input placeholder="Role" value={offerForm.role} onChange={(e) => setOfferForm({ ...offerForm, role: e.target.value })} className="bg-slate-950 border border-white/10 rounded-lg p-2" />
            <input type="number" step="0.1" placeholder="Fixed LPA" value={offerForm.fixed_lpa} onChange={(e) => setOfferForm({ ...offerForm, fixed_lpa: e.target.value })} className="bg-slate-950 border border-white/10 rounded-lg p-2" />
            <input type="number" step="0.1" placeholder="Variable LPA" value={offerForm.variable_lpa} onChange={(e) => setOfferForm({ ...offerForm, variable_lpa: e.target.value })} className="bg-slate-950 border border-white/10 rounded-lg p-2" />
            <input type="number" step="0.1" placeholder="ESOPs/yr LPA" value={offerForm.esops_lpa} onChange={(e) => setOfferForm({ ...offerForm, esops_lpa: e.target.value })} className="bg-slate-950 border border-white/10 rounded-lg p-2" />
            <input placeholder="Location" value={offerForm.location} onChange={(e) => setOfferForm({ ...offerForm, location: e.target.value })} className="bg-slate-950 border border-white/10 rounded-lg p-2" />
            <select value={offerForm.work_mode} onChange={(e) => setOfferForm({ ...offerForm, work_mode: e.target.value })} className="bg-slate-950 border border-white/10 rounded-lg p-2">
              <option value="Hybrid">Hybrid</option>
              <option value="Remote">Remote</option>
              <option value="Onsite">Onsite</option>
            </select>
            <input placeholder="Recruiter Email" value={offerForm.recruiter_email} onChange={(e) => setOfferForm({ ...offerForm, recruiter_email: e.target.value })} className="bg-slate-950 border border-white/10 rounded-lg p-2 col-span-2" />
            <button type="submit" className="px-3 py-2 rounded-lg bg-teal-600 hover:bg-teal-500 text-white font-semibold">+ Calculate & Save</button>
          </form>

          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
            {offers.map((o) => (
              <div key={o.id} className="bg-slate-900/70 border border-white/10 rounded-xl p-4 space-y-2">
                <div className="flex items-start justify-between">
                  <div>
                    <div className="text-sm font-semibold text-white">{o.company}</div>
                    <div className="text-slate-400">{o.role} · {o.work_mode} {o.location ? `(${o.location})` : ''}</div>
                  </div>
                  <button onClick={() => deleteOffer(o.id)} className="text-slate-400 hover:text-rose-400">✕</button>
                </div>
                <div className="bg-slate-950 rounded-lg p-3 border border-white/5 space-y-1">
                  <div className="flex justify-between"><span className="text-slate-400">Total CTC</span><span className="font-semibold text-white">{o.total_ctc_lpa} LPA</span></div>
                  <div className="flex justify-between"><span className="text-slate-400">Fixed / Var / ESOP</span><span>{o.fixed_lpa} / {o.variable_lpa} / {o.esops_lpa} L</span></div>
                  <div className="flex justify-between"><span className="text-slate-400">Est. Annual Tax + PF</span><span className="text-rose-300">-{((o.annual_tax_lpa || 0) + (o.annual_pf_lpa || 0)).toFixed(2)} L</span></div>
                  <div className="flex justify-between pt-1 border-t border-white/10"><span className="text-emerald-300 font-semibold">Est. Monthly In-Hand</span><span className="text-emerald-400 font-bold text-sm">₹{(o.monthly_in_hand_inr || 0).toLocaleString('en-IN')}/mo</span></div>
                </div>
                <button onClick={() => draftNegotiation(o)} className="w-full py-1.5 rounded-lg bg-indigo-600/80 hover:bg-indigo-600 text-white font-medium">
                  Draft +15% Negotiation Email
                </button>
              </div>
            ))}
            {offers.length === 0 && (
              <div className="col-span-full bg-slate-900/50 border border-white/10 rounded-xl p-6 text-center text-slate-400">
                Add any job offer above to calculate monthly in-hand take-home and compare CTC structures side-by-side.
              </div>
            )}
          </div>
        </div>
      ) : (
        <>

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
        </>
      )}
    </div>
  );
};
