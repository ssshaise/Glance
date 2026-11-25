import { app, dialog, session } from 'electron';
import { initializeSidecar, stopSidecar } from './sidecar';
import { createOverlayWindow, getOverlayWindow, markAppQuitting } from './windows/overlayWindow';
import { setupTray } from './tray';
import { normalizeAccelerator, setupShortcuts, unregisterShortcuts } from './shortcuts';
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

    let initialHotkey = 'Alt+G';
    try {
      const config = await initializeSidecar();
      applySecurityHeaders(config.port);
      try {
        const cfgRes = await fetch(`http://127.0.0.1:${config.port}/api/config`, {
          headers: { Authorization: `Bearer ${config.token}` }
        });
        if (cfgRes.ok) {
          const cfgData = await cfgRes.json();
          if (typeof cfgData?.hotkey === 'string' && cfgData.hotkey.trim()) {
            initialHotkey = normalizeAccelerator(cfgData.hotkey);
          }
        }
      } catch {
        // Fallback to default Alt+G if config read fails
      }
    } catch (err: any) {
      log.error('[Glance Desktop] Sidecar failed to initialize:', err);
      dialog.showErrorBox(
        'Glance Backend Failed to Start',
        `Glance could not start its background AI service.\n\n${err?.message || err}`
      );
    }

    createOverlayWindow();
    setupTray(initialHotkey);
    setupShortcuts(initialHotkey);
  });

  app.on('before-quit', () => {
    markAppQuitting();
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
  const csp = !app.isPackaged
    ? `default-src 'self'; script-src 'self' 'unsafe-inline' 'unsafe-eval' http://localhost:5173; style-src 'self' 'unsafe-inline' http://localhost:5173; font-src 'self' data: http://localhost:5173; img-src 'self' data: blob: http://localhost:5173; media-src 'self' data: blob:; connect-src 'self' http://127.0.0.1:${port} ws://127.0.0.1:${port} http://localhost:5173 ws://localhost:5173;`
    : `default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; font-src 'self' data:; img-src 'self' data: blob:; media-src 'self' data: blob:; connect-src 'self' http://127.0.0.1:${port} ws://127.0.0.1:${port};`;

  session.defaultSession.webRequest.onHeadersReceived((details, callback) => {
    callback({
      responseHeaders: {
        ...details.responseHeaders,
        'Content-Security-Policy': [csp]
      }
    });
  });
}
