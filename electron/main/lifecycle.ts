import { powerMonitor, screen } from 'electron';
import { getOverlayWindow, positionWindowNearCursor } from './windows/overlayWindow';
import { getSidecarConfig } from './sidecar';
import log from 'electron-log';

export function setupLifecycleMonitors(): void {
  powerMonitor.on('resume', async () => {
    log.info('[Lifecycle] System resumed from sleep. Verifying sidecar health...');
    try {
      const config = getSidecarConfig();
      const res = await fetch(`http://127.0.0.1:${config.port}/health`, {
        headers: { Authorization: `Bearer ${config.token}` }
      });
      if (!res.ok) throw new Error(`Healthcheck returned status ${res.status}`);
      log.info('[Lifecycle] Sidecar health verified post-resume.');
    } catch (err) {
      log.warn('[Lifecycle] Sidecar unhealthy post-resume:', err);
    }
  });

  screen.on('display-removed', () => {
    const win = getOverlayWindow();
    if (win && win.isVisible()) {
      const winBounds = win.getBounds();
      const currentDisplay = screen.getDisplayMatching(winBounds);
      if (!currentDisplay) {
        positionWindowNearCursor(win);
      }
    }
  });
}
