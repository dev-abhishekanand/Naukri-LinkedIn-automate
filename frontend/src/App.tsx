import React, { useState, useEffect, useRef } from 'react';
import CommandCenterHub from './components/CommandCenterHub';
import DirectApplyView from './components/DirectApplyView';
import GoogleSheetsBatchRunnerView from './components/GoogleSheetsBatchRunnerView';
import { PhoneConnectModal } from './components/PhoneConnectModal';
import { Drawer } from './components/Drawer';
import { SessionsPanel } from './components/SessionsPanel';
import { MetricsPanel } from './components/MetricsPanel';
import { ReviewQueuePanel } from './components/ReviewQueuePanel';

function App() {
  const [statusData, setStatusData] = useState<any>(null);
  const [runStatus, setRunStatus] = useState<any>({ is_running: false, logs: [], task_name: '' });
  const [meetingsData, setMeetingsData] = useState<any[]>([]);
  const [drawer, setDrawer] = useState<string | null>(null);
  const [phoneModalOpen, setPhoneModalOpen] = useState(false);

  // Battery-saving eco state ('auto', 'fast', 'paused')
  const [ecoMode, setEcoMode] = useState('auto');
  const [serverConnected, setServerConnected] = useState(true);
  const isRunningRef = useRef(false);
  isRunningRef.current = runStatus?.is_running || false;

  // Smart battery-aware poller with tab-invisibility sleep
  useEffect(() => {
    let timer: any = null;

    const fetchAll = async () => {
      if (document.hidden || ecoMode === 'paused') return;
      try {
        const promises: Promise<any>[] = [fetch('/api/status').then(r => r.json()).catch(() => null)];
        if (isRunningRef.current || ecoMode === 'fast' || drawer === 'logs') {
          promises.push(fetch('/api/run-status').then(r => r.json()).catch(() => null));
        }
        const [sRes, rRes] = await Promise.all(promises);
        if (sRes) {
          setStatusData(sRes);
          setServerConnected(true);
        } else {
          setServerConnected(false);
        }
        if (rRes) setRunStatus(rRes);
      } catch (e) {
        setServerConnected(false);
        console.error('Poll error:', e);
      }
    };

    const scheduleNext = () => {
      if (timer) clearTimeout(timer);
      if (document.hidden || ecoMode === 'paused') return;
      let delay = 12000;
      if (isRunningRef.current) delay = 2500;
      else if (ecoMode === 'fast') delay = 3000;
      else if (drawer === 'logs') delay = 4000;
      else if (statusData?.power_status?.is_on_battery) delay = 20000;

      timer = setTimeout(async () => {
        await fetchAll();
        scheduleNext();
      }, delay);
    };

    const onVisibilityChange = () => {
      if (!document.hidden) {
        fetchAll();
        scheduleNext();
      } else if (timer) {
        clearTimeout(timer);
      }
    };

    document.addEventListener('visibilitychange', onVisibilityChange);
    fetchAll();
    scheduleNext();

    return () => {
      document.removeEventListener('visibilitychange', onVisibilityChange);
      if (timer) clearTimeout(timer);
    };
  }, [ecoMode, runStatus.is_running, drawer]);

  // Fetch recruiter meetings once
  useEffect(() => {
    fetch('/api/recruiter-meetings')
      .then(r => r.json())
      .then(d => { if (d.success && d.meetings) setMeetingsData(d.meetings); })
      .catch(() => {});
  }, []);

  const [sheetsData, setSheetsData] = useState<any>(null);
  const [loadingSheets, setLoadingSheets] = useState(false);

  // Lazy-load sheet data when its drawer opens
  useEffect(() => {
    if (drawer === 'sheets' && !sheetsData && !loadingSheets) {
      setLoadingSheets(true);
      fetch('/api/google-sheets/jobs')
        .then(r => r.json())
        .then(d => setSheetsData(d))
        .catch(e => console.error(e))
        .finally(() => setLoadingSheets(false));
    }
  }, [drawer]);

  const stopRun = async () => {
    await fetch('/api/stop', { method: 'POST' });
    setRunStatus((prev: any) => ({ ...prev, is_running: false }));
  };

  const metrics = statusData?.all_metrics || {};

  return (
    <div className="flex-1 flex flex-col min-h-screen">
      {/* Slim header */}
      <header className="border-b border-white/10 bg-slate-950/90 backdrop-blur-md sticky top-0 z-40 px-4 sm:px-6 py-3">
        <div className="max-w-6xl mx-auto flex items-center justify-between gap-3">
          <div className="flex items-center gap-3 min-w-0">
            <div className="w-9 h-9 rounded-xl bg-gradient-to-tr from-brand-600 to-indigo-400 flex items-center justify-center font-bold text-white shadow-lg shadow-brand-500/20 text-sm shrink-0">
              AA
            </div>
            <div className="min-w-0">
              <div className="flex items-center gap-2">
                <h1 className="font-bold text-sm text-white tracking-tight truncate">Abhishek Anand</h1>
                <span
                  title={serverConnected ? 'Connected to the local dashboard server' : 'Server offline'}
                  className={`w-2 h-2 rounded-full shrink-0 ${serverConnected ? 'bg-emerald-400 animate-pulse pulse-dot' : 'bg-rose-400'}`}
                />
              </div>
              <p className="text-[11px] text-slate-400 font-mono truncate">React / Frontend Engineer · Immediate joiner</p>
            </div>
          </div>

          <div className="flex items-center gap-2 shrink-0">
            {runStatus.is_running ? (
              <>
                <span className="hidden sm:inline text-[11px] font-mono text-brand-300 bg-brand-950/60 border border-brand-500/40 px-2 py-0.5 rounded-full max-w-[180px] truncate">
                  {runStatus.task_name}
                </span>
                <button onClick={stopRun} className="px-3 py-1.5 rounded-lg bg-rose-600 hover:bg-rose-500 text-white font-semibold text-xs shadow transition">
                  Stop 🛑
                </button>
              </>
            ) : (
              <span className="text-[11px] font-mono text-emerald-300 bg-emerald-950/40 border border-emerald-500/30 px-2 py-0.5 rounded-full">
                ● Idle
              </span>
            )}
            <button
              onClick={() => setEcoMode(ecoMode === 'auto' ? 'fast' : (ecoMode === 'fast' ? 'paused' : 'auto'))}
              title="Polling speed: Auto Eco → Fast → Paused"
              className={`px-2 py-1.5 rounded-lg text-[11px] font-mono border transition ${
                ecoMode === 'auto'
                  ? 'bg-indigo-950/40 text-indigo-300 border-indigo-500/40'
                  : ecoMode === 'fast'
                  ? 'bg-emerald-950/40 text-emerald-300 border-emerald-500/40'
                  : 'bg-rose-950/40 text-rose-300 border-rose-500/40'
              }`}
            >
              {ecoMode === 'auto' ? '🌱' : ecoMode === 'fast' ? '⚡' : '⏸️'}
            </button>
            <button onClick={() => setDrawer('logs')} className="px-2.5 py-1.5 rounded-lg bg-slate-900 hover:bg-slate-800 border border-white/10 text-slate-300 text-[11px] font-semibold">
              Logs
            </button>
            <button onClick={() => setDrawer('sessions')} className="px-2.5 py-1.5 rounded-lg bg-slate-900 hover:bg-slate-800 border border-white/10 text-slate-300 text-[11px] font-semibold">
              ⚙ Status
            </button>
          </div>
        </div>
      </header>

      {/* Home */}
      <main className="flex-1 max-w-6xl mx-auto w-full p-4 sm:p-6">
        <CommandCenterHub
          metrics={metrics}
          meetingsData={meetingsData}
          statusData={statusData}
          runStatus={runStatus}
          onOpenDrawer={setDrawer}
        />
      </main>

      {/* Drawers */}
      <Drawer open={drawer === 'sessions'} title="Sessions & logins" subtitle="Portal authentication, power and phone access" onClose={() => setDrawer(null)}>
        <SessionsPanel statusData={statusData} onPhone={() => setPhoneModalOpen(true)} />
      </Drawer>

      <Drawer open={drawer === 'metrics'} title="Metrics" subtitle="Applications, sheet queue, LinkedIn and outreach" onClose={() => setDrawer(null)}>
        <MetricsPanel metrics={metrics} statusData={statusData} />
      </Drawer>

      <Drawer open={drawer === 'logs'} title="Live logs" subtitle={runStatus.is_running ? `Running: ${runStatus.task_name}` : 'Last run output'} onClose={() => setDrawer(null)}>
        <pre className="text-[11px] font-mono text-slate-300 whitespace-pre-wrap leading-relaxed">
          {runStatus.logs?.length ? runStatus.logs.join('\n') : 'No logs yet. Trigger a task to see live output here.'}
        </pre>
      </Drawer>

      <Drawer open={drawer === 'review'} title="Review queue" subtitle="Jobs that need a human decision" onClose={() => setDrawer(null)}>
        <ReviewQueuePanel />
      </Drawer>

      <Drawer open={drawer === 'sheets'} title="Google Sheet batch runner" subtitle="Apply Yourself queue" onClose={() => setDrawer(null)} width="max-w-5xl">
        <GoogleSheetsBatchRunnerView sheetsData={sheetsData} loading={loadingSheets} reload={async () => {
          const res = await fetch('/api/google-sheets/jobs');
          setSheetsData(await res.json());
        }} runStatus={runStatus} />
      </Drawer>

      <Drawer open={drawer === 'direct'} title="Direct apply" subtitle="Paste a job URL or intake feed" onClose={() => setDrawer(null)} width="max-w-5xl">
        <DirectApplyView runStatus={runStatus} />
      </Drawer>

      <PhoneConnectModal open={phoneModalOpen} onClose={() => setPhoneModalOpen(false)} />
    </div>
  );
}

export default App;
