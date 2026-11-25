import { autoUpdater } from 'electron-updater';
import { getOverlayWindow } from './windows/overlayWindow';
import log from 'electron-log';
import type { UpdateStatusPayload } from '../preload/types';

export function setupUpdater(): void {
  autoUpdater.logger = log;
  autoUpdater.autoDownload = false;
  autoUpdater.autoInstallOnAppQuit = true;

  const broadcastStatus = (payload: UpdateStatusPayload) => {
    const win = getOverlayWindow();
    if (win && !win.isDestroyed()) {
      win.webContents.send('updater:status', payload);
    }
  };

  autoUpdater.on('checking-for-update', () => {
    broadcastStatus({ status: 'checking' });
  });

  autoUpdater.on('update-available', (info) => {
    broadcastStatus({ status: 'available', version: info.version });
  });

  autoUpdater.on('update-not-available', () => {
    broadcastStatus({ status: 'checking' });
  });

  autoUpdater.on('download-progress', (progressObj) => {
    broadcastStatus({
      status: 'downloading',
      percent: Math.round(progressObj.percent)
    });
  });

  autoUpdater.on('update-downloaded', (info) => {
    broadcastStatus({ status: 'downloaded', version: info.version });
  });

  autoUpdater.on('error', (err) => {
    broadcastStatus({ status: 'error', error: err.message });
  });
}

export function checkForUpdates(): void {
  try {
    autoUpdater.checkForUpdates();
  } catch (err) {
    log.error('[Updater] Check failed:', err);
  }
}

export function downloadUpdate(): void {
  try {
    autoUpdater.downloadUpdate();
  } catch (err) {
    log.error('[Updater] Download failed:', err);
  }
}

export function quitAndInstall(): void {
  try {
    autoUpdater.quitAndInstall();
  } catch (err) {
    log.error('[Updater] Install failed:', err);
  }
}
