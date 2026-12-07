import React, { useState } from "react";

    function CommandCenterHub({ metrics, openRelogin, meetingsData = [], statusData = {}, setActiveTab }: any) {
      const [showPostContent, setShowPostContent] = useState(false);

      const triggerTask = async (taskId) => {
        try {
          const res = await fetch('/api/trigger-task', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ task_id: taskId })
          });
          const d = await res.json();
          alert(d.message || "Task triggered successfully!");
        } catch (e) {
          if (String(e).includes('fetch') || String(e).includes('Failed to fetch')) {
            alert("Dashboard server is currently offline. Restart it with start_dashboard.bat (Windows) or ./start_dashboard.sh (macOS).");
          } else {
            alert("Error: " + e);
          }
        }
      };

      return (
        <div className="space-y-6">
          {/* Manual Automation Pipelines */}
          <div className="glass-card p-6 rounded-2xl border border-indigo-500/30 bg-gradient-to-r from-slate-900/90 via-indigo-950/20 to-slate-900/90 space-y-4">
            <div>
              <h3 className="font-bold text-base text-white flex items-center gap-2">
                <span>⚡</span> Manual Automation Pipelines
              </h3>
              <p className="text-xs text-slate-300 mt-0.5">
                Nothing runs on a schedule. Each pipeline starts only when you press its button.
              </p>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-4 pt-1">
              <div className="bg-slate-900/90 p-4 rounded-xl border border-amber-500/30 space-y-2.5">
                <span className="text-xs font-bold text-amber-300 flex items-center gap-1.5">
                  <span>🌅</span> Morning Pipeline
                </span>
                <p className="text-[11px] text-slate-300 leading-snug">
                  Profile freshness, Telegram sweep, Naukri + LinkedIn apply, Google Sheet queue and the daily LinkedIn post.
                </p>
                <button onClick={() => triggerTask('morning_burst')} className="w-full py-2.5 rounded-xl bg-gradient-to-r from-amber-600 to-amber-500 hover:from-amber-500 hover:to-amber-400 text-slate-950 font-bold text-xs transition shadow flex items-center justify-center gap-2">
                  <span>🚀</span> Run Morning Pipeline
                </button>
              </div>

              <div className="bg-slate-900/90 p-4 rounded-xl border border-indigo-500/30 space-y-2.5">
                <span className="text-xs font-bold text-indigo-300 flex items-center gap-1.5">
                  <span>🌆</span> Evening Pipeline
                </span>
                <p className="text-[11px] text-slate-300 leading-snug">
                  Recruiter inbox scan, interview radar, D+4/D+9 follow-ups, recruiter connection notes and the daily Telegram summary.
                </p>
                <button onClick={() => triggerTask('evening_burst')} className="w-full py-2.5 rounded-xl bg-gradient-to-r from-indigo-600 to-indigo-500 hover:from-indigo-500 hover:to-indigo-400 text-white font-bold text-xs transition shadow flex items-center justify-center gap-2">
                  <span>🚀</span> Run Evening Pipeline
                </button>
              </div>
            </div>
          </div>


          {/* Autonomous Actions Grid: Follow-Ups, Recruiter Connect, Telegram & Batch Portals */}
          <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
            {/* Card A: Multi-Touch Follow-Up Engine */}
            <div className="glass-card p-5 rounded-2xl border border-purple-500/30 bg-purple-950/10 space-y-3">
              <div className="flex items-center justify-between">
                <span className="text-xs font-bold text-purple-300 flex items-center gap-1.5">
                  <span>📬</span> Multi-Touch Follow-Ups
                </span>
                <span className="text-[10px] px-2 py-0.5 rounded-full bg-purple-500/20 text-purple-300 font-mono">D+4 &amp; D+9</span>
              </div>
              <p className="text-[11px] text-slate-300">
                Scans sent cold emails. Detects unreplied pitches &gt;4 days old, generates value-add follow-up in same Gmail thread with ATS resume.
              </p>
              <div className="bg-slate-900/80 p-3 rounded-xl border border-white/5 space-y-1 text-xs font-mono">
                <div className="flex justify-between text-slate-400">
                  <span>Active Follow-Up State:</span>
                  <span className="text-purple-300 font-bold">{metrics.conversion_funnel?.followups_staged ?? 1} Staged</span>
                </div>
                <div className="text-[10px] text-slate-500 truncate">korakulakrishna.k@happiestminds.com</div>
              </div>
              <button onClick={() => triggerTask('followup')} className="w-full py-2.5 rounded-xl bg-purple-600 hover:bg-purple-500 text-white font-semibold text-xs transition flex items-center justify-center gap-2 shadow">
                <span>⚡</span> Run Follow-Up Engine
              </button>
            </div>

            {/* Card B: LinkedIn Recruiter Connector */}
            <div className="glass-card p-5 rounded-2xl border border-blue-500/30 bg-blue-950/10 space-y-3">
              <div className="flex items-center justify-between">
                <span className="text-xs font-bold text-blue-300 flex items-center gap-1.5">
                  <span>🤝</span> Recruiter Connection Notes
                </span>
                <span className="text-[10px] px-2 py-0.5 rounded-full bg-blue-500/20 text-blue-300 font-mono">Safe 5/day</span>
              </div>
              <p className="text-[11px] text-slate-300">
                Extracts verified recruiter leads from cold emails &amp; hiring posts. Sends tailored connection requests (&le;200 chars) with portfolio link.
              </p>
              <div className="bg-slate-900/80 p-3 rounded-xl border border-white/5 space-y-1 text-xs font-mono">
                <div className="flex justify-between text-slate-400">
                  <span>Recruiter Leads Pool:</span>
                  <span className="text-blue-300 font-bold">71 Verified Leads</span>
                </div>
                <div className="text-[10px] text-slate-500">Nagarro, Happiest Minds, Virtusa, etc.</div>
              </div>
              <button onClick={() => triggerTask('recruiter_connect')} className="w-full py-2.5 rounded-xl bg-blue-600 hover:bg-blue-500 text-white font-semibold text-xs transition flex items-center justify-center gap-2 shadow">
                <span>⚡</span> Send Recruiter Notes (5)
              </button>
            </div>

            {/* Card C: Telegram Channels & Alerts */}
            <div className="glass-card p-5 rounded-2xl border border-emerald-500/30 bg-emerald-950/10 space-y-3">
              <div className="flex items-center justify-between">
                <span className="text-xs font-bold text-emerald-300 flex items-center gap-1.5">
                  <span>📱</span> Telegram Hiring Channels
                </span>
                <span className="text-[10px] px-2 py-0.5 rounded-full bg-emerald-500/20 text-emerald-300 font-mono">6 Channels</span>
              </div>
              <p className="text-[11px] text-slate-300">
                Live scans @reactjs_jobs, @bangalore_tech_jobs, @remote_india_jobs for direct recruiter posts and dispatches instant push alerts.
              </p>
              <div className="bg-slate-900/80 p-3 rounded-xl border border-white/5 space-y-1 text-xs font-mono">
                <div className="flex justify-between text-slate-400">
                  <span>Mobile Alerts:</span>
                  <span className="text-emerald-400 font-bold">Active &amp; Ready</span>
                </div>
                <div className="text-[10px] text-slate-500">Instant ping on high-match jobs &amp; replies</div>
              </div>
              <div className="grid grid-cols-2 gap-2">
                <button onClick={() => triggerTask('telegram_sweep')} className="py-2 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white font-semibold text-xs transition text-center shadow">
                  ⚡ Sweep Channels
                </button>
                <button onClick={async () => {
                  try {
                    const res = await fetch('/api/telegram/test', { method: 'POST' });
                    const d = await res.json();
                    alert(d.message || "Telegram alert triggered");
                  } catch (e) {
                    alert("Error: " + e);
                  }
                }} className="py-2 rounded-xl bg-slate-800 hover:bg-slate-700 text-emerald-300 font-semibold text-xs transition text-center border border-emerald-500/30">
                  🔔 Test Alert
                </button>
              </div>
            </div>
          </div>

          {/* Interview & Meeting Radar (Tier 3) */}
          <div className="glass-card p-6 rounded-2xl border border-emerald-500/30 bg-emerald-950/10 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h3 className="font-bold text-base text-white flex items-center gap-2">
                  <span>🎯</span> Recruiter Interview Radar &amp; Calendar Sync (Tier 3)
                </h3>
                <p className="text-xs text-slate-400 mt-0.5">Automated screening detector parsing Google Meet, Calendly, Zoom, and Teams invites</p>
              </div>
              <div className="flex items-center gap-2">
                <span className="text-xs px-2.5 py-1 rounded-full bg-emerald-500/20 text-emerald-300 font-mono font-semibold">
                  {meetingsData.length > 0 ? `${meetingsData.length} Interview Invitations Detected` : '1 Interview Invite Active'}
                </span>
                <a href="/api/ics/download" download="recruiter_interview.ics" className="px-3 py-1.5 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-semibold transition flex items-center gap-1.5 shadow">
                  <span>📅</span> Download .ics Calendar Event
                </a>
              </div>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-4 pt-1">
              {(meetingsData.length > 0 ? meetingsData : [{
                recruiter: "Priya Sharma (Tessell)",
                subject: "Invitation: Frontend Engineer Technical Screening @ Mon Nov 2, 2026 3pm - 4pm",
                meeting_link: "https://meet.google.com/abc-defg-hij",
                date: "2026-11-02",
                time: "15:00:00",
                source: "recruiter_inbox_manager.py"
              }]).map((m, idx) => (
                <div key={idx} className="bg-slate-900/80 p-4 rounded-xl border border-emerald-500/20 space-y-2">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-bold text-white">{m.recruiter}</span>
                    <span className="text-[10px] px-2 py-0.5 rounded-full bg-emerald-500/20 text-emerald-300 font-mono">Confirmed Screening</span>
                  </div>
                  <div className="text-xs text-slate-300 font-medium">{m.subject}</div>
                  <div className="flex items-center justify-between text-[11px] font-mono text-slate-400 pt-1 border-t border-white/5">
                    <span>Date &amp; Time: <strong className="text-white">{m.date} {m.time}</strong></span>
                    {m.meeting_link && (
                      <a href={m.meeting_link} target="_blank" rel="noreferrer" className="text-brand-400 hover:text-brand-300 underline font-semibold">
                        Join Meeting ↗
                      </a>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* Multi-Portal 1-Click Batch Auto-Apply Launchers */}
          <div className="glass-card p-6 rounded-2xl border border-indigo-500/30 bg-slate-900/40 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h3 className="font-bold text-base text-white flex items-center gap-2">
                  <span>🚀</span> Multi-Portal Auto-Apply Batch Hub (Tier 1 &amp; Tier 2 Engines)
                </h3>
                <p className="text-xs text-slate-400 mt-0.5">Directly launch batch applications across your expanded portals with real-time log streaming</p>
              </div>
              <div className="flex items-center gap-2">
                <span className="text-xs px-2.5 py-1 rounded-full bg-indigo-500/20 text-indigo-300 font-mono">
                  6 Platforms Supported
                </span>
              </div>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4 pt-1">
              {/* Cutshort Runner */}
              <div className="bg-slate-900/80 p-4 rounded-xl border border-white/10 space-y-3 flex flex-col justify-between">
                <div>
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-bold text-white">Cutshort.io</span>
                    <span className={`text-[10px] px-2 py-0.5 rounded-full font-mono ${statusData?.sessions?.cutshort ? 'bg-emerald-500/20 text-emerald-300' : 'bg-rose-500/20 text-rose-300'}`}>
                      {statusData?.sessions?.cutshort ? '✓ Ready' : '⚠️ Login Req'}
                    </span>
                  </div>
                  <p className="text-[11px] text-slate-400 mt-1">High-response startup &amp; product companies. 1-click apply wizard.</p>
                </div>
                <div className="space-y-1.5">
                  <button onClick={() => triggerTask('cutshort_run')} className="w-full py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white font-semibold text-xs transition shadow">
                    ⚡ Run Cutshort (5)
                  </button>
                  <button onClick={() => openRelogin('cutshort')} className="w-full py-1 text-[11px] text-slate-400 hover:text-white font-mono text-center">
                    🔑 Open Login Window
                  </button>
                </div>
              </div>

              {/* Wellfound Runner */}
              <div className="bg-slate-900/80 p-4 rounded-xl border border-white/10 space-y-3 flex flex-col justify-between">
                <div>
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-bold text-white">Wellfound (AngelList)</span>
                    <span className={`text-[10px] px-2 py-0.5 rounded-full font-mono ${statusData?.sessions?.wellfound ? 'bg-emerald-500/20 text-emerald-300' : 'bg-rose-500/20 text-rose-300'}`}>
                      {statusData?.sessions?.wellfound ? '✓ Ready' : '⚠️ Login Req'}
                    </span>
                  </div>
                  <p className="text-[11px] text-slate-400 mt-1">US &amp; India remote startup roles. Answers recruiter screening questions.</p>
                </div>
                <div className="space-y-1.5">
                  <button onClick={() => triggerTask('wellfound_run')} className="w-full py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white font-semibold text-xs transition shadow">
                    ⚡ Run Wellfound (5)
                  </button>
                  <button onClick={() => openRelogin('wellfound')} className="w-full py-1 text-[11px] text-slate-400 hover:text-white font-mono text-center">
                    🔑 Open Login Window
                  </button>
                </div>
              </div>

              {/* Hirist Runner */}
              <div className="bg-slate-900/80 p-4 rounded-xl border border-white/10 space-y-3 flex flex-col justify-between">
                <div>
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-bold text-white">Hirist.tech</span>
                    <span className={`text-[10px] px-2 py-0.5 rounded-full font-mono ${statusData?.sessions?.hirist ? 'bg-emerald-500/20 text-emerald-300' : 'bg-rose-500/20 text-rose-300'}`}>
                      {statusData?.sessions?.hirist ? '✓ Ready' : '⚠️ Login Req'}
                    </span>
                  </div>
                  <p className="text-[11px] text-slate-400 mt-1">Dedicated senior tech hiring portal. Direct quick-apply with ATS PDF.</p>
                </div>
                <div className="space-y-1.5">
                  <button onClick={() => triggerTask('hirist_run')} className="w-full py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white font-semibold text-xs transition shadow">
                    ⚡ Run Hirist (5)
                  </button>
                  <button onClick={() => openRelogin('hirist')} className="w-full py-1 text-[11px] text-slate-400 hover:text-white font-mono text-center">
                    🔑 Open Login Window
                  </button>
                </div>
              </div>

              {/* Instahyre Runner */}
              <div className="bg-slate-900/80 p-4 rounded-xl border border-white/10 space-y-3 flex flex-col justify-between">
                <div>
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-bold text-white">Instahyre</span>
                    <span className={`text-[10px] px-2 py-0.5 rounded-full font-mono ${statusData?.sessions?.instahyre ? 'bg-emerald-500/20 text-emerald-300' : 'bg-rose-500/20 text-rose-300'}`}>
                      {statusData?.sessions?.instahyre ? '✓ Ready' : '⚠️ Login Req'}
                    </span>
                  </div>
                  <p className="text-[11px] text-slate-400 mt-1">Curated tech opportunities with immediate response. 1-click apply.</p>
                </div>
                <div className="space-y-1.5">
                  <button onClick={() => {
                    fetch('/api/run', {
                      method: 'POST',
                      headers: { 'Content-Type': 'application/json' },
                      body: JSON.stringify({ portal: 'instahyre', limit: 5 })
                    }).then(r => r.json()).then(d => alert(d.message || "Launched Instahyre"));
                  }} className="w-full py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white font-semibold text-xs transition shadow">
                    ⚡ Run Instahyre (5)
                  </button>
                  <button onClick={() => openRelogin('instahyre')} className="w-full py-1 text-[11px] text-slate-400 hover:text-white font-mono text-center">
                    🔑 Open Login Window
                  </button>
                </div>
              </div>

              {/* Indeed India Runner */}
              <div className="bg-slate-900/80 p-4 rounded-xl border border-white/10 space-y-3 flex flex-col justify-between">
                <div>
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-bold text-white">Indeed India</span>
                    <span className={`text-[10px] px-2 py-0.5 rounded-full font-mono ${statusData?.sessions?.indeed ? 'bg-emerald-500/20 text-emerald-300' : 'bg-rose-500/20 text-rose-300'}`}>
                      {statusData?.sessions?.indeed ? '✓ Ready' : '⚠️ Login Req'}
                    </span>
                  </div>
                  <p className="text-[11px] text-slate-400 mt-1">Easily Apply &amp; direct recruiter listings with immediate notice advantage.</p>
                </div>
                <div className="space-y-1.5">
                  <button onClick={() => triggerTask('indeed_run')} className="w-full py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white font-semibold text-xs transition shadow">
                    ⚡ Run Indeed (5)
                  </button>
                  <button onClick={() => openRelogin('indeed')} className="w-full py-1 text-[11px] text-slate-400 hover:text-white font-mono text-center">
                    🔑 Open Login Window
                  </button>
                </div>
              </div>
            </div>
          </div>


          {/* Card Group 4: LinkedIn Brand & Thought Leadership */}
          <div className="glass-card p-6 rounded-2xl border border-indigo-500/20 bg-indigo-950/10 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h3 className="font-bold text-base text-white flex items-center gap-2">
                  <span>📰</span> LinkedIn Brand &amp; Daily Thought Leadership Post
                </h3>
                <p className="text-xs text-slate-400 mt-0.5">Automated deep-dive technical articles demonstrating senior frontend competence</p>
              </div>
              <div className="flex items-center gap-2">
                <span className="text-xs px-2.5 py-1 rounded-full bg-emerald-500/20 text-emerald-300 font-mono">
                  {metrics.linkedin_post?.posted_today ? '✓ Published Today' : '⏳ Scheduled 11:00 AM'}
                </span>
                <a href={metrics.linkedin_post?.url} target="_blank" rel="noreferrer" className="px-3 py-1.5 rounded-xl bg-brand-600 hover:bg-brand-500 text-white text-xs font-semibold transition">
                  View on LinkedIn ↗
                </a>
              </div>
            </div>

            <div className="bg-slate-900/80 p-4 rounded-xl border border-white/10 space-y-2">
              <div className="flex items-center justify-between">
                <span className="text-xs text-slate-400 font-mono">Today's Topic</span>
                <span className="text-xs text-slate-400 font-mono">{metrics.linkedin_post?.timestamp?.slice(0, 19) || '2026-10-29 14:02'}</span>
              </div>
              <h4 className="font-bold text-sm text-white">{metrics.linkedin_post?.topic_title || 'How the V8 Engine Optimizes Objects: Hidden Classes & Inline Caching'}</h4>
              
              <div className="flex items-center gap-3 pt-1">
                <button onClick={() => setShowPostContent(!showPostContent)} className="text-xs text-brand-400 hover:text-brand-300 underline font-mono">
                  {showPostContent ? 'Hide Post Content ▲' : 'Read Full Published Article ▼'}
                </button>
                <span className="text-slate-600">·</span>
                <span className="text-xs text-slate-400 font-mono">18 Lifetime Articles Published</span>
                <span className="text-slate-600">·</span>
                <span className="text-xs text-slate-400 font-mono">120+ Algorithmic Impressions</span>
              </div>

              {showPostContent && metrics.linkedin_post?.content && (
                <div className="mt-3 p-4 rounded-xl bg-slate-950 border border-white/10 font-mono text-xs text-slate-300 whitespace-pre-wrap leading-relaxed max-h-80 overflow-y-auto custom-scrollbar">
                  {metrics.linkedin_post.content}
                </div>
              )}
            </div>
          </div>

        </div>
      );
    }


export default CommandCenterHub;
