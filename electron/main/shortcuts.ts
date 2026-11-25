import { globalShortcut } from 'electron';
import { toggleOverlayWindow } from './windows/overlayWindow';
import { openSnipWindow } from './windows/snipWindow';
import log from 'electron-log';

let currentHotkey = 'Alt+G';

/**
 * Converts pynput-style hotkey syntax (e.g. "<alt>+g") or lowercase strings
 * into a valid Electron globalShortcut / Menu accelerator (e.g. "Alt+G").
 */
export function normalizeAccelerator(raw?: string): string {
  if (!raw || typeof raw !== 'string') return 'Alt+G';
  const cleaned = raw.replace(/[<>]/g, '').trim();
  if (!cleaned) return 'Alt+G';

  const parts = cleaned
    .split('+')
    .map((p) => p.trim())
    .filter(Boolean)
    .map((part) => {
      const low = part.toLowerCase();
      if (low === 'alt' || low === 'option') return 'Alt';
      if (low === 'ctrl' || low === 'control' || low === 'cmdorctrl' || low === 'commandorcontrol') {
        return 'CommandOrControl';
      }
      if (low === 'shift') return 'Shift';
      if (low === 'cmd' || low === 'command' || low === 'super' || low === 'win' || low === 'meta') {
        return 'Super';
      }
      if (low.length === 1) return low.toUpperCase();
      return part.charAt(0).toUpperCase() + part.slice(1);
    });

  if (parts.length < 2) return 'Alt+G';
  return parts.join('+');
}

export function setupShortcuts(customHotkey?: string): void {
  if (customHotkey) {
    currentHotkey = normalizeAccelerator(customHotkey);
  }

  globalShortcut.unregisterAll();

  // Primary Glance toggle hotkey (fallback to Alt+G if custom hotkey fails)
  let registeredPrimary = false;
  try {
    registeredPrimary = globalShortcut.register(currentHotkey, () => {
      log.info(`[Shortcuts] Triggered ${currentHotkey}`);
      toggleOverlayWindow();
    });
  } catch (err) {
    log.warn(`[Shortcuts] Invalid shortcut "${currentHotkey}", falling back to Alt+G:`, err);
  }

  if (!registeredPrimary && currentHotkey !== 'Alt+G') {
    currentHotkey = 'Alt+G';
    try {
      registeredPrimary = globalShortcut.register('Alt+G', () => {
        log.info('[Shortcuts] Triggered Alt+G');
        toggleOverlayWindow();
      });
    } catch (err) {
      log.error('[Shortcuts] Fallback Alt+G registration failed:', err);
    }
  }

  if (!registeredPrimary) {
    log.warn(`[Shortcuts] Failed to register global shortcut: ${currentHotkey}`);
  }

  // Region snip hotkey: Alt+Shift+G
  try {
    const registeredSnip = globalShortcut.register('Alt+Shift+G', () => {
      log.info('[Shortcuts] Triggered Alt+Shift+G (Region Snip)');
      openSnipWindow();
    });
    if (!registeredSnip) {
      log.warn('[Shortcuts] Failed to register global shortcut: Alt+Shift+G');
    }
  } catch (err) {
    log.error('[Shortcuts] Failed registering Alt+Shift+G:', err);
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
