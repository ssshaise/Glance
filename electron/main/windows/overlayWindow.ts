import { app, BrowserWindow, screen, shell } from 'electron';
import path from 'node:path';
import { getSidecarConfig } from '../sidecar';
import { hideMicroPill, isMicroPillVisible } from './pillWindow';
import log from 'electron-log';

let overlayWindow: BrowserWindow | null = null;
let isAppQuitting = false;

export function markAppQuitting(): void {
  isAppQuitting = true;
}

export function resolveBuildAsset(filename: string): string {
  return app.isPackaged
    ? path.join(process.resourcesPath, 'build', filename)
    : path.join(__dirname, '../../build', filename);
}

function syncBoundsToBackend(win: BrowserWindow) {
  try {
    if (win.isDestroyed()) return;
    const dipBounds = win.getBounds();
    const physBounds = screen.dipToScreenRect(win, dipBounds);
    const visible = win.isVisible();
    const focused = win.isFocused();
    const config = getSidecarConfig();
    if (config.port && config.token) {
      fetch(`http://127.0.0.1:${config.port}/api/overlay-bounds`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${config.token}`
        },
        body: JSON.stringify({
          x: physBounds.x,
          y: physBounds.y,
          width: physBounds.width,
          height: physBounds.height,
          visible,
          focused
        })
      }).catch(() => {});
    }
  } catch (e) {
    // Ignore bounds sync errors
  }
}

export function createOverlayWindow(showOnReady = false): BrowserWindow {
  overlayWindow = new BrowserWindow({
    title: 'Glance',
    icon: resolveBuildAsset('tray-icon@2x.png'),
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
  overlayWindow.on('focus', () => {
    if (overlayWindow) syncBoundsToBackend(overlayWindow);
  });
  overlayWindow.on('blur', () => {
    if (overlayWindow) syncBoundsToBackend(overlayWindow);
  });
  overlayWindow.on('close', (event) => {
    if (!isAppQuitting && overlayWindow && !overlayWindow.isDestroyed()) {
      event.preventDefault();
      overlayWindow.hide();
    }
  });
  overlayWindow.on('closed', () => {
    overlayWindow = null;
  });

  overlayWindow.webContents.on('did-fail-load', (_, errorCode, errorDescription, validatedURL) => {
    log.error(`[Overlay] did-fail-load (${errorCode}): ${errorDescription} -> ${validatedURL}`);
  });
  overlayWindow.webContents.on('render-process-gone', (_, details) => {
    log.error(`[Overlay] render-process-gone: ${details.reason} (exitCode ${details.exitCode})`);
  });
  overlayWindow.webContents.on('console-message', (_, level, message, line, sourceId) => {
    if (level >= 2) {
      log.warn(`[Renderer Console L${level}] ${message} (${sourceId}:${line})`);
    }
  });

  if (showOnReady) {
    overlayWindow.once('ready-to-show', () => {
      if (overlayWindow && !overlayWindow.isDestroyed()) {
        const primaryDisplay = screen.getPrimaryDisplay();
        const { x, y, width, height } = primaryDisplay.workArea;
        const [winW, winH] = overlayWindow.getSize();
        overlayWindow.setPosition(
          Math.round(x + (width - winW) / 2),
          Math.round(y + (height - winH) / 2)
        );
        overlayWindow.show();
        overlayWindow.focus();
      }
    });
  }

  const devUrl = !app.isPackaged ? (process.env.ELECTRON_RENDERER_URL || process.env.VITE_DEV_SERVER_URL) : undefined;
  log.info(`[Overlay] Loading renderer from: ${devUrl || path.join(__dirname, '../renderer/index.html')}`);
  if (devUrl) {
    overlayWindow.loadURL(devUrl);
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

export function toggleOverlayWindow(focusOnShow = false): void {
  if (!overlayWindow || overlayWindow.isDestroyed()) {
    createOverlayWindow();
  }
  if (overlayWindow) {
    const currentlyVisible = overlayWindow.isVisible();
    log.info(`[Overlay] toggleOverlayWindow(focus=${focusOnShow}) currentlyVisible=${currentlyVisible}`);
    if (currentlyVisible) {
      overlayWindow.hide();
    } else {
      if (focusOnShow && isMicroPillVisible()) {
        hideMicroPill();
        overlayWindow.show();
        overlayWindow.focus();
        return;
      }
      positionWindowNearCursor(overlayWindow);
      const b = overlayWindow.getBounds();
      log.info(`[Overlay] Showing at x=${b.x}, y=${b.y}, w=${b.width}, h=${b.height}`);
      // Trigger capture on backend sidecar while active target window is in foreground
      try {
        const config = getSidecarConfig();
        if (config.port && config.token) {
          fetch(`http://127.0.0.1:${config.port}/api/capture`, {
            method: 'POST',
            headers: { Authorization: `Bearer ${config.token}` }
          }).catch((err) => {
            log.warn('[Overlay] Trigger capture error:', err);
          });
        }
      } catch {
        // Still show the overlay window cleanly even if sidecar isn't ready yet
      }
      if (focusOnShow) {
        overlayWindow.show();
        overlayWindow.focus();
      } else {
        overlayWindow.showInactive();
      }
    }
  }
}
