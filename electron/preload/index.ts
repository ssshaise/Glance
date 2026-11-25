import { contextBridge, ipcRenderer } from 'electron';
import type { GlanceAPI, SecretKeyName, UpdateStatusPayload } from './types';

const glanceAPI: GlanceAPI = {
  getBackendConfig: () => ipcRenderer.invoke('backend:get-config'),
  showOverlay: () => ipcRenderer.send('window:show-overlay'),
  hideOverlay: () => ipcRenderer.send('window:hide-overlay'),
  minimizeOverlay: () => ipcRenderer.send('window:minimize-overlay'),
  recenterOverlay: () => ipcRenderer.send('window:recenter-overlay'),
  setAlwaysOnTop: (enabled) => ipcRenderer.send('window:set-always-on-top', enabled),
  startRegionSnip: () => ipcRenderer.send('snip:start'),
  submitSnip: (payload) => ipcRenderer.send('snip:submit', payload),
  cancelSnip: () => ipcRenderer.send('snip:cancel'),
  dismissMicroPill: () => ipcRenderer.send('pill:dismiss'),
  expandFromMicroPill: (captureId) => ipcRenderer.send('pill:expand', captureId),
  startPillDrag: () => ipcRenderer.send('pill:drag-start'),
  movePillDrag: (dx, dy) => ipcRenderer.send('pill:drag-move', dx, dy),
  endPillDrag: () => ipcRenderer.send('pill:drag-end'),
  setSecret: (key, value) => ipcRenderer.invoke('secrets:set', key, value),
  hasSecret: (key) => ipcRenderer.invoke('secrets:has', key),
  deleteSecret: (key) => ipcRenderer.invoke('secrets:delete', key),
  syncSecretsToBackend: () => ipcRenderer.invoke('secrets:sync'),
  startGoogleOAuth: () => ipcRenderer.invoke('auth:start-google-oauth'),
  clearAuthSession: () => ipcRenderer.invoke('auth:clear-session'),
  onAuthUpdated: (callback) => {
    const sub = () => callback();
    ipcRenderer.on('auth:updated', sub);
    return () => ipcRenderer.removeListener('auth:updated', sub);
  },
  updateHotkey: (accelerator) => ipcRenderer.invoke('shortcuts:update-hotkey', accelerator),
  getAutoLaunch: () => ipcRenderer.invoke('app:get-autolaunch'),
  setAutoLaunch: (enabled) => ipcRenderer.invoke('app:set-autolaunch', enabled),
  openExternal: (url) => ipcRenderer.send('app:open-external', url),
  openLogsFolder: () => ipcRenderer.send('app:open-logs'),
  checkForUpdates: () => ipcRenderer.send('updater:check'),
  downloadUpdate: () => ipcRenderer.send('updater:download'),
  quitAndInstall: () => ipcRenderer.send('updater:quit-and-install'),
  onUpdateStatus: (callback) => {
    const sub = (_: any, payload: UpdateStatusPayload) => callback(payload);
    ipcRenderer.on('updater:status', sub);
    return () => ipcRenderer.removeListener('updater:status', sub);
  },
  onOpenSettings: (callback) => {
    const sub = () => callback();
    ipcRenderer.on('nav:open-settings', sub);
    return () => ipcRenderer.removeListener('nav:open-settings', sub);
  },
  onOpenHistory: (callback) => {
    const sub = () => callback();
    ipcRenderer.on('nav:open-history', sub);
    return () => ipcRenderer.removeListener('nav:open-history', sub);
  },
  onBackendStatus: (callback) => {
    const sub = (_: any, status: string) => callback(status);
    ipcRenderer.on('backend:status', sub);
    return () => ipcRenderer.removeListener('backend:status', sub);
  },
  onSnipComplete: (callback) => {
    const sub = (_: any, bounds: any) => callback(bounds);
    ipcRenderer.on('snip:complete', sub);
    return () => ipcRenderer.removeListener('snip:complete', sub);
  }
};

contextBridge.exposeInMainWorld('glanceAPI', glanceAPI);
