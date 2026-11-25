import { useState } from 'react';
import { Key, Cpu, ExternalLink, Loader2, AlertCircle, CheckCircle2, ArrowRight, ShieldCheck } from 'lucide-react';
import { useGlanceStore } from '../store/useGlanceStore';
import type { SecretKeyName } from '../../../electron/preload/types';

type OnboardProvider = 'gemini' | 'groq' | 'openai' | 'anthropic' | 'ollama';

const PROVIDERS: Array<{
  id: OnboardProvider;
  label: string;
  badge: string;
  model: string;
  keyName?: SecretKeyName;
  keyUrl?: string;
}> = [
  { id: 'gemini', label: 'Gemini', badge: 'Free tier', model: 'gemini-3.8-flash', keyName: 'GEMINI_API_KEY', keyUrl: 'https://aistudio.google.com/apikey' },
  { id: 'groq', label: 'Groq', badge: 'Fast · Free tier', model: 'openai/gpt-oss-120b', keyName: 'GROQ_API_KEY', keyUrl: 'https://console.groq.com/keys' },
  { id: 'openai', label: 'OpenAI', badge: 'Paid key', model: 'gpt-4o-mini', keyName: 'OPENAI_API_KEY', keyUrl: 'https://platform.openai.com/api-keys' },
  { id: 'anthropic', label: 'Anthropic', badge: 'Paid key', model: 'claude-3-5-sonnet-20241022', keyName: 'ANTHROPIC_API_KEY', keyUrl: 'https://console.anthropic.com/' },
  { id: 'ollama', label: 'Ollama', badge: '100% Free · Offline', model: 'llama3.2' }
];

