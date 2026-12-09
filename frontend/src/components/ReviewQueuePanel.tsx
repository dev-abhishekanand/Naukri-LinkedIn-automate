import React, { useEffect, useState } from "react";

export function ReviewQueuePanel() {
  const [entries, setEntries] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const load = async () => {
    setLoading(true);
    try {
      const res = await fetch("/api/review");
      const d = await res.json();
      if (d.success) {
        setEntries(d.entries || []);
        setError("");
      } else {
        setError(d.error || "Failed to load review queue");
      }
    } catch (e) {
      setError(String(e));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const act = async (id: string, action: "approve" | "reject") => {
    const res = await fetch("/api/review", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ id, action }),
    });
    const d = await res.json();
    if (!d.success) alert(d.message || d.error || "Action failed");
    load();
  };

  if (loading) return <div className="text-xs text-slate-500 italic">Loading review queue…</div>;
  if (error) return <div className="p-3 rounded-xl bg-rose-950/50 border border-rose-500/30 text-rose-300 text-xs">{error}</div>;
  if (entries.length === 0) {
    return (
      <div className="text-center py-12 text-slate-500 text-xs italic">
        Nothing needs your decision. Jobs that end in REVIEW_REQUIRED, DRAFT_SAVED, NEEDS_REVIEW or PENDING_USER_APPLY appear here.
      </div>
    );
  }

  return (
    <div className="space-y-3">
      <div className="text-[11px] text-slate-400">{entries.length} pending · approve/reject only updates the record, it never submits an application.</div>
      {entries.map((entry) => (
        <div key={entry.id} className="p-4 rounded-xl bg-slate-900/70 border border-white/10 space-y-2">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <span className="text-[10px] px-2 py-0.5 rounded-full bg-indigo-500/20 text-indigo-300 font-mono uppercase">{entry.platform || "unknown"}</span>
              <span className="text-xs font-bold text-white">{entry.title || "Untitled"}{entry.company ? ` @ ${entry.company}` : ""}</span>
            </div>
            <span className="text-[10px] px-2 py-0.5 rounded-full bg-amber-500/20 text-amber-300 font-mono">{entry.status || "-"}</span>
          </div>
          {entry.reason && <div className="text-[11px] text-slate-400">{entry.reason}</div>}
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="text-[10px] text-slate-500 font-mono truncate max-w-full">
              {entry.id} · {entry.created_at || ""} {entry.url ? `· ${entry.url}` : ""}
            </div>
            <div className="flex gap-2">
              {entry.url && (
                <a href={entry.url} target="_blank" rel="noreferrer" className="px-2.5 py-1 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 text-[11px] font-semibold">
                  Open ↗
                </a>
              )}
              <button onClick={() => act(entry.id, "approve")} className="px-2.5 py-1 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white text-[11px] font-semibold">
                Approve
              </button>
              <button onClick={() => act(entry.id, "reject")} className="px-2.5 py-1 rounded-lg bg-rose-950/80 hover:bg-rose-900 border border-rose-500/40 text-rose-300 text-[11px] font-semibold">
                Reject
              </button>
            </div>
          </div>
        </div>
      ))}
    </div>
  );
}
