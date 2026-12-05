import { useState, useEffect } from 'react';
import { useGlanceStore } from '../store/useGlanceStore';
import {
  Key,
  Cpu,
  Keyboard,
  ShieldCheck,
  FolderOpen,
  RefreshCw,
  Check,
  ExternalLink,
  Lock,
  Volume2,
  Square,
  Loader2,
  LogOut,
  User
} from 'lucide-react';
import { playVoice, stopVoice } from '../lib/voicePlayer';
import type { SecretKeyName } from '../../../electron/preload/types';

interface VoiceOption {
  id: string;
  label: string;
  locale: string;
  downloaded?: boolean;
}

const DEFAULT_PIPER_VOICES: VoiceOption[] = [
  { id: 'en_US-lessac-medium', label: 'Lessac (US) — Natural Female', locale: 'en-US' },
  { id: 'en_US-ryan-medium', label: 'Ryan (US) — Crisp Male', locale: 'en-US' },
  { id: 'en_US-amy-medium', label: 'Amy (US) — Warm Female', locale: 'en-US' },
  { id: 'en_GB-alan-medium', label: 'Alan (UK) — Clear Male', locale: 'en-GB' },
  { id: 'en_GB-alba-medium', label: 'Alba (UK) — Natural Female', locale: 'en-GB' }
];

const DEFAULT_EDGE_VOICES: VoiceOption[] = [
  { id: 'en-CA-LiamNeural', label: 'Liam (Canada) — Natural Male', locale: 'en-CA' },
  { id: 'en-CA-ClaraNeural', label: 'Clara (Canada) — Natural Female', locale: 'en-CA' },
  { id: 'en-US-AndrewNeural', label: 'Andrew (US) — Warm Male', locale: 'en-US' },
  { id: 'en-US-AriaNeural', label: 'Aria (US) — Natural Female', locale: 'en-US' },
  { id: 'en-US-AvaNeural', label: 'Ava (US) — Conversational Female', locale: 'en-US' },
  { id: 'en-GB-RyanNeural', label: 'Ryan (UK) — Natural Male', locale: 'en-GB' },
  { id: 'en-GB-SoniaNeural', label: 'Sonia (UK) — Natural Female', locale: 'en-GB' },
  { id: 'en-AU-WilliamNeural', label: 'William (Australia) — Natural Male', locale: 'en-AU' },
  { id: 'en-IN-NeerjaNeural', label: 'Neerja (India) — Natural Female', locale: 'en-IN' },
  { id: 'en-IN-PrabhatNeural', label: 'Prabhat (India) — Natural Male', locale: 'en-IN' },
  { id: 'en-HK-YanNeural', label: 'Yan (Hong Kong) — Natural Female', locale: 'en-HK' },
  { id: 'en-HK-SamNeural', label: 'Sam (Hong Kong) — Natural Male', locale: 'en-HK' }
];

const VOICE_SPEED_PRESETS = [0.9, 1.0, 1.15, 1.25, 1.5];

const MODEL_PRESETS: Record<string, string[]> = {
  groq: [
    'meta-llama/llama-4-scout-17b-16e-instruct',
    'meta-llama/llama-4-maverick-17b-128e-instruct',
    'openai/gpt-oss-120b',
    'openai/gpt-oss-20b',
    'qwen/qwen3.8-27b',
    'llama-3.3-70b-versatile',
    'llama-3.1-8b-instant'
  ],
  gemini: ['gemini-3.8-flash', 'gemini-3.5-flash', 'gemini-flash-latest', 'gemini-pro-latest'],
  openai: ['gpt-4o-mini', 'gpt-4o', 'o3-mini'],
  anthropic: ['claude-3-5-sonnet-20241022', 'claude-3-5-haiku-20241022'],
  ollama: ['llama3.2-vision', 'llama3.2', 'qwen2.5-coder', 'mistral', 'phi3'],
  local_openai: ['local-model', 'qwen2.5-coder', 'llama-3.2']
};

const isVisionPreset = (p: string, m: string): boolean => {
  if (p === 'gemini' || p === 'anthropic') return true;
  if (p === 'openai') return !m.includes('o3-mini');
  if (p === 'groq') return m.includes('llama-4') || m.includes('vision');
  return m.includes('vision') || m.includes('llava');
};

