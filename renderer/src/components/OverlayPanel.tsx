import { useState, useRef, useEffect, useCallback } from 'react';
import { useGlanceStore } from '../store/useGlanceStore';
import { useGlanceSocket } from '../hooks/useGlanceSocket';
import { HeaderBar } from './HeaderBar';
import { UpdateBanner } from './UpdateBanner';
import { ChatBubble } from './ChatBubble';
import { ContextTab } from './ContextTab';
import { HistoryView } from './HistoryView';
import { SettingsView } from './SettingsView';
import { AuthView } from './AuthView';
import { OnboardingView } from './OnboardingView';
import { GlanceLogo } from './GlanceLogo';
import {
  ArrowUp,
  ArrowDown,
  Square,
  Globe,
  AlertCircle,
  Loader2,
  Scissors
} from 'lucide-react';

export function OverlayPanel() {
  const [inputValue, setInputValue] = useState('');
  const [showJumpToBottom, setShowJumpToBottom] = useState(false);
  const showJumpRef = useRef(false);
  const isProgrammaticScrollRef = useRef(false);
  const scrollRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  const autoScrollEnabledRef = useRef(true);

  const updateShowJumpToBottom = useCallback((next: boolean) => {
    if (showJumpRef.current === next) return;
    showJumpRef.current = next;
    setShowJumpToBottom(next);
  }, []);

  const {
    activeTab,
    setActiveTab,
    authStatus,
    messages,
    isStreaming,
    activeRequestId,
    backendError,
    activeToolCall,
    capturedState,
    waitingForSelection,
    addMessage
  } = useGlanceStore();

  const { sendCancel, sendQuery } = useGlanceSocket();

  const scrollToBottom = useCallback((smooth = false) => {
    const el = scrollRef.current;
    if (!el) return;
    isProgrammaticScrollRef.current = true;
    if (smooth) {
      el.scrollTo({ top: el.scrollHeight, behavior: 'smooth' });
    } else {
      el.scrollTop = el.scrollHeight;
    }
    requestAnimationFrame(() => {
      isProgrammaticScrollRef.current = false;
    });
  }, []);

  // Auto-scroll & keep Jump-to-latest synced without redundant setState inside useEffect
  useEffect(() => {
    if (messages.length === 0) {
      autoScrollEnabledRef.current = true;
      updateShowJumpToBottom(false);
      return;
    }
    const el = scrollRef.current;
    if (!el) return;
    if (el.scrollHeight <= el.clientHeight + 24) {
      autoScrollEnabledRef.current = true;
      updateShowJumpToBottom(false);
    }
    if (activeTab === 'chat' && autoScrollEnabledRef.current) {
      scrollToBottom(false);
    }
  }, [messages, activeTab, scrollToBottom, updateShowJumpToBottom]);

  // Listen for tray navigation events
  useEffect(() => {
    if (!window.glanceAPI) return;
    const unsubSettings = window.glanceAPI.onOpenSettings?.(() => setActiveTab('settings'));
    const unsubHistory = window.glanceAPI.onOpenHistory?.(() => setActiveTab('history'));
    return () => {
      unsubSettings?.();
      unsubHistory?.();
    };
  }, [setActiveTab]);

  const handleScroll = () => {
    if (isProgrammaticScrollRef.current) return;
    const el = scrollRef.current;
    if (!el || messages.length === 0) {
      updateShowJumpToBottom(false);
      return;
    }
    const hasOverflow = el.scrollHeight > el.clientHeight + 24;
    if (!hasOverflow) {
      autoScrollEnabledRef.current = true;
      updateShowJumpToBottom(false);
      return;
    }
    const distanceFromBottom = el.scrollHeight - el.scrollTop - el.clientHeight;
    if (distanceFromBottom > 40) {
      autoScrollEnabledRef.current = false;
      updateShowJumpToBottom(true);
    } else if (distanceFromBottom <= 20) {
      autoScrollEnabledRef.current = true;
      updateShowJumpToBottom(false);
    }
  };

  const handleWheel = (e: React.WheelEvent<HTMLDivElement>) => {
    const el = scrollRef.current;
    if (!el || messages.length === 0) return;
    if (el.scrollHeight <= el.clientHeight + 24) return;
    if (e.deltaY < 0) {
      autoScrollEnabledRef.current = false;
      updateShowJumpToBottom(true);
    }
  };

  const handleJumpToBottom = () => {
    autoScrollEnabledRef.current = true;
    updateShowJumpToBottom(false);
    scrollToBottom(true);
  };

  // Keyboard shortcut: Esc to hide overlay
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        window.glanceAPI?.hideOverlay();
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, []);

  const submitQueryText = (queryText: string) => {
    const query = queryText.trim();
    if (!query || isStreaming) return;

    autoScrollEnabledRef.current = true;
    updateShowJumpToBottom(false);

    addMessage({
      id: Date.now().toString(),
      sender: 'user',
      text: query
    });

    setInputValue('');
    sendQuery(query, capturedState);
  };

  const handleSendMessage = (e: React.FormEvent) => {
    e.preventDefault();
    submitQueryText(inputValue);
  };

  const handleCancel = () => {
    sendCancel(activeRequestId || '*');
  };

  const activeThinkingStatus =
    messages[messages.length - 1]?.thinking?.status && !messages[messages.length - 1]?.text
      ? messages[messages.length - 1].thinking!.status
      : 'Generating response...';

  return (
    <div className="flex flex-col h-screen w-screen bg-[#f6f6f8]/96 dark:bg-[#121214]/96 text-zinc-900 dark:text-zinc-100 border border-black/[0.1] dark:border-white/[0.09] rounded-2xl shadow-[0_24px_64px_rgba(0,0,0,0.18),inset_0_1px_0_rgba(255,255,255,0.85)] dark:shadow-[0_24px_64px_rgba(0,0,0,0.65),inset_0_1px_0_rgba(255,255,255,0.07)] backdrop-blur-2xl overflow-hidden">
      {/* Native Drag Titlebar Header */}
      <HeaderBar />

      {/* Auto-updater Banner */}
      <UpdateBanner />

      {/* Main Content Area */}
      <div className="flex-1 overflow-hidden relative flex flex-col min-h-0">
        {authStatus === 'loading' && (
          <div className="flex-1 flex flex-col items-center justify-center gap-2 text-zinc-500 dark:text-zinc-400">
            <Loader2 className="w-5 h-5 animate-spin" />
            <span className="text-[12px]">Restoring session...</span>
          </div>
        )}

        {authStatus === 'unauthenticated' && <AuthView />}
        {authStatus === 'onboarding' && <OnboardingView />}

        {authStatus === 'authenticated' && activeTab === 'chat' && (
          <div className="flex-1 flex flex-col h-full min-h-0 relative">
            {/* Subtle Web Search Pill */}
            {activeToolCall && (
              <div className="px-3.5 py-1.5 bg-black/[0.03] dark:bg-white/[0.03] border-b border-black/[0.06] dark:border-white/[0.06] text-zinc-600 dark:text-zinc-300 text-[11px] flex items-center justify-between shrink-0">
                <div className="flex items-center gap-1.5 truncate">
                  <Globe className="w-3 h-3 text-zinc-500 dark:text-zinc-400 shrink-0" />
                  <span className="font-medium text-zinc-500 dark:text-zinc-400">Web Search</span>
                  <span className="truncate">“{activeToolCall.query || 'Searching context...'}”</span>
                </div>
                {activeToolCall.results_count !== undefined && (
                  <span className="text-[10px] text-zinc-500 shrink-0 ml-2 tabular-nums">
                    {activeToolCall.results_count} sources
                  </span>
                )}
              </div>
            )}

            {/* Error Banner */}
            {backendError && (
              <div className="px-3.5 py-2 bg-red-500/10 border-b border-red-500/20 text-red-700 dark:text-red-300 text-[11.5px] flex items-center gap-2 shrink-0">
                <AlertCircle className="w-3.5 h-3.5 text-red-500 dark:text-red-400 shrink-0" />
                <span className="truncate select-text">{backendError}</span>
              </div>
            )}

            {/* Messages Scroll Area */}
            <div
              ref={scrollRef}
              onScroll={handleScroll}
              onWheel={handleWheel}
              className="flex-1 overflow-y-auto px-3.5 py-3 space-y-2.5 min-h-0"
            >
              {messages.length === 0 ? (
                <div className="flex flex-col items-center justify-center h-full text-center px-6">
                  <GlanceLogo className="w-12 h-12 mb-3.5" />
                  <p className="text-[14px] font-medium text-zinc-800 dark:text-zinc-100 tracking-[-0.01em]">
                    Ready?
                  </p>
                  <p className="text-[12px] text-zinc-500 mt-1.5 max-w-[290px] leading-relaxed">
                    Highlight text anywhere on your screen, circle a region, or ask a question below.
                  </p>
                  <button
                    type="button"
                    onClick={() => window.glanceAPI?.startRegionSnip?.()}
                    className="mt-4 inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-black/[0.04] hover:bg-black/[0.08] dark:bg-white/[0.04] dark:hover:bg-white/[0.08] border border-black/[0.08] dark:border-white/[0.08] text-[11.5px] font-medium text-zinc-600 hover:text-zinc-900 dark:text-zinc-300 dark:hover:text-zinc-100 transition-colors cursor-pointer"
                  >
                    <Scissors className="w-3.5 h-3.5 text-zinc-500 dark:text-zinc-400" />
                    <span>Snip Region</span>
                    <kbd className="ml-1 px-1.5 py-0.5 rounded bg-black/[0.05] dark:bg-white/[0.06] text-[10px] text-zinc-500 dark:text-zinc-400 font-sans">
                      Alt+Shift+G
                    </kbd>
                  </button>
                </div>
              ) : (
                messages.map((m, idx) => (
                  <ChatBubble
                    key={m.id}
                    id={m.id}
                    sender={m.sender}
                    text={m.text}
                    thinking={m.thinking}
                    isGenerating={isStreaming && idx === messages.length - 1}
                  />
                ))
              )}

              {/* Subtle Streaming Status Row */}
              {isStreaming && (
                <div className="flex items-center gap-2 text-[11.5px] text-zinc-500 dark:text-zinc-400 py-1 px-0.5">
                  <Loader2 className="w-3.5 h-3.5 animate-spin shrink-0" />
                  <span className="truncate">{activeThinkingStatus}</span>
                </div>
              )}
            </div>

            {/* Jump to Latest Button (Only shown when scrollable AND scrolled up) */}
            {showJumpToBottom && (
              <button
                type="button"
                onClick={handleJumpToBottom}
                className="absolute bottom-[68px] left-1/2 -translate-x-1/2 z-10 flex items-center gap-1.5 px-3 py-1 rounded-full bg-white/95 hover:bg-zinc-50 dark:bg-[#222226]/95 dark:hover:bg-[#2a2a2f] border border-black/[0.1] dark:border-white/[0.12] text-zinc-800 dark:text-zinc-200 text-[11px] font-medium shadow-lg backdrop-blur-md transition-all cursor-pointer"
              >
                <ArrowDown className="w-3 h-3" />
                <span>Jump to latest</span>
              </button>
            )}

            {/* Docked Bottom Input Bar */}
            <div className="p-3 border-t border-black/[0.07] dark:border-white/[0.07] bg-[#f0f0f3]/90 dark:bg-[#141417]/90 shrink-0">
              <form onSubmit={handleSendMessage} className="relative flex items-center">
                <input
                  ref={inputRef}
                  type="text"
                  value={inputValue}
                  onChange={(e) => setInputValue(e.target.value)}
                  placeholder={waitingForSelection ? 'Highlight text on screen or ask a question...' : 'Ask a follow-up question...'}
                  className="w-full bg-white/90 dark:bg-white/[0.04] border border-black/[0.09] dark:border-white/[0.08] rounded-xl pl-3.5 pr-11 py-2.5 text-[12.5px] text-zinc-900 dark:text-zinc-100 placeholder:text-zinc-400 dark:placeholder:text-zinc-500 focus:outline-none focus:border-black/[0.25] dark:focus:border-white/[0.22] transition-colors select-text"
                />
                {isStreaming ? (
                  <button
                    type="button"
                    onClick={handleCancel}
                    title="Stop generation"
                    className="absolute right-1.5 p-1.5 rounded-lg bg-zinc-900 hover:bg-zinc-800 dark:bg-white/[0.1] dark:hover:bg-white/[0.16] border border-black/[0.1] dark:border-white/[0.12] text-white dark:text-zinc-100 transition-all cursor-pointer"
                  >
                    <Square className="w-3.5 h-3.5 fill-current" />
                  </button>
                ) : (
                  <button
                    type="submit"
                    disabled={!inputValue.trim()}
                    title="Send message"
                    className="absolute right-1.5 p-1.5 rounded-lg bg-zinc-900 hover:bg-zinc-800 disabled:bg-black/[0.06] disabled:text-zinc-400 text-white dark:bg-zinc-100 dark:hover:bg-white dark:disabled:bg-white/[0.05] dark:disabled:text-zinc-600 dark:text-zinc-950 transition-all cursor-pointer"
                  >
                    <ArrowUp className="w-3.5 h-3.5 stroke-[2.2]" />
                  </button>
                )}
              </form>
            </div>
          </div>
        )}

        {authStatus === 'authenticated' && activeTab === 'context' && <ContextTab />}
        {authStatus === 'authenticated' && activeTab === 'history' && <HistoryView />}
        {authStatus === 'authenticated' && activeTab === 'settings' && <SettingsView />}
      </div>
    </div>
  );
}
