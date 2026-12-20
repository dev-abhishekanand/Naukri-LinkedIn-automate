import React from 'react';
import { StatusData } from '../types';

interface ProfilePageProps {
  status: StatusData | null;
  resumeMsg: string;
  saveMsg: string;
  uploadResume: (e: React.ChangeEvent<HTMLInputElement>) => void;
  saveProfile: (e: React.FormEvent) => void;
  headline: string;
  setHeadline: (s: string) => void;
  roles: string;
  setRoles: (s: string) => void;
  exp: string;
  setExp: (s: string) => void;
  skills: string;
  setSkills: (s: string) => void;
  resumeLink: string;
  setResumeLink: (s: string) => void;
  linkedinUrl: string;
  setLinkedinUrl: (s: string) => void;
  githubUrl: string;
  setGithubUrl: (s: string) => void;
  portfolioUrl: string;
  setPortfolioUrl: (s: string) => void;
  geminiKey: string;
  setGeminiKey: (s: string) => void;
  gmailUser: string;
  setGmailUser: (s: string) => void;
  gmailPass: string;
  setGmailPass: (s: string) => void;
  tgToken: string;
  setTgToken: (s: string) => void;
  tgChat: string;
  setTgChat: (s: string) => void;
}

export const ProfilePage: React.FC<ProfilePageProps> = ({
  status,
  resumeMsg,
  saveMsg,
  uploadResume,
  saveProfile,
  headline,
  setHeadline,
  roles,
  setRoles,
  exp,
  setExp,
  skills,
  setSkills,
  resumeLink,
  setResumeLink,
  linkedinUrl,
  setLinkedinUrl,
  githubUrl,
  setGithubUrl,
  portfolioUrl,
  setPortfolioUrl,
  geminiKey,
  setGeminiKey,
  gmailUser,
  setGmailUser,
  gmailPass,
  setGmailPass,
  tgToken,
  setTgToken,
  tgChat,
  setTgChat,
}) => (
  <div className="space-y-6 max-w-3xl">
    <div>
      <h1 className="text-xl font-semibold">Profile & Resume Settings</h1>
      <p className="text-xs text-slate-400">Manage your base PDF resume and `profile.yaml` keywords.</p>
    </div>

    <div className="bg-slate-900/70 border border-white/10 rounded-xl p-5 flex flex-wrap items-center justify-between gap-4">
      <div>
        <div className="text-xs text-slate-400">Active Base Resume</div>
        <div className="text-sm font-semibold mt-0.5">
          {status?.resume_info?.filename || 'Abhishek_Anand_Resume.pdf'}
        </div>
        <div className="text-xs text-slate-400 mt-0.5">
          {status?.resume_info?.size_kb ? `${status.resume_info.size_kb} KB • ` : ''}
          Updated: {status?.resume_info?.updated_at || 'Unknown'}
        </div>
      </div>
      <div className="flex items-center gap-3">
        {resumeMsg && <span className="text-xs text-emerald-400">{resumeMsg}</span>}
        <label className="cursor-pointer px-4 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 text-xs font-medium border border-white/10">
          Replace Base PDF
          <input type="file" accept=".pdf" onChange={uploadResume} className="hidden" />
        </label>
      </div>
    </div>

    <form onSubmit={saveProfile} className="bg-slate-900/70 border border-white/10 rounded-xl p-5 space-y-4">
      <div className="flex items-center justify-between">
        <h2 className="text-sm font-semibold">Keywords & Integrations (profile.yaml)</h2>
        {saveMsg && <span className="text-xs text-emerald-400">{saveMsg}</span>}
      </div>
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-sm">
        <div className="sm:col-span-2">
          <label className="block text-xs text-slate-400 mb-1">Custom Headline (optional)</label>
          <input
            value={headline}
            onChange={(e) => setHeadline(e.target.value)}
            className="w-full bg-slate-950 border border-white/10 rounded-lg px-3 py-2"
          />
        </div>
        <div>
          <label className="block text-xs text-slate-400 mb-1">Target Roles (comma-separated)</label>
          <input
            value={roles}
            onChange={(e) => setRoles(e.target.value)}
            className="w-full bg-slate-950 border border-white/10 rounded-lg px-3 py-2"
          />
        </div>
        <div>
          <label className="block text-xs text-slate-400 mb-1">Experience (years)</label>
          <input
            type="number"
            step="0.5"
            value={exp}
            onChange={(e) => setExp(e.target.value)}
            className="w-full bg-slate-950 border border-white/10 rounded-lg px-3 py-2"
          />
        </div>
        <div className="sm:col-span-2">
          <label className="block text-xs text-slate-400 mb-1">Core Skills (comma-separated)</label>
          <input
            value={skills}
            onChange={(e) => setSkills(e.target.value)}
            className="w-full bg-slate-950 border border-white/10 rounded-lg px-3 py-2"
          />
        </div>
        <div>
          <label className="block text-xs text-slate-400 mb-1">Resume Drive/Public Link</label>
          <input
            value={resumeLink}
            onChange={(e) => setResumeLink(e.target.value)}
            className="w-full bg-slate-950 border border-white/10 rounded-lg px-3 py-2"
          />
        </div>
        <div>
          <label className="block text-xs text-slate-400 mb-1">LinkedIn URL</label>
          <input
            value={linkedinUrl}
            onChange={(e) => setLinkedinUrl(e.target.value)}
            className="w-full bg-slate-950 border border-white/10 rounded-lg px-3 py-2"
          />
        </div>
        <div>
          <label className="block text-xs text-slate-400 mb-1">GitHub URL</label>
          <input
            value={githubUrl}
            onChange={(e) => setGithubUrl(e.target.value)}
            className="w-full bg-slate-950 border border-white/10 rounded-lg px-3 py-2"
          />
        </div>
        <div>
          <label className="block text-xs text-slate-400 mb-1">Portfolio / Website URL</label>
          <input
            value={portfolioUrl}
            onChange={(e) => setPortfolioUrl(e.target.value)}
            className="w-full bg-slate-950 border border-white/10 rounded-lg px-3 py-2"
          />
        </div>
        <div className="sm:col-span-2">
          <label className="block text-xs text-slate-400 mb-1">Gemini API Key (for JobPitch AI)</label>
          <input
            type="password"
            value={geminiKey}
            onChange={(e) => setGeminiKey(e.target.value)}
            placeholder="AIza..."
            className="w-full bg-slate-950 border border-white/10 rounded-lg px-3 py-2"
          />
        </div>
        <div>
          <label className="block text-xs text-slate-400 mb-1">Gmail Address (Drafts & Digest)</label>
          <input
            value={gmailUser}
            onChange={(e) => setGmailUser(e.target.value)}
            placeholder="you@gmail.com"
            className="w-full bg-slate-950 border border-white/10 rounded-lg px-3 py-2"
          />
        </div>
        <div>
          <label className="block text-xs text-slate-400 mb-1">Gmail App Password (16-char)</label>
          <input
            type="password"
            value={gmailPass}
            onChange={(e) => setGmailPass(e.target.value)}
            className="w-full bg-slate-950 border border-white/10 rounded-lg px-3 py-2"
          />
        </div>
        <div>
          <label className="block text-xs text-slate-400 mb-1">Telegram Bot Token (Digest)</label>
          <input
            type="password"
            value={tgToken}
            onChange={(e) => setTgToken(e.target.value)}
            className="w-full bg-slate-950 border border-white/10 rounded-lg px-3 py-2"
          />
        </div>
        <div>
          <label className="block text-xs text-slate-400 mb-1">Telegram Chat ID (Digest)</label>
          <input
            value={tgChat}
            onChange={(e) => setTgChat(e.target.value)}
            className="w-full bg-slate-950 border border-white/10 rounded-lg px-3 py-2"
          />
        </div>
      </div>
      <button type="submit" className="px-4 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-sm font-medium">
        Save Profile
      </button>
    </form>
  </div>
);
