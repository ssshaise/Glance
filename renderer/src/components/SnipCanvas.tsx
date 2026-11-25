import { useState, useRef, useEffect, useCallback } from 'react';
import { Pencil, Square, X } from 'lucide-react';

type SnipMode = 'freehand' | 'rect';

export function SnipCanvas() {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const [mode, setMode] = useState<SnipMode>('freehand');
  const [isDrawing, setIsDrawing] = useState(false);
  const pointsRef = useRef<Array<[number, number]>>([]);
  const rectStartRef = useRef<[number, number] | null>(null);
  const rectEndRef = useRef<[number, number] | null>(null);

  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        window.glanceAPI?.cancelSnip?.();
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, []);

  const drawCanvas = useCallback(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const dpr = window.devicePixelRatio || 1;
    const width = window.innerWidth;
    const height = window.innerHeight;
    if (canvas.width !== Math.round(width * dpr) || canvas.height !== Math.round(height * dpr)) {
      canvas.width = Math.round(width * dpr);
      canvas.height = Math.round(height * dpr);
    }

    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    ctx.save();
    ctx.scale(dpr, dpr);
    ctx.clearRect(0, 0, width, height);

    // Subtle dark scrim over screen
    ctx.fillStyle = 'rgba(0, 0, 0, 0.36)';
    ctx.fillRect(0, 0, width, height);

    if (mode === 'freehand' && pointsRef.current.length >= 2) {
      const pts = pointsRef.current;

      // Clear inside the circled polygon so the underlying diagram/text pops brightly
      ctx.save();
      ctx.beginPath();
      ctx.moveTo(pts[0][0], pts[0][1]);
      for (let i = 1; i < pts.length; i++) {
        ctx.lineTo(pts[i][0], pts[i][1]);
      }
      ctx.closePath();
      ctx.clip();
      ctx.clearRect(0, 0, width, height);
      ctx.fillStyle = 'rgba(255, 255, 255, 0.06)';
      ctx.fillRect(0, 0, width, height);
      ctx.restore();

      // Draw crisp glowing freehand stroke
      ctx.beginPath();
      ctx.moveTo(pts[0][0], pts[0][1]);
      for (let i = 1; i < pts.length - 1; i++) {
        const xc = (pts[i][0] + pts[i + 1][0]) / 2;
        const yc = (pts[i][1] + pts[i + 1][1]) / 2;
        ctx.quadraticCurveTo(pts[i][0], pts[i][1], xc, yc);
      }
      ctx.lineTo(pts[pts.length - 1][0], pts[pts.length - 1][1]);
      ctx.strokeStyle = '#f4f4f5';
      ctx.lineWidth = 2.5;
      ctx.lineCap = 'round';
      ctx.lineJoin = 'round';
      ctx.shadowColor = 'rgba(255, 255, 255, 0.45)';
      ctx.shadowBlur = 8;
      ctx.stroke();
    } else if (mode === 'rect' && rectStartRef.current && rectEndRef.current) {
      const [sx, sy] = rectStartRef.current;
      const [ex, ey] = rectEndRef.current;
      const x = Math.min(sx, ex);
      const y = Math.min(sy, ey);
      const w = Math.abs(ex - sx);
      const h = Math.abs(ey - sy);

      if (w > 2 && h > 2) {
        ctx.clearRect(x, y, w, h);
        ctx.fillStyle = 'rgba(255, 255, 255, 0.05)';
        ctx.fillRect(x, y, w, h);
        ctx.strokeStyle = '#e4e4e7';
        ctx.lineWidth = 1.5;
        ctx.strokeRect(x, y, w, h);
      }
    }

    ctx.restore();
  }, [mode]);

  useEffect(() => {
    drawCanvas();
    const onResize = () => drawCanvas();
    window.addEventListener('resize', onResize);
    return () => window.removeEventListener('resize', onResize);
  }, [drawCanvas]);

  const handleMouseDown = (e: React.MouseEvent) => {
    if (e.button !== 0) return;
    setIsDrawing(true);
    if (mode === 'freehand') {
      pointsRef.current = [[e.clientX, e.clientY]];
    } else {
      rectStartRef.current = [e.clientX, e.clientY];
      rectEndRef.current = [e.clientX, e.clientY];
    }
    drawCanvas();
  };

  const handleMouseMove = (e: React.MouseEvent) => {
    if (!isDrawing) return;
    if (mode === 'freehand') {
      const pts = pointsRef.current;
      const last = pts[pts.length - 1];
      const dx = e.clientX - last[0];
      const dy = e.clientY - last[1];
      if (dx * dx + dy * dy >= 4) {
        pts.push([e.clientX, e.clientY]);
        drawCanvas();
      }
    } else {
      rectEndRef.current = [e.clientX, e.clientY];
      drawCanvas();
    }
  };

  const handleMouseUp = () => {
    if (!isDrawing) return;
    setIsDrawing(false);

    if (mode === 'freehand') {
      const pts = pointsRef.current;
      if (pts.length < 3) {
        window.glanceAPI?.cancelSnip?.();
        return;
      }

      let minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity;
      for (const [px, py] of pts) {
        if (px < minX) minX = px;
        if (py < minY) minY = py;
        if (px > maxX) maxX = px;
        if (py > maxY) maxY = py;
      }

      const pad = 16;
      const x = Math.max(0, Math.floor(minX - pad));
      const y = Math.max(0, Math.floor(minY - pad));
      const maxRight = Math.min(window.innerWidth, Math.ceil(maxX + pad));
      const maxBottom = Math.min(window.innerHeight, Math.ceil(maxY + pad));
      const width = maxRight - x;
      const height = maxBottom - y;

      if (width > 16 && height > 16) {
        window.glanceAPI?.submitSnip?.({ x, y, width, height, points: pts, mode: 'freehand' });
      } else {
        window.glanceAPI?.cancelSnip?.();
      }
    } else if (rectStartRef.current && rectEndRef.current) {
      const [sx, sy] = rectStartRef.current;
      const [ex, ey] = rectEndRef.current;
      const x = Math.min(sx, ex);
      const y = Math.min(sy, ey);
      const width = Math.abs(ex - sx);
      const height = Math.abs(ey - sy);

      if (width > 16 && height > 16) {
        window.glanceAPI?.submitSnip?.({ x, y, width, height, points: [], mode: 'rect' });
      } else {
        window.glanceAPI?.cancelSnip?.();
      }
    }
  };

  return (
    <div className="w-screen h-screen relative overflow-hidden select-none">
      <canvas
        ref={canvasRef}
        onMouseDown={handleMouseDown}
        onMouseMove={handleMouseMove}
        onMouseUp={handleMouseUp}
        className="w-full h-full block cursor-crosshair"
      />

      {/* Floating Controls Pill */}
      <div
        onMouseDown={(e) => e.stopPropagation()}
        className="absolute top-5 left-1/2 -translate-x-1/2 flex items-center gap-1 bg-[#18181b]/95 text-zinc-200 border border-white/[0.12] p-1 rounded-full text-[11.5px] font-medium shadow-2xl backdrop-blur-xl"
      >
        <button
          onClick={() => setMode('freehand')}
          className={`flex items-center gap-1.5 px-3 py-1 rounded-full transition-colors cursor-pointer ${
            mode === 'freehand'
              ? 'bg-zinc-100 text-zinc-950 font-semibold'
              : 'text-zinc-400 hover:text-zinc-200 hover:bg-white/[0.06]'
          }`}
        >
          <Pencil className="w-3 h-3" />
          <span>Draw</span>
        </button>

        <button
          onClick={() => setMode('rect')}
          className={`flex items-center gap-1.5 px-3 py-1 rounded-full transition-colors cursor-pointer ${
            mode === 'rect'
              ? 'bg-zinc-100 text-zinc-950 font-semibold'
              : 'text-zinc-400 hover:text-zinc-200 hover:bg-white/[0.06]'
          }`}
        >
          <Square className="w-3 h-3" />
          <span>Box</span>
        </button>

        <div className="w-px h-4 bg-white/[0.1] mx-1" />

        <span className="text-[11px] text-zinc-400 px-1.5">
          {mode === 'freehand' ? 'Circle region to explain' : 'Drag box over region'}
        </span>

        <button
          onClick={() => window.glanceAPI?.cancelSnip?.()}
          title="Cancel (Esc)"
          className="p-1.5 rounded-full text-zinc-400 hover:text-zinc-100 hover:bg-white/[0.08] transition-colors cursor-pointer"
        >
          <X className="w-3.5 h-3.5" />
        </button>
      </div>
    </div>
  );
}
