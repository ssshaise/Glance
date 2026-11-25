import { useState, useEffect } from 'react';
import { useGlanceStore } from '../store/useGlanceStore';
import { Search, Clock, Sparkles, Trash2 } from 'lucide-react';

interface HistorySession {
  id: string;
  created_at: number;
  window_title: string;
  selected_text: string;
  classification: string;
  mode: string;
  full_explanation: string;
}

export function HistoryView() {
  const [sessions, setSessions] = useState<HistorySession[]>([]);
  const [searchQuery, setSearchQuery] = useState('');
  const [loading, setLoading] = useState(false);
  const [confirmClear, setConfirmClear] = useState(false);
  const { backendConfig, setActiveTab, setMessages } = useGlanceStore();

  const fetchHistory = async (query = '') => {
    if (!backendConfig) return;
    setLoading(true);
    try {
      const qParam = query ? `?q=${encodeURIComponent(query)}` : '';
      const res = await fetch(`http://127.0.0.1:${backendConfig.port}/api/history${qParam}`, {
        headers: {
          Authorization: `Bearer ${backendConfig.token}`
        }
      });
      if (res.ok) {
        const data = await res.json();
        setSessions(data.sessions || []);
      }
    } catch (e) {
      console.error('[History fetch error]', e);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchHistory();
  }, [backendConfig]);

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault();
    fetchHistory(searchQuery);
  };

  const handleClearHistory = async () => {
    if (!backendConfig) return;
    try {
      const res = await fetch(`http://127.0.0.1:${backendConfig.port}/api/history`, {
        method: 'DELETE',
        headers: {
          Authorization: `Bearer ${backendConfig.token}`
        }
      });
      if (res.ok) {
        setSessions([]);
        setConfirmClear(false);
      }
    } catch (e) {
      console.error('[History clear error]', e);
    }
  };

  const handleDeleteSession = async (e: React.MouseEvent, sessionId: string) => {
    e.stopPropagation();
    if (!backendConfig) return;
    try {
      const res = await fetch(`http://127.0.0.1:${backendConfig.port}/api/history/${encodeURIComponent(sessionId)}`, {
        method: 'DELETE',
        headers: {
          Authorization: `Bearer ${backendConfig.token}`
        }
      });
      if (res.ok) {
        setSessions((prev) => prev.filter((s) => s.id !== sessionId));
      }
    } catch (err) {
      console.error('[History delete error]', err);
    }
  };

  const handleSelectSession = (session: HistorySession) => {
    setMessages([
      {
        id: `hist_user_${session.id}`,
        sender: 'user',
        text: session.selected_text || `Context: ${session.window_title}`
      },
      {
        id: `hist_ai_${session.id}`,
        sender: 'ai',
        text: session.full_explanation
      }
    ]);
    setActiveTab('chat');
  };

  return (
    <div className="flex flex-col flex-1 min-h-0 p-3.5 space-y-3">
      {/* Search Bar & Clear Action */}
      <div className="flex items-center gap-2 shrink-0">
        <form onSubmit={handleSearch} className="relative flex-1">
          <Search className="w-3.5 h-3.5 text-zinc-400 dark:text-zinc-500 absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="Search past sessions..."
            className="w-full bg-white/90 dark:bg-white/[0.04] border border-black/[0.09] dark:border-white/[0.08] rounded-xl pl-9 pr-3.5 py-2 text-[12px] text-zinc-900 dark:text-zinc-200 placeholder:text-zinc-400 dark:placeholder:text-zinc-500 focus:outline-none focus:border-black/[0.22] dark:focus:border-white/[0.2] transition-colors select-text"
          />
        </form>

        {sessions.length > 0 && (
          confirmClear ? (
            <div className="flex items-center gap-1 shrink-0">
              <button
                onClick={handleClearHistory}
                className="px-2.5 py-2 rounded-xl bg-red-600 hover:bg-red-500 text-white text-[11px] font-medium transition-colors cursor-pointer"
              >
                Confirm Clear
              </button>
              <button
                onClick={() => setConfirmClear(false)}
                className="px-2.5 py-2 rounded-xl bg-black/[0.06] hover:bg-black/[0.1] dark:bg-white/[0.06] dark:hover:bg-white/[0.1] text-zinc-700 dark:text-zinc-300 text-[11px] transition-colors cursor-pointer"
              >
                Cancel
              </button>
            </div>
          ) : (
            <button
              onClick={() => setConfirmClear(true)}
              title="Clear All History"
              className="flex items-center gap-1.5 px-2.5 py-2 rounded-xl bg-white/80 hover:bg-white dark:bg-white/[0.04] dark:hover:bg-white/[0.08] border border-black/[0.08] dark:border-white/[0.08] text-zinc-600 hover:text-zinc-900 dark:text-zinc-400 dark:hover:text-zinc-200 text-[11.5px] font-medium transition-colors shrink-0 cursor-pointer"
            >
              <Trash2 className="w-3.5 h-3.5" />
              <span>Clear</span>
            </button>
          )
        )}
      </div>

      {/* Session List */}
      <div className="flex-1 overflow-y-auto space-y-2 pr-1 min-h-0">
        {loading ? (
          <div className="flex items-center justify-center py-12 text-zinc-500 text-[12px]">
            <Sparkles className="w-4 h-4 animate-spin mr-2 text-zinc-400" />
            Searching history...
          </div>
        ) : sessions.length === 0 ? (
          <div className="flex flex-col items-center justify-center py-16 text-zinc-500 text-center">
            <Clock className="w-7 h-7 mb-2 text-zinc-400 dark:text-zinc-600 stroke-[1.5]" />
            <p className="text-[12.5px] font-medium text-zinc-700 dark:text-zinc-300">No saved sessions</p>
            <p className="text-[11px] text-zinc-500 mt-0.5">Captures and explanations appear here.</p>
          </div>
        ) : (
          sessions.map((s) => (
            <div
              key={s.id}
              onClick={() => handleSelectSession(s)}
              className="p-3 rounded-xl bg-white/80 dark:bg-white/[0.025] border border-black/[0.07] dark:border-white/[0.07] hover:bg-white dark:hover:bg-white/[0.06] hover:border-black/[0.12] dark:hover:border-white/[0.12] transition-all cursor-pointer group space-y-1.5"
            >
              <div className="flex items-center justify-between">
                <span className="text-[10px] font-medium text-zinc-600 dark:text-zinc-300 uppercase tracking-wider bg-black/[0.05] dark:bg-white/[0.06] border border-black/[0.06] dark:border-white/[0.06] px-2 py-0.5 rounded">
                  {s.classification || 'GENERAL'}
                </span>
                <div className="flex items-center gap-2">
                  <span className="text-[10px] text-zinc-500 tabular-nums">
                    {s.created_at ? new Date(s.created_at * 1000).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) : ''}
                  </span>
                  <button
                    onClick={(e) => handleDeleteSession(e, s.id)}
                    title="Delete session"
                    className="opacity-0 group-hover:opacity-100 p-1 rounded-md hover:bg-black/[0.06] dark:hover:bg-white/[0.1] text-zinc-400 hover:text-red-500 dark:text-zinc-500 dark:hover:text-red-300 transition-all cursor-pointer"
                  >
                    <Trash2 className="w-3 h-3" />
                  </button>
                </div>
              </div>

              <p className="text-[12px] text-zinc-800 dark:text-zinc-200 font-medium line-clamp-1 group-hover:text-zinc-950 dark:group-hover:text-white transition-colors">
                {s.selected_text || s.window_title}
              </p>

              <p className="text-[11px] text-zinc-500 dark:text-zinc-400 line-clamp-2">
                {s.full_explanation?.replace(/[#*`_]/g, '')}
              </p>
            </div>
          ))
        )}
      </div>
    </div>
  );
}
