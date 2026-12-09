import React from "react";

interface DrawerProps {
  open: boolean;
  title: string;
  subtitle?: string;
  onClose: () => void;
  children: React.ReactNode;
  width?: string;
}

export function Drawer({ open, title, subtitle, onClose, children, width = "max-w-3xl" }: DrawerProps) {
  if (!open) return null;
  return (
    <div className="fixed inset-0 z-50 flex justify-end">
      <div className="absolute inset-0 bg-black/70 backdrop-blur-sm" onClick={onClose} />
      <aside className={`relative h-full w-full ${width} bg-slate-950 border-l border-white/10 shadow-2xl flex flex-col`}>
        <header className="px-5 py-4 border-b border-white/10 flex items-center justify-between gap-3 shrink-0">
          <div>
            <h2 className="text-sm font-bold text-white">{title}</h2>
            {subtitle && <p className="text-[11px] text-slate-400 mt-0.5">{subtitle}</p>}
          </div>
          <button onClick={onClose} className="text-slate-400 hover:text-white text-lg leading-none px-2">✕</button>
        </header>
        <div className="flex-1 overflow-y-auto custom-scrollbar p-5">{children}</div>
      </aside>
    </div>
  );
}
