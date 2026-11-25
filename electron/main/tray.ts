import { Tray, Menu, app, nativeImage } from 'electron';
import log from 'electron-log';
import { createOverlayWindow, getOverlayWindow, resolveBuildAsset, toggleOverlayWindow } from './windows/overlayWindow';
import { openSnipWindow } from './windows/snipWindow';
import { normalizeAccelerator } from './shortcuts';

let tray: Tray | null = null;
let currentHotkeyLabel = 'Alt+G';

function ensureOverlayAndSend(channel: string): void {
  const win = (!getOverlayWindow() || getOverlayWindow()!.isDestroyed())
    ? createOverlayWindow()
    : getOverlayWindow()!;
  win.show();
  win.focus();
  win.webContents.send(channel);
}

function buildTrayMenu(): Menu {
  return Menu.buildFromTemplate([
    {
      label: 'Open Glance',
      accelerator: currentHotkeyLabel,
      type: 'normal',
      click: () => {
        toggleOverlayWindow(true);
      }
    },
    {
      label: 'Freehand Snip Region',
      accelerator: 'Alt+Shift+G',
      type: 'normal',
      click: () => {
        openSnipWindow();
      }
    },
    { type: 'separator' },
    {
      label: 'Settings',
      type: 'normal',
      click: () => {
        ensureOverlayAndSend('nav:open-settings');
      }
    },
    {
      label: 'History',
      type: 'normal',
      click: () => {
        ensureOverlayAndSend('nav:open-history');
      }
    },
    { type: 'separator' },
    {
      label: 'Quit Glance',
      type: 'normal',
      click: () => {
        app.quit();
      }
    }
  ]);
}

export function refreshTrayMenu(hotkey?: string): void {
  if (hotkey) currentHotkeyLabel = normalizeAccelerator(hotkey);
  if (tray && !tray.isDestroyed()) {
    try {
      tray.setContextMenu(buildTrayMenu());
    } catch (err) {
      log.warn('[Tray] Failed to build tray menu with accelerator:', err);
    }
  }
}

export function setupTray(initialHotkey = 'Alt+G'): Tray {
  currentHotkeyLabel = normalizeAccelerator(initialHotkey);
  const iconPath = resolveBuildAsset('tray-icon.png');
  const icon = nativeImage.createFromPath(iconPath);

  tray = new Tray(icon.resize({ width: 16, height: 16, quality: 'best' }));
  tray.setToolTip('Glance — AI Desktop Companion');

  // Attach click handler first so a menu accelerator error never disables tray click
  tray.on('click', () => {
    toggleOverlayWindow(true);
  });

  try {
    tray.setContextMenu(buildTrayMenu());
  } catch (err) {
    log.warn('[Tray] Failed to attach context menu:', err);
  }

  return tray;
}

export function getTray(): Tray | null {
  return tray;
}