export function SettingsView() {
  const [provider, setProvider] = useState<'gemini' | 'groq' | 'openai' | 'anthropic' | 'ollama' | 'local_openai'>('groq');
  const [model, setModel] = useState('openai/gpt-oss-120b');
  const [apiKeyInput, setApiKeyInput] = useState('');
  const [hasKey, setHasKey] = useState(false);
  const [savedSuccess, setSavedSuccess] = useState(false);
  const [testStatus, setTestStatus] = useState<{ checking: boolean; success?: boolean; message?: string }>({ checking: false });
  const [hotkey, setHotkey] = useState('Alt+G');
  const [autoLaunch, setAutoLaunch] = useState(false);
  const [piperVoices, setPiperVoices] = useState<VoiceOption[]>(DEFAULT_PIPER_VOICES);
  const [edgeVoices, setEdgeVoices] = useState<VoiceOption[]>(DEFAULT_EDGE_VOICES);
  const {
    backendConfig,
    authUser,
    logoutUser,
    ttsEngine,
    ttsVoice,
    ttsSpeed,
    ttsAutoRead,
    setTtsSettings,
    speakingMessageId,
    loadingVoiceMessageId
  } = useGlanceStore();

  const activeVoices = ttsEngine === 'piper' ? piperVoices : edgeVoices;

  const isPreviewPlaying = speakingMessageId === 'settings_voice_preview';
  const isPreviewLoading = loadingVoiceMessageId === 'settings_voice_preview';

  const getSecretKeyName = (p: string): SecretKeyName => {
    switch (p) {
      case 'gemini': return 'GEMINI_API_KEY';
      case 'groq': return 'GROQ_API_KEY';
      case 'openai': return 'OPENAI_API_KEY';
      case 'anthropic': return 'ANTHROPIC_API_KEY';
      default: return 'GEMINI_API_KEY';
    }
  };

  useEffect(() => {
    async function loadConfig() {
      if (!backendConfig) return;
      try {
        const res = await fetch(`http://127.0.0.1:${backendConfig.port}/api/config`, {
          headers: { Authorization: `Bearer ${backendConfig.token}` }
        });
        const data = await res.json();
        if (data.active_provider) setProvider(data.active_provider);
        if (data.model && data.model !== 'default') setModel(data.model);
        if (data.hotkey) {
          setHotkey(
            data.hotkey === '<alt>+g'
              ? 'Alt+G'
              : String(data.hotkey).replace(/[<>]/g, '')
          );
        }
        setTtsSettings({
          ttsEnabled: typeof data.tts_enabled === 'boolean' ? data.tts_enabled : undefined,
          ttsEngine: data.tts_engine === 'edge' ? 'edge' : data.tts_engine === 'piper' ? 'piper' : undefined,
          ttsVoice: typeof data.tts_voice === 'string' ? data.tts_voice : undefined,
          ttsSpeed: typeof data.tts_speed === 'number' ? data.tts_speed : undefined,
          ttsAutoRead: typeof data.tts_auto_read === 'boolean' ? data.tts_auto_read : undefined
        });

        const voicesRes = await fetch(`http://127.0.0.1:${backendConfig.port}/api/tts/voices`, {
          headers: { Authorization: `Bearer ${backendConfig.token}` }
        });
        if (voicesRes.ok) {
          const vData = await voicesRes.json();
          if (Array.isArray(vData?.piper_voices) && vData.piper_voices.length > 0) {
            setPiperVoices(vData.piper_voices);
          }
          if (Array.isArray(vData?.edge_voices) && vData.edge_voices.length > 0) {
            setEdgeVoices(vData.edge_voices);
          }
        }
      } catch (e) {}
    }
    loadConfig();
    loadAutoLaunch();
  }, [backendConfig]);

  useEffect(() => {
    void checkKeyStatus();
    setTestStatus((prev) =>
      prev.checking || prev.success !== undefined || prev.message ? { checking: false } : prev
    );
  }, [provider, authUser?.id]);

  const checkKeyStatus = async () => {
    if (!window.glanceAPI) return;
    const keyName = getSecretKeyName(provider);
    const exists = await window.glanceAPI.hasSecret(keyName);
    setHasKey(exists);
  };

  const handleClearKey = async () => {
    if (!window.glanceAPI) return;
    const keyName = getSecretKeyName(provider);
    const ok = await window.glanceAPI.deleteSecret(keyName);
    if (ok) {
      setHasKey(false);
      setApiKeyInput('');
      setTestStatus({ checking: false });
    }
  };

  const loadAutoLaunch = async () => {
    if (!window.glanceAPI) return;
    const enabled = await window.glanceAPI.getAutoLaunch();
    setAutoLaunch(enabled);
  };

  const updateActiveProvider = async (newProvider: any, newModel?: string) => {
    setProvider(newProvider);
    const chosenModel = newModel || MODEL_PRESETS[newProvider]?.[0] || 'default';
    setModel(chosenModel);
    setTestStatus({ checking: false });
    if (backendConfig) {
      await fetch(`http://127.0.0.1:${backendConfig.port}/api/config`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${backendConfig.token}`
        },
        body: JSON.stringify({ active_provider: newProvider, model: chosenModel })
      }).catch(() => {});
    }
  };

  const handleModelChange = async (newModel: string) => {
    setModel(newModel);
    useGlanceStore.getState().setActiveModel(newModel);
    setTestStatus({ checking: false });
    if (backendConfig) {
      await fetch(`http://127.0.0.1:${backendConfig.port}/api/config`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${backendConfig.token}`
        },
        body: JSON.stringify({ active_provider: provider, model: newModel })
      }).catch(() => {});
    }
  };

  const handleSaveKey = async () => {
    if (!apiKeyInput.trim() || !window.glanceAPI) return;
    const keyName = getSecretKeyName(provider);
    const ok = await window.glanceAPI.setSecret(keyName, apiKeyInput.trim());
    if (ok) {
      setHasKey(true);
      setApiKeyInput('');
      setSavedSuccess(true);
      setTimeout(() => setSavedSuccess(false), 2500);
      updateActiveProvider(provider, model);
    }
  };

  const handleTestConnection = async () => {
    if (!backendConfig) return;
    setTestStatus({ checking: true });
    try {
      const res = await fetch(`http://127.0.0.1:${backendConfig.port}/api/test-connection`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${backendConfig.token}`
        },
        body: JSON.stringify({
          provider,
          model,
          api_key: apiKeyInput.trim() || undefined
        })
      });
      const data = await res.json();
      setTestStatus({ checking: false, success: data.success, message: data.message });
    } catch (e: any) {
      setTestStatus({ checking: false, success: false, message: e.message || 'Connection test failed' });
    }
  };

  const handleToggleAutoLaunch = async () => {
    const next = !autoLaunch;
    setAutoLaunch(next);
    await window.glanceAPI?.setAutoLaunch(next);
  };

  const persistTtsUpdate = async (patch: {
    tts_engine?: 'piper' | 'edge';
    tts_voice?: string;
    tts_speed?: number;
    tts_auto_read?: boolean;
  }) => {
    if (!backendConfig) return;
    await fetch(`http://127.0.0.1:${backendConfig.port}/api/config`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${backendConfig.token}`
      },
      body: JSON.stringify(patch)
    }).catch(() => {});
  };

  const handleEngineChange = async (newEngine: 'piper' | 'edge') => {
    const targetList = newEngine === 'piper' ? piperVoices : edgeVoices;
    const nextVoice = targetList.some((v) => v.id === ttsVoice)
      ? ttsVoice
      : targetList[0]?.id || (newEngine === 'piper' ? 'en_US-lessac-medium' : 'en-CA-LiamNeural');
    setTtsSettings({ ttsEngine: newEngine, ttsVoice: nextVoice });
    await persistTtsUpdate({ tts_engine: newEngine, tts_voice: nextVoice });
  };

  const handleVoiceChange = async (newVoice: string) => {
    setTtsSettings({ ttsVoice: newVoice });
    await persistTtsUpdate({ tts_voice: newVoice });
  };

  const handleSpeedChange = async (newSpeed: number) => {
    setTtsSettings({ ttsSpeed: newSpeed });
    await persistTtsUpdate({ tts_speed: newSpeed });
  };

  const handleToggleAutoRead = async () => {
    const next = !ttsAutoRead;
    setTtsSettings({ ttsAutoRead: next });
    await persistTtsUpdate({ tts_auto_read: next });
  };

  const handlePreviewVoice = () => {
    if (isPreviewPlaying || isPreviewLoading) {
      stopVoice();
    } else {
      void playVoice(
        'settings_voice_preview',
        "Hi, I'm Glance. Here is how I explain your screen content aloud.",
        { engine: ttsEngine, voice: ttsVoice, speed: ttsSpeed }
      );
    }
  };

  const handleUpdateHotkey = async (e: React.FormEvent) => {
    e.preventDefault();
    if (window.glanceAPI) {
      await window.glanceAPI.updateHotkey(hotkey);
    }
  };

  return (
    <div className="flex flex-col flex-1 min-h-0 p-4 space-y-4 overflow-y-auto">
      {/* Signed-in Account Card */}
      {authUser && (
        <div className="p-3 rounded-xl bg-white/80 dark:bg-white/[0.025] border border-black/[0.07] dark:border-white/[0.07] flex items-center justify-between gap-3">
          <div className="flex items-center gap-2.5 min-w-0">
            <div className="w-8 h-8 rounded-full bg-zinc-900 text-white dark:bg-white/[0.1] dark:text-zinc-100 flex items-center justify-center text-[12px] font-semibold shrink-0">
              {(authUser.full_name || authUser.email || 'U')[0].toUpperCase()}
            </div>
            <div className="min-w-0">
              <div className="flex items-center gap-1.5">
                <span className="text-[12px] font-medium text-zinc-900 dark:text-zinc-100 truncate">
                  {authUser.full_name || authUser.email}
                </span>
                <span className="text-[9.5px] uppercase tracking-wider px-1.5 py-0.5 rounded bg-black/[0.05] dark:bg-white/[0.07] text-zinc-500 dark:text-zinc-400">
                  {authUser.provider || 'email'}
                </span>
              </div>
              {authUser.full_name && authUser.email && (
                <p className="text-[10.5px] text-zinc-500 truncate">{authUser.email}</p>
              )}
            </div>
          </div>
          <button
            type="button"
            onClick={() => void logoutUser()}
            className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg text-[11px] font-medium text-zinc-600 hover:text-zinc-900 dark:text-zinc-400 dark:hover:text-zinc-100 bg-black/[0.04] hover:bg-black/[0.08] dark:bg-white/[0.04] dark:hover:bg-white/[0.08] transition-colors shrink-0 cursor-pointer"
          >
            <LogOut className="w-3 h-3" />
            <span>Sign out</span>
          </button>
        </div>
      )}

      {/* Provider Selector */}
      <div className="space-y-1.5">
        <label className="text-[11.5px] font-medium text-zinc-700 dark:text-zinc-300 flex items-center gap-1.5">
          <Cpu className="w-3.5 h-3.5 text-zinc-500 dark:text-zinc-400" />
          <span>Active AI Provider</span>
        </label>
        <div className="grid grid-cols-3 gap-1 bg-black/[0.05] dark:bg-black/30 p-1 rounded-xl border border-black/[0.07] dark:border-white/[0.07]">
          {(['gemini', 'groq', 'openai', 'anthropic', 'ollama', 'local_openai'] as const).map((p) => (
            <button
              key={p}
              onClick={() => updateActiveProvider(p)}
              className={`py-1.5 px-2 rounded-lg text-[11.5px] font-medium capitalize transition-all cursor-pointer ${
                provider === p
                  ? 'bg-white text-zinc-900 shadow-xs dark:bg-white/[0.11] dark:text-white dark:shadow-[inset_0_1px_0_rgba(255,255,255,0.08)]'
                  : 'text-zinc-600 hover:text-zinc-900 hover:bg-black/[0.04] dark:text-zinc-400 dark:hover:text-zinc-200 dark:hover:bg-white/[0.03]'
              }`}
            >
              {p.replace('_', ' ')}
            </button>
          ))}
        </div>
      </div>

      {/* API Key Vault (Windows DPAPI) */}
      {provider !== 'ollama' && provider !== 'local_openai' && (
        <div className="p-3.5 rounded-xl bg-white/80 dark:bg-white/[0.025] border border-black/[0.07] dark:border-white/[0.07] space-y-2.5">
          <div className="flex items-center justify-between">
            <span className="text-[11.5px] font-medium text-zinc-800 dark:text-zinc-200 flex items-center gap-1.5">
              <Lock className="w-3.5 h-3.5 text-zinc-500 dark:text-zinc-400" />
              <span>API Key ({getSecretKeyName(provider)})</span>
            </span>
            {hasKey ? (
              <div className="flex items-center gap-1.5">
                <span className="text-[10px] font-medium text-emerald-700 dark:text-emerald-400 bg-emerald-500/10 border border-emerald-500/20 px-2 py-0.5 rounded-md flex items-center gap-1">
                  <Check className="w-3 h-3" /> Stored in Vault
                </span>
                <button
                  type="button"
                  onClick={() => void handleClearKey()}
                  className="text-[10px] text-zinc-500 hover:text-red-500 dark:hover:text-red-400 px-1.5 py-0.5 rounded hover:bg-black/[0.04] dark:hover:bg-white/[0.06] transition-colors cursor-pointer"
                  title="Remove stored API key for this account"
                >
                  Clear
                </button>
              </div>
            ) : (
              <span className="text-[10px] text-zinc-500">Not set</span>
            )}
          </div>

          <div className="flex gap-2">
            <input
              type="password"
              value={apiKeyInput}
              onChange={(e) => setApiKeyInput(e.target.value)}
              placeholder={hasKey ? '••••••••••••••••••••••••' : 'Enter API Key...'}
              className="flex-1 bg-white dark:bg-black/40 border border-black/[0.1] dark:border-white/[0.08] rounded-lg px-3 py-1.5 text-[12px] text-zinc-900 dark:text-zinc-200 placeholder:text-zinc-400 dark:placeholder:text-zinc-600 focus:outline-none focus:border-black/[0.25] dark:focus:border-white/[0.22] select-text"
            />
            <button
              onClick={handleSaveKey}
              className="bg-zinc-900 hover:bg-zinc-800 text-white dark:bg-zinc-100 dark:hover:bg-white dark:text-zinc-950 px-3.5 py-1.5 rounded-lg text-[11.5px] font-medium transition-colors cursor-pointer"
            >
              {savedSuccess ? 'Saved' : 'Save'}
            </button>
          </div>

          <div className="flex items-center justify-between pt-1">
            <button
              type="button"
              onClick={handleTestConnection}
              disabled={testStatus.checking}
              className="text-[11px] text-zinc-700 hover:text-zinc-950 dark:text-zinc-300 dark:hover:text-white transition-colors flex items-center gap-1.5 bg-black/[0.04] hover:bg-black/[0.08] dark:bg-white/[0.05] dark:hover:bg-white/[0.09] px-2.5 py-1 rounded-md border border-black/[0.08] dark:border-white/[0.08] cursor-pointer"
            >
              <RefreshCw className={`w-3 h-3 ${testStatus.checking ? 'animate-spin' : ''}`} />
              <span>{testStatus.checking ? 'Testing...' : 'Test Connection'}</span>
            </button>
            <p className="text-[10px] text-zinc-500">
              Encrypted via Windows DPAPI
            </p>
          </div>

          {testStatus.message && (
            <div className={`p-2 rounded-lg text-[11px] border select-text ${
              testStatus.success
                ? 'bg-emerald-500/10 border-emerald-500/20 text-emerald-700 dark:text-emerald-300'
                : 'bg-red-500/10 border-red-500/20 text-red-700 dark:text-red-300'
            }`}>
              {testStatus.message}
            </div>
          )}
        </div>
      )}

      {/* Model Preset Selection */}
      <div className="space-y-1.5">
        <label className="text-[11.5px] font-medium text-zinc-700 dark:text-zinc-300">Model</label>
        <select
          value={model}
          onChange={(e) => handleModelChange(e.target.value)}
          className="w-full bg-white/90 dark:bg-white/[0.04] border border-black/[0.09] dark:border-white/[0.08] rounded-xl px-3 py-2 text-[12px] text-zinc-900 dark:text-zinc-200 focus:outline-none focus:border-black/[0.25] dark:focus:border-white/[0.22]"
        >
          {MODEL_PRESETS[provider]?.map((m) => (
            <option key={m} value={m} className="bg-white text-zinc-900 dark:bg-zinc-900 dark:text-zinc-200">
              {m}{isVisionPreset(provider, m) ? ' (Vision + Text)' : ''}
            </option>
          ))}
        </select>
      </div>

      {/* Global Hotkey */}
      <form onSubmit={handleUpdateHotkey} className="space-y-1.5">
        <label className="text-[11.5px] font-medium text-zinc-700 dark:text-zinc-300 flex items-center gap-1.5">
          <Keyboard className="w-3.5 h-3.5 text-zinc-500 dark:text-zinc-400" />
          <span>Activation Hotkey</span>
        </label>
        <div className="flex gap-2">
          <input
            type="text"
            value={hotkey}
            onChange={(e) => setHotkey(e.target.value)}
            className="flex-1 bg-white/90 dark:bg-white/[0.04] border border-black/[0.09] dark:border-white/[0.08] rounded-xl px-3 py-2 text-[12px] text-zinc-900 dark:text-zinc-200 focus:outline-none focus:border-black/[0.25] dark:focus:border-white/[0.22] select-text"
          />
          <button
            type="submit"
            className="bg-black/[0.06] hover:bg-black/[0.1] dark:bg-white/[0.08] dark:hover:bg-white/[0.14] text-zinc-800 dark:text-zinc-200 px-3.5 py-2 rounded-xl text-[11.5px] font-medium transition-colors cursor-pointer"
          >
            Update
          </button>
        </div>
      </form>

      {/* Voice & Narration */}
      <div className="p-3.5 rounded-xl bg-white/80 dark:bg-white/[0.025] border border-black/[0.07] dark:border-white/[0.07] space-y-3">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-1.5 text-[11.5px] font-medium text-zinc-800 dark:text-zinc-200">
            <Volume2 className="w-3.5 h-3.5 text-zinc-500 dark:text-zinc-400" />
            <span>Voice & Narration</span>
          </div>
          <button
            type="button"
            onClick={handlePreviewVoice}
            className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md text-[11px] font-medium bg-black/[0.05] hover:bg-black/[0.09] dark:bg-white/[0.07] dark:hover:bg-white/[0.12] text-zinc-800 dark:text-zinc-200 transition-colors cursor-pointer"
          >
            {isPreviewLoading ? (
              <Loader2 className="w-3 h-3 animate-spin" />
            ) : isPreviewPlaying ? (
              <Square className="w-3 h-3" />
            ) : (
              <Volume2 className="w-3 h-3" />
            )}
            <span>{isPreviewLoading ? 'Loading' : isPreviewPlaying ? 'Stop' : 'Preview'}</span>
          </button>
        </div>

        <div className="space-y-1.5">
          <label className="text-[11px] text-zinc-500 dark:text-zinc-400">Voice Engine</label>
          <div className="grid grid-cols-2 gap-1.5">
            <button
              type="button"
              onClick={() => void handleEngineChange('piper')}
              className={`py-1.5 px-2.5 rounded-lg text-[11px] font-medium border transition-colors cursor-pointer ${
                ttsEngine === 'piper'
                  ? 'bg-zinc-900 text-white border-zinc-900 dark:bg-zinc-200 dark:text-zinc-900 dark:border-zinc-200'
                  : 'bg-black/[0.03] hover:bg-black/[0.07] text-zinc-600 border-black/[0.07] dark:bg-white/[0.03] dark:hover:bg-white/[0.07] dark:text-zinc-400 dark:border-white/[0.07]'
              }`}
            >
              Local Neural (Fast · Offline)
            </button>
            <button
              type="button"
              onClick={() => void handleEngineChange('edge')}
              className={`py-1.5 px-2.5 rounded-lg text-[11px] font-medium border transition-colors cursor-pointer ${
                ttsEngine === 'edge'
                  ? 'bg-zinc-900 text-white border-zinc-900 dark:bg-zinc-200 dark:text-zinc-900 dark:border-zinc-200'
                  : 'bg-black/[0.03] hover:bg-black/[0.07] text-zinc-600 border-black/[0.07] dark:bg-white/[0.03] dark:hover:bg-white/[0.07] dark:text-zinc-400 dark:border-white/[0.07]'
              }`}
            >
              Edge Cloud (HD)
            </button>
          </div>
        </div>

        <div className="space-y-1">
          <label className="text-[11px] text-zinc-500 dark:text-zinc-400">
            {ttsEngine === 'piper' ? 'Local Neural Voice (Piper ONNX)' : 'Natural Voice (Microsoft Edge Neural)'}
          </label>
          <select
            value={ttsVoice}
            onChange={(e) => void handleVoiceChange(e.target.value)}
            className="w-full bg-white/90 dark:bg-white/[0.04] border border-black/[0.09] dark:border-white/[0.08] rounded-xl px-3 py-2 text-[12px] text-zinc-900 dark:text-zinc-200 focus:outline-none focus:border-black/[0.25] dark:focus:border-white/[0.22]"
          >
            {activeVoices.map((v) => (
              <option key={v.id} value={v.id} className="bg-white text-zinc-900 dark:bg-zinc-900 dark:text-zinc-200">
                {v.label}
                {ttsEngine === 'piper' && v.downloaded === false ? ' (Downloads ~60 MB on first use)' : ''}
              </option>
            ))}
          </select>
        </div>

        <div className="space-y-1.5">
          <label className="text-[11px] text-zinc-500 dark:text-zinc-400">Speaking Speed</label>
          <div className="flex items-center gap-1.5">
            {VOICE_SPEED_PRESETS.map((spd) => {
              const active = Math.abs(ttsSpeed - spd) < 0.02;
              return (
                <button
                  key={spd}
                  type="button"
                  onClick={() => void handleSpeedChange(spd)}
                  className={`flex-1 py-1 rounded-lg text-[11px] font-medium border transition-colors cursor-pointer ${
                    active
                      ? 'bg-zinc-900 text-white border-zinc-900 dark:bg-zinc-200 dark:text-zinc-900 dark:border-zinc-200'
                      : 'bg-black/[0.03] hover:bg-black/[0.07] text-zinc-600 border-black/[0.07] dark:bg-white/[0.03] dark:hover:bg-white/[0.07] dark:text-zinc-400 dark:border-white/[0.07]'
                  }`}
                >
                  {spd}x
                </button>
              );
            })}
          </div>
        </div>

        <div className="flex items-center justify-between pt-2 border-t border-black/[0.06] dark:border-white/[0.06]">
          <div>
            <p className="text-[12px] font-medium text-zinc-800 dark:text-zinc-200">Auto-Read Explanations</p>
            <p className="text-[10.5px] text-zinc-500">Read new responses aloud automatically when finished.</p>
          </div>
          <button
            type="button"
            onClick={() => void handleToggleAutoRead()}
            className={`w-9 h-5 rounded-full transition-colors relative cursor-pointer ${
              ttsAutoRead ? 'bg-zinc-900 dark:bg-zinc-200' : 'bg-zinc-300 dark:bg-zinc-700'
            }`}
          >
            <div
              className={`w-3.5 h-3.5 rounded-full absolute top-0.75 transition-transform ${
                ttsAutoRead ? 'translate-x-4.5 bg-white dark:bg-zinc-900' : 'translate-x-0.75 bg-white'
              }`}
            />
          </button>
        </div>
      </div>

      {/* System Preferences */}
      <div className="p-3.5 rounded-xl bg-white/80 dark:bg-white/[0.025] border border-black/[0.07] dark:border-white/[0.07] space-y-3">
        <div className="flex items-center justify-between">
          <div>
            <p className="text-[12px] font-medium text-zinc-800 dark:text-zinc-200">Launch at Windows Startup</p>
            <p className="text-[10.5px] text-zinc-500">Run silently in the system tray on boot.</p>
          </div>
          <button
            onClick={handleToggleAutoLaunch}
            className={`w-9 h-5 rounded-full transition-colors relative cursor-pointer ${
              autoLaunch ? 'bg-zinc-900 dark:bg-zinc-200' : 'bg-zinc-300 dark:bg-zinc-700'
            }`}
          >
            <div
              className={`w-3.5 h-3.5 rounded-full absolute top-0.75 transition-transform ${
                autoLaunch ? 'translate-x-4.5 bg-white dark:bg-zinc-900' : 'translate-x-0.75 bg-white'
              }`}
            />
          </button>
        </div>

        <div className="flex items-center justify-between pt-2 border-t border-black/[0.06] dark:border-white/[0.06]">
          <button
            onClick={() => window.glanceAPI?.openLogsFolder()}
            className="text-[11.5px] text-zinc-500 hover:text-zinc-900 dark:text-zinc-400 dark:hover:text-zinc-200 flex items-center gap-1.5 transition-colors cursor-pointer"
          >
            <FolderOpen className="w-3.5 h-3.5" />
            <span>Open Logs</span>
          </button>

          <button
            onClick={() => window.glanceAPI?.checkForUpdates()}
            className="text-[11.5px] text-zinc-500 hover:text-zinc-900 dark:text-zinc-400 dark:hover:text-zinc-200 flex items-center gap-1.5 transition-colors cursor-pointer"
          >
            <RefreshCw className="w-3.5 h-3.5" />
            <span>Check for Updates</span>
          </button>
        </div>
      </div>
    </div>
  );
}
