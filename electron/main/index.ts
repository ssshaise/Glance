import { app, session } from 'electron';
import { initializeSidecar, stopSidecar } from './sidecar';
import { createOverlayWindow, getOverlayWindow } from './windows/overlayWindow';
import { setupTray } from './tray';
import { setupShortcuts, unregisterShortcuts } from './shortcuts';
import { registerIpcHandlers } from './ipc';
import { initLogger } from './logger';
import { setupLifecycleMonitors } from './lifecycle';
import { setupUpdater } from './updater';
import log from 'electron-log';

const isSingleInstance = app.requestSingleInstanceLock();

if (!isSingleInstance) {
  log.info('[Glance Desktop] Another instance is already running. Quitting.');
  app.quit();
} else {
  app.on('second-instance', () => {
    const win = getOverlayWindow();
    if (win) {
      if (win.isMinimized()) win.restore();
      win.show();
      win.focus();
    }
  });

  app.whenReady().then(async () => {
    initLogger();
    app.setAppUserModelId('com.glance.desktop');

    registerIpcHandlers();
    setupLifecycleMonitors();
    setupUpdater();

    try {
      const config = await initializeSidecar();
      applySecurityHeaders(config.port);
    } catch (err) {
      log.error('[Glance Desktop] Sidecar failed to initialize:', err);
    }
    
    createOverlayWindow();
    setupTray();
    setupShortcuts();
  });

  app.on('will-quit', () => {
    unregisterShortcuts();
    stopSidecar();
  });

  app.on('window-all-closed', () => {
    // Prevent application exit when all UI windows are hidden (tray app behavior)
  });
}

export function applySecurityHeaders(port: number): void {
  session.defaultSession.webRequest.onHeadersReceived((details, callback) => {
    callback({
      responseHeaders: {
        ...details.responseHeaders,
        'Content-Security-Policy': [
          `default-src 'self'; script-src 'self' 'unsafe-eval'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; media-src 'self' data: blob:; connect-src 'self' http://127.0.0.1:${port} ws://127.0.0.1:${port} http://localhost:5173 ws://localhost:5173;`
        ]
      }
    });
  });
}
