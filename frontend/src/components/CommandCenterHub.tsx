import React, { useEffect, useState } from "react";
import AiScannerView from "./AiScannerView";

const SESSION_PORTALS = [
  { key: "naukri_primary", label: "Naukri P1" },
  { key: "naukri_secondary", label: "Naukri P2" },
  { key: "linkedin", label: "LinkedIn" },
  { key: "indeed", label: "Indeed" },
  { key: "instahyre", label: "Instahyre" },
  { key: "cutshort", label: "Cutshort" },
  { key: "wellfound", label: "Wellfound" },
  { key: "hirist", label: "Hirist" },
];

const APPLY_PORTALS = [
  { portal: "indeed", label: "Indeed", session: "indeed" },
  { portal: "cutshort", label: "Cutshort", session: "cutshort" },
  { portal: "wellfound", label: "Wellfound", session: "wellfound" },
  { portal: "hirist", label: "Hirist", session: "hirist" },
  { portal: "instahyre", label: "Instahyre", session: "instahyre" },
];

function PipelineStatus() {
  const [data, setData] = useState<any>(null);

  useEffect(() => {
    fetch('/api/pipelines')
      .then(r => r.json())
      .then(d => { if (d.success) setData(d.pipelines); })
      .catch(() => {});
  }, []);

  if (!data) return null;

  const renderPipeline = (name: string) => {
    const pipeline = data[name];
    if (!pipeline) return null;
    return (
      <div key={name} className="bg-slate-900/70 p-4 rounded-xl border border-white/5 space-y-2">
        <div className="flex items-center justify-between gap-2">
          <span className="text-xs font-bold text-white">{name === 'morning' ? '🌅 Morning' : '🌆 Evening'} pipeline</span>
          <span className="text-[10px] font-mono text-slate-500 truncate">
            {pipeline.last_run ? `last run ${pipeline.last_run.time}` : 'never run'}
          </span>
        </div>
        <ul className="space-y-1">
          {pipeline.steps.map((step: string) => {
            const result = pipeline.results[step];
            const icon = result === 'OK' ? '✓' : result ? '✗' : '○';
            const tone = result === 'OK' ? 'text-emerald-400' : result ? 'text-rose-400' : 'text-slate-600';
            return (
              <li key={step} className="flex items-center gap-2 text-[11px]">
                <span className={`${tone} font-bold w-3 shrink-0`}>{icon}</span>
                <span className={result ? 'text-slate-300' : 'text-slate-500'}>{step}</span>
              </li>
            );
          })}
        </ul>
      </div>
    );
  };

  return (
    <section className="glass-card p-5 rounded-2xl border border-white/10 space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="font-bold text-sm text-white flex items-center gap-2">
          <span>🧭</span> Pipeline steps &amp; completion
        </h3>
        <span className="text-[10px] font-mono text-slate-500">✓ done · ✗ failed · ○ not run</span>
      </div>
      <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
        {renderPipeline('morning')}
        {renderPipeline('evening')}
      </div>
    </section>
  );
}

