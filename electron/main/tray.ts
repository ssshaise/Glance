import { Tray, Menu, app, nativeImage } from 'electron';
import path from 'node:path';
import { getOverlayWindow, toggleOverlayWindow } from './windows/overlayWindow';
import { openSnipWindow } from './windows/snipWindow';

let tray: Tray | null = null;

export function setupTray(): Tray {
  const iconPath = path.join(__dirname, '../../build/tray-icon.png');
  const icon = nativeImage.createFromPath(iconPath);

  tray = new Tray(icon.resize({ width: 16, height: 16, quality: 'best' }));
  tray.setToolTip('Glance — AI Desktop Companion');

  const contextMenu = Menu.buildFromTemplate([
    {
      label: 'Open Glance',
      accelerator: 'Alt+G',
      type: 'normal',
      click: () => {
        toggleOverlayWindow();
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
        const win = getOverlayWindow();
        if (win) {
          win.show();
          win.focus();
          win.webContents.send('nav:open-settings');
        }
      }
    },
    {
      label: 'History',
      type: 'normal',
      click: () => {
        const win = getOverlayWindow();
        if (win) {
          win.show();
          win.focus();
          win.webContents.send('nav:open-history');
        }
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

  tray.setContextMenu(contextMenu);

  tray.on('click', () => {
    toggleOverlayWindow();
  });

  return tray;
}

export function getTray(): Tray | null {
  return tray;
}
