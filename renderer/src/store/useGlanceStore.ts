import { create } from 'zustand';

export interface ThinkingState {
  status: string;
  steps: string[];
  classification?: string;
  plan?: string;
  searchQueries?: string[];
  startTime?: number;
  durationMs?: number;
}

export interface Message {
  id: string;
  sender: 'user' | 'ai';
  text: string;
  mode?: string;
  thinking?: ThinkingState;
  imageB64?: string;
  attachmentName?: string;
}

export interface CapturedState {
  session_id?: string;
  selected_text?: string;
  window_title?: string;
  page_context?: string;
  screenshot_b64?: string;
  image?: string;
  is_snip?: boolean;
  has_new_image?: boolean;
  attached_doc_name?: string;
  attached_doc_text?: string;
  cursor_x?: number;
  cursor_y?: number;
  mode?: string;
  [key: string]: any;
}

export interface ToolCallInfo {
  tool: string;
  status: 'running' | 'completed';
  query?: string;
  results_count?: number;
  summary?: string;
}

export type TabType = 'chat' | 'context' | 'history' | 'settings';
export type ThemeMode = 'dark' | 'light';
export type AuthStatus = 'loading' | 'unauthenticated' | 'onboarding' | 'authenticated';

export interface AuthUser {
  id: string;
  email: string;
  full_name?: string;
  avatar_url?: string;
  provider?: string;
}

function applyDocumentTheme(theme: ThemeMode) {
  try {
    localStorage.setItem('glance_theme', theme);
    if (theme === 'dark') {
      document.documentElement.classList.add('dark');
    } else {
      document.documentElement.classList.remove('dark');
    }
    document.documentElement.style.colorScheme = theme;
  } catch {
    // ignore storage errors
  }
}

const initialTheme: ThemeMode = (() => {
  try {
    const saved = localStorage.getItem('glance_theme');
    const resolved: ThemeMode = saved === 'light' ? 'light' : 'dark';
    applyDocumentTheme(resolved);
    return resolved;
  } catch {
    return 'dark';
  }
})();

interface GlanceStoreState {
  activeRequestId: string;
  activeTab: TabType;
  theme: ThemeMode;
  activeModel: string;
  messages: Message[];
  capturedState: CapturedState | null;
  waitingForSelection: boolean;
  isStreaming: boolean;
  backendError: string | null;
  activeToolCall: ToolCallInfo | null;
  backendConfig: { port: number; token: string; version: string } | null;
  ttsEnabled: boolean;
  ttsEngine: 'piper' | 'edge';
  ttsVoice: string;
  ttsSpeed: number;
  ttsAutoRead: boolean;
  speakingMessageId: string | null;
  loadingVoiceMessageId: string | null;
  authStatus: AuthStatus;
  supabaseConfigured: boolean;
  authUser: AuthUser | null;

  setActiveTab: (tab: TabType) => void;
  setTheme: (theme: ThemeMode) => void;
  toggleTheme: () => void;
  setActiveModel: (model: string) => void;
  refreshAuthSession: () => Promise<void>;
  logoutUser: () => Promise<void>;
  setTtsSettings: (opts: {
    ttsEnabled?: boolean;
    ttsEngine?: 'piper' | 'edge';
    ttsVoice?: string;
    ttsSpeed?: number;
    ttsAutoRead?: boolean;
  }) => void;
  setVoicePlayback: (speakingMessageId: string | null, loadingVoiceMessageId: string | null) => void;
  newChat: () => void;
  setActiveRequestId: (id: string) => void;
  addMessage: (message: Message) => void;
  setMessages: (messages: Message[] | ((prev: Message[]) => Message[])) => void;
  startThinking: (initialStatus?: string) => void;
  appendThinkingStep: (step: string) => void;
  setThinkingPlan: (data: { plan: string; searchQueries?: string[]; classification?: string }) => void;
  addToken: (token: string) => void;
  setIsStreaming: (streaming: boolean) => void;
  setStreamComplete: () => void;
  setBackendError: (error: string | null) => void;
  setCapturedState: (state: CapturedState | null) => void;
  setWaitingForSelection: (waiting: boolean) => void;
  setActiveToolCall: (tool: ToolCallInfo | null) => void;
  setBackendConfig: (config: { port: number; token: string; version: string } | null) => void;
  resetStream: () => void;
}

