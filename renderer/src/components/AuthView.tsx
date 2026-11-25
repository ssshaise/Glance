import { useState } from 'react';
import { Mail, Lock, User, Loader2, ArrowRight, CheckCircle2, AlertCircle, Settings2 } from 'lucide-react';
import { useGlanceStore } from '../store/useGlanceStore';
import { GlanceLogo } from './GlanceLogo';

type AuthMode = 'login' | 'signup' | 'reset';

export function AuthView() {
  const { backendConfig, supabaseConfigured, refreshAuthSession } = useGlanceStore();
  const [mode, setMode] = useState<AuthMode>('login');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [fullName, setFullName] = useState('');
  const [loading, setLoading] = useState(false);
  const [oauthLoading, setOauthLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [infoMsg, setInfoMsg] = useState<string | null>(null);

  // Developer/self-host Supabase config fallback when .env isn't pre-populated
  const [showSetup, setShowSetup] = useState(!supabaseConfigured);
  const [supaUrl, setSupaUrl] = useState('');
  const [supaAnonKey, setSupaAnonKey] = useState('');

  const handleSaveSupabaseConfig = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!backendConfig || !supaUrl.trim() || !supaAnonKey.trim()) return;
    setLoading(true);
    setErrorMsg(null);
    try {
      const cleanUrl = supaUrl.trim().replace(/\/+$/, '');
      const cleanKey = supaAnonKey.trim();
      const res = await fetch(`http://127.0.0.1:${backendConfig.port}/api/auth/configure`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${backendConfig.token}`
        },
        body: JSON.stringify({ supabase_url: cleanUrl, supabase_anon_key: cleanKey })
      });
      const data = await res.json();
      if (!res.ok) {
        throw new Error(data?.detail || 'Invalid Supabase configuration.');
      }
      if (window.glanceAPI) {
        await window.glanceAPI.setSecret('SUPABASE_URL', cleanUrl);
        await window.glanceAPI.setSecret('SUPABASE_ANON_KEY', cleanKey);
      }
      setShowSetup(false);
      await refreshAuthSession();
    } catch (err: any) {
      setErrorMsg(err?.message || 'Could not save Supabase configuration.');
    } finally {
      setLoading(false);
    }
  };

  const handleGoogleLogin = async () => {
    if (!window.glanceAPI?.startGoogleOAuth) return;
    setOauthLoading(true);
    setErrorMsg(null);
    setInfoMsg(null);
    try {
      const res = await window.glanceAPI.startGoogleOAuth();
      if (!res.success && res.error) {
        setErrorMsg(res.error);
      } else {
        await refreshAuthSession();
      }
    } catch (err: any) {
      setErrorMsg(err?.message || 'Google sign-in failed.');
    } finally {
      setOauthLoading(false);
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!backendConfig) return;
    setLoading(true);
    setErrorMsg(null);
    setInfoMsg(null);

    try {
      const baseUrl = `http://127.0.0.1:${backendConfig.port}`;
      const authHeader = {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${backendConfig.token}`
      };

      if (mode === 'reset') {
        const res = await fetch(`${baseUrl}/api/auth/reset-password`, {
          method: 'POST',
          headers: authHeader,
          body: JSON.stringify({ email: email.trim() })
        });
        const data = await res.json();
        if (!res.ok) throw new Error(data?.detail || 'Could not send reset email.');
        setInfoMsg('Password reset link sent. Check your inbox.');
        return;
      }

      const endpoint = mode === 'signup' ? '/api/auth/signup' : '/api/auth/login';
      const body =
        mode === 'signup'
          ? { email: email.trim(), password, full_name: fullName.trim() }
          : { email: email.trim(), password };

      const res = await fetch(`${baseUrl}${endpoint}`, {
        method: 'POST',
        headers: authHeader,
        body: JSON.stringify(body)
      });
      const data = await res.json();
      if (!res.ok) {
        throw new Error(data?.detail || 'Authentication failed.');
      }

      if (data.email_confirmation_required) {
        setInfoMsg('Account created! Check your email to confirm before signing in.');
        setMode('login');
        return;
      }

      if (window.glanceAPI && data.access_token) {
        await window.glanceAPI.setSecret('SUPABASE_ACCESS_TOKEN', data.access_token);
        if (data.refresh_token) {
          await window.glanceAPI.setSecret('SUPABASE_REFRESH_TOKEN', data.refresh_token);
        }
        if (data.user) {
          await window.glanceAPI.setSecret('SUPABASE_USER_JSON', JSON.stringify(data.user));
        }
      }

      await refreshAuthSession();
    } catch (err: any) {
      setErrorMsg(err?.message || 'Sign-in failed.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex-1 overflow-y-auto px-5 py-5 flex flex-col justify-center min-h-0">
      <div className="w-full max-w-[360px] mx-auto space-y-4">
        {/* Header */}
        <div className="text-center space-y-1.5">
          <GlanceLogo className="w-10 h-10 mx-auto" />
          <h2 className="text-[15px] font-semibold text-zinc-900 dark:text-zinc-100 tracking-[-0.01em]">
            {mode === 'login' ? 'Sign in to Glance' : mode === 'signup' ? 'Create your Glance account' : 'Reset password'}
          </h2>
          <p className="text-[11.5px] text-zinc-500 dark:text-zinc-400">
            {mode === 'reset'
              ? 'Enter your email and we will send you a reset link.'
              : 'Sync your session and securely store keys on this device.'}
          </p>
        </div>

        {/* Feedback Banners */}
        {errorMsg && (
          <div className="p-2.5 rounded-xl bg-red-500/10 border border-red-500/20 text-red-700 dark:text-red-300 text-[11.5px] flex items-start gap-2">
            <AlertCircle className="w-3.5 h-3.5 shrink-0 mt-0.5" />
            <span>{errorMsg}</span>
          </div>
        )}
        {infoMsg && (
          <div className="p-2.5 rounded-xl bg-emerald-500/10 border border-emerald-500/20 text-emerald-700 dark:text-emerald-300 text-[11.5px] flex items-start gap-2">
            <CheckCircle2 className="w-3.5 h-3.5 shrink-0 mt-0.5" />
            <span>{infoMsg}</span>
          </div>
        )}

        {/* Supabase Setup Card if env variables are missing */}
        {(!supabaseConfigured || showSetup) && (
          <form
            onSubmit={handleSaveSupabaseConfig}
            className="p-3 rounded-xl bg-white/80 dark:bg-white/[0.03] border border-black/[0.08] dark:border-white/[0.08] space-y-2.5"
          >
            <div className="flex items-center justify-between text-[11.5px] font-medium text-zinc-800 dark:text-zinc-200">
              <span className="flex items-center gap-1.5">
                <Settings2 className="w-3.5 h-3.5 text-zinc-500 dark:text-zinc-400" />
                <span>Connect Supabase Project</span>
              </span>
              {supabaseConfigured && (
                <button
                  type="button"
                  onClick={() => setShowSetup(false)}
                  className="text-[11px] text-zinc-500 hover:text-zinc-800 dark:hover:text-zinc-200 cursor-pointer"
                >
                  Close
                </button>
              )}
            </div>
            <input
              type="url"
              required
              value={supaUrl}
              onChange={(e) => setSupaUrl(e.target.value)}
              placeholder="https://your-project.supabase.co"
              className="w-full bg-white dark:bg-black/40 border border-black/[0.1] dark:border-white/[0.08] rounded-lg px-2.5 py-1.5 text-[11.5px] text-zinc-900 dark:text-zinc-200 placeholder:text-zinc-400 focus:outline-none select-text"
            />
            <input
              type="password"
              required
              value={supaAnonKey}
              onChange={(e) => setSupaAnonKey(e.target.value)}
              placeholder="Supabase Anon Public Key"
              className="w-full bg-white dark:bg-black/40 border border-black/[0.1] dark:border-white/[0.08] rounded-lg px-2.5 py-1.5 text-[11.5px] text-zinc-900 dark:text-zinc-200 placeholder:text-zinc-400 focus:outline-none select-text"
            />
            <button
              type="submit"
              disabled={loading}
              className="w-full py-1.5 rounded-lg bg-zinc-900 hover:bg-zinc-800 text-white dark:bg-zinc-100 dark:hover:bg-white dark:text-zinc-950 text-[11.5px] font-medium transition-colors cursor-pointer"
            >
              {loading ? 'Connecting...' : 'Save Supabase Credentials'}
            </button>
          </form>
        )}

        {/* Main Auth Controls */}
        {supabaseConfigured && (
          <>
            {mode !== 'reset' && (
              <>
                <button
                  type="button"
                  onClick={handleGoogleLogin}
                  disabled={oauthLoading || loading}
                  className="w-full flex items-center justify-center gap-2 py-2 px-3 rounded-xl bg-white hover:bg-zinc-50 dark:bg-white/[0.06] dark:hover:bg-white/[0.1] border border-black/[0.1] dark:border-white/[0.1] text-[12px] font-medium text-zinc-800 dark:text-zinc-100 transition-colors cursor-pointer"
                >
                  {oauthLoading ? (
                    <Loader2 className="w-3.5 h-3.5 animate-spin" />
                  ) : (
                    <svg className="w-3.5 h-3.5" viewBox="0 0 24 24">
                      <path fill="#4285F4" d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z" />
                      <path fill="#34A853" d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z" />
                      <path fill="#FBBC05" d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.07H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.93l2.85-2.22.81-.62z" />
                      <path fill="#EA4335" d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.07l3.66 2.84c.87-2.6 3.3-4.53 6.16-4.53z" />
                    </svg>
                  )}
                  <span>{oauthLoading ? 'Waiting for browser sign-in...' : 'Continue with Google'}</span>
                </button>

                <div className="flex items-center gap-2 text-[10.5px] text-zinc-400">
                  <div className="h-px flex-1 bg-black/[0.08] dark:bg-white/[0.08]" />
                  <span>or</span>
                  <div className="h-px flex-1 bg-black/[0.08] dark:bg-white/[0.08]" />
                </div>
              </>
            )}

            <form onSubmit={handleSubmit} className="space-y-2.5">
              {mode === 'signup' && (
                <div className="relative">
                  <User className="w-3.5 h-3.5 text-zinc-400 absolute left-3 top-1/2 -translate-y-1/2" />
                  <input
                    type="text"
                    value={fullName}
                    onChange={(e) => setFullName(e.target.value)}
                    placeholder="Full name (optional)"
                    className="w-full bg-white/90 dark:bg-white/[0.04] border border-black/[0.09] dark:border-white/[0.08] rounded-xl pl-8.5 pr-3 py-2 text-[12px] text-zinc-900 dark:text-zinc-100 placeholder:text-zinc-400 focus:outline-none focus:border-black/[0.25] dark:focus:border-white/[0.22] select-text"
                  />
                </div>
              )}

              <div className="relative">
                <Mail className="w-3.5 h-3.5 text-zinc-400 absolute left-3 top-1/2 -translate-y-1/2" />
                <input
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="Email address"
                  className="w-full bg-white/90 dark:bg-white/[0.04] border border-black/[0.09] dark:border-white/[0.08] rounded-xl pl-8.5 pr-3 py-2 text-[12px] text-zinc-900 dark:text-zinc-100 placeholder:text-zinc-400 focus:outline-none focus:border-black/[0.25] dark:focus:border-white/[0.22] select-text"
                />
              </div>

              {mode !== 'reset' && (
                <div className="relative">
                  <Lock className="w-3.5 h-3.5 text-zinc-400 absolute left-3 top-1/2 -translate-y-1/2" />
                  <input
                    type="password"
                    required
                    minLength={6}
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder="Password (min. 6 characters)"
                    className="w-full bg-white/90 dark:bg-white/[0.04] border border-black/[0.09] dark:border-white/[0.08] rounded-xl pl-8.5 pr-3 py-2 text-[12px] text-zinc-900 dark:text-zinc-100 placeholder:text-zinc-400 focus:outline-none focus:border-black/[0.25] dark:focus:border-white/[0.22] select-text"
                  />
                </div>
              )}

              <button
                type="submit"
                disabled={loading || oauthLoading}
                className="w-full flex items-center justify-center gap-1.5 py-2 px-3 rounded-xl bg-zinc-900 hover:bg-zinc-800 text-white dark:bg-zinc-100 dark:hover:bg-white dark:text-zinc-950 text-[12px] font-medium transition-colors cursor-pointer disabled:opacity-60"
              >
                {loading ? (
                  <Loader2 className="w-3.5 h-3.5 animate-spin" />
                ) : (
                  <>
                    <span>
                      {mode === 'login' ? 'Sign In' : mode === 'signup' ? 'Create Account' : 'Send Reset Link'}
                    </span>
                    <ArrowRight className="w-3.5 h-3.5" />
                  </>
                )}
              </button>
            </form>

            <div className="flex items-center justify-between text-[11px] text-zinc-500 dark:text-zinc-400 pt-1">
              {mode === 'login' ? (
                <>
                  <button type="button" onClick={() => { setMode('signup'); setErrorMsg(null); }} className="hover:text-zinc-900 dark:hover:text-zinc-200 cursor-pointer">
                    Create account
                  </button>
                  <button type="button" onClick={() => { setMode('reset'); setErrorMsg(null); }} className="hover:text-zinc-900 dark:hover:text-zinc-200 cursor-pointer">
                    Forgot password?
                  </button>
                </>
              ) : (
                <button type="button" onClick={() => { setMode('login'); setErrorMsg(null); }} className="hover:text-zinc-900 dark:hover:text-zinc-200 cursor-pointer">
                  Back to sign in
                </button>
              )}
              <button
                type="button"
                onClick={() => setShowSetup((v) => !v)}
                className="hover:text-zinc-900 dark:hover:text-zinc-200 cursor-pointer"
                title="Change Supabase Project"
              >
                Config
              </button>
            </div>
          </>
        )}
      </div>
    </div>
  );
}
