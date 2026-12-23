import React, { useEffect, useState } from 'react';
import { FreelanceChannel, FreelanceLead, FreelancePortfolio, FreelanceRemoteJob, FreelanceTask } from '../types';
import { DeleteBtn, RestoreHiddenBar, useHiddenCards } from './useHiddenCards';

interface FreelancePageProps {
  leads: FreelanceLead[];
  tasks: FreelanceTask[];
  channels: FreelanceChannel[];
  portfolio?: FreelancePortfolio;
  remoteJobs: FreelanceRemoteJob[];
  telegramReady?: boolean;
  onRefresh: () => void;
  copyText: (label: string, text: string) => void;
}

const LEAD_STAGES = ['New Lead', 'Pitched', 'In Discussion', 'Proposal Sent', 'Won', 'Delivered'] as const;

export const FreelancePage: React.FC<FreelancePageProps> = ({
  leads,
  tasks,
  channels,
  portfolio,
  remoteJobs,
  telegramReady,
  onRefresh,
  copyText,
}) => {
  const { isHidden, hide, restoreAll, hiddenCount } = useHiddenCards('freelance');
  const [tab, setTab] = useState<'leads' | 'remote' | 'tasks' | 'portfolio' | 'telegram'>('leads');
  const [smartPicks, setSmartPicks] = useState<any[]>([]);
  const [smartLoading, setSmartLoading] = useState(false);
  const [expandedOutreach, setExpandedOutreach] = useState<Record<string, boolean>>({});
  const [oppFilter, setOppFilter] = useState<'All' | 'Freelance' | 'Remote Job' | 'Onsite / Hybrid'>('All');
  const [remoteScanning, setRemoteScanning] = useState(false);
  const [rawPost, setRawPost] = useState('');
  const [channelSrc, setChannelSrc] = useState('Telegram Channel');
  const [handleOverride, setHandleOverride] = useState('');
  const [analyzing, setAnalyzing] = useState(false);
  const [scanMsg, setScanMsg] = useState('');
  const [chInput, setChInput] = useState('');
  const [tgPhone, setTgPhone] = useState('+91');
  const [tgCode, setTgCode] = useState('');
  const [tg2fa, setTg2fa] = useState('');
  const [tgAuthMsg, setTgAuthMsg] = useState('');
  const [tgAuthErr, setTgAuthErr] = useState(false);
  const [tgBusy, setTgBusy] = useState(false);
  const [dialogs, setDialogs] = useState<Array<{ title: string; username: string }>>([]);
  const [taskTitle, setTaskTitle] = useState('');
  const [taskProject, setTaskProject] = useState('');
  const [pfDraft, setPfDraft] = useState<FreelancePortfolio>(
    portfolio || { name: 'Abhishek Anand', tagline: '', bio: '', email: '', telegram: '', github: '', linkedin: '', offers: [], projects: [] }
  );
  const [pfMsg, setPfMsg] = useState('');

  useEffect(() => {
    if (portfolio) setPfDraft(portfolio);
  }, [portfolio]);

  const analyzePost = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!rawPost.trim()) return;
    setAnalyzing(true);
    setScanMsg('');
    try {
      const res = await fetch('/api/freelance/analyze', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ raw_text: rawPost, channel: channelSrc, contact_handle: handleOverride }),
      }).then((r) => r.json());
      if (res.ok) {
        setRawPost('');
        setHandleOverride('');
        setScanMsg(`Lead scored (${res.lead.fit_score}/5 ★) & Month-1 pitches generated!`);
        onRefresh();
      }
    } finally {
      setAnalyzing(false);
    }
  };

  const scanTelegram = async () => {
    setScanMsg('');
    const res = await fetch('/api/freelance/telegram/scan', { method: 'POST' }).then((r) => r.json());
    setScanMsg(res.ok ? `Scanned channels — added ${res.added} new lead(s)!` : res.error || 'Telegram scan failed');
    if (res.ok) onRefresh();
  };

  const scanRemoteBoards = async () => {
    setRemoteScanning(true);
    setScanMsg('');
    try {
      const res = await fetch('/api/freelance/remote/scan', { method: 'POST' }).then((r) => r.json());
      setScanMsg(`Scanned Remotive, RemoteOK & WeWorkRemotely — found ${res.matched_count} remote/freelance roles!`);
      onRefresh();
    } finally {
      setRemoteScanning(false);
    }
  };

  const buildApproachForRemote = async (j: FreelanceRemoteJob) => {
    setAnalyzing(true);
    try {
      await fetch('/api/freelance/analyze', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          raw_text: `Role: ${j.title}\nCompany: ${j.company}\nType: ${j.job_type}\nLocation: ${j.location}\nURL: ${j.url}`,
          channel: j.source,
        }),
      });
      setTab('leads');
      onRefresh();
    } finally {
      setAnalyzing(false);
    }
  };

  const updateStage = async (id: string, stage: string) => {
    await fetch('/api/freelance/leads/update', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ id, stage }),
    });
    onRefresh();
  };

  const winLead = async (id: string) => {
    await fetch('/api/freelance/leads/win', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ id }),
    });
    setTab('tasks');
    onRefresh();
  };

  const deleteLead = async (id: string) => {
    await fetch('/api/freelance/leads/delete', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ id }),
    });
    onRefresh();
  };

  const addTask = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!taskTitle.trim()) return;
    await fetch('/api/freelance/tasks/add', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ title: taskTitle, project: taskProject || 'Freelance Project' }),
    });
    setTaskTitle('');
    onRefresh();
  };

  const toggleTask = async (id: string) => {
    await fetch('/api/freelance/tasks/toggle', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ id }),
    });
    onRefresh();
  };

  const deleteTask = async (id: string) => {
    await fetch('/api/freelance/tasks/delete', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ id }),
    });
    onRefresh();
  };

  const savePortfolio = async (e: React.FormEvent) => {
    e.preventDefault();
    const res = await fetch('/api/freelance/portfolio/save', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(pfDraft),
    }).then((r) => r.json());
    if (res.ok) {
      setPfMsg('Portfolio saved! Live at /portfolio');
      onRefresh();
      setTimeout(() => setPfMsg(''), 3500);
    }
  };

  const addChannel = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!chInput.trim()) return;
    await fetch('/api/freelance/channels/add', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ username: chInput }),
    });
    setChInput('');
    onRefresh();
  };

  const deleteChannel = async (id: string) => {
    await fetch('/api/freelance/channels/delete', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ id }),
    });
    onRefresh();
  };

  const sendTgOtp = async () => {
    setTgBusy(true);
    setTgAuthMsg('');
    setTgAuthErr(false);
    try {
      const res = await fetch('/api/freelance/telegram/send-code', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ phone: tgPhone }),
      }).then((r) => r.json());
      setTgAuthErr(!res.ok);
      setTgAuthMsg(res.message || res.error || '');
      onRefresh();
    } finally {
      setTgBusy(false);
    }
  };

  const verifyTgOtp = async () => {
    setTgBusy(true);
    setTgAuthMsg('');
    setTgAuthErr(false);
    try {
      const res = await fetch('/api/freelance/telegram/verify-code', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ phone: tgPhone, code: tgCode, password: tg2fa }),
      }).then((r) => r.json());
      setTgAuthErr(!res.ok);
      setTgAuthMsg(res.message || res.error || '');
      onRefresh();
    } finally {
      setTgBusy(false);
    }
  };

  const resetTgSession = async () => {
    const res = await fetch('/api/freelance/telegram/reset', { method: 'POST' }).then((r) => r.json());
    setTgAuthErr(false);
    setTgAuthMsg(res.message || 'Session reset.');
    onRefresh();
  };

  const loadJoinedChannels = async () => {
    setTgAuthMsg('');
    const res = await fetch('/api/freelance/telegram/dialogs').then((r) => r.json());
    if (res.ok) setDialogs(res.dialogs || []);
    else setTgAuthMsg(res.error || 'Could not load joined channels');
  };

  const watchSpecific = async (username: string) => {
    await fetch('/api/freelance/channels/add', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ username }),
    });
    onRefresh();
  };

  const wonCount = leads.filter((l) => l.stage === 'Won' || l.stage === 'Delivered').length;
  const openTasks = tasks.filter((t) => !t.done).length;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold tracking-tight">Freelance Sales &amp; Delivery Hub</h1>
          <p className="text-xs text-slate-400 mt-0.5">
            Month-1 Client Acquisition Mode: capture Telegram leads, pitch fast, and focus only on Today&apos;s Dev Tasks.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <RestoreHiddenBar count={hiddenCount} onRestore={restoreAll} />
          <button
            disabled={smartLoading}
            onClick={async () => {
              setSmartLoading(true);
              try {
                const r = await fetch('/api/freelance/smart-plan', { method: 'POST' }).then((x) => x.json());
                setSmartPicks(r.top_picks || []);
                setScanMsg(`Smart Plan: ranked ${r.total_actionable ?? 0} actionable leads by lowest workload & reusable portfolio templates.`);
              } finally {
                setSmartLoading(false);
              }
            }}
            className="h-9 px-3.5 rounded-xl bg-amber-600 hover:bg-amber-500 text-white text-xs font-semibold disabled:opacity-50"
          >
            {smartLoading ? 'Planning...' : 'Smart Low-Workload Plan'}
          </button>
          <div className="flex gap-1 bg-slate-900 p-1 rounded-xl border border-white/10 text-xs">
            {[
              { id: 'leads', label: `Leads (${leads.length})` },
              { id: 'remote', label: `Remote Boards (${remoteJobs.length})` },
              { id: 'tasks', label: `Dev Tasks (${openTasks})` },
              { id: 'portfolio', label: 'Portfolio' },
              { id: 'telegram', label: 'Telegram & Guide' },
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
          <a
            href="/portfolio"
            target="_blank"
            rel="noreferrer"
            className="h-9 px-3.5 inline-flex items-center rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-semibold"
          >
            Preview Portfolio ↗
          </a>
        </div>
      </div>

      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 text-xs">
        <div className="bg-slate-900/70 border border-white/10 rounded-xl p-3.5">
          <div className="text-slate-400">Total Leads</div>
          <div className="text-xl font-bold mt-0.5">{leads.length}</div>
        </div>
        <div className="bg-slate-900/70 border border-white/10 rounded-xl p-3.5">
          <div className="text-slate-400">Pitched / Active</div>
          <div className="text-xl font-bold text-sky-400 mt-0.5">{leads.filter((l) => l.stage !== 'New Lead').length}</div>
        </div>
        <div className="bg-slate-900/70 border border-white/10 rounded-xl p-3.5">
          <div className="text-slate-400">Clients Won</div>
          <div className="text-xl font-bold text-emerald-400 mt-0.5">{wonCount}</div>
        </div>
        <div className="bg-slate-900/70 border border-white/10 rounded-xl p-3.5">
          <div className="text-slate-400">Open Dev Tasks</div>
          <div className="text-xl font-bold text-amber-400 mt-0.5">{openTasks}</div>
        </div>
      </div>

      {scanMsg && (
        <div className="bg-indigo-500/15 border border-indigo-500/30 text-indigo-200 rounded-xl px-4 py-2.5 text-xs">
          {scanMsg}
        </div>
      )}

      {smartPicks.length > 0 && !isHidden('smart_plan_card') && (
        <div className="bg-slate-900/70 border border-amber-500/30 rounded-xl p-4 space-y-2.5 text-xs">
          <div className="flex items-center justify-between">
            <div>
              <div className="font-semibold text-amber-300">Today&apos;s Min-Workload Quick Wins (Top {smartPicks.length})</div>
              <div className="text-[11px] text-slate-400">Ranked by lowest effort, existing reusable template, and direct contact info.</div>
            </div>
            <DeleteBtn onClick={() => hide('smart_plan_card')} title="Hide Smart Plan" />
          </div>
          <div className="space-y-2">
            {smartPicks.map((pk) => !isHidden(`pk_${pk.id}`) && (
              <div key={pk.id} className="bg-slate-950 border border-white/10 rounded-lg p-3 flex flex-wrap items-center justify-between gap-2">
                <div className="min-w-0">
                  <div className="font-semibold text-white">{pk.client} — {pk.title}</div>
                  <div className="text-[11px] text-slate-400">
                    ROI: <strong className="text-emerald-400">{pk.quick_win_score}/100</strong> · Est: {pk.est_hours} · Reuse: <span className="text-sky-300">{pk.reusable_template}</span> · Contact: {pk.contact}
                  </div>
                </div>
                <div className="flex items-center gap-1.5">
                  {pk.pitch && (
                    <button onClick={() => copyText('Quick-Win Pitch', pk.pitch)} className="px-2.5 py-1 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white font-semibold">
                      Copy Pitch
                    </button>
                  )}
                  {pk.apply_url && (
                    <a href={pk.apply_url} target="_blank" rel="noreferrer" className="px-2.5 py-1 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white font-semibold">
                      Open ↗
                    </a>
                  )}
                  <DeleteBtn onClick={() => hide(`pk_${pk.id}`)} title="Hide pick" />
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {tab === 'leads' && (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
          <form onSubmit={analyzePost} className="lg:col-span-5 lg:sticky lg:top-6 bg-slate-900/70 border border-white/10 rounded-xl p-4 space-y-3 text-xs">
            <div className="flex items-center justify-between">
              <span className="font-semibold text-slate-200">Capture &amp; Pitch Freelance Lead</span>
              <button
                type="button"
                onClick={scanTelegram}
                className="px-2.5 py-1 rounded-lg bg-sky-600/80 hover:bg-sky-600 text-white font-medium"
              >
                Scan Telegram
              </button>
            </div>
            <div className="grid grid-cols-2 gap-2">
              <input value={channelSrc} onChange={(e) => setChannelSrc(e.target.value)} placeholder="Channel / Source" className="bg-slate-950 border border-white/10 rounded-lg p-2" />
              <input value={handleOverride} onChange={(e) => setHandleOverride(e.target.value)} placeholder="Client @handle or email (optional)" className="bg-slate-950 border border-white/10 rounded-lg p-2" />
            </div>
            <textarea
              rows={6}
              required
              value={rawPost}
              onChange={(e) => setRawPost(e.target.value)}
              placeholder="Paste any Telegram channel gig post, client message, or freelance requirement here..."
              className="w-full bg-slate-950 border border-white/10 rounded-lg p-3"
            />
            <button
              disabled={analyzing || !rawPost.trim()}
              type="submit"
              className="w-full h-9 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white font-semibold disabled:opacity-50"
            >
              {analyzing ? 'Generating Sales Pitch...' : 'Score Lead & Generate DM / Email'}
            </button>
          </form>

          <div className="lg:col-span-7 space-y-3 text-xs">
            <div className="flex flex-wrap gap-1.5">
              {(['All', 'Freelance', 'Remote Job', 'Onsite / Hybrid'] as const).map((f) => (
                <button
                  key={f}
                  type="button"
                  onClick={() => setOppFilter(f)}
                  className={`px-2.5 py-1 rounded-lg border ${oppFilter === f ? 'bg-indigo-600 border-indigo-500 text-white' : 'bg-slate-900 border-white/10 text-slate-400'}`}
                >
                  {f}
                </button>
              ))}
            </div>
            {leads.filter((l) => oppFilter === 'All' || (l.opportunity_type || 'Remote Job') === oppFilter).length === 0 ? (
              <div className="bg-slate-900/50 border border-white/10 rounded-xl p-8 text-center text-slate-400">
                Paste a Telegram gig post on the left (or click <strong>Scan Telegram</strong>) to score it and generate instant client outreach.
              </div>
            ) : (
              leads
                .filter((l) => (l.fit_score || 0) >= 3 && (oppFilter === 'All' || (l.opportunity_type || 'Remote Job') === oppFilter))
                .slice()
                .sort((a, b) => (b.fit_score || 0) - (a.fit_score || 0))
                .map((l: any) => {
                  const hasRealHandle = l.contact_handle && l.contact_handle.startsWith('@');
                  const pAct = l.primary_action || (l.apply_url ? 'apply_link' : l.contact_email ? 'email' : l.whatsapp_phone ? 'whatsapp' : hasRealHandle ? 'telegram_dm' : 'manual');
                  const showMore = !!expandedOutreach[l.id];
                  return (
                <div key={l.id} className="bg-slate-900/70 border border-white/10 rounded-xl p-4 space-y-3">
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div>
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="font-semibold text-sm text-white">{l.project_title}</span>
                        <span className={`px-2 py-0.5 rounded text-[10px] font-semibold ${l.fit_score >= 5 ? 'bg-emerald-500/20 text-emerald-300' : 'bg-sky-500/15 text-sky-300'}`}>
                          {l.fit_score}/5 ★
                        </span>
                        {l.opportunity_type && (
                          <span className="px-2 py-0.5 rounded bg-indigo-500/20 text-indigo-200 text-[10px] font-medium">
                            {l.opportunity_type}
                          </span>
                        )}
                        <span className="px-2 py-0.5 rounded bg-slate-800 text-slate-300 text-[10px]">{l.channel}</span>
                      </div>
                      <div className="text-slate-400 mt-0.5 flex flex-wrap gap-x-2">
                        <span>Client: <span className="text-slate-200">{l.client_name}</span></span>
                        {hasRealHandle && <span className="text-sky-300">{l.contact_handle}</span>}
                        {l.contact_email && <span className="text-indigo-300">{l.contact_email}</span>}
                        {l.whatsapp_phone && <span className="text-emerald-300">{l.whatsapp_phone}</span>}
                        {l.budget_hint && <span>· Budget: {l.budget_hint}</span>}
                      </div>
                    </div>
                    <div className="flex items-center gap-1.5">
                      <select
                        value={l.stage}
                        onChange={(e) => updateStage(l.id, e.target.value)}
                        className="bg-slate-950 border border-white/10 rounded-lg px-2 py-1 text-xs"
                      >
                        {LEAD_STAGES.map((st) => <option key={st} value={st}>{st}</option>)}
                      </select>
                      <button
                        onClick={() => winLead(l.id)}
                        className="px-2.5 py-1 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white font-semibold"
                      >
                        Won → Tasks
                      </button>
                      <button onClick={() => deleteLead(l.id)} className="px-2 py-1 rounded-lg bg-slate-800 text-slate-400 hover:text-rose-400">✕</button>
                    </div>
                  </div>

                  {l.red_flags?.length > 0 && (
                    <div className="text-rose-300 bg-rose-500/10 border border-rose-500/20 rounded-lg px-2.5 py-1.5">
                      Red Flag: {l.red_flags.join(', ')}
                    </div>
                  )}

                  {/* Primary Action First (based on deep message analysis) */}
                  <div className="bg-slate-950 p-3 rounded-lg border border-emerald-500/20 flex flex-wrap items-center justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-2">
                      {pAct === 'apply_link' && l.apply_url && (
                        <a href={l.apply_url} target="_blank" rel="noreferrer" className="px-3 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white font-semibold">
                          Apply via Direct Link ↗
                        </a>
                      )}
                      {pAct === 'email' && l.contact_email && (
                        <>
                          <a
                            href={`https://mail.google.com/mail/?view=cm&fs=1&to=${encodeURIComponent(l.contact_email)}&su=${encodeURIComponent(l.email_subject || '')}&body=${encodeURIComponent(l.email_body || '')}`}
                            target="_blank"
                            rel="noreferrer"
                            className="px-3 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white font-semibold"
                          >
                            Email {l.contact_email} ↗
                          </a>
                          <button onClick={() => copyText('Email Pitch', `Subject: ${l.email_subject}\n\n${l.email_body}`)} className="px-2.5 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200">
                            Copy Email Pitch
                          </button>
                        </>
                      )}
                      {pAct === 'whatsapp' && l.whatsapp_phone && (
                        <>
                          <a
                            href={`https://wa.me/${l.whatsapp_phone.replace(/\D/g, '')}?text=${encodeURIComponent(l.telegram_dm || '')}`}
                            target="_blank"
                            rel="noreferrer"
                            className="px-3 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white font-semibold"
                          >
                            WhatsApp {l.whatsapp_phone} ↗
                          </a>
                          <button onClick={() => copyText('WhatsApp Message', l.telegram_dm)} className="px-2.5 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200">
                            Copy Message
                          </button>
                        </>
                      )}
                      {pAct === 'telegram_dm' && hasRealHandle && (
                        <>
                          <a
                            href={`https://t.me/${l.contact_handle.slice(1)}`}
                            target="_blank"
                            rel="noreferrer"
                            className="px-3 py-1.5 rounded-lg bg-sky-600 hover:bg-sky-500 text-white font-semibold"
                          >
                            DM {l.contact_handle} on Telegram ↗
                          </a>
                          <button onClick={() => copyText('Telegram DM', l.telegram_dm)} className="px-2.5 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200">
                            Copy DM Message
                          </button>
                        </>
                      )}
                      {l.telegram_post_url && (
                        <a href={l.telegram_post_url} target="_blank" rel="noreferrer" className="px-2.5 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-sky-300">
                          Source Post ↗
                        </a>
                      )}
                    </div>
                    <button
                      type="button"
                      onClick={() => setExpandedOutreach((prev) => ({ ...prev, [l.id]: !showMore }))}
                      className="text-[11px] text-slate-400 hover:text-white"
                    >
                      {showMore ? 'Hide Details ▾' : 'Pitch Text & Follow-Up ▸'}
                    </button>
                  </div>

                  {showMore && (
                    <div className="bg-slate-950/70 p-3 rounded-lg border border-white/5 space-y-2">
                      <div className="text-slate-300 whitespace-pre-wrap">{l.telegram_dm || l.email_body}</div>
                      <div className="flex flex-wrap gap-2">
                        <button onClick={() => copyText('DM Pitch', l.telegram_dm)} className="px-2.5 py-1 rounded-lg bg-slate-800 hover:bg-slate-700">Copy DM</button>
                        <button onClick={() => copyText('Email Pitch', `Subject: ${l.email_subject}\n\n${l.email_body}`)} className="px-2.5 py-1 rounded-lg bg-slate-800 hover:bg-slate-700">Copy Email</button>
                        <button onClick={() => copyText('Follow-up DM', l.followup_dm)} className="px-2.5 py-1 rounded-lg bg-slate-800 hover:bg-slate-700">Copy 24h Follow-Up</button>
                      </div>
                    </div>
                  )}
                </div>
                  );
                })
            )}
          </div>
        </div>
      )}

      {tab === 'remote' && (
        <div className="space-y-4 text-xs">
          <div className="bg-slate-900/70 border border-white/10 rounded-xl p-4 flex flex-wrap items-center justify-between gap-3">
            <div>
              <div className="text-sm font-semibold">Remote &amp; Freelance Opportunity Boards</div>
              <div className="text-slate-400">
                Fetches live React / Next.js / Full-Stack opportunities from Remotive, RemoteOK &amp; WeWorkRemotely, then builds a client approach plan.
              </div>
            </div>
            <button
              disabled={remoteScanning}
              onClick={scanRemoteBoards}
              className="h-9 px-4 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white font-semibold disabled:opacity-50"
            >
              {remoteScanning ? 'Scanning Boards...' : 'Scan Remote Boards Now'}
            </button>
          </div>
          <div className="space-y-2">
            {remoteJobs
              .slice()
              .sort((a, b) => {
                const sc = (x: any) => (/react|next\.?js|typescript|frontend/i.test(`${x.title} ${x.job_type}`) ? 5 : 3);
                return sc(b) - sc(a);
              })
              .map((j) => !isHidden(`rem_${j.id}`) && (
              <div key={j.id} className="flex flex-wrap items-center justify-between gap-3 bg-slate-900/70 border border-white/10 rounded-xl p-3">
                <div>
                  <div className="flex items-center gap-2">
                    <span className="font-semibold text-white">{j.company} — {j.title}</span>
                    <span className="px-1.5 py-0.5 rounded bg-emerald-500/15 text-emerald-300 text-[10px] font-semibold">
                      {/react|next\.?js|typescript|frontend/i.test(`${j.title} ${j.job_type}`) ? '5/5 ★' : '3/5 ★'}
                    </span>
                  </div>
                  <div className="text-slate-400">{j.source} · {j.job_type} · {j.location} {j.posted_at ? `· ${j.posted_at}` : ''}</div>
                </div>
                <div className="flex items-center gap-2">
                  <button
                    disabled={analyzing}
                    onClick={() => buildApproachForRemote(j)}
                    className="px-3 py-1 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white font-medium disabled:opacity-50"
                  >
                    Build Approach Plan
                  </button>
                  <a href={j.url} target="_blank" rel="noreferrer" className="px-3 py-1 rounded-lg bg-slate-800 hover:bg-slate-700">
                    Open ↗
                  </a>
                  <DeleteBtn onClick={() => hide(`rem_${j.id}`)} title="Hide remote job" />
                </div>
              </div>
            ))}
            {remoteJobs.length === 0 && (
              <div className="bg-slate-900/50 border border-white/10 rounded-xl p-8 text-center text-slate-400">
                Click <strong>Scan Remote Boards Now</strong> to pull live opportunities from Remotive, RemoteOK &amp; WeWorkRemotely.
              </div>
            )}
          </div>
        </div>
      )}

      {tab === 'tasks' && (
        <div className="space-y-4 text-xs">
          <form onSubmit={addTask} className="bg-slate-900/70 border border-white/10 rounded-xl p-4 flex flex-wrap gap-2">
            <input value={taskProject} onChange={(e) => setTaskProject(e.target.value)} placeholder="Project / Client" className="bg-slate-950 border border-white/10 rounded-lg p-2 w-48" />
            <input required value={taskTitle} onChange={(e) => setTaskTitle(e.target.value)} placeholder="Today's coding task..." className="flex-1 min-w-[220px] bg-slate-950 border border-white/10 rounded-lg p-2" />
            <button type="submit" className="px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white font-semibold">+ Add Dev Task</button>
          </form>

          <div className="space-y-2">
            {tasks.map((t) => (
              <div key={t.id} className="flex items-center justify-between gap-3 bg-slate-900/70 border border-white/10 rounded-xl p-3">
                <label className="flex items-center gap-3 cursor-pointer flex-1">
                  <input type="checkbox" checked={t.done} onChange={() => toggleTask(t.id)} className="rounded bg-slate-950" />
                  <div>
                    <div className={`font-medium ${t.done ? 'line-through text-slate-500' : 'text-white'}`}>{t.title}</div>
                    <div className="text-[11px] text-slate-400">{t.project} · {t.client} · {t.created_at}</div>
                  </div>
                </label>
                <div className="flex gap-2">
                  <button
                    onClick={() => copyText('Client Update', `Quick update on ${t.project}: Completed "${t.title}". Moving to the next milestone!`)}
                    className="px-2.5 py-1 rounded-lg bg-slate-800 hover:bg-slate-700"
                  >
                    Copy Client Update
                  </button>
                  <button onClick={() => deleteTask(t.id)} className="px-2 py-1 rounded-lg bg-slate-800 text-slate-400 hover:text-rose-400">✕</button>
                </div>
              </div>
            ))}
            {tasks.length === 0 && (
              <div className="bg-slate-900/50 border border-white/10 rounded-xl p-8 text-center text-slate-400">
                No dev tasks yet. Mark any lead as <strong>Won → Tasks</strong> (or add one above) to populate your daily coding queue.
              </div>
            )}
          </div>
        </div>
      )}

      {tab === 'portfolio' && (
        <form onSubmit={savePortfolio} className="bg-slate-900/70 border border-white/10 rounded-xl p-5 space-y-4 text-xs">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-sm font-semibold">Freelance Portfolio Builder</h2>
              <p className="text-slate-400">Live at <code className="text-indigo-300">http://localhost:8585/portfolio</code> or download HTML to host on Vercel/Netlify.</p>
            </div>
            <div className="flex gap-2">
              {pfMsg && <span className="text-emerald-400 self-center">{pfMsg}</span>}
              <a href="/portfolio?download=1" className="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 border border-white/10">Download HTML</a>
              <button type="submit" className="px-4 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white font-semibold">Save Portfolio</button>
            </div>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <input value={pfDraft.name} onChange={(e) => setPfDraft({ ...pfDraft, name: e.target.value })} placeholder="Your Name" className="bg-slate-950 border border-white/10 rounded-lg p-2.5" />
            <input value={pfDraft.telegram} onChange={(e) => setPfDraft({ ...pfDraft, telegram: e.target.value })} placeholder="Telegram @username" className="bg-slate-950 border border-white/10 rounded-lg p-2.5" />
            <input value={pfDraft.tagline} onChange={(e) => setPfDraft({ ...pfDraft, tagline: e.target.value })} placeholder="Headline / Tagline" className="sm:col-span-2 bg-slate-950 border border-white/10 rounded-lg p-2.5" />
            <textarea rows={2} value={pfDraft.bio} onChange={(e) => setPfDraft({ ...pfDraft, bio: e.target.value })} placeholder="Short client-focused bio" className="sm:col-span-2 bg-slate-950 border border-white/10 rounded-lg p-2.5" />
          </div>
        </form>
      )}

      {tab === 'telegram' && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4 text-xs">
          <div className="bg-slate-900/70 border border-white/10 rounded-xl p-4 space-y-3">
            <div className="flex items-center justify-between">
              <div className="font-semibold text-sm">Watched Telegram Channels</div>
              <span className={`px-2 py-0.5 rounded text-[10px] font-semibold ${telegramReady ? 'bg-emerald-500/20 text-emerald-300' : 'bg-amber-500/20 text-amber-300'}`}>
                {telegramReady ? 'Telethon Keys Ready' : 'Needs TG_API_ID / TG_API_HASH'}
              </span>
            </div>
            <form onSubmit={addChannel} className="flex gap-2">
              <input required value={chInput} onChange={(e) => setChInput(e.target.value)} placeholder="@channel_username or invite slug" className="flex-1 bg-slate-950 border border-white/10 rounded-lg p-2" />
              <button type="submit" className="px-3 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white font-semibold">+ Watch</button>
            </form>
            <div className="bg-slate-950 border border-white/10 rounded-lg p-3 space-y-2">
              <div className="font-medium text-slate-200">One-Time Telegram Login (for Auto-Scanning)</div>
              <div className="flex flex-wrap gap-2">
                <input value={tgPhone} onChange={(e) => setTgPhone(e.target.value)} placeholder="+91XXXXXXXXXX" className="bg-slate-900 border border-white/10 rounded-lg px-2.5 py-1.5 w-36" />
                <button type="button" disabled={tgBusy} onClick={sendTgOtp} className="px-3 py-1.5 rounded-lg bg-sky-600 hover:bg-sky-500 text-white font-medium disabled:opacity-50">{tgBusy ? 'Working...' : 'Send OTP'}</button>
                <input value={tgCode} onChange={(e) => setTgCode(e.target.value)} placeholder="OTP Code" className="bg-slate-900 border border-white/10 rounded-lg px-2.5 py-1.5 w-24" />
                <input type="password" value={tg2fa} onChange={(e) => setTg2fa(e.target.value)} placeholder="2FA (if any)" className="bg-slate-900 border border-white/10 rounded-lg px-2.5 py-1.5 w-24" />
                <button type="button" disabled={tgBusy} onClick={verifyTgOtp} className="px-3 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white font-medium disabled:opacity-50">Verify</button>
                <button type="button" onClick={loadJoinedChannels} className="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 border border-white/10">Load My Channels</button>
                <button type="button" onClick={resetTgSession} className="px-2.5 py-1.5 rounded-lg bg-slate-800 hover:bg-rose-600/30 text-slate-300 border border-white/10">Reset</button>
              </div>
              {tgAuthMsg && <div className={tgAuthErr ? 'text-rose-400' : 'text-emerald-400'}>{tgAuthMsg}</div>}
              {dialogs.length > 0 && (
                <div className="max-h-36 overflow-y-auto space-y-1 pt-1">
                  {dialogs.map((d) => (
                    <div key={d.username} className="flex items-center justify-between text-[11px] bg-slate-900 px-2 py-1 rounded">
                      <span className="truncate">{d.title} ({d.username})</span>
                      <button type="button" onClick={() => watchSpecific(d.username)} className="text-indigo-400 hover:underline shrink-0 ml-2">+ Watch</button>
                    </div>
                  ))}
                </div>
              )}
            </div>
            <div className="space-y-1.5">
              {channels.map((c) => (
                <div key={c.id} className="flex items-center justify-between bg-slate-950 border border-white/5 rounded-lg px-3 py-2">
                  <span className="text-slate-200">{c.username}</span>
                  <button onClick={() => deleteChannel(c.id)} className="text-slate-500 hover:text-rose-400">✕</button>
                </div>
              ))}
              {channels.length === 0 && <div className="text-slate-500">No channels added yet.</div>}
            </div>
          </div>

          <div className="bg-slate-900/70 border border-white/10 rounded-xl p-4 space-y-2.5">
            <div className="font-semibold text-sm text-indigo-200">Month-1 Client Acquisition Playbook</div>
            <ul className="space-y-1.5 text-slate-300 list-disc pl-4">
              <li><strong>Speed Wins:</strong> Reply within 15–30 mins on Telegram with a specific 3-line DM + your live <code>/portfolio</code> link.</li>
              <li><strong>Zero-Friction Starter Offer:</strong> Offer a small paid first milestone or a quick UI/landing preview so clients say YES fast.</li>
              <li><strong>Payment Safety:</strong> Even at starter rates, always split 40–50% upfront + 50% on staging demo before handing over final repo.</li>
              <li><strong>To Auto-Scan Channels:</strong> Get free <code>TG_API_ID</code> &amp; <code>TG_API_HASH</code> from <code>my.telegram.org</code> and add them to <code>.env</code>.</li>
            </ul>
          </div>
        </div>
      )}
    </div>
  );
};
