import { ipcMain, app, shell, screen } from 'electron';
import log from 'electron-log';
import { getSidecarConfig } from './sidecar';
import { getOverlayWindow, positionWindowNearCursor } from './windows/overlayWindow';
import { openSnipWindow, closeSnipWindow, getSnipWindow, shouldRestoreOverlayOnCancel } from './windows/snipWindow';
import { showMicroPill, hideMicroPill, beginPillDrag, movePillBy, endPillDrag } from './windows/pillWindow';
import { setSecret, hasSecret, deleteSecret, syncSecretsToBackend } from './secrets';
import { startGoogleOAuthFlow, clearStoredAuthSecrets } from './auth';
import { updateRegisteredHotkey } from './shortcuts';
import { refreshTrayMenu } from './tray';
import { checkForUpdates, downloadUpdate, quitAndInstall } from './updater';
import { getLogsDir } from './logger';
import type { SecretKeyName, SnipSubmitPayload } from '../preload/types';

export function registerIpcHandlers(): void {
  // 1. Backend configuration & token handshake
  ipcMain.handle('backend:get-config', () => {
    const config = getSidecarConfig();
    return {
      port: config.port,
      token: config.token,
      version: app.getVersion()
    };
  });

  // 2. Window control actions
  ipcMain.on('window:show-overlay', () => {
    const win = getOverlayWindow();
    if (win && !win.isDestroyed()) {
      if (!win.isVisible()) {
        positionWindowNearCursor(win);
        win.show();
      }
      win.focus();
    }
  });

  ipcMain.on('window:hide-overlay', () => {
    const win = getOverlayWindow();
    if (win && !win.isDestroyed()) {
      win.hide();
    }
  });

  ipcMain.on('window:minimize-overlay', () => {
    const win = getOverlayWindow();
    if (win && !win.isDestroyed()) {
      const [x, y] = win.getPosition();
      const [w] = win.getSize();
      win.hide();
      showMicroPill(x + Math.max(0, w - 48), y + 6);
    }
  });

  ipcMain.on('window:recenter-overlay', () => {
    const win = getOverlayWindow();
    if (win && !win.isDestroyed()) {
      positionWindowNearCursor(win);
      win.show();
      win.focus();
    }
  });

  ipcMain.on('window:set-always-on-top', (_, enabled: boolean) => {
    const win = getOverlayWindow();
    if (win && !win.isDestroyed()) {
      win.setAlwaysOnTop(enabled, 'screen-saver');
    }
  });

  // 3. Screen region snip
  ipcMain.on('snip:start', () => {
    openSnipWindow();
  });

  ipcMain.on('snip:cancel', () => {
    closeSnipWindow();
    if (shouldRestoreOverlayOnCancel()) {
      const win = getOverlayWindow();
      if (win && !win.isDestroyed()) {
        win.showInactive();
      }
    }
  });

  ipcMain.on('snip:submit', async (_, payload: SnipSubmitPayload) => {
    try {
      const snipWin = getSnipWindow();
      const snipBounds = snipWin && !snipWin.isDestroyed() ? snipWin.getBounds() : { x: 0, y: 0, width: 1920, height: 1080 };
      const dipRect = {
        x: Math.round(snipBounds.x + payload.x),
        y: Math.round(snipBounds.y + payload.y),
        width: Math.max(12, Math.round(payload.width)),
        height: Math.max(12, Math.round(payload.height))
      };

      const physRect = snipWin && !snipWin.isDestroyed()
        ? screen.dipToScreenRect(snipWin, dipRect)
        : dipRect;

      const scaleX = dipRect.width > 0 ? physRect.width / dipRect.width : 1;
      const scaleY = dipRect.height > 0 ? physRect.height / dipRect.height : 1;
      const scaledRelPoints = (payload.points || []).map(([px, py]) => [
        Math.round((px - payload.x) * scaleX),
        Math.round((py - payload.y) * scaleY)
      ]);

      closeSnipWindow();
      // Allow Windows compositor to clear translucent snip scrim before MSS grabs pixels
      await new Promise((r) => setTimeout(r, 140));

      const config = getSidecarConfig();
      if (config.port && config.token) {
        const res = await fetch(`http://127.0.0.1:${config.port}/api/snip`, {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            Authorization: `Bearer ${config.token}`
          },
          body: JSON.stringify({
            rect: [physRect.x, physRect.y, physRect.x + physRect.width, physRect.y + physRect.height],
            points: scaledRelPoints,
            mode: payload.mode || 'freehand'
          })
        });
        if (!res.ok) {
          log.warn(`[Snip] Backend /api/snip failed with status ${res.status}`);
          if (shouldRestoreOverlayOnCancel()) {
            const win = getOverlayWindow();
            if (win && !win.isDestroyed()) win.showInactive();
          }
        }
      }
    } catch (err) {
      log.error('[Snip] Failed to process snip capture:', err);
      closeSnipWindow();
      if (shouldRestoreOverlayOnCancel()) {
        const win = getOverlayWindow();
        if (win && !win.isDestroyed()) win.showInactive();
      }
    }
  });

  // 4. Micro-pill companion actions
  ipcMain.on('pill:dismiss', () => {
    hideMicroPill();
  });

  ipcMain.on('pill:drag-start', () => {
    beginPillDrag();
  });

  ipcMain.on('pill:drag-move', (_, dx: number, dy: number) => {
    movePillBy(dx, dy);
  });

  ipcMain.on('pill:drag-end', () => {
    endPillDrag();
  });

  ipcMain.on('pill:expand', () => {
    hideMicroPill();
    const win = getOverlayWindow();
    if (win && !win.isDestroyed()) {
      win.show();
      win.focus();
    }
  });

  // 5. Windows DPAPI Encrypted Secrets Vault
  ipcMain.handle('secrets:set', async (_, key: SecretKeyName, value: string) => {
    const ok = await setSecret(key, value);
    if (ok) {
      const config = getSidecarConfig();
      await syncSecretsToBackend(config.port, config.token);
    }
    return ok;
  });

  ipcMain.handle('secrets:has', async (_, key: SecretKeyName) => {
    return await hasSecret(key);
  });

  ipcMain.handle('secrets:delete', async (_, key: SecretKeyName) => {
    const ok = await deleteSecret(key);
    if (ok) {
      const config = getSidecarConfig();
      await syncSecretsToBackend(config.port, config.token);
    }
    return ok;
  });

  ipcMain.handle('secrets:sync', async () => {
    const config = getSidecarConfig();
    return await syncSecretsToBackend(config.port, config.token);
  });

  ipcMain.handle('auth:start-google-oauth', async () => {
    return await startGoogleOAuthFlow();
  });

  ipcMain.handle('auth:clear-session', async () => {
    const ok = await clearStoredAuthSecrets();
    try {
      const config = getSidecarConfig();
      await syncSecretsToBackend(config.port, config.token);
    } catch {
      // Backend may not be ready during shutdown
    }
    return ok;
  });

  // 6. Global hotkeys & auto-launch
  ipcMain.handle('shortcuts:update-hotkey', async (_, accelerator: string) => {
    const ok = updateRegisteredHotkey(accelerator);
    if (ok) {
      refreshTrayMenu(accelerator);
      try {
        const config = getSidecarConfig();
        await fetch(`http://127.0.0.1:${config.port}/api/config`, {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            Authorization: `Bearer ${config.token}`
          },
          body: JSON.stringify({ hotkey: accelerator })
        });
      } catch {
        // Hotkey stays active even if config sync fails
      }
    }
    return ok;
  });

  ipcMain.handle('app:get-autolaunch', () => {
    return app.getLoginItemSettings().openAtLogin;
  });

  ipcMain.handle('app:set-autolaunch', (_, enabled: boolean) => {
    app.setLoginItemSettings({ openAtLogin: enabled });
  });

  // 7. System integration & external shell
  ipcMain.on('app:open-external', (_, url: string) => {
    if (url.startsWith('http:') || url.startsWith('https:')) {
      shell.openExternal(url);
    }
  });

  ipcMain.on('app:open-logs', () => {
    shell.openPath(getLogsDir());
  });

  // 8. Auto-updater IPC triggers
  ipcMain.on('updater:check', () => {
    checkForUpdates();
  });

  ipcMain.on('updater:download', () => {
    downloadUpdate();
  });

  ipcMain.on('updater:quit-and-install', () => {
    quitAndInstall();
  });
}
