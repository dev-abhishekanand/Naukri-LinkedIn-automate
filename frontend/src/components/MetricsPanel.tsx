import React from "react";

function Stat({ label, value, hint, tone = "slate" }: any) {
  const tones: any = {
    slate: "text-slate-200",
    emerald: "text-emerald-400",
    amber: "text-amber-400",
    indigo: "text-indigo-300",
    brand: "text-brand-400",
  };
  return (
    <div className="bg-slate-900/70 p-3.5 rounded-xl border border-white/5">
      <div className="text-[11px] text-slate-400">{label}</div>
      <div className={`text-lg font-bold mt-0.5 ${tones[tone] || tones.slate}`}>{value}</div>
      {hint && <div className="text-[10px] text-slate-500 font-mono mt-0.5">{hint}</div>}
    </div>
  );
}

export function MetricsPanel({ metrics = {}, statusData = {} }: any) {
  const today = metrics.today || {};
  const byPortal = today.by_portal || {};
  const sheet = metrics.google_sheets || {};
  const post = metrics.linkedin_post || {};
  const outreach = metrics.outreach || {};
  const funnel = metrics.conversion_funnel || {};
  const power = statusData?.power_status;

  return (
    <div className="space-y-4">
      <div>
        <div className="text-xs font-semibold text-slate-300 mb-2">🎯 Applied today</div>
        <div className="grid grid-cols-2 sm:grid-cols-3 gap-2">
          <Stat label="Total" value={today.applied_total ?? 0} tone="emerald" />
          <Stat label="Naukri" value={(byPortal.naukri_primary || 0) + (byPortal.naukri_secondary || 0)} />
          <Stat label="LinkedIn" value={byPortal.linkedin || 0} />
          <Stat label="Indeed" value={byPortal.indeed || 0} />
          <Stat label="Instahyre" value={byPortal.instahyre || 0} />
          <Stat label="Cutshort / Wellfound / Hirist" value={(byPortal.cutshort || 0) + (byPortal.wellfound || 0) + (byPortal.hirist || 0)} />
        </div>
      </div>

      <div>
        <div className="text-xs font-semibold text-slate-300 mb-2">📊 Google Sheet queue</div>
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
          <Stat label="Pending" value={sheet.pending ?? 0} tone="amber" />
          <Stat label="Applied" value={sheet.applied ?? 0} tone="emerald" />
          <Stat label="Review" value={sheet.review_required ?? 0} tone="indigo" />
          <Stat label="Total" value={sheet.total ?? 0} />
        </div>
      </div>

      <div>
        <div className="text-xs font-semibold text-slate-300 mb-2">💼 LinkedIn &amp; outreach</div>
        <div className="grid grid-cols-2 sm:grid-cols-3 gap-2">
          <Stat label="Post" value={post.posted_today ? "Published" : "Pending"} hint={post.topic_title} tone={post.posted_today ? "emerald" : "amber"} />
          <Stat label="Outreach logged" value={outreach.logged_outreaches ?? 0} />
          <Stat label="Follow-ups staged" value={funnel.followups_staged ?? 0} />
          <Stat label="Interviews detected" value={funnel.interviews_scheduled ?? 0} tone="emerald" />
          <Stat label="Queue items" value={outreach.queue_count ?? 0} />
          <Stat label="Replies" value={funnel.replies_detected ?? 0} />
        </div>
      </div>

      {power && (
        <div className="p-3.5 rounded-xl bg-slate-900/70 border border-white/5 text-[11px] font-mono text-slate-400 flex items-center justify-between">
          <span>{power.is_on_battery ? "🔋" : "⚡"} {power.power_source} · {power.battery_percent}%</span>
          <span>{power.should_throttle ? "Eco-throttled" : "Full performance"}</span>
        </div>
      )}
    </div>
  );
}
