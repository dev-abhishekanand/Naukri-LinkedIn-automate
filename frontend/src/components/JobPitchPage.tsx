import React from 'react';
import { StatusData } from '../types';

interface JobPitchPageProps {
  status: StatusData | null;
  jpTab: 'analyzer' | 'templates' | 'history';
  setJpTab: (t: 'analyzer' | 'templates' | 'history') => void;
  jdText: string;
  setJdText: (s: string) => void;
  jdImageB64: string;
  setJdImageB64: (s: string) => void;
  jpLoading: boolean;
  jpError: string;
  jpResult: any;
  setJpResult: (r: any) => void;
  draftMsg: string;
  autoDraft: boolean;
  setAutoDraft: (b: boolean) => void;
  tplCompany: string;
  setTplCompany: (s: string) => void;
  tplRole: string;
  setTplRole: (s: string) => void;
  tplRecruiter: string;
  setTplRecruiter: (s: string) => void;
  exp: string;
  resumeLink: string;
  handleJdImage: (e: React.ChangeEvent<HTMLInputElement>) => void;
  runJobPitchAnalyze: () => void;
  createGmailDraft: (to: string, subject: string, body: string) => void;
  copyText: (label: string, text: string) => void;
  post: (url: string, body?: any) => void;
}

export const JobPitchPage: React.FC<JobPitchPageProps> = ({
  status,
  jpTab,
  setJpTab,
  jdText,
  setJdText,
  jdImageB64,
  setJdImageB64,
  jpLoading,
  jpError,
  jpResult,
  setJpResult,
  draftMsg,
  autoDraft,
  setAutoDraft,
  tplCompany,
  setTplCompany,
  tplRole,
  setTplRole,
  tplRecruiter,
  setTplRecruiter,
  exp,
  resumeLink,
  handleJdImage,
  runJobPitchAnalyze,
  createGmailDraft,
  copyText,
  post,
}) => (
  <div className="space-y-5">
    <div className="flex flex-wrap items-center justify-between gap-4">
      <div>
        <h1 className="text-xl font-semibold">JobPitch AI — Outreach & JD Analyzer</h1>
        <p className="text-xs text-slate-400">
          Paste a JD or upload a job screenshot to extract recruiter contacts and generate tailored pitches.
        </p>
      </div>
      <div className="flex gap-1 bg-slate-900 p-1 rounded-xl border border-white/10 text-xs">
        {(['analyzer', 'templates', 'history'] as const).map((t) => (
          <button
            key={t}
            onClick={() => setJpTab(t)}
            className={`px-3 py-1.5 rounded-lg capitalize font-medium ${
              jpTab === t ? 'bg-indigo-600 text-white' : 'text-slate-400 hover:text-white'
            }`}
          >
            {t}
          </button>
        ))}
      </div>
    </div>

    {jpTab === 'analyzer' && (
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
        <div className="lg:col-span-5 lg:sticky lg:top-6 bg-slate-900/70 border border-white/10 rounded-xl p-4 space-y-3">
          <div className="flex items-center justify-between text-xs">
            <span className="font-semibold text-slate-200">Job Description / Screenshot</span>
            <label className="cursor-pointer px-2.5 py-1 rounded-lg bg-slate-800 hover:bg-slate-700 border border-white/10">
              {jdImageB64 ? 'Screenshot Ready ✓' : 'Upload Screenshot'}
              <input type="file" accept="image/*" onChange={handleJdImage} className="hidden" />
            </label>
          </div>
          <textarea
            value={jdText}
            onChange={(e) => setJdText(e.target.value)}
            rows={8}
            placeholder="Paste job description, recruiter post, or email here..."
            className="w-full bg-slate-950 border border-white/10 rounded-lg p-3 text-xs"
          />
          {jpError && <div className="text-xs text-rose-400">{jpError}</div>}
          <label className="flex items-center gap-2 text-xs text-slate-300 cursor-pointer select-none">
            <input
              type="checkbox"
              checked={autoDraft}
              onChange={(e) => setAutoDraft(e.target.checked)}
              className="rounded border-white/20 bg-slate-950 text-indigo-500"
            />
            <span>Auto-create Gmail Draft (with resume attached) if recruiter email is found</span>
          </label>
          <div className="flex gap-2">
            <button
              disabled={jpLoading || (!jdText.trim() && !jdImageB64)}
              onClick={runJobPitchAnalyze}
              className="px-4 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-xs font-semibold disabled:opacity-50"
            >
              {jpLoading ? 'Analyzing...' : 'Analyze & Generate Pitches'}
            </button>
            <button
              onClick={() => {
                setJdText('');
                setJdImageB64('');
                setJpResult(null);
              }}
              className="px-3 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 text-xs"
            >
              Clear
            </button>
          </div>
          {status?.skill_gap_summary && (status.skill_gap_summary.top_missing?.length ?? 0) > 0 && (
            <div className="bg-slate-950/80 border border-white/10 rounded-lg p-3 space-y-1.5 text-xs">
              <div className="font-semibold text-amber-300">Recurring Skill Gaps & Weekend Proof-of-Work</div>
              <div className="flex flex-wrap gap-1">
                {status.skill_gap_summary.top_missing.map((g) => (
                  <span key={g.skill} className="px-2 py-0.5 rounded bg-amber-500/15 text-amber-200 text-[10px]">
                    {g.skill} ({g.count}x)
                  </span>
                ))}
              </div>
              <div className="text-[11px] text-slate-300 font-medium">{status.skill_gap_summary.suggested_project.title}</div>
              <div className="text-[11px] text-slate-400">{status.skill_gap_summary.suggested_project.summary}</div>
            </div>
          )}
        </div>

        <div className="lg:col-span-7 bg-slate-900/70 border border-white/10 rounded-xl p-4 space-y-3">
          <div className="text-xs font-semibold text-slate-200">Generated Outreach Pitches</div>
          {jpResult ? (
            <div className="space-y-3 text-xs">
              <div className="grid grid-cols-2 gap-2 bg-slate-950 p-2.5 rounded-lg border border-white/5">
                <div><span className="text-slate-400">Company:</span> {jpResult.company || '-'}</div>
                <div><span className="text-slate-400">Role:</span> {jpResult.role || '-'}</div>
                <div><span className="text-slate-400">Email:</span> {jpResult.recruiter_email || '-'}</div>
                <div className="flex items-center justify-between">
                  <span className="flex items-center gap-2">
                    <span><span className="text-slate-400">ATS:</span> <strong className="text-emerald-400">{jpResult.ats_score ?? 0}%</strong></span>
                    {jpResult.ghost_risk && (
                      <span
                        title={(jpResult.ghost_reasons || []).join('; ')}
                        className={`px-1.5 py-0.5 rounded text-[10px] font-medium ${
                          jpResult.ghost_risk === 'High'
                            ? 'bg-rose-500/20 text-rose-300'
                            : jpResult.ghost_risk === 'Medium'
                            ? 'bg-amber-500/20 text-amber-300'
                            : 'bg-emerald-500/15 text-emerald-300'
                        }`}
                      >
                        Ghost: {jpResult.ghost_risk}
                      </span>
                    )}
                  </span>
                  {jpResult.company && (
                    <a
                      href={`https://www.linkedin.com/search/results/people/?keywords=${encodeURIComponent(`Talent Acquisition ${jpResult.company}`)}`}
                      target="_blank"
                      rel="noreferrer"
                      className="text-blue-400 hover:underline"
                    >
                      Find Recruiter ↗
                    </a>
                  )}
                </div>
              </div>

              {(() => {
                const action = jpResult.recommended_action || (jpResult.recruiter_email ? 'email' : jpResult.whatsapp_phone ? 'whatsapp' : jpResult.apply_url ? 'apply_link' : 'linkedin_dm');
                const meta: Record<string, { label: string; desc: string; badge: string }> = {
                  email: {
                    label: 'Recommended: Send Direct Email',
                    desc: `Recruiter email detected (${jpResult.recruiter_email || 'found'}). Draft or send directly with resume attached.`,
                    badge: 'bg-indigo-500/20 border-indigo-500/40 text-indigo-200',
                  },
                  whatsapp: {
                    label: 'Recommended: Send WhatsApp Message',
                    desc: jpResult.whatsapp_phone ? `WhatsApp contact detected (${jpResult.whatsapp_phone}).` : 'WhatsApp outreach requested in the post.',
                    badge: 'bg-emerald-500/20 border-emerald-500/40 text-emerald-200',
                  },
                  apply_link: {
                    label: 'Recommended: Apply via Job Link',
                    desc: 'Application link found in the JD — apply directly on the portal, then follow up on LinkedIn.',
                    badge: 'bg-amber-500/20 border-amber-500/40 text-amber-200',
                  },
                  linkedin_dm: {
                    label: 'Recommended: Reach Out via LinkedIn DM',
                    desc: 'No direct email, phone, or apply link found — message the recruiter on LinkedIn.',
                    badge: 'bg-sky-500/20 border-sky-500/40 text-sky-200',
                  },
                };
                const info = meta[action] || meta.linkedin_dm;
                return (
                  <div className={`p-3 rounded-lg border space-y-2 ${info.badge}`}>
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="font-semibold">{info.label}</div>
                      <div className="flex flex-wrap gap-1.5">
                        {jpResult.apply_url && (
                          <a
                            href={jpResult.apply_url}
                            target="_blank"
                            rel="noreferrer"
                            className="px-2.5 py-1 rounded bg-amber-500 hover:bg-amber-400 text-slate-950 font-semibold"
                          >
                            Apply Now ↗
                          </a>
                        )}
                        {action === 'email' && (
                          <button
                            onClick={() => createGmailDraft(jpResult.recruiter_email || '', jpResult.direct_subject || '', jpResult.direct_body || '')}
                            className="px-2.5 py-1 rounded bg-indigo-600 hover:bg-indigo-500 text-white font-semibold"
                          >
                            Save Gmail Draft
                          </button>
                        )}
                        {action === 'whatsapp' && (
                          <a
                            href={`https://wa.me/${(jpResult.whatsapp_phone || '').replace(/\D/g, '')}?text=${encodeURIComponent(jpResult.whatsapp_msg || '')}`}
                            target="_blank"
                            rel="noreferrer"
                            className="px-2.5 py-1 rounded bg-emerald-600 hover:bg-emerald-500 text-white font-semibold"
                          >
                            Open WhatsApp ↗
                          </a>
                        )}
                        {action === 'linkedin_dm' && jpResult.company && (
                          <a
                            href={`https://www.linkedin.com/search/results/people/?keywords=${encodeURIComponent(`Talent Acquisition ${jpResult.company}`)}`}
                            target="_blank"
                            rel="noreferrer"
                            className="px-2.5 py-1 rounded bg-sky-600 hover:bg-sky-500 text-white font-semibold"
                          >
                            Find Recruiter ↗
                          </a>
                        )}
                      </div>
                    </div>
                    <div className="text-[11px] opacity-90">{info.desc}</div>
                    {jpResult.auto_draft_status && (
                      <div className="text-[11px] font-medium text-emerald-300">Auto-Draft: {jpResult.auto_draft_status}</div>
                    )}
                  </div>
                );
              })()}

              {((jpResult.matched_keywords?.length ?? 0) > 0 || (jpResult.missing_keywords?.length ?? 0) > 0) && (
                <div className="bg-slate-950 p-3 rounded-lg border border-white/5 space-y-2">
                  <div className="font-semibold text-slate-300">ATS Resume Gap Check</div>
                  {jpResult.matched_keywords?.length > 0 && (
                    <div className="flex flex-wrap gap-1">
                      {jpResult.matched_keywords.map((k: string) => (
                        <span key={k} className="px-2 py-0.5 rounded bg-emerald-500/15 text-emerald-300 text-[10px]">
                          ✓ {k}
                        </span>
                      ))}
                    </div>
                  )}
                  {jpResult.missing_keywords?.length > 0 && (
                    <div className="flex flex-wrap gap-1">
                      {jpResult.missing_keywords.map((k: string) => (
                        <span key={k} className="px-2 py-0.5 rounded bg-amber-500/15 text-amber-300 text-[10px]">
                          Missing: {k}
                        </span>
                      ))}
                    </div>
                  )}
                </div>
              )}

              {(() => {
                const emailCard = (
                  <div key="email" className="bg-slate-950 p-3 rounded-lg border border-white/5 space-y-1.5">
                    <div className="flex items-center justify-between font-semibold text-indigo-300">
                      <span>Direct Email</span>
                      <div className="flex gap-1.5">
                        <button
                          onClick={() => copyText('Direct Email', `Subject: ${jpResult.direct_subject}\n\n${jpResult.direct_body}`)}
                          className="px-2 py-0.5 rounded bg-slate-800 hover:bg-slate-700"
                        >
                          Copy
                        </button>
                        <button
                          onClick={() => createGmailDraft(jpResult.recruiter_email || '', jpResult.direct_subject || '', jpResult.direct_body || '')}
                          className="px-2 py-0.5 rounded bg-emerald-600 hover:bg-emerald-500 text-white"
                        >
                          Save Gmail Draft
                        </button>
                        <a
                          href={`https://mail.google.com/mail/?view=cm&fs=1&to=${encodeURIComponent(jpResult.recruiter_email || '')}&su=${encodeURIComponent(jpResult.direct_subject || '')}&body=${encodeURIComponent(jpResult.direct_body || '')}`}
                          target="_blank"
                          rel="noreferrer"
                          className="px-2 py-0.5 rounded bg-indigo-600 hover:bg-indigo-500 text-white"
                        >
                          Open Gmail ↗
                        </a>
                      </div>
                    </div>
                    {draftMsg && <div className="text-[11px] text-emerald-400">{draftMsg}</div>}
                    <div className="text-slate-300 font-medium">Subject: {jpResult.direct_subject}</div>
                    <div className="text-slate-400 whitespace-pre-wrap">{jpResult.direct_body}</div>
                  </div>
                );

                const linkedinCard = (
                  <div key="linkedin_dm" className="bg-slate-950 p-3 rounded-lg border border-white/5 space-y-1.5">
                    <div className="flex items-center justify-between font-semibold text-sky-300">
                      <span>LinkedIn DM</span>
                      <button
                        onClick={() => copyText('LinkedIn DM', jpResult.linkedin_dm || '')}
                        className="px-2 py-0.5 rounded bg-slate-800 hover:bg-slate-700"
                      >
                        Copy
                      </button>
                    </div>
                    <div className="text-slate-400 whitespace-pre-wrap">{jpResult.linkedin_dm}</div>
                  </div>
                );

                const whatsappCard = (
                  <div key="whatsapp" className="bg-slate-950 p-3 rounded-lg border border-white/5 space-y-1.5">
                    <div className="flex items-center justify-between font-semibold text-emerald-300">
                      <span>WhatsApp Pitch</span>
                      <div className="flex gap-1.5">
                        <button
                          onClick={() => copyText('WhatsApp', jpResult.whatsapp_msg || '')}
                          className="px-2 py-0.5 rounded bg-slate-800 hover:bg-slate-700"
                        >
                          Copy
                        </button>
                        <a
                          href={`https://wa.me/${(jpResult.whatsapp_phone || '').replace(/\D/g, '')}?text=${encodeURIComponent(jpResult.whatsapp_msg || '')}`}
                          target="_blank"
                          rel="noreferrer"
                          className="px-2 py-0.5 rounded bg-emerald-600 hover:bg-emerald-500 text-white"
                        >
                          WhatsApp ↗
                        </a>
                      </div>
                    </div>
                    <div className="text-slate-400 whitespace-pre-wrap">{jpResult.whatsapp_msg}</div>
                  </div>
                );

                const action = jpResult.recommended_action || 'email';
                if (action === 'whatsapp') return [whatsappCard, emailCard, linkedinCard];
                if (action === 'linkedin_dm') return [linkedinCard, emailCard, whatsappCard];
                return [emailCard, linkedinCard, whatsappCard];
              })()}

              {jpResult.hiring_manager_pitch && (
                <div className="bg-slate-950 p-3 rounded-lg border border-purple-500/20 space-y-2">
                  <div className="flex flex-wrap items-center justify-between gap-2 font-semibold text-purple-300">
                    <span>Hiring Manager / Tech Lead Outreach (Bypass HR)</span>
                    <div className="flex flex-wrap gap-1.5">
                      {jpResult.hm_search_links?.eng_manager && (
                        <a href={jpResult.hm_search_links.eng_manager} target="_blank" rel="noreferrer" className="px-2 py-0.5 rounded bg-purple-600/30 hover:bg-purple-600/50 text-purple-200">
                          Eng Manager ↗
                        </a>
                      )}
                      {jpResult.hm_search_links?.frontend_lead && (
                        <a href={jpResult.hm_search_links.frontend_lead} target="_blank" rel="noreferrer" className="px-2 py-0.5 rounded bg-purple-600/30 hover:bg-purple-600/50 text-purple-200">
                          Frontend Lead ↗
                        </a>
                      )}
                      {jpResult.hm_search_links?.vp_cto && (
                        <a href={jpResult.hm_search_links.vp_cto} target="_blank" rel="noreferrer" className="px-2 py-0.5 rounded bg-purple-600/30 hover:bg-purple-600/50 text-purple-200">
                          VP Eng / CTO ↗
                        </a>
                      )}
                      <button
                        onClick={() => copyText('HM Pitch', jpResult.hiring_manager_pitch || '')}
                        className="px-2 py-0.5 rounded bg-slate-800 hover:bg-slate-700 text-slate-200"
                      >
                        Copy
                      </button>
                    </div>
                  </div>
                  <div className="text-slate-400 whitespace-pre-wrap">{jpResult.hiring_manager_pitch}</div>
                </div>
              )}

              {jpResult.followup_body && (
                <div className="bg-slate-950 p-3 rounded-lg border border-white/5 space-y-1.5">
                  <div className="flex items-center justify-between font-semibold text-amber-300">
                    <span>3-Day Follow-Up Email</span>
                    <div className="flex gap-1.5">
                      <button
                        onClick={() => copyText('Follow-Up', `Subject: ${jpResult.followup_subject}\n\n${jpResult.followup_body}`)}
                        className="px-2 py-0.5 rounded bg-slate-800 hover:bg-slate-700"
                      >
                        Copy
                      </button>
                      <a
                        href={`https://mail.google.com/mail/?view=cm&fs=1&to=${encodeURIComponent(jpResult.recruiter_email || '')}&su=${encodeURIComponent(jpResult.followup_subject || '')}&body=${encodeURIComponent(jpResult.followup_body || '')}`}
                        target="_blank"
                        rel="noreferrer"
                        className="px-2 py-0.5 rounded bg-amber-600 hover:bg-amber-500 text-white"
                      >
                        Open Gmail ↗
                      </a>
                    </div>
                  </div>
                  <div className="text-slate-400 whitespace-pre-wrap">{jpResult.followup_body}</div>
                </div>
              )}

              {jpResult.tailored_bullets?.length > 0 && (
                <div className="bg-slate-950 p-3 rounded-lg border border-white/5 space-y-2">
                  <div className="flex items-center justify-between font-semibold text-sky-300">
                    <span>Tailored Resume Bullets (ATS-Optimized)</span>
                    <button
                      onClick={() => copyText('Bullets', jpResult.tailored_bullets.map((b: string) => `• ${b}`).join('\n'))}
                      className="px-2 py-0.5 rounded bg-slate-800 hover:bg-slate-700"
                    >
                      Copy All
                    </button>
                  </div>
                  <ul className="space-y-1 text-slate-300 list-disc pl-4">
                    {jpResult.tailored_bullets.map((b: string, idx: number) => (
                      <li key={idx}>{b}</li>
                    ))}
                  </ul>
                  {jpResult.bullet_diffs?.length > 0 && (
                    <div className="pt-2 border-t border-white/10 space-y-1.5">
                      <div className="text-[11px] font-semibold text-emerald-300">
                        ATS Visual Diff ({jpResult.resume_version || 'Active Resume'} · {jpResult.anti_fabrication_note || 'No fabricated skills'})
                      </div>
                      {jpResult.bullet_diffs.map((df: any, i: number) => (
                        <div key={i} className="bg-slate-900/80 p-2 rounded border border-white/5 text-[11px] space-y-0.5">
                          <div className="text-rose-300/80 line-through">- {df.original}</div>
                          <div className="text-emerald-300">+ {df.tailored}</div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              )}

              {jpResult.interview_prep?.length > 0 && (
                <div className="bg-slate-950 p-3 rounded-lg border border-white/5 space-y-2">
                  <div className="font-semibold text-purple-300">Interview Prep (Tailored to JD)</div>
                  {jpResult.interview_prep.map((q: any, idx: number) => (
                    <div key={idx} className="border-t border-white/5 pt-1.5">
                      <div className="text-slate-200 font-medium">{idx + 1}. {q.question}</div>
                      <div className="text-slate-400 text-[11px]">{q.tip}</div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          ) : (
            <div className="text-xs text-slate-500 py-16 text-center">
              Paste a JD or upload a screenshot and click Analyze.
            </div>
          )}
        </div>
      </div>
    )}

    {jpTab === 'templates' && (
      <div className="bg-slate-900/70 border border-white/10 rounded-xl p-5 space-y-4">
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 text-xs">
          <input
            value={tplCompany}
            onChange={(e) => setTplCompany(e.target.value)}
            placeholder="Company Name"
            className="bg-slate-950 border border-white/10 rounded-lg px-3 py-2"
          />
          <input
            value={tplRole}
            onChange={(e) => setTplRole(e.target.value)}
            placeholder="Role Title"
            className="bg-slate-950 border border-white/10 rounded-lg px-3 py-2"
          />
          <input
            value={tplRecruiter}
            onChange={(e) => setTplRecruiter(e.target.value)}
            placeholder="Recruiter / Contact Name"
            className="bg-slate-950 border border-white/10 rounded-lg px-3 py-2"
          />
        </div>
        {(() => {
          const hi = tplRecruiter ? `Hi ${tplRecruiter}` : 'Hi';
          const comp = tplCompany || 'your team';
          const dm = `${hi}, I noticed ${comp} is hiring for ${tplRole}. With ${exp || '3.5'}+ years in React.js, Next.js & TypeScript, I'd love to be considered.\nResume: ${resumeLink || '[Add Resume Link]'}`;
          return (
            <div className="bg-slate-950 border border-white/10 rounded-lg p-3 space-y-2 text-xs">
              <div className="flex items-center justify-between font-semibold text-indigo-300">
                <span>Quick LinkedIn DM / WhatsApp Template</span>
                <button onClick={() => copyText('Template', dm)} className="px-2.5 py-1 rounded bg-slate-800 hover:bg-slate-700">
                  Copy
                </button>
              </div>
              <pre className="text-slate-300 whitespace-pre-wrap font-sans">{dm}</pre>
            </div>
          );
        })()}
      </div>
    )}

    {jpTab === 'history' && (
      <div className="bg-slate-900/70 border border-white/10 rounded-xl p-5 space-y-3">
        <div className="flex items-center justify-between">
          <span className="text-sm font-semibold">Outreach History ({status?.jobpitch_history?.length ?? 0})</span>
          <button
            onClick={() => post('/api/jobpitch/clear-history')}
            className="px-3 py-1 rounded-lg bg-slate-800 hover:bg-slate-700 text-xs"
          >
            Clear History
          </button>
        </div>
        <div className="space-y-2 max-h-80 overflow-y-auto">
          {status?.jobpitch_history?.length ? (
            status.jobpitch_history.map((item, i) => (
              <div
                key={i}
                className="p-3 rounded-lg bg-slate-950 border border-white/5 flex items-center justify-between gap-3 text-xs"
              >
                <div
                  onClick={() => {
                    setJpResult(item.result);
                    setJpTab('analyzer');
                  }}
                  className="cursor-pointer min-w-0 flex-1"
                >
                  <div className="font-semibold text-indigo-300 hover:underline truncate">
                    {item.company || 'Company'} — {item.role || 'Role'}
                    {item.ats_score ? ` (${item.ats_score}% ATS)` : ''}
                  </div>
                  <div className="text-[11px] text-slate-400">
                    {item.recruiter_email || item.whatsapp_phone || 'No contact'} • {item.created_at}
                  </div>
                </div>
                <select
                  value={item.stage || 'Sent'}
                  onChange={(e) => post('/api/jobpitch/stage', { index: i, stage: e.target.value })}
                  className="bg-slate-900 border border-white/10 rounded-lg px-2 py-1 text-[11px]"
                >
                  <option value="Sent">Sent</option>
                  <option value="Followed Up">Followed Up</option>
                  <option value="Replied">Replied</option>
                  <option value="Interview">Interview</option>
                </select>
              </div>
            ))
          ) : (
            <div className="text-xs text-slate-500 py-6 text-center">No pitches generated yet.</div>
          )}
        </div>
      </div>
    )}
  </div>
);
