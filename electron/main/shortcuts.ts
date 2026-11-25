import { globalShortcut } from 'electron';
import { toggleOverlayWindow } from './windows/overlayWindow';
import { openSnipWindow } from './windows/snipWindow';
import log from 'electron-log';

let currentHotkey = 'Alt+G';

export function setupShortcuts(customHotkey?: string): void {
  if (customHotkey) {
    currentHotkey = customHotkey;
  }

  globalShortcut.unregisterAll();

  // Primary Glance toggle hotkey
  const registeredPrimary = globalShortcut.register(currentHotkey, () => {
    log.info(`[Shortcuts] Triggered ${currentHotkey}`);
    toggleOverlayWindow();
  });

  if (!registeredPrimary) {
    log.warn(`[Shortcuts] Failed to register global shortcut: ${currentHotkey}`);
  }

  // Region snip hotkey: Alt+Shift+G
  const registeredSnip = globalShortcut.register('Alt+Shift+G', () => {
    log.info('[Shortcuts] Triggered Alt+Shift+G (Region Snip)');
    openSnipWindow();
  });

  if (!registeredSnip) {
    log.warn('[Shortcuts] Failed to register global shortcut: Alt+Shift+G');
  }
}

export function updateRegisteredHotkey(newHotkey: string): boolean {
  try {
    setupShortcuts(newHotkey);
    return true;
  } catch (err) {
    log.error('[Shortcuts] Failed to update hotkey:', err);
    return false;
  }
}

export function unregisterShortcuts(): void {
  globalShortcut.unregisterAll();
}
