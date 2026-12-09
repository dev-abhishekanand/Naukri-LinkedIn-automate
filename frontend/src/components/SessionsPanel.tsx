import React, { useState } from "react";

const PORTALS = [
  { key: "naukri_primary", site: "naukri", label: "Naukri P1" },
  { key: "naukri_secondary", site: "naukri_secondary", label: "Naukri P2" },
  { key: "linkedin", site: "linkedin", label: "LinkedIn" },
  { key: "indeed", site: "indeed", label: "Indeed" },
  { key: "instahyre", site: "instahyre", label: "Instahyre" },
  { key: "cutshort", site: "cutshort", label: "Cutshort" },
  { key: "wellfound", site: "wellfound", label: "Wellfound" },
  { key: "hirist", site: "hirist", label: "Hirist" },
];

export function SessionsPanel({ statusData = {}, onPhone }: any) {
  const [relogin, setRelogin] = useState<{ open: boolean; site: string; portalKey: string; command: string }>({
    open: false,
    site: "",
    portalKey: "",
    command: "",
  });
  const sessions = statusData?.sessions || {};
  const power = statusData?.power_status;

  const openRelogin = (site: string) => {
    const key = (site || "naukri").toLowerCase();
    setRelogin({ open: true, site: key.toUpperCase(), portalKey: key, command: `python login_capture.py ${key}` });
  };

  const resetAll = async () => {
    if (!confirm("⚠️ Clear all existing sessions and log in fresh to all portals?")) return;
    const res = await fetch("/api/session/reset", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ portal: "all" }),
    });
    const d = await res.json();
    alert(d.message || "All sessions cleared!");
    window.location.reload();
  };

  const verifyAll = async () => {
    const res = await fetch("/api/session/verify-all", { method: "POST" });
    const d = await res.json();
    alert(d.success ? "Sessions verified. The page will refresh." : "Error: " + d.error);
    if (d.success) window.location.reload();
  };

  return (
    <div className="space-y-5">
      <div className="grid grid-cols-2 sm:grid-cols-3 gap-2">
        {PORTALS.map((portal) => {
          const connected = Boolean(sessions[portal.key]);
          return (
            <button
              key={portal.key}
              onClick={() => openRelogin(portal.site)}
              className={`p-3 rounded-xl border text-left transition ${
                connected
                  ? "bg-emerald-950/30 border-emerald-500/30 hover:bg-emerald-900/30"
                  : "bg-rose-950/30 border-rose-500/30 hover:bg-rose-900/30"
              }`}
            >
              <div className="flex items-center gap-2">
                <span className={`w-2 h-2 rounded-full ${connected ? "bg-emerald-400" : "bg-rose-400"}`} />
                <span className="text-xs font-semibold text-white">{portal.label}</span>
              </div>
              <div className={`text-[10px] font-mono mt-1 ${connected ? "text-emerald-300" : "text-rose-300"}`}>
                {connected ? "Connected" : "Login required"}
              </div>
            </button>
          );
        })}
      </div>

      <div className="flex flex-wrap gap-2">
        <button onClick={verifyAll} className="px-3 py-2 rounded-xl bg-brand-600 hover:bg-brand-500 text-white text-xs font-semibold">
          ✓ Verify all sessions
        </button>
        <button onClick={resetAll} className="px-3 py-2 rounded-xl bg-rose-950/80 hover:bg-rose-900 border border-rose-500/50 text-rose-300 text-xs font-semibold">
          🧹 Clear all sessions
        </button>
        <button onClick={onPhone} className="px-3 py-2 rounded-xl bg-indigo-950/50 hover:bg-indigo-900/60 border border-indigo-500/40 text-indigo-200 text-xs font-semibold">
          📱 Phone app / QR
        </button>
      </div>

      {power && (
        <div className="p-3 rounded-xl bg-slate-900/70 border border-white/5 text-[11px] font-mono text-slate-400 flex items-center justify-between">
          <span>{power.is_on_battery ? "🔋" : "⚡"} {power.power_source} · {power.battery_percent}%</span>
          <span>{power.should_throttle ? "Eco-throttled" : power.is_charging ? "Charging" : "Normal"}</span>
        </div>
      )}

      <div className="text-[11px] text-slate-500 leading-relaxed">
        Sessions are stored under <span className="font-mono text-slate-400">runtime/sessions/</span>. Click any portal to launch a Chrome login window, import cookies, or reset that session.
      </div>

      {/* Relogin / import modal */}
      {relogin.open && (
        <div className="fixed inset-0 z-[60] flex items-center justify-center p-4 bg-black/80 backdrop-blur-sm">
          <div className="glass-card w-full max-w-lg rounded-2xl p-6 border border-brand-500/30 shadow-2xl space-y-4">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2 text-rose-400 font-semibold text-sm">
                <span>🔑</span> Authenticate Portal:
                <select
                  value={relogin.portalKey || "naukri"}
                  onChange={(e) => {
                    const val = e.target.value.toLowerCase().trim();
                    setRelogin({ open: true, site: val.toUpperCase(), portalKey: val, command: `python login_capture.py ${val}` });
                  }}
                  className="bg-slate-900 border border-white/20 text-white rounded-lg px-2 py-1 text-xs font-semibold focus:outline-none focus:border-brand-500 cursor-pointer"
                >
                  {PORTALS.map((p) => (
                    <option key={p.site} value={p.site}>{p.label}</option>
                  ))}
                </select>
              </div>
              <button onClick={() => setRelogin({ open: false, site: "", portalKey: "", command: "" })} className="text-slate-400 hover:text-white">✕</button>
            </div>
            <p className="text-xs text-slate-300 leading-relaxed">
              Active session is missing or expired. Re-authenticate with anti-bot cookies by launching Chrome below, or import cookies from your normal browser.
            </p>
            <div className="bg-slate-950 p-3.5 rounded-xl border border-white/10 font-mono text-xs text-brand-300 flex items-center justify-between">
              <span className="select-all">{relogin.command}</span>
              <button onClick={() => { navigator.clipboard.writeText(relogin.command); alert("Copied command!"); }} className="ml-2 px-2 py-1 bg-brand-600 hover:bg-brand-500 text-white rounded text-[11px] font-sans">Copy</button>
            </div>
            <div className="flex justify-between items-center pt-2">
              <button
                onClick={async () => {
                  const target = relogin.portalKey || "naukri";
                  if (!confirm(`Remove old session for ${target.toUpperCase()} and start fresh?`)) return;
                  const res = await fetch("/api/session/reset", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ portal: target }),
                  });
                  const d = await res.json();
                  alert(d.message || "Session reset!");
                  window.location.reload();
                }}
                className="px-3 py-2 rounded-xl bg-rose-950/70 hover:bg-rose-900 border border-rose-500/40 text-rose-300 text-xs font-semibold"
              >
                🗑️ Reset this session
              </button>
              <button
                onClick={async () => {
                  try {
                    const target = relogin.portalKey || "naukri";
                    const res = await fetch("/api/chrome/open-login", {
                      method: "POST",
                      headers: { "Content-Type": "application/json" },
                      body: JSON.stringify({ site: target }),
                    });
                    const data = await res.json();
                    alert(data.success ? (data.message || `Chrome opened for ${target.toUpperCase()}. Complete your login there.`) : "Error: " + (data.error || "Failed to launch browser"));
                  } catch (err: any) {
                    alert("Network error: " + err.message);
                  }
                }}
                className="px-4 py-2 rounded-xl bg-brand-600 hover:bg-brand-500 text-white text-xs font-semibold shadow-lg shadow-brand-600/30"
              >
                🚀 Launch Chrome window
              </button>
            </div>

            <div className="border-t border-white/10 pt-3 space-y-2">
              <span className="text-[11px] font-semibold text-slate-200 block">⚡ Or import from your normal Chrome (zero captcha):</span>
              <p className="text-[10px] text-slate-400 leading-tight">
                Log in to {relogin.site} in your regular Chrome → F12 → Network tab → refresh → right-click the top request → "Copy as cURL" → paste below.
              </p>
              <textarea
                rows={2}
                id="importCookieInput"
                placeholder="Paste 'Copy as cURL' or Cookie-Editor JSON here..."
                className="w-full bg-slate-950 border border-white/10 rounded-lg p-2 text-[10px] text-slate-200 font-mono resize-none focus:outline-none focus:border-brand-500"
              />
              <div className="flex justify-end">
                <button
                  onClick={async () => {
                    const inputElem = document.getElementById("importCookieInput") as HTMLTextAreaElement | null;
                    const val = inputElem ? inputElem.value.trim() : "";
                    if (!val) return alert("Please paste cURL command or Cookie JSON");
                    try {
                      const res = await fetch("/api/session/import", {
                        method: "POST",
                        headers: { "Content-Type": "application/json" },
                        body: JSON.stringify({ portal: relogin.portalKey || "naukri", data: val }),
                      });
                      const d = await res.json();
                      if (d.success) {
                        alert(`✅ Saved ${d.cookie_count} cookies for ${d.portal.toUpperCase()}!`);
                        setRelogin({ open: false, site: "", portalKey: "", command: "" });
                        window.location.reload();
                      } else {
                        alert("Import error: " + (d.error || "Failed to parse cookies"));
                      }
                    } catch (e) {
                      alert("Network error: " + e);
                    }
                  }}
                  className="px-3 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-semibold shadow transition flex items-center gap-1.5"
                >
                  <span>📥</span> Import session instantly
                </button>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
