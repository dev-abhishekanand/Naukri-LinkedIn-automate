import React, { useEffect, useRef, useState } from 'react';
import { JobItem, NavPage, PortalKey, StatusData, WorkspaceTab } from './types';
import { Sidebar } from './components/Sidebar';
import { OverviewPage } from './components/OverviewPage';
import { PortalWorkspace } from './components/PortalWorkspace';
import { JobPitchPage } from './components/JobPitchPage';
import { InterviewsPage } from './components/InterviewsPage';
import { AnalyzerPage } from './components/AnalyzerPage';
import { Naukri360Page } from './components/Naukri360Page';
import { PipelinePage } from './components/PipelinePage';
import { FreelancePage } from './components/FreelancePage';
import { ProfilePage } from './components/ProfilePage';

export default function App() {
  const [page, setPage] = useState<NavPage>('overview');
  const [wsTab, setWsTab] = useState<WorkspaceTab>('manual');
  const [scheduleOpen, setScheduleOpen] = useState(false);
  const [status, setStatus] = useState<StatusData | null>(null);

  const [headline, setHeadline] = useState('');
  const [roles, setRoles] = useState('');
  const [skills, setSkills] = useState('');
  const [exp, setExp] = useState('');
  const [saveMsg, setSaveMsg] = useState('');
  const [resumeMsg, setResumeMsg] = useState('');
  const [resumeLink, setResumeLink] = useState('');
  const [linkedinUrl, setLinkedinUrl] = useState('');
  const [githubUrl, setGithubUrl] = useState('');
  const [portfolioUrl, setPortfolioUrl] = useState('');
  const [geminiKey, setGeminiKey] = useState('');
  const [gmailUser, setGmailUser] = useState('');
  const [gmailPass, setGmailPass] = useState('');
  const [tgToken, setTgToken] = useState('');
  const [tgChat, setTgChat] = useState('');
  const [draftMsg, setDraftMsg] = useState('');
  const [copiedLink, setCopiedLink] = useState('');

  const [jpTab, setJpTab] = useState<'analyzer' | 'templates' | 'history'>('analyzer');
  const [jdText, setJdText] = useState('');
  const [jdImageB64, setJdImageB64] = useState('');
  const [jdImageMime, setJdImageMime] = useState('image/png');
  const [jpLoading, setJpLoading] = useState(false);
  const [jpError, setJpError] = useState('');
  const [jpResult, setJpResult] = useState<any>(null);
  const [tplCompany, setTplCompany] = useState('');
  const [tplRole, setTplRole] = useState('Frontend / React Developer');
  const [tplRecruiter, setTplRecruiter] = useState('');
  const [autoDraft, setAutoDraft] = useState(false);

  const [jobAge, setJobAge] = useState(2);
  const [maxApply, setMaxApply] = useState(25);
  const [locations, setLocations] = useState('');
  const [workMode, setWorkMode] = useState('');
  const [answersDraft, setAnswersDraft] = useState<Record<string, string>>({});

  const profileLoaded = useRef(false);
  const logsEndRef = useRef<HTMLPreElement | null>(null);

  const fetchStatus = async () => {
    try {
      const res = await fetch('/api/status');
      const data: StatusData = await res.json();
      setStatus(data);
      if (!profileLoaded.current && data.profile) {
        profileLoaded.current = true;
        setHeadline(data.profile.headline || '');
        setRoles((data.profile.target_roles || []).join(', '));
        setSkills((data.profile.skills || []).join(', '));
        setExp(data.profile.experience_years ? String(data.profile.experience_years) : '');
        setResumeLink(data.profile.resume_link || '');
        setLinkedinUrl(data.profile.linkedin_url || '');
        setGithubUrl(data.profile.github_url || '');
        setPortfolioUrl(data.profile.portfolio_url || '');
        setGeminiKey(data.profile.gemini_api_key || '');
        setGmailUser(data.profile.gmail_user || '');
        setGmailPass(data.profile.gmail_app_password || '');
        setTgToken(data.profile.telegram_bot_token || '');
        setTgChat(data.profile.telegram_chat_id || '');
      }
    } catch (e) {
      console.error(e);
    }
  };

  useEffect(() => {
    fetchStatus();
    const id = setInterval(fetchStatus, 2000);
    return () => clearInterval(id);
  }, []);

  useEffect(() => {
    if (logsEndRef.current) logsEndRef.current.scrollTop = logsEndRef.current.scrollHeight;
  }, [status?.logs]);

  const post = async (url: string, body?: any) => {
    await fetch(url, {
      method: 'POST',
      headers: body ? { 'Content-Type': 'application/json' } : undefined,
      body: body ? JSON.stringify(body) : undefined,
    });
    fetchStatus();
  };

  const runPortalApply = (portal: PortalKey) =>
    post(`/api/apply/${portal}`, { max_apply: maxApply, job_age: jobAge, locations, work_mode: workMode });

  const removeManual = (portal: PortalKey, url: string) =>
    post(portal === 'naukri' ? '/api/manual-jobs/remove' : `/api/${portal}/manual-jobs/remove`, { url });

  const submitAnswer = async (question: string) => {
    const ans = (answersDraft[question] || '').trim();
    if (!ans) return;
    await post('/api/questions/answer', { question, answer: ans });
    setAnswersDraft((prev) => {
      const next = { ...prev };
      delete next[question];
      return next;
    });
  };

  const uploadResume = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = async () => {
      const b64 = (reader.result as string).split(',')[1];
      await post('/api/naukri/resume', { filename: file.name, content_base64: b64 });
      setResumeMsg(`Updated to ${file.name}!`);
      setTimeout(() => setResumeMsg(''), 3000);
    };
    reader.readAsDataURL(file);
  };

  const saveProfile = async (e: React.FormEvent) => {
    e.preventDefault();
    const payload: any = {
      target_roles: roles.split(',').map((s) => s.trim()).filter(Boolean),
      skills: skills.split(',').map((s) => s.trim()).filter(Boolean),
      experience_years: parseFloat(exp) || 0,
      resume_link: resumeLink.trim(),
      linkedin_url: linkedinUrl.trim(),
      github_url: githubUrl.trim(),
      portfolio_url: portfolioUrl.trim(),
      gemini_api_key: geminiKey.trim(),
      gmail_user: gmailUser.trim(),
      gmail_app_password: gmailPass.trim(),
      telegram_bot_token: tgToken.trim(),
      telegram_chat_id: tgChat.trim(),
    };
    if (headline.trim()) payload.headline = headline.trim();
    await fetch('/api/profile', {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ profile: payload }),
    });
    setSaveMsg('Saved!');
    setTimeout(() => setSaveMsg(''), 2500);
  };

  const copyText = async (label: string, text: string) => {
    if (!text) return;
    await navigator.clipboard.writeText(text);
    setCopiedLink(label);
    setTimeout(() => setCopiedLink(''), 1500);
  };

  const handleJdImage = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setJdImageMime(file.type || 'image/png');
    const reader = new FileReader();
    reader.onload = () => setJdImageB64((reader.result as string).split(',')[1] || '');
    reader.readAsDataURL(file);
  };

  const runJobPitchAnalyze = async () => {
    setJpLoading(true);
    setJpError('');
    try {
      const res = await fetch('/api/jobpitch/analyze', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          jd_text: jdText,
          image_base64: jdImageB64,
          image_mime: jdImageMime,
          auto_draft: autoDraft,
        }),
      }).then((r) => r.json());
      if (!res.ok) setJpError(res.error || 'Analysis failed');
      else setJpResult(res.result);
      fetchStatus();
    } catch (err: any) {
      setJpError(err?.message || 'Network error');
    } finally {
      setJpLoading(false);
    }
  };

  const createGmailDraft = async (to: string, subject: string, body: string) => {
    setDraftMsg('');
    const res = await fetch('/api/jobpitch/gmail-draft', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ to, subject, body }),
    }).then((r) => r.json());
    setDraftMsg(res.ok ? res.message : res.error || 'Failed to create draft');
    setTimeout(() => setDraftMsg(''), 4000);
  };

  const openPitchForJob = (job: JobItem) => {
    setJdText(`Role: ${job.title}\nCompany: ${job.company}\nLink: ${job.url}`);
    setTplCompany(job.company);
    setTplRole(job.title);
    setJpTab('analyzer');
    setPage('jobpitch');
  };

  const getPortalData = (p: PortalKey) => {
    if (p === 'naukri') return { appliedToday: status?.applied_today ?? 0, applied: status?.applied_jobs || [], manual: status?.manual_jobs || [], tracker: status?.daily_tracker || [] };
    if (p === 'linkedin') return { appliedToday: status?.linkedin_applied_today ?? 0, applied: status?.linkedin_applied_jobs || [], manual: status?.linkedin_manual_jobs || [], tracker: status?.linkedin_daily_tracker || [] };
    if (p === 'instahyre') return { appliedToday: status?.instahyre_applied_today ?? 0, applied: status?.instahyre_applied_jobs || [], manual: status?.instahyre_manual_jobs || [], tracker: status?.instahyre_daily_tracker || [] };
    return { appliedToday: status?.hirist_applied_today ?? 0, applied: status?.hirist_applied_jobs || [], manual: status?.hirist_manual_jobs || [], tracker: status?.hirist_daily_tracker || [] };
  };

  const isRunning = status?.is_running ?? false;
  const totalToday = (['naukri', 'linkedin', 'instahyre', 'hirist'] as PortalKey[]).reduce((s, p) => s + getPortalData(p).appliedToday, 0);
  const totalManual = (['naukri', 'linkedin', 'instahyre', 'hirist'] as PortalKey[]).reduce((s, p) => s + getPortalData(p).manual.length, 0);

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 flex flex-col md:flex-row">
      <Sidebar
        page={page}
        setPage={setPage}
        onSelectPortal={(p) => { setPage(p); setWsTab('manual'); }}
        status={status}
        totalToday={totalToday}
        getPortalAppliedToday={(p) => getPortalData(p).appliedToday}
        quickLinks={[
          { label: 'Resume', val: resumeLink },
          { label: 'LinkedIn', val: linkedinUrl },
          { label: 'GitHub', val: githubUrl },
          { label: 'Website', val: portfolioUrl },
        ]}
        copiedLink={copiedLink}
        copyText={copyText}
      />

      <main className="flex-1 min-w-0 px-5 py-6 md:px-8 max-w-7xl mx-auto w-full space-y-6">
        {page === 'overview' && (
          <OverviewPage
            status={status}
            totalToday={totalToday}
            totalManual={totalManual}
            isRunning={isRunning}
            post={post}
            runPortalApply={runPortalApply}
            onOpenPortal={(p) => { setPage(p); setWsTab('manual'); }}
            onNavigate={(p) => setPage(p)}
            onOpenSchedule={() => setScheduleOpen(true)}
            getPortalData={getPortalData}
            logsEndRef={logsEndRef}
          />
        )}

        {page === 'analyzer' && (
          <AnalyzerPage
            status={status}
            onNavigate={(p) => setPage(p)}
            onRefresh={fetchStatus}
            runPortalApply={runPortalApply}
            post={post}
            copyText={copyText}
          />
        )}

        {page === 'naukri360' && (
          <Naukri360Page
            status={status}
            onRefresh={fetchStatus}
            post={post}
          />
        )}

        {page === 'interviews' && (
          <InterviewsPage
            interviews={status?.interviews || []}
            offers={status?.offers || []}
            scanMeta={status?.interview_scan_meta}
            onRefresh={fetchStatus}
            onOpenPitch={(company, role, contextText) => {
              setJdText(contextText);
              setTplCompany(company);
              setTplRole(role);
              setJpTab('analyzer');
              setPage('jobpitch');
            }}
          />
        )}

        {page === 'pipeline' && (
          <PipelinePage
            crmJobs={status?.crm_jobs || []}
            atsWatchlist={status?.ats_watchlist || []}
            atsJobs={status?.ats_radar_jobs || []}
            contacts={status?.contacts || []}
            onRefresh={fetchStatus}
            onOpenPitch={(company, role, contextText) => {
              setJdText(contextText);
              setTplCompany(company);
              setTplRole(role);
              setJpTab('analyzer');
              setPage('jobpitch');
            }}
            copyText={copyText}
          />
        )}

        {page === 'freelance' && (
          <FreelancePage
            leads={status?.freelance_leads || []}
            tasks={status?.freelance_tasks || []}
            channels={status?.freelance_channels || []}
            portfolio={status?.freelance_portfolio}
            remoteJobs={status?.freelance_remote_jobs || []}
            telegramReady={status?.telegram_ready}
            onRefresh={fetchStatus}
            copyText={copyText}
          />
        )}

        {(page === 'naukri' || page === 'linkedin' || page === 'instahyre' || page === 'hirist') && (
          <PortalWorkspace
            portal={page}
            status={status}
            wsTab={wsTab}
            setWsTab={setWsTab}
            isRunning={isRunning}
            jobAge={jobAge}
            setJobAge={setJobAge}
            maxApply={maxApply}
            setMaxApply={setMaxApply}
            locations={locations}
            setLocations={setLocations}
            workMode={workMode}
            setWorkMode={setWorkMode}
            answersDraft={answersDraft}
            setAnswersDraft={setAnswersDraft}
            post={post}
            runPortalApply={runPortalApply}
            removeManual={removeManual}
            openPitchForJob={openPitchForJob}
            submitAnswer={submitAnswer}
            portalData={getPortalData(page)}
            logsEndRef={logsEndRef}
          />
        )}

        {page === 'jobpitch' && (
          <JobPitchPage
            status={status}
            jpTab={jpTab}
            setJpTab={setJpTab}
            jdText={jdText}
            setJdText={setJdText}
            jdImageB64={jdImageB64}
            setJdImageB64={setJdImageB64}
            jpLoading={jpLoading}
            jpError={jpError}
            jpResult={jpResult}
            setJpResult={setJpResult}
            draftMsg={draftMsg}
            autoDraft={autoDraft}
            setAutoDraft={setAutoDraft}
            tplCompany={tplCompany}
            setTplCompany={setTplCompany}
            tplRole={tplRole}
            setTplRole={setTplRole}
            tplRecruiter={tplRecruiter}
            setTplRecruiter={setTplRecruiter}
            exp={exp}
            resumeLink={resumeLink}
            handleJdImage={handleJdImage}
            runJobPitchAnalyze={runJobPitchAnalyze}
            createGmailDraft={createGmailDraft}
            copyText={copyText}
            post={post}
          />
        )}

        {page === 'profile' && (
          <ProfilePage
            status={status}
            onRefresh={fetchStatus}
            resumeMsg={resumeMsg}
            saveMsg={saveMsg}
            uploadResume={uploadResume}
            saveProfile={saveProfile}
            headline={headline}
            setHeadline={setHeadline}
            roles={roles}
            setRoles={setRoles}
            exp={exp}
            setExp={setExp}
            skills={skills}
            setSkills={setSkills}
            resumeLink={resumeLink}
            setResumeLink={setResumeLink}
            linkedinUrl={linkedinUrl}
            setLinkedinUrl={setLinkedinUrl}
            githubUrl={githubUrl}
            setGithubUrl={setGithubUrl}
            portfolioUrl={portfolioUrl}
            setPortfolioUrl={setPortfolioUrl}
            geminiKey={geminiKey}
            setGeminiKey={setGeminiKey}
            gmailUser={gmailUser}
            setGmailUser={setGmailUser}
            gmailPass={gmailPass}
            setGmailPass={setGmailPass}
            tgToken={tgToken}
            setTgToken={setTgToken}
            tgChat={tgChat}
            setTgChat={setTgChat}
          />
        )}
      </main>

      {scheduleOpen && (
        <div
          onClick={() => setScheduleOpen(false)}
          className="fixed inset-0 z-50 bg-black/70 backdrop-blur-sm flex items-center justify-center p-4"
        >
          <div
            onClick={(e) => e.stopPropagation()}
            className="bg-slate-900 border border-white/10 rounded-2xl max-w-lg w-full p-5 space-y-4 shadow-2xl"
          >
            <div className="flex items-center justify-between">
              <div>
                <h2 className="text-base font-semibold">Daily Automation Pipeline (IST)</h2>
                <p className="text-xs text-slate-400">Runs automatically when server is active</p>
              </div>
              <button onClick={() => setScheduleOpen(false)} className="px-2.5 py-1 rounded-lg bg-slate-800 hover:bg-slate-700 text-xs">
                Close
              </button>
            </div>
            <div className="space-y-2">
              {(status?.scheduler?.slots || []).map((slot, idx) => (
                <div key={slot.time} className="flex items-center justify-between bg-slate-950 border border-white/10 rounded-lg px-3 py-2 text-xs">
                  <span className="font-semibold text-indigo-400">{idx + 1}. {slot.time}</span>
                  <span className="text-slate-200">{slot.label}</span>
                </div>
              ))}
            </div>
            <div className="flex justify-end pt-1">
              <button
                onClick={() => post('/api/scheduler/toggle')}
                className={`px-3.5 py-1.5 rounded-lg text-xs font-semibold ${
                  status?.scheduler?.enabled
                    ? 'bg-emerald-500/20 text-emerald-300 border border-emerald-500/30'
                    : 'bg-slate-800 text-slate-400 border border-white/10'
                }`}
              >
                {status?.scheduler?.enabled ? 'Auto-Schedule: ON' : 'Auto-Schedule: OFF'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