function CommandCenterHub({ metrics = {}, meetingsData = [], statusData = {}, runStatus = {}, onOpenDrawer }: any) {
  const [showPostContent, setShowPostContent] = useState(false);

  const triggerTask = async (taskId: string) => {
    try {
      const res = await fetch("/api/trigger-task", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ task_id: taskId }),
      });
      const d = await res.json();
      alert(d.message || d.error || "Task triggered successfully!");
    } catch (e) {
      if (String(e).includes("fetch") || String(e).includes("Failed to fetch")) {
        alert("Dashboard server is offline. Restart it with start_dashboard.bat (Windows) or ./start_dashboard.sh (macOS).");
      } else {
        alert("Error: " + e);
      }
    }
  };

  const runPortal = (portal: string) => {
    if (portal === "instahyre") {
      fetch("/api/run", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ portal: "instahyre", limit: 5 }),
      })
        .then((r) => r.json())
        .then((d) => alert(d.message || d.error || "Launched Instahyre"))
        .catch((e) => alert("Error: " + e));
    } else {
      triggerTask(`${portal}_run`);
    }
  };

  const sessionReady = (key: string) => Boolean(statusData?.sessions?.[key]);
  const appliedToday = metrics.today?.applied_total ?? 0;
  const sheetPending = metrics.google_sheets?.pending ?? 0;
  const reviewPending = statusData?.review_queue?.pending ?? 0;
  const lastRun = statusData?.last_run;
  const missingSessions = SESSION_PORTALS.filter((p) => !sessionReady(p.key));
  const isRunning = runStatus?.is_running;

  const attention = [
    missingSessions.length > 0 ? `${missingSessions.length} session${missingSessions.length > 1 ? "s" : ""} need login` : null,
    reviewPending > 0 ? `${reviewPending} job${reviewPending > 1 ? "s" : ""} to review` : null,
  ].filter(Boolean);

  return (
    <div className="space-y-6">
      {/* ── MORNING BRIEF ─────────────────────────────────────────────── */}
      <section className="glass-card p-5 rounded-2xl border border-brand-500/30 bg-gradient-to-r from-slate-900/90 via-brand-950/20 to-slate-900/90 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="font-bold text-base text-white flex items-center gap-2">
            <span>☀️</span> Morning Brief
          </h2>
          <span className={`text-[11px] px-2.5 py-0.5 rounded-full border font-mono ${
            isRunning ? "bg-brand-500/20 text-brand-300 border-brand-500/40 animate-pulse" : "bg-emerald-950/40 text-emerald-300 border-emerald-500/30"
          }`}>
            {isRunning ? `Running: ${runStatus.task_name}` : "Idle · nothing running"}
          </span>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
          {/* Today snapshot */}
          <div
            onClick={() => onOpenDrawer?.("metrics")}
            title="Open detailed metrics"
            className="bg-slate-900/80 p-4 rounded-xl border border-white/5 space-y-3 cursor-pointer hover:border-brand-500/40 transition"
          >
            <div>
              <div className="text-[11px] text-slate-400">Applied today</div>
              <div className="text-2xl font-extrabold text-emerald-400 leading-none mt-0.5">{appliedToday}</div>
            </div>
            <div className="text-[11px] font-mono text-slate-400 space-y-1">
              <div className="flex justify-between gap-2">
                <span>Last run</span>
                <span className="text-slate-200 truncate max-w-[60%] text-right" title={lastRun?.name || ""}>{lastRun ? `${lastRun.time}` : "none yet"}</span>
              </div>
              <div className="flex justify-between gap-2">
                <span>Sheet queue</span>
                <span className="text-amber-300">{sheetPending} pending</span>
              </div>
              <div className="flex justify-between gap-2">
                <span>Review</span>
                <span className={reviewPending ? "text-purple-300" : "text-slate-300"}>{reviewPending} items</span>
              </div>
            </div>
            <div className={`text-[11px] rounded-lg px-2.5 py-2 border ${
              attention.length
                ? "bg-amber-950/30 border-amber-500/30 text-amber-300"
                : "bg-emerald-950/20 border-emerald-500/20 text-emerald-300"
            }`}>
              {attention.length ? `⚠️ ${attention.join(" · ")}` : "✓ All clear"}
            </div>
          </div>

          {/* Actions */}
          <div className="lg:col-span-2 grid grid-cols-2 gap-2.5 content-start">
            <button
              onClick={() => triggerTask("morning_burst")}
              className="col-span-2 py-3.5 rounded-xl bg-gradient-to-r from-amber-600 to-amber-500 hover:from-amber-500 hover:to-amber-400 text-slate-950 font-bold text-sm transition shadow flex items-center justify-center gap-2"
            >
              <span>▶</span> Run Morning Pipeline
              <span className="text-[10px] font-mono font-semibold opacity-70">apply · post · sheet</span>
            </button>
            <button onClick={() => triggerTask("naukri_run")} className="py-3 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white font-bold text-xs transition shadow flex items-center justify-center gap-2">
              <span>🔍</span> Naukri Apply
            </button>
            <button onClick={() => triggerTask("linkedin_run")} className="py-3 rounded-xl bg-blue-600 hover:bg-blue-500 text-white font-bold text-xs transition shadow flex items-center justify-center gap-2">
              <span>💼</span> LinkedIn Apply
            </button>
            <button onClick={() => onOpenDrawer?.("sheets")} className="py-3 rounded-xl bg-amber-500/15 hover:bg-amber-500/25 border border-amber-500/30 text-amber-300 font-bold text-xs transition flex items-center justify-center gap-2">
              <span>📊</span> Sheet Queue
              <span className="text-[10px] px-1.5 py-0.5 rounded-full bg-amber-500/20 font-mono">{sheetPending}</span>
            </button>
            <button onClick={() => onOpenDrawer?.("review")} className="py-3 rounded-xl bg-purple-500/15 hover:bg-purple-500/25 border border-purple-500/30 text-purple-300 font-bold text-xs transition flex items-center justify-center gap-2">
              <span>📋</span> Review Queue
              <span className="text-[10px] px-1.5 py-0.5 rounded-full bg-purple-500/20 font-mono">{reviewPending}</span>
            </button>
            <button onClick={() => triggerTask("evening_burst")} className="col-span-2 py-2 rounded-xl bg-slate-900 hover:bg-slate-800 border border-indigo-500/30 text-indigo-300 font-semibold text-[11px] transition">
              🌆 Run Evening Pipeline (inbox · follow-ups · connect)
            </button>
          </div>
        </div>
      </section>

      <PipelineStatus />

      {/* ── QUICK PASTE ───────────────────────────────────────────────── */}
      <section>
        <AiScannerView statusData={statusData} />
      </section>

      {/* ── APPLY LAUNCHERS ──────────────────────────────────────────── */}
      <section className="glass-card p-5 rounded-2xl border border-indigo-500/30 bg-slate-900/40 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="font-bold text-sm text-white flex items-center gap-2">
            <span>🚀</span> Apply now
          </h3>
          <div className="flex gap-2">
            <button onClick={() => onOpenDrawer?.("direct")} className="px-2.5 py-1 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 text-[11px] font-semibold border border-white/10">
              🔗 Direct URL / Feed
            </button>
            <button onClick={() => onOpenDrawer?.("sheets")} className="px-2.5 py-1 rounded-lg bg-amber-500/15 hover:bg-amber-500/25 text-amber-300 text-[11px] font-semibold border border-amber-500/30">
              📊 Sheet Batch ({sheetPending})
            </button>
          </div>
        </div>

        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-2">
          {APPLY_PORTALS.map((p) => (
            <button
              key={p.portal}
              onClick={() => runPortal(p.portal)}
              className="p-2.5 rounded-xl bg-slate-900/80 hover:bg-slate-800 border border-white/10 text-left transition"
            >
              <div className="flex items-center justify-between">
                <span className="text-xs font-bold text-white">{p.label}</span>
                <span className={`w-2 h-2 rounded-full ${sessionReady(p.session) ? "bg-emerald-400" : "bg-rose-400"}`} title={sessionReady(p.session) ? "Session ready" : "Login required"} />
              </div>
              <div className="text-[10px] font-mono text-slate-500 mt-0.5">{sessionReady(p.session) ? "Ready · 5 applies" : "Login required"}</div>
            </button>
          ))}
        </div>

        <div className="flex flex-wrap gap-2 pt-1 border-t border-white/5">
          <button
            onClick={async () => {
              const res = await fetch("/api/telegram/test", { method: "POST" });
              const d = await res.json();
              alert(d.message || "Telegram alert triggered");
            }}
            className="px-2.5 py-1 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-300 text-[11px] font-semibold border border-white/10"
          >
            🔔 Test alert
          </button>
        </div>
      </section>

      {/* ── LINKEDIN AUTOMATION ──────────────────────────────────────── */}
      <section className="glass-card p-5 rounded-2xl border border-indigo-500/20 bg-indigo-950/10 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="font-bold text-sm text-white flex items-center gap-2">
            <span>💼</span> LinkedIn automation
          </h3>
          <div className="flex items-center gap-2">
            <span className={`text-[10px] px-2 py-0.5 rounded-full font-mono ${metrics.linkedin_post?.posted_today ? "bg-emerald-500/20 text-emerald-300" : "bg-amber-500/20 text-amber-300"}`}>
              Post: {metrics.linkedin_post?.posted_today ? "published today" : "not posted today"}
            </span>
            <a href={metrics.linkedin_post?.url} target="_blank" rel="noreferrer" className="text-[11px] px-2 py-0.5 rounded-lg bg-brand-600/40 hover:bg-brand-600 text-indigo-200 font-mono">
              View ↗
            </a>
          </div>
        </div>

        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-2">
          {[
            { task: "linkedin_matched_jobs", label: "Matched Jobs", icon: "🎯" },
            { task: "linkedin_post", label: "Daily Post", icon: "📰" },
            { task: "outreach_gather", label: "Outreach Gather", icon: "🔎" },
            { task: "outreach_dispatch", label: "Outreach Dispatch", icon: "✉️" },
            { task: "inbox", label: "Inbox", icon: "📥" },
            { task: "followup", label: "Follow-ups", icon: "🔁" },
            { task: "recruiter_connect", label: "Recruiter Connect", icon: "🤝" },
          ].map((action) => (
            <button key={action.task} onClick={() => triggerTask(action.task)} className="p-2.5 rounded-xl bg-slate-900/80 hover:bg-slate-800 border border-white/10 text-left transition">
              <div className="text-sm">{action.icon}</div>
              <div className="text-[11px] font-semibold text-white mt-1 leading-tight">{action.label}</div>
            </button>
          ))}
        </div>

        <div className="bg-slate-900/80 p-3.5 rounded-xl border border-white/10 space-y-1.5">
          <div className="flex items-center justify-between">
            <span className="text-[11px] text-slate-400 font-mono">Today's post topic</span>
            <button onClick={() => setShowPostContent(!showPostContent)} className="text-[10px] text-brand-400 hover:text-brand-300 underline font-mono">
              {showPostContent ? "Hide content ▲" : "Read content ▼"}
            </button>
          </div>
          <div className="text-xs font-bold text-white">{metrics.linkedin_post?.topic_title || "No post generated yet"}</div>
          {showPostContent && metrics.linkedin_post?.content && (
            <div className="mt-2 p-3 rounded-lg bg-slate-950 border border-white/10 font-mono text-[11px] text-slate-300 whitespace-pre-wrap leading-relaxed max-h-64 overflow-y-auto custom-scrollbar">
              {metrics.linkedin_post.content}
            </div>
          )}
        </div>
      </section>

      {/* ── INTERVIEW RADAR (only when there is something) ───────────── */}
      {meetingsData.length > 0 && (
        <section className="glass-card p-5 rounded-2xl border border-emerald-500/30 bg-emerald-950/10 space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="font-bold text-sm text-white flex items-center gap-2">
              <span>🎯</span> Interview radar
            </h3>
            <a href="/api/ics/download" download="recruiter_interview.ics" className="px-2.5 py-1 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white text-[11px] font-semibold">
              📅 Download .ics
            </a>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            {meetingsData.map((m: any, idx: number) => (
              <div key={idx} className="bg-slate-900/80 p-3.5 rounded-xl border border-emerald-500/20 space-y-1.5">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-bold text-white">{m.recruiter}</span>
                  <span className="text-[10px] px-2 py-0.5 rounded-full bg-emerald-500/20 text-emerald-300 font-mono">Screening</span>
                </div>
                <div className="text-[11px] text-slate-300">{m.subject}</div>
                <div className="flex items-center justify-between text-[10px] font-mono text-slate-400 pt-1 border-t border-white/5">
                  <span>{m.date} {m.time}</span>
                  {m.meeting_link && <a href={m.meeting_link} target="_blank" rel="noreferrer" className="text-brand-400 hover:text-brand-300 underline">Join ↗</a>}
                </div>
              </div>
            ))}
          </div>
        </section>
      )}
    </div>
  );
}

export default CommandCenterHub;
