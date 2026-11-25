import { app } from 'electron';
import { spawn, ChildProcess } from 'node:child_process';
import crypto from 'node:crypto';
import path from 'node:path';
import fs from 'node:fs';
import appData from 'appdata-path';
import log from 'electron-log';
import { syncSecretsToBackend } from './secrets';

let sidecarProcess: ChildProcess | null = null;
let sidecarConfig: { port: number; token: string } | null = null;

export async function initializeSidecar(): Promise<{ port: number; token: string }> {
  const token = crypto.randomBytes(32).toString('hex');
  const dataDir = path.join(appData('Glance'), 'Glance');

  const isDev = !app.isPackaged;

  let executablePath = 'python';
  let args: string[] = [];

  if (isDev) {
    // Look for virtualenv python or system python
    const venvPython = path.join(__dirname, '../../backend/.venv/Scripts/python.exe');
    if (fs.existsSync(venvPython)) {
      executablePath = venvPython;
    } else {
      executablePath = 'python';
    }
    const serverScript = path.join(__dirname, '../../backend/server.py');
    args = [serverScript];
  } else {
    executablePath = path.join(process.resourcesPath, 'backend/glance-backend.exe');
    if (!fs.existsSync(executablePath)) {
      throw new Error(`Packaged backend binary missing at: ${executablePath}`);
    }
    args = [];
  }

  log.info(`[Sidecar] Launching sidecar from: ${executablePath} ${args.join(' ')}`);

  return new Promise((resolve, reject) => {
    const timeout = setTimeout(() => {
      reject(new Error('Sidecar failed to emit startup handshake within 35 seconds.'));
    }, 35000);

    sidecarProcess = spawn(executablePath, args, {
      env: {
        ...process.env,
        GLANCE_IPC_TOKEN: token,
        GLANCE_PARENT_PID: process.pid.toString(),
        GLANCE_DATA_DIR: dataDir,
        GLANCE_HOST: '127.0.0.1',
        GLANCE_PORT: '0'
      },
      windowsHide: true
    });

    sidecarProcess.stdout?.on('data', async (data: Buffer) => {
      const lines = data.toString().split('\n');
      for (const line of lines) {
        if (line.startsWith('GLANCE_SIDECAR_READY:')) {
          clearTimeout(timeout);
          try {
            const payload = JSON.parse(line.replace('GLANCE_SIDECAR_READY:', '').trim());
            sidecarConfig = { port: payload.port, token };
            
            log.info(`[Sidecar] Bound to port ${payload.port} (PID ${payload.pid}). Probing health...`);

            // Validate auth bearer handshake with retries
            let res: Response | null = null;
            let lastErr: any = null;

            for (let attempt = 1; attempt <= 50; attempt++) {
              try {
                res = await fetch(`http://127.0.0.1:${payload.port}/health`, {
                  headers: { Authorization: `Bearer ${token}` }
                });
                if (res && res.status === 200) {
                  break;
                }
              } catch (fetchErr) {
                lastErr = fetchErr;
                await new Promise((r) => setTimeout(r, 120));
              }
            }

            if (res && res.status === 200) {
              log.info(`[Sidecar] Health check succeeded on port ${payload.port}.`);
              await syncSecretsToBackend(payload.port, token);
              resolve(sidecarConfig);
            } else {
              const errMsg = lastErr?.message || (res ? `Status ${res.status}` : 'Unknown error');
              log.error(`[Sidecar] Health check failed after 50 retries: ${errMsg}`);
              reject(new Error(`Sidecar health check failed: ${errMsg}`));
            }
          } catch (parseErr) {
            reject(parseErr);
          }
        }
      }
    });

    sidecarProcess.stderr?.on('data', (data: Buffer) => {
      log.warn(`[Sidecar Stderr] ${data.toString()}`);
    });

    sidecarProcess.on('exit', (code) => {
      log.warn(`[Sidecar] Process exited with code ${code}`);
    });

    sidecarProcess.on('error', (err) => {
      clearTimeout(timeout);
      log.error(`[Sidecar] Process spawn error: ${err}`);
      reject(err);
    });
  });
}

export function getSidecarConfig(): { port: number; token: string } {
  if (!sidecarConfig) {
    throw new Error('Sidecar configuration requested before initialization.');
  }
  return sidecarConfig;
}

export function stopSidecar(): void {
  if (sidecarProcess && !sidecarProcess.killed) {
    try {
      sidecarProcess.kill();
    } catch (e) {
      log.error('[Sidecar] Failed to kill process:', e);
    }
    sidecarProcess = null;
  }
  sidecarConfig = null;
}
