import { app, BrowserWindow, screen } from 'electron';
import path from 'node:path';
import { getOverlayWindow } from './overlayWindow';

let snipWindow: BrowserWindow | null = null;
let restoreOverlayOnCancel = false;

export function getSnipWindow(): BrowserWindow | null {
  return snipWindow;
}

export function shouldRestoreOverlayOnCancel(): boolean {
  return restoreOverlayOnCancel;
}

export function openSnipWindow(): void {
  if (snipWindow && !snipWindow.isDestroyed()) {
    snipWindow.focus();
    return;
  }

  const overlay = getOverlayWindow();
  restoreOverlayOnCancel = Boolean(overlay && !overlay.isDestroyed() && overlay.isVisible());
  if (restoreOverlayOnCancel && overlay) {
    overlay.hide();
  }

  // Calculate bounding rectangle covering all active displays
  const displays = screen.getAllDisplays();
  let minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity;

  for (const d of displays) {
    minX = Math.min(minX, d.bounds.x);
    minY = Math.min(minY, d.bounds.y);
    maxX = Math.max(maxX, d.bounds.x + d.bounds.width);
    maxY = Math.max(maxY, d.bounds.y + d.bounds.height);
  }
  if (!Number.isFinite(minX)) {
    minX = 0; minY = 0; maxX = 1920; maxY = 1080;
  }

  snipWindow = new BrowserWindow({
    x: minX,
    y: minY,
    width: maxX - minX,
    height: maxY - minY,
    frame: false,
    transparent: true,
    backgroundColor: '#00000000',
    alwaysOnTop: true,
    skipTaskbar: true,
    resizable: false,
    movable: false,
    enableLargerThanScreen: true,
    webPreferences: {
      preload: path.join(__dirname, '../preload/index.js'),
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: true
    }
  });

  snipWindow.setAlwaysOnTop(true, 'screen-saver');
  const devUrl = !app.isPackaged ? (process.env.ELECTRON_RENDERER_URL || process.env.VITE_DEV_SERVER_URL) : undefined;
  if (devUrl) {
    snipWindow.loadURL(`${devUrl}#/snip`);
  } else {
    snipWindow.loadFile(path.join(__dirname, '../renderer/index.html'), { hash: '/snip' });
  }
  snipWindow.once('ready-to-show', () => {
    if (snipWindow && !snipWindow.isDestroyed()) {
      snipWindow.show();
      snipWindow.focus();
    }
  });

  snipWindow.on('closed', () => {
    snipWindow = null;
  });
}

export function closeSnipWindow(): void {
  if (snipWindow && !snipWindow.isDestroyed()) {
    snipWindow.close();
    snipWindow = null;
  }
}
