import { useState } from 'react';
import { useGlanceStore } from '../store/useGlanceStore';
import { GlanceLogo } from './GlanceLogo';
import {
  Pin,
  PinOff,
  Scissors,
  SquarePen,
  Sun,
  Moon,
  Minus,
  X,
  MessageSquare,
  FileText,
  Clock,
  Settings
} from 'lucide-react';

export function HeaderBar() {
  const { activeTab, setActiveTab, capturedState, theme, toggleTheme, messages, newChat, authStatus } = useGlanceStore();
  const [isPinned, setIsPinned] = useState(true);
  const isAuthenticated = authStatus === 'authenticated';

  const togglePin = () => {
    const next = !isPinned;
    setIsPinned(next);
    window.glanceAPI?.setAlwaysOnTop(next);
  };

  const handleSnip = () => {
    window.glanceAPI?.startRegionSnip();
  };

  const handleMinimize = () => {
    window.glanceAPI?.minimizeOverlay();
  };

  const handleClose = () => {
    window.glanceAPI?.hideOverlay();
  };

  const navBtnClass = (tab: string) =>
    `flex items-center gap-1.5 px-1.5 min-[440px]:px-2 min-[490px]:px-2.5 py-1 rounded-md text-[11px] min-[460px]:text-[11.5px] font-medium transition-all cursor-pointer shrink-0 whitespace-nowrap ${
      activeTab === tab
        ? 'bg-white text-zinc-900 shadow-xs dark:bg-white/[0.11] dark:text-zinc-100 dark:shadow-[inset_0_1px_0_rgba(255,255,255,0.08)]'
        : 'text-zinc-600 hover:text-zinc-900 hover:bg-black/[0.04] dark:text-zinc-400 dark:hover:text-zinc-200 dark:hover:bg-white/[0.04]'
    }`;

  return (
    <div
      className="flex items-center justify-between gap-2 h-11 px-2.5 min-[460px]:px-3 bg-[#ededf0]/95 dark:bg-[#17171a]/95 border-b border-black/[0.07] dark:border-white/[0.07] select-none rounded-t-2xl shrink-0 overflow-hidden"
      style={{ WebkitAppRegion: 'drag' } as any}
    >
      {/* Left: Restrained Monochrome Mark & Window Context */}
      <div className="flex items-center gap-2 min-w-0 overflow-hidden">
        <div
          className="w-5 h-5 flex items-center justify-center shrink-0"
          title="Glance"
        >
          <GlanceLogo className="w-5 h-5" />
        </div>
        <span className="hidden min-[485px]:inline text-[12.5px] font-semibold text-zinc-900 dark:text-zinc-100 tracking-[-0.01em] shrink-0">
          Glance
        </span>
        {capturedState?.window_title &&
          !['Glance', 'Glance Overlay', 'Glance Desktop'].includes(capturedState.window_title) && (
            <span
              className="hidden min-[560px]:inline text-[11px] text-zinc-500 truncate min-w-0"
              title={capturedState.window_title}
            >
              {capturedState.window_title}
            </span>
          )}
      </div>

      {/* Center: macOS Segmented Navigation */}
      {isAuthenticated && (
        <div
          className="flex items-center bg-black/[0.05] dark:bg-black/30 p-0.5 rounded-lg border border-black/[0.06] dark:border-white/[0.06] shrink-0"
          style={{ WebkitAppRegion: 'no-drag' } as any}
        >
          <button onClick={() => setActiveTab('chat')} className={navBtnClass('chat')} title="Chat">
            <MessageSquare className="hidden min-[450px]:block w-3 h-3 shrink-0" />
            <span>Chat</span>
          </button>

          <button onClick={() => setActiveTab('context')} className={navBtnClass('context')} title="Context">
            <FileText className="hidden min-[450px]:block w-3 h-3 shrink-0" />
            <span>Context</span>
          </button>

          <button onClick={() => setActiveTab('history')} className={navBtnClass('history')} title="History">
            <Clock className="hidden min-[450px]:block w-3 h-3 shrink-0" />
            <span>History</span>
          </button>

          <button onClick={() => setActiveTab('settings')} className={navBtnClass('settings')} title="Settings">
            <Settings className="hidden min-[450px]:block w-3 h-3 shrink-0" />
            <span>Settings</span>
          </button>
        </div>
      )}

      {/* Right: Monochrome Utility, Theme Toggle & Window Controls */}
      <div
        className="flex items-center gap-0.5 text-zinc-500 dark:text-zinc-400 shrink-0"
        style={{ WebkitAppRegion: 'no-drag' } as any}
      >
        {isAuthenticated && messages.length > 0 && (
          <button
            onClick={newChat}
            title="New Chat"
            className="p-1 min-[440px]:p-1.5 rounded-md hover:bg-black/[0.06] dark:hover:bg-white/[0.08] hover:text-zinc-900 dark:hover:text-zinc-100 transition-colors cursor-pointer"
          >
            <SquarePen className="w-3.5 h-3.5" />
          </button>
        )}

        {isAuthenticated && (
          <button
            onClick={handleSnip}
            title="Freehand Snip Region (Alt+Shift+G)"
            className="p-1 min-[440px]:p-1.5 rounded-md hover:bg-black/[0.06] dark:hover:bg-white/[0.08] hover:text-zinc-900 dark:hover:text-zinc-100 transition-colors cursor-pointer"
          >
            <Scissors className="w-3.5 h-3.5" />
          </button>
        )}

        <button
          onClick={togglePin}
          title={isPinned ? 'Pinned on Top' : 'Unpinned'}
          className={`p-1 min-[440px]:p-1.5 rounded-md hover:bg-black/[0.06] dark:hover:bg-white/[0.08] transition-colors cursor-pointer ${
            isPinned ? 'text-zinc-900 dark:text-zinc-100' : 'text-zinc-400 dark:text-zinc-500 hover:text-zinc-700 dark:hover:text-zinc-200'
          }`}
        >
          {isPinned ? <Pin className="w-3.5 h-3.5" /> : <PinOff className="w-3.5 h-3.5" />}
        </button>

        <button
          onClick={toggleTheme}
          title={theme === 'dark' ? 'Switch to Light Mode' : 'Switch to Dark Mode'}
          className="p-1 min-[440px]:p-1.5 rounded-md hover:bg-black/[0.06] dark:hover:bg-white/[0.08] hover:text-zinc-900 dark:hover:text-zinc-100 transition-colors cursor-pointer"
        >
          {theme === 'dark' ? <Sun className="w-3.5 h-3.5" /> : <Moon className="w-3.5 h-3.5" />}
        </button>

        <div className="w-px h-3.5 bg-black/[0.08] dark:bg-white/[0.08] mx-0.5 min-[440px]:mx-1" />

        <button
          onClick={handleMinimize}
          title="Minimize to Floating Pill"
          className="p-1 min-[440px]:p-1.5 rounded-md hover:bg-black/[0.06] dark:hover:bg-white/[0.08] hover:text-zinc-900 dark:hover:text-zinc-100 transition-colors cursor-pointer"
        >
          <Minus className="w-3.5 h-3.5" />
        </button>

        <button
          onClick={handleClose}
          title="Close to Tray (Esc)"
          className="p-1 min-[440px]:p-1.5 rounded-md hover:bg-black/[0.08] dark:hover:bg-white/[0.1] hover:text-zinc-900 dark:hover:text-zinc-100 transition-colors cursor-pointer"
        >
          <X className="w-3.5 h-3.5" />
        </button>
      </div>
    </div>
  );
}
