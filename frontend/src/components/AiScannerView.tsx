import React, { useMemo, useState } from "react";
import { analyzeHiringPost, buildGmailComposeUrl, canonicalUrl } from "../utils/jobAnalyzer";
import type { CandidateFacts } from "../utils/jobAnalyzer";

// Quick Paste & Auto-Analyze Hiring Post
// Ported from the job-portals workflow: live client-side analysis of a pasted
// hiring post with ready-to-send email + DM pitch.
function AiScannerView({ statusData = {} }: any) {
  const [text, setText] = useState('');
  const [showEmail, setShowEmail] = useState(false);

  const [emailTo, setEmailTo] = useState('');
  const [emailSubject, setEmailSubject] = useState('');
  const [emailBody, setEmailBody] = useState('');
  const [savingDraft, setSavingDraft] = useState(false);
  const [draftResult, setDraftResult] = useState<any>(null);
  const [sendingEmail, setSendingEmail] = useState(false);
  const [sendResult, setSendResult] = useState<any>(null);

  const [applyingDirect, setApplyingDirect] = useState(false);
  const [directApplyReceipt, setDirectApplyReceipt] = useState<any>(null);
  const [copied, setCopied] = useState('');

  const [jdText, setJdText] = useState('');
  const [buildingResume, setBuildingResume] = useState(false);
  const [resumeResult, setResumeResult] = useState<any>(null);

  const existingUrls = useMemo<Set<string>>(
    () => new Set<string>(
      (statusData?.recent_applications || [])
        .map((a: any) => canonicalUrl(a.url || ''))
        .filter((u: string): u is string => Boolean(u))
    ),
    [statusData]
  );

  const candidate = useMemo<CandidateFacts | undefined>(() => {
    const c = statusData?.candidate;
    if (!c) return undefined;
    return {
      fullName: c.name,
      email: c.email,
      phone: c.phone,
      experienceYears: c.experience,
      currentCity: c.current_city,
      noticePeriod: c.notice_period,
      currentCtc: c.current_ctc,
      expectedCtc: c.expected_ctc,
    };
  }, [statusData]);

  const analyzed = useMemo(
    () => analyzeHiringPost(text, existingUrls, candidate),
    [text, existingUrls, candidate]
  );

  const copy = async (label: string, value: string) => {
    try {
      await navigator.clipboard.writeText(value);
      setCopied(label);
      setTimeout(() => setCopied(''), 1500);
    } catch {
      alert("Could not copy to clipboard.");
    }
  };

  const prepareEmail = () => {
    if (!analyzed) return;
    setEmailTo(analyzed.primaryEmail);
    setEmailSubject(analyzed.subject);
    setEmailBody(analyzed.plainEmail);
    setDraftResult(null);
    setSendResult(null);
    setShowEmail(true);
  };

  const handleApplyNow = async () => {
    const url = analyzed?.primaryUrl;
    if (!url) return alert("No apply link detected in this post.");
    setApplyingDirect(true);
    setDirectApplyReceipt({ status: 'RUNNING', message: `Launching Universal ATS engine for: ${url}` });
    try {
      const res = await fetch('/api/apply-url', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ url, visible: true })
      });
      const d = await res.json();
      setDirectApplyReceipt(
        d.success
          ? { status: 'LAUNCHED', message: '🚀 Universal ATS application launched. Watch the live console for progress.' }
          : { status: 'ERROR', message: d.error || 'Failed to trigger application' }
      );
    } catch (e) {
      setDirectApplyReceipt({ status: 'ERROR', message: 'Network error: ' + e });
    } finally {
      setApplyingDirect(false);
    }
  };

  const handleOpenInChrome = async () => {
    const url = analyzed?.primaryUrl;
    if (!url) return alert("No link found to open.");
    try {
      await fetch('/api/chrome/open-portal', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ url })
      });
    } catch {
      window.open(url, '_blank');
    }
  };

  const handleSaveDraftToGmail = async () => {
    if (!emailTo) return alert("Please enter the recruiter email address.");
    setSavingDraft(true);
    setDraftResult(null);
    try {
      const res = await fetch('/api/save-draft', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          to_email: emailTo,
          subject: emailSubject,
          body: emailBody,
          company: analyzed?.company || '',
          role: analyzed?.roleGuess || ''
        })
      });
      const d = await res.json();
      if (d.success) setDraftResult(d.result || { message: "Draft saved into Gmail Drafts." });
      else alert("Failed to save draft: " + (d.error || d.message));
    } catch (err) {
      alert("Network error: " + err);
    } finally {
      setSavingDraft(false);
    }
  };

  const handleSendEmailNow = async () => {
    if (!emailTo) return alert("Please enter the recruiter email address.");
    if (!confirm(`Send this application email to ${emailTo}?`)) return;
    setSendingEmail(true);
    setSendResult(null);
    try {
      const res = await fetch('/api/send-email', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          to_email: emailTo,
          subject: emailSubject,
          body: emailBody,
          company: analyzed?.company || '',
          role: analyzed?.roleGuess || ''
        })
      });
      const d = await res.json();
      if (d.status === 'SENT' || d.success) setSendResult({ success: true, message: `Application email sent to ${emailTo}.` });
      else alert("Failed to send email: " + (d.message || d.error));
    } catch (err) {
      alert("Error sending email: " + err);
    } finally {
      setSendingEmail(false);
    }
  };

  const buildResume = async () => {
    if (jdText.trim().length < 40) return alert("Paste a fuller job description.");
    setBuildingResume(true);
    setResumeResult(null);
    try {
      const res = await fetch('/api/resume/tailor', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ job_description: jdText })
      });
      const d = await res.json();
      if (d.success) setResumeResult(d);
      else alert(d.error || 'Failed to build resume');
    } catch (e) {
      alert('Error: ' + e);
    } finally {
      setBuildingResume(false);
    }
  };

  return (
    <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
      {/* Paste input */}
      <div className="glass-card p-6 rounded-2xl space-y-4 h-fit">
        <div>
          <h3 className="font-bold text-base text-white flex items-center gap-2">
            <span>📋</span> Quick Paste &amp; Auto-Analyze Hiring Post
          </h3>
          <p className="text-xs text-slate-400 mt-1">
            Paste any LinkedIn post, WhatsApp/Telegram forward, career link or JD. The post is analysed live as you type - contacts, links, skills, role guess, email draft and DM pitch.
          </p>
        </div>

        <textarea
          rows={16}
          value={text}
          onChange={e => setText(e.target.value)}
          placeholder="Paste any LinkedIn post, WhatsApp/Telegram forward, company career link, or JD here..."
          className="w-full bg-slate-900 border border-white/10 rounded-xl p-3.5 text-xs text-white focus:outline-none focus:border-brand-500 font-mono custom-scrollbar"
        />

        <div className="flex items-center justify-between text-[11px] text-slate-500 font-mono">
          <span>{text.length.toLocaleString('en-IN')} characters</span>
          {text && <button onClick={() => setText('')} className="hover:text-slate-300 underline">Clear</button>}
        </div>

        <div className="p-3 rounded-xl bg-slate-900/60 border border-white/5 text-[11px] text-slate-400 leading-relaxed">
          <strong className="text-slate-300">What gets detected:</strong> recruiter emails, apply links, your matching skills, experience mismatch, duplicates against recent applications, company/recruiter name, location, and whether the post asks for CTC / notice details.
        </div>
      </div>

      {/* Resume builder from a pasted JD */}
      <div className="glass-card p-6 rounded-2xl space-y-3 h-fit">
        <div>
          <h3 className="font-bold text-base text-white flex items-center gap-2">
            <span>📄</span> Resume Builder from Job Description
          </h3>
          <p className="text-xs text-slate-400 mt-1">
            Paste a JD - a tailored resume is generated from your attached base resume.
          </p>
        </div>
        <textarea
          rows={6}
          value={jdText}
          onChange={e => setJdText(e.target.value)}
          placeholder="Paste the full job description here..."
          className="w-full bg-slate-900 border border-white/10 rounded-xl p-3 text-xs text-white focus:outline-none focus:border-brand-500 font-mono custom-scrollbar"
        />
        <button
          onClick={buildResume}
          disabled={buildingResume || jdText.trim().length < 40}
          className="w-full py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50 text-white font-semibold text-xs transition">
          {buildingResume ? '⏳ Generating tailored resume…' : '⚡ Generate Tailored Resume'}
        </button>
        {resumeResult && (
          <div className="p-3 rounded-xl bg-emerald-950/40 border border-emerald-500/30 text-xs space-y-2">
            <div className="text-emerald-300 font-semibold">✓ Resume generated</div>
            <div className="flex flex-wrap gap-2">
              <a href={`/api/resume/download?name=${encodeURIComponent(resumeResult.pdf)}`} className="px-2.5 py-1 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white font-semibold text-[11px]">⬇ PDF</a>
              <a href={`/api/resume/download?name=${encodeURIComponent(resumeResult.docx)}`} className="px-2.5 py-1 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 font-semibold text-[11px] border border-white/10">⬇ DOCX</a>
            </div>
            {resumeResult.keywords?.length > 0 && (
              <div className="text-[10px] text-slate-400 font-mono leading-relaxed">
                Keywords: {resumeResult.keywords.slice(0, 12).join(', ')}
              </div>
            )}
          </div>
        )}
      </div>

      {/* Live analysis */}
      <div className="space-y-6">
        {!analyzed ? (
          <div className="glass-card p-6 rounded-2xl border border-white/10 text-slate-500 text-xs italic p-12 text-center">
            Paste a hiring post on the left - the analysis appears here instantly.
          </div>
        ) : (
          <>
            <div className="glass-card p-6 rounded-2xl space-y-4 border border-brand-500/20">
              <div className="flex flex-wrap items-center gap-2">
                <span className={`text-[10px] px-2 py-0.5 rounded-full font-mono font-semibold border ${
                  analyzed.matchedSkills.length >= 2
                    ? 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30'
                    : 'bg-amber-500/15 text-amber-300 border-amber-500/30'
                }`}>
                  {analyzed.matchedSkills.length >= 2 ? 'Strong Fit' : 'Review Fit'} ({analyzed.matchedSkills.length} skills)
                </span>
                {analyzed.highExpWarning && (
                  <span className="text-[10px] px-2 py-0.5 rounded-full font-mono bg-rose-500/15 text-rose-300 border border-rose-500/30">
                    Asks {analyzed.minExp}+ yrs
                  </span>
                )}
                {analyzed.isDuplicate && (
                  <span className="text-[10px] px-2 py-0.5 rounded-full font-mono bg-amber-500/15 text-amber-300 border border-amber-500/30">
                    Already Applied / Tracked
                  </span>
                )}
                {analyzed.asksDetails && (
                  <span className="text-[10px] px-2 py-0.5 rounded-full font-mono bg-slate-800 text-slate-300 border border-white/10">
                    Asks CTC / notice details
                  </span>
                )}
              </div>

              <div>
                <div className="font-bold text-base text-white leading-snug">{analyzed.roleGuess}</div>
                <div className="text-xs text-slate-400 mt-0.5">
                  {analyzed.company !== 'your team' ? analyzed.company : 'Company not stated'}
                  {analyzed.firstName !== 'Hiring Team' ? ` · ${analyzed.firstName}` : ''}
                </div>
              </div>

              {analyzed.matchedSkills.length > 0 && (
                <div className="flex flex-wrap gap-1.5">
                  {analyzed.matchedSkills.map(s => (
                    <span key={s} className="text-[10px] px-2 py-0.5 rounded-full bg-slate-800 text-slate-300 border border-white/10 font-mono">{s}</span>
                  ))}
                </div>
              )}

              <div className="text-[11px] font-mono text-slate-400 space-y-0.5">
                <div>✉️ {analyzed.primaryEmail ? analyzed.emails.join(', ') : 'No email detected'}</div>
                <div className="break-all">🔗 {analyzed.primaryUrl || 'No link detected'}</div>
              </div>

              <div className="flex flex-wrap items-center gap-2">
                {analyzed.primaryUrl && (
                  <a href={analyzed.primaryUrl} target="_blank" rel="noreferrer"
                    className="px-3 py-2 rounded-xl bg-brand-600 hover:bg-brand-500 text-white text-xs font-semibold transition inline-flex items-center gap-1.5">
                    ↗ Open &amp; Apply
                  </a>
                )}
                {analyzed.primaryUrl && (
                  <button onClick={handleApplyNow} disabled={applyingDirect}
                    className="px-3 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-500 disabled:opacity-50 text-white text-xs font-semibold transition">
                    {applyingDirect ? 'Launching…' : '⚡ Apply via Universal ATS'}
                  </button>
                )}
                {analyzed.primaryEmail && (
                  <button onClick={prepareEmail}
                    className="px-3 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-semibold transition">
                    ✉️ Prepare Email Draft
                  </button>
                )}
                <button onClick={() => copy('email', analyzed.plainEmail)}
                  className="px-3 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-200 text-xs font-semibold transition border border-white/10">
                  {copied === 'email' ? '✓ Copied' : 'Copy Email'}
                </button>
                <button onClick={() => copy('dm', analyzed.dmPitch)}
                  className="px-3 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-200 text-xs font-semibold transition border border-white/10">
                  {copied === 'dm' ? '✓ Copied' : 'Copy DM Pitch'}
                </button>
                {analyzed.primaryUrl && (
                  <button onClick={handleOpenInChrome}
                    className="px-3 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-200 text-xs font-semibold transition border border-white/10">
                    Open in Chrome
                  </button>
                )}
              </div>

              {directApplyReceipt && (
                <div className="p-4 rounded-xl bg-slate-950 border border-brand-500/40 space-y-1.5 text-xs">
                  <div className="flex items-center justify-between">
                    <span className="font-bold text-white">Application Execution</span>
                    <span className="px-2 py-0.5 rounded text-[10px] font-mono font-semibold bg-emerald-500/20 text-emerald-300">{directApplyReceipt.status}</span>
                  </div>
                  <p className="text-slate-300 font-mono text-[11px]">{directApplyReceipt.message}</p>
                </div>
              )}

              <div className="p-3 rounded-xl bg-slate-900/60 border border-white/5 space-y-1">
                <div className="flex items-center justify-between">
                  <span className="text-[11px] font-semibold text-slate-300">DM pitch</span>
                  <button onClick={() => copy('dm2', analyzed.dmPitch)} className="text-[10px] text-brand-400 hover:text-brand-300 font-mono">
                    {copied === 'dm2' ? '✓ Copied' : 'Copy'}
                  </button>
                </div>
                <p className="text-[11px] text-slate-400 leading-relaxed">{analyzed.dmPitch}</p>
              </div>
            </div>

            {/* Email composer */}
            <div className="glass-card p-6 rounded-2xl space-y-4 border border-emerald-500/20">
              <button onClick={() => setShowEmail(!showEmail)} className="w-full flex items-center justify-between">
                <h4 className="font-bold text-sm text-white flex items-center gap-2">
                  <span>✉️</span> Recruiter Email Composer
                </h4>
                <span className="text-[11px] text-brand-400 font-mono">{showEmail ? 'Hide ▲' : 'Open ▼'}</span>
              </button>

              {showEmail && (
                <>
                  {draftResult && (
                    <div className="p-3 rounded-xl bg-emerald-950/60 border border-emerald-500/40 text-emerald-300 text-xs flex items-center justify-between gap-2">
                      <span>✅ Draft saved to Gmail Drafts.</span>
                      <a href="https://mail.google.com/mail/#drafts" target="_blank" rel="noreferrer" className="px-2.5 py-1 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white font-semibold text-[11px]">Open Drafts ↗</a>
                    </div>
                  )}
                  {sendResult && (
                    <div className="p-3 rounded-xl bg-blue-950/60 border border-blue-500/40 text-blue-300 text-xs">🚀 {sendResult.message}</div>
                  )}

                  <div className="space-y-3 text-xs">
                    <div>
                      <label className="block text-slate-400 font-medium mb-1">To (recruiter email)</label>
                      <input type="email" value={emailTo} onChange={e => setEmailTo(e.target.value)} placeholder="recruiter@company.com"
                        className="w-full bg-slate-900 border border-white/10 rounded-xl p-2.5 text-white focus:outline-none focus:border-brand-500 font-mono text-xs" />
                    </div>
                    <div>
                      <label className="block text-slate-400 font-medium mb-1">Subject</label>
                      <input type="text" value={emailSubject} onChange={e => setEmailSubject(e.target.value)}
                        className="w-full bg-slate-900 border border-white/10 rounded-xl p-2.5 text-white focus:outline-none focus:border-brand-500 text-xs font-semibold" />
                    </div>
                    <div>
                      <label className="block text-slate-400 font-medium mb-1">Body</label>
                      <textarea rows={8} value={emailBody} onChange={e => setEmailBody(e.target.value)}
                        className="w-full bg-slate-900 border border-white/10 rounded-xl p-3 text-white focus:outline-none focus:border-brand-500 text-xs font-mono leading-relaxed custom-scrollbar"></textarea>
                    </div>
                  </div>

                  <div className="flex flex-wrap items-center gap-2">
                    <button onClick={handleSaveDraftToGmail} disabled={savingDraft || !emailTo}
                      className="flex-1 py-2.5 rounded-xl bg-emerald-600 hover:bg-emerald-500 disabled:opacity-50 text-white font-semibold text-xs transition">
                      {savingDraft ? 'Saving…' : '💾 Save to Gmail Drafts'}
                    </button>
                    {emailTo && (
                      <a href={buildGmailComposeUrl(emailTo, emailSubject, emailBody)} target="_blank" rel="noreferrer"
                        className="px-4 py-2.5 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-200 font-semibold text-xs transition border border-white/10">
                        Open Gmail Compose ↗
                      </a>
                    )}
                    <button onClick={handleSendEmailNow} disabled={sendingEmail || !emailTo}
                      className="px-4 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50 text-white font-semibold text-xs transition">
                      {sendingEmail ? 'Sending…' : '🚀 Send Now'}
                    </button>
                  </div>
                </>
              )}
            </div>
          </>
        )}
      </div>
    </div>
  );
}

export default AiScannerView;