export const useGlanceStore = create<GlanceStoreState>((set, get) => ({
  activeRequestId: '',
  activeTab: 'chat',
  theme: initialTheme,
  activeModel: 'gpt-oss-120b',
  messages: [],
  capturedState: null,
  waitingForSelection: false,
  isStreaming: false,
  backendError: null,
  activeToolCall: null,
  backendConfig: null,
  ttsEnabled: true,
  ttsEngine: 'piper',
  ttsVoice: 'en_US-lessac-medium',
  ttsSpeed: 1.0,
  ttsAutoRead: false,
  speakingMessageId: null,
  loadingVoiceMessageId: null,
  authStatus: 'loading',
  supabaseConfigured: true,
  authUser: null,

  setActiveTab: (tab) => set({ activeTab: tab }),
  setActiveModel: (activeModel) => set({ activeModel }),
  refreshAuthSession: async () => {
    const cfg = get().backendConfig;
    if (!cfg) return;
    try {
      const res = await fetch(`http://127.0.0.1:${cfg.port}/api/auth/session`, {
        headers: { Authorization: `Bearer ${cfg.token}` }
      });
      if (!res.ok) {
        set({ authStatus: 'unauthenticated' });
        return;
      }
      const data = await res.json();
      if (data.refreshed && data.access_token && window.glanceAPI) {
        await window.glanceAPI.setSecret('SUPABASE_ACCESS_TOKEN', data.access_token);
        if (data.refresh_token) {
          await window.glanceAPI.setSecret('SUPABASE_REFRESH_TOKEN', data.refresh_token);
        }
        if (data.user) {
          await window.glanceAPI.setSecret('SUPABASE_USER_JSON', JSON.stringify(data.user));
        }
      }
      const nextStatus: AuthStatus = !data.authenticated
        ? 'unauthenticated'
        : data.needs_onboarding
          ? 'onboarding'
          : 'authenticated';
      set({
        supabaseConfigured: Boolean(data.configured),
        authUser: data.user || null,
        authStatus: nextStatus
      });
    } catch {
      set({ authStatus: 'unauthenticated' });
    }
  },
  logoutUser: async () => {
    const cfg = get().backendConfig;
    if (cfg) {
      await fetch(`http://127.0.0.1:${cfg.port}/api/auth/logout`, {
        method: 'POST',
        headers: { Authorization: `Bearer ${cfg.token}` }
      }).catch(() => {});
    }
    await window.glanceAPI?.clearAuthSession?.().catch(() => false);
    set({
      authStatus: 'unauthenticated',
      authUser: null,
      messages: [],
      capturedState: null,
      activeRequestId: '',
      isStreaming: false,
      activeTab: 'chat'
    });
  },
  setTtsSettings: (opts) =>
    set((s) => ({
      ttsEnabled: opts.ttsEnabled ?? s.ttsEnabled,
      ttsEngine: opts.ttsEngine ?? s.ttsEngine,
      ttsVoice: opts.ttsVoice ?? s.ttsVoice,
      ttsSpeed: opts.ttsSpeed ?? s.ttsSpeed,
      ttsAutoRead: opts.ttsAutoRead ?? s.ttsAutoRead
    })),
  setVoicePlayback: (speakingMessageId, loadingVoiceMessageId) =>
    set({ speakingMessageId, loadingVoiceMessageId }),
  newChat: () =>
    set({
      messages: [],
      capturedState: null,
      activeRequestId: '',
      isStreaming: false,
      activeToolCall: null,
      backendError: null,
      waitingForSelection: true,
      activeTab: 'chat'
    }),
  setTheme: (theme) => {
    applyDocumentTheme(theme);
    set({ theme });
  },
  toggleTheme: () => {
    const next: ThemeMode = get().theme === 'dark' ? 'light' : 'dark';
    applyDocumentTheme(next);
    set({ theme: next });
    const cfg = get().backendConfig;
    if (cfg) {
      fetch(`http://127.0.0.1:${cfg.port}/api/config`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${cfg.token}`
        },
        body: JSON.stringify({ theme_mode: next })
      }).catch(() => { });
    }
  },
  setActiveRequestId: (id) => set({ activeRequestId: id }),
  addMessage: (message) => set((s) => ({ messages: [...s.messages, message] })),
  setMessages: (messages) =>
    set((s) => ({
      messages: typeof messages === 'function' ? messages(s.messages) : messages
    })),
  startThinking: (initialStatus = 'Analyzing selection...') =>
    set((s) => {
      const msgs = [...s.messages];
      const thinking: ThinkingState = {
        status: initialStatus,
        steps: [initialStatus],
        startTime: Date.now()
      };
      if (msgs.length === 0 || msgs[msgs.length - 1].sender !== 'ai') {
        msgs.push({
          id: `ai_${Date.now()}`,
          sender: 'ai',
          text: '',
          thinking
        });
      } else {
        const last = msgs[msgs.length - 1];
        const isPlaceholder =
          last.text.startsWith('**Ready?**') ||
          last.text.startsWith('Ready?') ||
          !last.text.trim();
        if (isPlaceholder) {
          msgs[msgs.length - 1] = {
            ...last,
            text: '',
            thinking
          };
        } else {
          msgs.push({
            id: `ai_${Date.now()}`,
            sender: 'ai',
            text: '',
            thinking
          });
        }
      }
      return { messages: msgs, isStreaming: true, backendError: null };
    }),
  appendThinkingStep: (step) =>
    set((s) => {
      if (!step || step === 'Ready') return s;
      const msgs = [...s.messages];
      if (msgs.length === 0 || msgs[msgs.length - 1].sender !== 'ai') return s;
      const last = msgs[msgs.length - 1];
      const prevThinking = last.thinking || {
        status: step,
        steps: [],
        startTime: Date.now()
      };
      const steps = prevThinking.steps.includes(step)
        ? prevThinking.steps
        : [...prevThinking.steps, step];
      msgs[msgs.length - 1] = {
        ...last,
        thinking: {
          ...prevThinking,
          status: step,
          steps
        }
      };
      return { messages: msgs };
    }),
  setThinkingPlan: ({ plan, searchQueries, classification }) =>
    set((s) => {
      const msgs = [...s.messages];
      if (msgs.length === 0 || msgs[msgs.length - 1].sender !== 'ai') return s;
      const last = msgs[msgs.length - 1];
      const prevThinking = last.thinking || {
        status: 'Synthesizing explanation...',
        steps: [],
        startTime: Date.now()
      };
      msgs[msgs.length - 1] = {
        ...last,
        thinking: {
          ...prevThinking,
          plan,
          searchQueries,
          classification
        }
      };
      return { messages: msgs };
    }),
  addToken: (token) =>
    set((s) => {
      const msgs = [...s.messages];
      if (msgs.length === 0 || msgs[msgs.length - 1].sender !== 'ai') {
        msgs.push({
          id: Date.now().toString(),
          sender: 'ai',
          text: token
        });
      } else {
        const last = msgs[msgs.length - 1];
        const isPlaceholder =
          last.text.startsWith('**Ready?**') ||
          last.text.startsWith('Ready?');
        let updatedThinking = last.thinking;
        if (updatedThinking && updatedThinking.startTime && !updatedThinking.durationMs) {
          updatedThinking = {
            ...updatedThinking,
            status: 'Completed analysis',
            durationMs: Math.max(100, Date.now() - updatedThinking.startTime)
          };
        }
        msgs[msgs.length - 1] = {
          ...last,
          text: isPlaceholder ? token : last.text + token,
          thinking: updatedThinking
        };
      }
      return { messages: msgs, isStreaming: true };
    }),
  setIsStreaming: (isStreaming) => set({ isStreaming }),
  setStreamComplete: () =>
    set((s) => {
      const msgs = [...s.messages];
      if (msgs.length > 0 && msgs[msgs.length - 1].sender === 'ai') {
        const last = msgs[msgs.length - 1];
        if (last.thinking && last.thinking.startTime && !last.thinking.durationMs) {
          msgs[msgs.length - 1] = {
            ...last,
            thinking: {
              ...last.thinking,
              durationMs: Math.max(100, Date.now() - last.thinking.startTime)
            }
          };
        }
      }
      return { messages: msgs, isStreaming: false, activeToolCall: null, activeRequestId: '' };
    }),
  setBackendError: (error) => set({ backendError: error, isStreaming: false }),
  setCapturedState: (state) => set({ capturedState: state }),
  setWaitingForSelection: (waiting) => set({ waitingForSelection: waiting }),
  setActiveToolCall: (tool) => set({ activeToolCall: tool }),
  setBackendConfig: (config) => set({ backendConfig: config }),
  resetStream: () =>
    set((s) => {
      const msgs = [...s.messages];
      if (msgs.length > 0 && msgs[msgs.length - 1].sender === 'ai') {
        const last = msgs[msgs.length - 1];
        if (last.thinking && last.thinking.startTime && !last.thinking.durationMs) {
          msgs[msgs.length - 1] = {
            ...last,
            thinking: {
              ...last.thinking,
              status: 'Stopped',
              durationMs: Math.max(100, Date.now() - last.thinking.startTime)
            }
          };
        }
      }
      return {
        messages: msgs,
        isStreaming: false,
        activeToolCall: null,
        backendError: null,
        activeRequestId: ''
      };
    })
}));
