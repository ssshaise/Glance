import { useEffect, useRef, useState } from 'react';
import { GlanceLogo } from './GlanceLogo';

export function MicroPill() {
  const [dragging, setDragging] = useState(false);
  const [isDark, setIsDark] = useState(() => {
    try {
      return localStorage.getItem('glance_theme') !== 'light';
    } catch {
      return true;
    }
  });
  const dragRef = useRef<{ startX: number; startY: number; moved: boolean } | null>(null);

  useEffect(() => {
    const onStorage = (e: StorageEvent) => {
      if (e.key === 'glance_theme') {
        setIsDark(e.newValue !== 'light');
      }
    };
    window.addEventListener('storage', onStorage);
    return () => window.removeEventListener('storage', onStorage);
  }, []);

  const handlePointerDown = (e: React.PointerEvent<HTMLDivElement>) => {
    if (e.button !== 0) return;
    e.currentTarget.setPointerCapture(e.pointerId);
    dragRef.current = { startX: e.screenX, startY: e.screenY, moved: false };
    setDragging(true);
    window.glanceAPI?.startPillDrag?.();
  };

  const handlePointerMove = (e: React.PointerEvent<HTMLDivElement>) => {
    if (!dragRef.current) return;
    const dx = e.screenX - dragRef.current.startX;
    const dy = e.screenY - dragRef.current.startY;
    if (dx * dx + dy * dy > 16) {
      dragRef.current.moved = true;
    }
    if (dragRef.current.moved) {
      window.glanceAPI?.movePillDrag?.(dx, dy);
    }
  };

  const handlePointerUp = (e: React.PointerEvent<HTMLDivElement>) => {
    if (!dragRef.current) return;
    try {
      e.currentTarget.releasePointerCapture(e.pointerId);
    } catch {
      // ignore if capture was already released
    }
    const wasMoved = dragRef.current.moved;
    dragRef.current = null;
    setDragging(false);
    window.glanceAPI?.endPillDrag?.();

    if (!wasMoved) {
      window.glanceAPI?.expandFromMicroPill('pill_trigger');
    }
  };

  const handleContextMenu = (e: React.MouseEvent) => {
    e.preventDefault();
    window.glanceAPI?.dismissMicroPill();
  };

  return (
    <div
      onPointerDown={handlePointerDown}
      onPointerMove={handlePointerMove}
      onPointerUp={handlePointerUp}
      onContextMenu={handleContextMenu}
      className={`w-screen h-screen rounded-full flex items-center justify-center transition-colors ${
        isDark
          ? 'bg-[#18181b] hover:bg-[#232328] border border-white/[0.18] text-zinc-100'
          : 'bg-white hover:bg-zinc-100 border border-black/[0.15] text-zinc-900'
      } ${dragging ? 'cursor-grabbing opacity-90' : 'cursor-grab'}`}
      title="Click to restore Glance • Drag to move • Right-click to dismiss"
    >
      <GlanceLogo className="w-5 h-5" forceTheme={isDark ? 'dark' : 'light'} />
    </div>
  );
}
