import { BrowserWindow, screen, shell } from 'electron';
import path from 'node:path';
import { getSidecarConfig } from '../sidecar';
import { hideMicroPill } from './pillWindow';
import log from 'electron-log';

let overlayWindow: BrowserWindow | null = null;

function syncBoundsToBackend(win: BrowserWindow) {
  try {
    if (win.isDestroyed()) return;
    const [x, y] = win.getPosition();
    const [width, height] = win.getSize();
    const visible = win.isVisible();
    const config = getSidecarConfig();
    if (config.port && config.token) {
      fetch(`http://127.0.0.1:${config.port}/api/overlay-bounds`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${config.token}`
        },
        body: JSON.stringify({ x, y, width, height, visible })
      }).catch(() => {});
    }
  } catch (e) {
    // Ignore bounds sync errors
  }
}

export function createOverlayWindow(): BrowserWindow {
  const primaryDisplay = screen.getPrimaryDisplay();
  const { width: workWidth, height: workHeight } = primaryDisplay.workArea;

  overlayWindow = new BrowserWindow({
    title: 'Glance',
    icon: path.join(__dirname, '../../build/tray-icon@2x.png'),
    width: 520,
    height: 640,
    minWidth: 380,
    minHeight: 320,
    frame: false,
    transparent: true,
    backgroundColor: '#00000000',
    alwaysOnTop: true,
    skipTaskbar: true,
    resizable: true,
    minimizable: true,
    maximizable: false,
    show: false,
    webPreferences: {
      preload: path.join(__dirname, '../preload/index.js'),
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: true,
      spellcheck: false,
      backgroundThrottling: false
    }
  });

  // Keep window always-on-top above full-screen apps and taskbar elements
  overlayWindow.setAlwaysOnTop(true, 'screen-saver');

  overlayWindow.on('move', () => {
    if (overlayWindow) syncBoundsToBackend(overlayWindow);
  });
  overlayWindow.on('resize', () => {
    if (overlayWindow) syncBoundsToBackend(overlayWindow);
  });
  overlayWindow.on('show', () => {
    hideMicroPill();
    if (overlayWindow) syncBoundsToBackend(overlayWindow);
  });
  overlayWindow.on('hide', () => {
    if (overlayWindow) syncBoundsToBackend(overlayWindow);
  });

  if (process.env.VITE_DEV_SERVER_URL) {
    overlayWindow.loadURL(process.env.VITE_DEV_SERVER_URL);
  } else {
    overlayWindow.loadFile(path.join(__dirname, '../renderer/index.html'));
  }

  // Security enforcement: Route external web navigation to the system default browser
  overlayWindow.webContents.setWindowOpenHandler(({ url }) => {
    if (url.startsWith('https:') || url.startsWith('http:')) {
      shell.openExternal(url);
    }
    return { action: 'deny' };
  });

  return overlayWindow;
}

export function getOverlayWindow(): BrowserWindow | null {
  return overlayWindow;
}

export function positionWindowNearCursor(win: BrowserWindow): void {
  const cursorPoint = screen.getCursorScreenPoint();
  const currentDisplay = screen.getDisplayNearestPoint(cursorPoint);
  const { x: workX, y: workY, width: workWidth, height: workHeight } = currentDisplay.workArea;
  const [winWidth, winHeight] = win.getSize();

  let targetX = cursorPoint.x + 12;
  let targetY = cursorPoint.y + 12;

  // Clamp layout bounds to avoid spawning outside active display work area
  if (targetX + winWidth > workX + workWidth) {
    targetX = cursorPoint.x - winWidth - 12;
  }
  if (targetY + winHeight > workY + workHeight) {
    targetY = workY + workHeight - winHeight - 12;
  }

  targetX = Math.max(workX, targetX);
  targetY = Math.max(workY, targetY);

  win.setPosition(Math.round(targetX), Math.round(targetY));
}

export function toggleOverlayWindow(): void {
  if (!overlayWindow) {
    createOverlayWindow();
  }
  if (overlayWindow) {
    if (overlayWindow.isVisible()) {
      overlayWindow.hide();
    } else {
      positionWindowNearCursor(overlayWindow);
      // Trigger capture on backend sidecar while active target window is in foreground
      const config = getSidecarConfig();
      if (config.port && config.token) {
        fetch(`http://127.0.0.1:${config.port}/api/capture`, {
          method: 'POST',
          headers: { 'Authorization': `Bearer ${config.token}` }
        }).catch((err) => {
          log.warn('[Overlay] Trigger capture error:', err);
        });
      }
      overlayWindow.showInactive();
    }
  }
}
