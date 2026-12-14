import { app, BrowserWindow, screen } from 'electron';
import path from 'node:path';

let pillWindow: BrowserWindow | null = null;
let dragStartPos: [number, number] | null = null;

export function showMicroPill(x: number, y: number): void {
  if (!pillWindow || pillWindow.isDestroyed()) {
    pillWindow = new BrowserWindow({
      width: 38,
      height: 38,
      frame: false,
      transparent: true,
      backgroundColor: '#00000000',
      hasShadow: false,
      thickFrame: false,
      alwaysOnTop: true,
      skipTaskbar: true,
      focusable: false,
      resizable: false,
      webPreferences: {
        preload: path.join(__dirname, '../preload/index.js'),
        contextIsolation: true,
        sandbox: true
      }
    });

    pillWindow.setAlwaysOnTop(true, 'screen-saver');
    const devUrl = !app.isPackaged ? (process.env.ELECTRON_RENDERER_URL || process.env.VITE_DEV_SERVER_URL) : undefined;
    if (devUrl) {
      pillWindow.loadURL(`${devUrl}#/pill`);
    } else {
      pillWindow.loadFile(path.join(__dirname, '../renderer/index.html'), { hash: '/pill' });
    }
    pillWindow.on('closed', () => {
      pillWindow = null;
      dragStartPos = null;
    });
  }

  const display = screen.getDisplayNearestPoint({ x: Math.round(x), y: Math.round(y) });
  const wa = display.workArea;
  const clampedX = Math.max(wa.x, Math.min(wa.x + wa.width - 38, Math.round(x)));
  const clampedY = Math.max(wa.y, Math.min(wa.y + wa.height - 38, Math.round(y)));

  pillWindow.setPosition(clampedX, clampedY);
  pillWindow.showInactive();
}

export function beginPillDrag(): void {
  if (pillWindow && !pillWindow.isDestroyed()) {
    const pos = pillWindow.getPosition();
    dragStartPos = [pos[0], pos[1]];
  }
}

export function movePillBy(dx: number, dy: number): void {
  if (!pillWindow || pillWindow.isDestroyed() || !dragStartPos) return;
  const targetX = Math.round(dragStartPos[0] + dx);
  const targetY = Math.round(dragStartPos[1] + dy);
  const display = screen.getDisplayNearestPoint({ x: targetX, y: targetY });
  const wa = display.workArea;
  const clampedX = Math.max(wa.x, Math.min(wa.x + wa.width - 38, targetX));
  const clampedY = Math.max(wa.y, Math.min(wa.y + wa.height - 38, targetY));
  pillWindow.setPosition(clampedX, clampedY);
}

export function endPillDrag(): void {
  dragStartPos = null;
}

export function hideMicroPill(): void {
  if (pillWindow && !pillWindow.isDestroyed()) {
    pillWindow.hide();
  }
}

export function isMicroPillVisible(): boolean {
  return Boolean(pillWindow && !pillWindow.isDestroyed() && pillWindow.isVisible());
}