export function OnboardingView() {
  const { backendConfig, authUser, refreshAuthSession, logoutUser } = useGlanceStore();
  const [provider, setProvider] = useState<OnboardProvider>('gemini');
  const [apiKey, setApiKey] = useState('');
  const [checking, setChecking] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const selectedMeta = PROVIDERS.find((p) => p.id === provider)!;
  const isLocal = provider === 'ollama';

  const handleContinue = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!backendConfig) return;
    if (!isLocal && !apiKey.trim()) {
      setErrorMsg(`Please enter your ${selectedMeta.label} API key or choose Ollama for free offline use.`);
      return;
    }

    setChecking(true);
    setErrorMsg(null);
    const baseUrl = `http://127.0.0.1:${backendConfig.port}`;
    const authHeader = {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${backendConfig.token}`
    };

    try {
      // 1. Test live connectivity first
      const testRes = await fetch(`${baseUrl}/api/test-connection`, {
        method: 'POST',
        headers: authHeader,
        body: JSON.stringify({
          provider,
          model: selectedMeta.model,
          api_key: isLocal ? '' : apiKey.trim()
        })
      });
      const testData = await testRes.json();
      if (!testData.success) {
        throw new Error(testData.message || `Could not verify ${selectedMeta.label}.`);
      }

      // 2. Store key encrypted via Windows DPAPI
      if (!isLocal && selectedMeta.keyName && window.glanceAPI) {
        await window.glanceAPI.setSecret(selectedMeta.keyName, apiKey.trim());
      }

      // 3. Persist provider & complete onboarding
      await fetch(`${baseUrl}/api/config`, {
        method: 'POST',
        headers: authHeader,
        body: JSON.stringify({
          active_provider: provider,
          model: selectedMeta.model,
          onboarding_completed: true
        })
      });
      await fetch(`${baseUrl}/api/auth/complete-onboarding`, {
        method: 'POST',
        headers: { Authorization: `Bearer ${backendConfig.token}` }
      });

      useGlanceStore.getState().setActiveModel(selectedMeta.model);
      await refreshAuthSession();
    } catch (err: any) {
      setErrorMsg(err?.message || 'Setup verification failed.');
    } finally {
      setChecking(false);
    }
  };

  const handleSkip = async () => {
    if (!backendConfig) return;
    await fetch(`http://127.0.0.1:${backendConfig.port}/api/auth/complete-onboarding`, {
      method: 'POST',
      headers: { Authorization: `Bearer ${backendConfig.token}` }
    }).catch(() => {});
    await refreshAuthSession();
  };

  return (
    <div className="flex-1 overflow-y-auto px-5 py-4 flex flex-col justify-center min-h-0">
      <div className="w-full max-w-[390px] mx-auto space-y-4">
        <div className="space-y-1">
          <div className="inline-flex items-center gap-1.5 px-2 py-0.5 rounded-full bg-black/[0.05] dark:bg-white/[0.06] text-[10.5px] font-medium text-zinc-600 dark:text-zinc-300">
            <CheckCircle2 className="w-3 h-3 text-emerald-600 dark:text-emerald-400" />
            <span>Signed in{authUser?.email ? ` as ${authUser.email}` : ''} · Step 2 of 2</span>
          </div>
          <h2 className="text-[15px] font-semibold text-zinc-900 dark:text-zinc-100 tracking-[-0.01em]">
            Connect your AI provider
          </h2>
          <p className="text-[11.5px] text-zinc-500 dark:text-zinc-400 leading-relaxed">
            Bring your own API key (encrypted locally via Windows DPAPI) or select local Ollama to run free offline.
          </p>
        </div>

        {/* Provider Selector Pills */}
        <div className="grid grid-cols-3 gap-1.5">
          {PROVIDERS.map((p) => {
            const active = p.id === provider;
            return (
              <button
                key={p.id}
                type="button"
                onClick={() => {
                  setProvider(p.id);
                  setErrorMsg(null);
                }}
                className={`p-2 rounded-xl border text-left transition-all cursor-pointer ${
                  active
                    ? 'bg-zinc-900 text-white border-zinc-900 dark:bg-white/[0.12] dark:text-zinc-100 dark:border-white/[0.22]'
                    : 'bg-white/80 hover:bg-white text-zinc-700 border-black/[0.08] dark:bg-white/[0.03] dark:hover:bg-white/[0.06] dark:text-zinc-300 dark:border-white/[0.07]'
                }`}
              >
                <div className="text-[11.5px] font-semibold">{p.label}</div>
                <div className={`text-[10px] ${active ? 'text-zinc-300 dark:text-zinc-400' : 'text-zinc-500'}`}>
                  {p.badge}
                </div>
              </button>
            );
          })}
        </div>

        {errorMsg && (
          <div className="p-2.5 rounded-xl bg-red-500/10 border border-red-500/20 text-red-700 dark:text-red-300 text-[11.5px] flex items-start gap-2">
            <AlertCircle className="w-3.5 h-3.5 shrink-0 mt-0.5" />
            <span>{errorMsg}</span>
          </div>
        )}

        <form onSubmit={handleContinue} className="space-y-3">
          {isLocal ? (
            <div className="p-3 rounded-xl bg-white/80 dark:bg-white/[0.03] border border-black/[0.08] dark:border-white/[0.08] space-y-1">
              <div className="flex items-center gap-1.5 text-[11.5px] font-medium text-zinc-800 dark:text-zinc-200">
                <Cpu className="w-3.5 h-3.5 text-zinc-500 dark:text-zinc-400" />
                <span>Local Ollama ({selectedMeta.model})</span>
              </div>
              <p className="text-[11px] text-zinc-500 dark:text-zinc-400">
                Uses your local Ollama runtime at <code className="font-mono">http://localhost:11434</code>. No API key required.
              </p>
            </div>
          ) : (
            <div className="p-3 rounded-xl bg-white/80 dark:bg-white/[0.03] border border-black/[0.08] dark:border-white/[0.08] space-y-2">
              <div className="flex items-center justify-between">
                <label className="text-[11.5px] font-medium text-zinc-800 dark:text-zinc-200 flex items-center gap-1.5">
                  <Key className="w-3.5 h-3.5 text-zinc-500 dark:text-zinc-400" />
                  <span>{selectedMeta.label} API Key</span>
                </label>
                {selectedMeta.keyUrl && (
                  <button
                    type="button"
                    onClick={() => window.glanceAPI?.openExternal(selectedMeta.keyUrl!)}
                    className="text-[11px] text-zinc-500 hover:text-zinc-900 dark:text-zinc-400 dark:hover:text-zinc-200 flex items-center gap-1 cursor-pointer"
                  >
                    <span>Get API key</span>
                    <ExternalLink className="w-2.5 h-2.5" />
                  </button>
                )}
              </div>
              <input
                type="password"
                value={apiKey}
                onChange={(e) => setApiKey(e.target.value)}
                placeholder={`Paste your ${selectedMeta.label} API key...`}
                className="w-full bg-white dark:bg-black/40 border border-black/[0.1] dark:border-white/[0.08] rounded-lg px-3 py-2 text-[12px] text-zinc-900 dark:text-zinc-200 placeholder:text-zinc-400 focus:outline-none select-text"
              />
              <p className="text-[10.5px] text-zinc-500 flex items-center gap-1">
                <ShieldCheck className="w-3 h-3 shrink-0" />
                <span>Stored locally with Windows DPAPI encryption.</span>
              </p>
            </div>
          )}

          <button
            type="submit"
            disabled={checking}
            className="w-full flex items-center justify-center gap-1.5 py-2 px-3 rounded-xl bg-zinc-900 hover:bg-zinc-800 text-white dark:bg-zinc-100 dark:hover:bg-white dark:text-zinc-950 text-[12px] font-medium transition-colors cursor-pointer disabled:opacity-60"
          >
            {checking ? (
              <>
                <Loader2 className="w-3.5 h-3.5 animate-spin" />
                <span>Verifying connection...</span>
              </>
            ) : (
              <>
                <span>Verify & Start Using Glance</span>
                <ArrowRight className="w-3.5 h-3.5" />
              </>
            )}
          </button>
        </form>

        <div className="flex items-center justify-between text-[11px] text-zinc-500 dark:text-zinc-400 pt-1">
          <button type="button" onClick={handleSkip} className="hover:text-zinc-900 dark:hover:text-zinc-200 cursor-pointer">
            Skip for now (configure in Settings)
          </button>
          <button type="button" onClick={() => void logoutUser()} className="hover:text-zinc-900 dark:hover:text-zinc-200 cursor-pointer">
            Sign out
          </button>
        </div>
      </div>
    </div>
  );
}
