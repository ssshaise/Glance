import http from 'node:http';
import crypto from 'node:crypto';
import { shell } from 'electron';
import log from 'electron-log';
import { getSidecarConfig } from './sidecar';
import { setSecret, deleteSecret, syncSecretsToBackend } from './secrets';
import { getOverlayWindow } from './windows/overlayWindow';

function base64Url(buf: Buffer): string {
  return buf.toString('base64').replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
}

const CALLBACK_HTML = `<!doctype html>
<html>
<head>
  <meta charset="utf-8" />
  <title>Glance Sign In</title>
  <style>
    body { margin: 0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; background: #121214; color: #f4f4f5; display: flex; align-items: center; justify-content: center; height: 100vh; }
    .card { text-align: center; padding: 28px 36px; border-radius: 14px; background: #18181b; border: 1px solid rgba(255,255,255,0.08); max-width: 360px; }
    h1 { font-size: 16px; margin: 0 0 8px; font-weight: 600; }
    p { font-size: 13px; color: #a1a1aa; margin: 0; line-height: 1.5; }
  </style>
</head>
<body>
  <div class="card">
    <h1 id="title">Completing sign-in...</h1>
    <p id="msg">You can return to Glance in a moment.</p>
  </div>
  <script>
    (async function () {
      const qs = new URLSearchParams(window.location.search);
      const hash = new URLSearchParams(window.location.hash.replace(/^#/, ''));
      const payload = {
        code: qs.get('code') || '',
        access_token: hash.get('access_token') || qs.get('access_token') || '',
        refresh_token: hash.get('refresh_token') || qs.get('refresh_token') || '',
        error: qs.get('error_description') || hash.get('error_description') || qs.get('error') || ''
      };
      try {
        const res = await fetch('/complete', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payload)
        });
        if (res.ok) {
          document.getElementById('title').textContent = 'Signed in to Glance';
          document.getElementById('msg').textContent = 'You can safely close this browser tab.';
        } else {
          document.getElementById('title').textContent = 'Sign-in failed';
          document.getElementById('msg').textContent = 'Please close this tab and try again in Glance.';
        }
      } catch (e) {
        document.getElementById('title').textContent = 'Sign-in completed';
      }
    })();
  </script>
</body>
</html>`;

export async function clearStoredAuthSecrets(): Promise<boolean> {
  await deleteSecret('SUPABASE_ACCESS_TOKEN');
  await deleteSecret('SUPABASE_REFRESH_TOKEN');
  await deleteSecret('SUPABASE_USER_JSON');
  return true;
}

export async function startGoogleOAuthFlow(): Promise<{ success: boolean; error?: string }> {
  let cfg: { port: number; token: string };
  try {
    cfg = getSidecarConfig();
  } catch (err: any) {
    return { success: false, error: err?.message || 'Backend is not ready yet.' };
  }

  // Ask backend for configured Supabase URL
  let supabaseUrl = '';
  try {
    const res = await fetch(`http://127.0.0.1:${cfg.port}/api/auth/session`, {
      headers: { Authorization: `Bearer ${cfg.token}` }
    });
    if (!res.ok) {
      return { success: false, error: `Backend auth configuration returned status ${res.status}.` };
    }
    const data = await res.json();
    supabaseUrl = (data?.supabase_url || '').replace(/\/+$/, '');
  } catch {
    return { success: false, error: 'Could not reach backend auth configuration.' };
  }

  if (!supabaseUrl) {
    return { success: false, error: 'Supabase URL is not configured.' };
  }

  const codeVerifier = base64Url(crypto.randomBytes(32));
  const codeChallenge = base64Url(crypto.createHash('sha256').update(codeVerifier).digest());

  return await new Promise((resolve) => {
    let settled = false;
    let server: http.Server | null = null;
    let timer: NodeJS.Timeout | null = null;

    const finish = (result: { success: boolean; error?: string }) => {
      if (settled) return;
      settled = true;
      if (timer) clearTimeout(timer);
      if (server) {
        try {
          server.close();
        } catch {
          // ignore
        }
      }
      const win = getOverlayWindow();
      if (win && !win.isDestroyed()) {
        win.show();
        win.focus();
        if (result.success) {
          win.webContents.send('auth:updated');
        }
      }
      resolve(result);
    };

    server = http.createServer((req, res) => {
      const reqUrl = new URL(req.url || '/', 'http://127.0.0.1');
      if (req.method === 'GET' && reqUrl.pathname === '/auth/callback') {
        res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8' });
        res.end(CALLBACK_HTML);
        return;
      }

      if (req.method === 'POST' && reqUrl.pathname === '/complete') {
        let body = '';
        req.on('data', (chunk) => {
          body += chunk.toString();
        });
        req.on('end', async () => {
          try {
            const payload = JSON.parse(body || '{}');
            if (payload.error) {
              res.writeHead(400);
              res.end('error');
              finish({ success: false, error: String(payload.error) });
              return;
            }

            const exchangeRes = await fetch(`http://127.0.0.1:${cfg.port}/api/auth/oauth/exchange`, {
              method: 'POST',
              headers: {
                'Content-Type': 'application/json',
                Authorization: `Bearer ${cfg.token}`
              },
              body: JSON.stringify({
                code: payload.code || '',
                code_verifier: codeVerifier,
                access_token: payload.access_token || '',
                refresh_token: payload.refresh_token || ''
              })
            });

            const authData = await exchangeRes.json();
            if (!exchangeRes.ok || !authData?.authenticated) {
              res.writeHead(400);
              res.end('exchange_failed');
              finish({ success: false, error: authData?.detail || 'OAuth verification failed.' });
              return;
            }

            await setSecret('SUPABASE_ACCESS_TOKEN', authData.access_token || '');
            if (authData.refresh_token) {
              await setSecret('SUPABASE_REFRESH_TOKEN', authData.refresh_token);
            }
            if (authData.user) {
              await setSecret('SUPABASE_USER_JSON', JSON.stringify(authData.user));
            }
            await syncSecretsToBackend(cfg.port, cfg.token);

            res.writeHead(200);
            res.end('ok');
            finish({ success: true });
          } catch (err: any) {
            log.error('[Auth] OAuth callback exchange error:', err);
            res.writeHead(500);
            res.end('error');
            finish({ success: false, error: err?.message || 'OAuth exchange failed.' });
          }
        });
        return;
      }

      res.writeHead(404);
      res.end('Not found');
    });

    server.listen(0, '127.0.0.1', () => {
      const addr = server?.address();
      if (!addr || typeof addr === 'string') {
        finish({ success: false, error: 'Failed to bind local OAuth callback port.' });
        return;
      }
      const redirectUri = `http://127.0.0.1:${addr.port}/auth/callback`;
      const authorizeUrl =
        `${supabaseUrl}/auth/v1/authorize` +
        `?provider=google` +
        `&redirect_to=${encodeURIComponent(redirectUri)}` +
        `&code_challenge=${encodeURIComponent(codeChallenge)}` +
        `&code_challenge_method=s256`;

      shell.openExternal(authorizeUrl);
    });

    timer = setTimeout(() => {
      finish({ success: false, error: 'Google sign-in timed out. Please try again.' });
    }, 3 * 60 * 1000);
  });
}
