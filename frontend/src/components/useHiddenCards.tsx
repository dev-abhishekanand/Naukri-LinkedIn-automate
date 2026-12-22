import React, { useEffect, useState } from 'react';

const STORAGE_KEY = 'hidden_ui_items_v1';

export function useHiddenCards(scope: string) {
  const [hiddenMap, setHiddenMap] = useState<Record<string, boolean>>(() => {
    try {
      const raw = localStorage.getItem(STORAGE_KEY);
      return raw ? JSON.parse(raw) : {};
    } catch {
      return {};
    }
  });

  useEffect(() => {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(hiddenMap));
    } catch {
      // ignore storage errors
    }
  }, [hiddenMap]);

  const keyFor = (id: string) => `${scope}:${id}`;
  const isHidden = (id: string) => !!hiddenMap[keyFor(id)];
  const hide = (id: string) => setHiddenMap((prev) => ({ ...prev, [keyFor(id)]: true }));
  const restoreAll = () =>
    setHiddenMap((prev) => {
      const next: Record<string, boolean> = {};
      for (const [k, v] of Object.entries(prev)) {
        if (!k.startsWith(`${scope}:`)) next[k] = v;
      }
      return next;
    });
  const hiddenCount = Object.keys(hiddenMap).filter((k) => k.startsWith(`${scope}:`) && hiddenMap[k]).length;

  return { isHidden, hide, restoreAll, hiddenCount };
}

export const DeleteBtn: React.FC<{ onClick: (e: React.MouseEvent) => void; title?: string; className?: string }> = ({
  onClick,
  title = 'Hide / Delete',
  className = '',
}) => (
  <button
    type="button"
    onClick={(e) => {
      e.stopPropagation();
      onClick(e);
    }}
    title={title}
    className={`px-1.5 py-0.5 rounded text-slate-500 hover:text-rose-400 hover:bg-rose-500/10 text-xs transition shrink-0 ${className}`}
  >
    ✕
  </button>
);

export const RestoreHiddenBar: React.FC<{ count: number; onRestore: () => void }> = ({ count, onRestore }) => {
  if (!count) return null;
  return (
    <button
      type="button"
      onClick={onRestore}
      className="h-8 px-3 rounded-lg bg-slate-800/80 hover:bg-slate-700 border border-white/10 text-[11px] text-slate-300"
    >
      Restore hidden ({count})
    </button>
  );
};
