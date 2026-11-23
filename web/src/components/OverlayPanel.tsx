import { useEffect, useRef, useState } from "react"
import { ChatBubble } from "./ChatBubble"
import {
  Settings,
  Volume2,
  VolumeX,
  Search,
  ArrowUp,
  ExternalLink,
  Minus,
  X,
  Sparkles,
  Globe,
  MousePointerClick
} from "lucide-react"

interface Message {
  id: string
  sender: "user" | "ai"
  text: string
}

interface HistorySession {
  id?: number
  session_id: string
  window_title: string
  selected_text: string
  classification: string
  mode: string
  full_explanation: string
  created_at: string
}

interface ToolCallInfo {
  tool: string
  status: "running" | "completed"
  query?: string
  results_count?: number
  summary?: string
}

type TabType = "chat" | "context" | "history"

export function OverlayPanel() {
  const [messages, setMessages] = useState<Message[]>([])
  const [input, setInput] = useState("")
  const [activeTab, setActiveTab] = useState<TabType>("chat")
  const [historySessions, setHistorySessions] = useState<HistorySession[]>([])
  const [historySearchQuery, setHistorySearchQuery] = useState("")
  const [isLoadingHistory, setIsLoadingHistory] = useState(false)
  const [isSpeaking, setIsSpeaking] = useState(false)
  const [windowTitle, setWindowTitle] = useState("")
  const [activeTargetSnippet, setActiveTargetSnippet] = useState<string>("")
  const [waitingForSelection, setWaitingForSelection] = useState<boolean>(false)
  const [activeToolCall, setActiveToolCall] = useState<ToolCallInfo | null>(null)

  const scrollRef = useRef<HTMLDivElement>(null)
  const wsRef = useRef<WebSocket | null>(null)
  const lastStateRef = useRef<any>(null)

  // Dragging state
  const isDraggingRef = useRef(false)
  const lastDragPosRef = useRef({ x: 0, y: 0 })

  // Resizing state
  const isResizingRef = useRef(false)
  const lastResizePosRef = useRef({ x: 0, y: 0 })

  const handleResizeMouseDown = (e: React.MouseEvent) => {
    e.preventDefault()
    e.stopPropagation()
    isResizingRef.current = true
    lastResizePosRef.current = { x: e.screenX, y: e.screenY }

    const onMouseMove = (moveEv: MouseEvent) => {
      if (!isResizingRef.current) return
      const dw = moveEv.screenX - lastResizePosRef.current.x
      const dh = moveEv.screenY - lastResizePosRef.current.y
      lastResizePosRef.current = { x: moveEv.screenX, y: moveEv.screenY }

      if (dw !== 0 || dh !== 0) {
        wsRef.current?.send(JSON.stringify({ type: "resize_window", dw, dh }))
      }
    }

    const onMouseUp = () => {
      isResizingRef.current = false
      window.removeEventListener("mousemove", onMouseMove)
      window.removeEventListener("mouseup", onMouseUp)
    }

    window.addEventListener("mousemove", onMouseMove)
    window.addEventListener("mouseup", onMouseUp)
  }

  useEffect(() => {
    let ws: WebSocket | null = null
    let reconnectTimer: ReturnType<typeof setTimeout>

    const connect = () => {
      ws = new WebSocket("ws://127.0.0.1:8000/ws")
      wsRef.current = ws

      ws.onmessage = (event) => {
        try {
          const data = JSON.parse(event.data)

          if (data.type === "capture") {
            const state = data.state
            lastStateRef.current = state
            setActiveTab("chat")
            setWindowTitle(state.window_title || "Screen Context")
            setActiveToolCall(null)

            const isWaiting = Boolean(
              data.waiting_for_selection ||
              !state.selected_text ||
              state.selected_text.startsWith("(No text")
            )

            if (isWaiting) {
              setWaitingForSelection(true)
              setActiveTargetSnippet("")
              setMessages([
                {
                  id: (Date.now() + 1).toString(),
                  sender: "ai",
                  text: "**Ready!** Highlight or select any text on your screen, and I'll explain it for you."
                }
              ])
              // Do NOT send start_analysis when waiting for user to highlight
            } else {
              setWaitingForSelection(false)
              setActiveTargetSnippet(state.selected_text)
              setMessages([
                {
                  id: (Date.now() + 1).toString(),
                  sender: "ai",
                  text: "*Understanding screen context...*"
                }
              ])

              // Auto-start analysis for highlighted text
              ws!.send(JSON.stringify({ type: "start_analysis", state: state }))
            }
          } else if (data.type === "tool_call") {
            setActiveToolCall({
              tool: data.tool || "web_search",
              status: data.status || "running",
              query: data.query || "",
              results_count: data.results_count,
              summary: data.summary,
            })
          } else if (data.type === "token") {
            setMessages((prev) => {
              const newMessages = [...prev]
              const lastMsg = newMessages[newMessages.length - 1]
              if (lastMsg && lastMsg.sender === "ai") {
                if (
                  lastMsg.text === "*Understanding screen context...*" ||
                  lastMsg.text === "*Thinking...*"
                ) {
                  lastMsg.text = data.content
                } else {
                  lastMsg.text += data.content
                }
              }
              return newMessages
            })
          } else if (data.type === "error") {
            setMessages((prev) => {
              const newMessages = [...prev]
              const lastMsg = newMessages[newMessages.length - 1]
              if (lastMsg && lastMsg.sender === "ai") {
                lastMsg.text = `⚠️ ${data.content}`
              }
              return newMessages
            })
          }
        } catch (e) {
          console.error("[Glance] Message parse error:", e)
        }
      }

      ws.onclose = () => {
        reconnectTimer = setTimeout(connect, 1000)
      }
    }

    connect()

    return () => {
      clearTimeout(reconnectTimer)
      if (ws) ws.close()
    }
  }, [])

  useEffect(() => {
    if (scrollRef.current && activeTab === "chat") {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight
    }
  }, [messages, activeTab])

  const fetchHistory = (query = "") => {
    setIsLoadingHistory(true)
    const url = query.trim()
      ? `http://127.0.0.1:8000/api/history?q=${encodeURIComponent(query.trim())}`
      : "http://127.0.0.1:8000/api/history"

    fetch(url)
      .then((res) => res.json())
      .then((data) => {
        if (data && data.sessions) {
          setHistorySessions(data.sessions)
        }
      })
      .catch((err) => console.error("Failed to load history:", err))
      .finally(() => setIsLoadingHistory(false))
  }

  useEffect(() => {
    if (activeTab === "history") {
      fetchHistory(historySearchQuery)
    }
  }, [activeTab])

  const handleSend = () => {
    if (!input.trim() || !lastStateRef.current) return

    setMessages((prev) => [
      ...prev,
      { id: Date.now().toString(), sender: "user", text: input },
      { id: (Date.now() + 1).toString(), sender: "ai", text: "*Thinking...*" }
    ])

    wsRef.current?.send(
      JSON.stringify({
        type: "user_query",
        query: input,
        state: lastStateRef.current
      })
    )
    setInput("")
  }

  const toggleGlobalTTS = () => {
    if (isSpeaking) {
      fetch("http://127.0.0.1:8000/api/tts/stop", { method: "POST" }).catch(() => { })
      setIsSpeaking(false)
    } else {
      const lastAiMsg = [...messages].reverse().find((m) => m.sender === "ai")
      if (lastAiMsg && lastAiMsg.text) {
        fetch("http://127.0.0.1:8000/api/tts/speak", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ text: lastAiMsg.text })
        }).catch(() => { })
        setIsSpeaking(true)
      }
    }
  }

  const handleClose = () => {
    wsRef.current?.send(JSON.stringify({ type: "close" }))
  }

  const handleMinimize = () => {
    wsRef.current?.send(JSON.stringify({ type: "minimize" }))
  }

  // Smooth window dragging
  const handleTitleMouseDown = (e: React.MouseEvent) => {
    if ((e.target as HTMLElement).closest("button") || (e.target as HTMLElement).closest("input")) {
      return
    }
    isDraggingRef.current = true
    lastDragPosRef.current = { x: e.screenX, y: e.screenY }

    const onMouseMove = (moveEv: MouseEvent) => {
      if (!isDraggingRef.current) return
      const dx = moveEv.screenX - lastDragPosRef.current.x
      const dy = moveEv.screenY - lastDragPosRef.current.y
      lastDragPosRef.current = { x: moveEv.screenX, y: moveEv.screenY }

      if (dx !== 0 || dy !== 0) {
        wsRef.current?.send(JSON.stringify({ type: "move_window", dx, dy }))
      }
    }

    const onMouseUp = () => {
      isDraggingRef.current = false
      window.removeEventListener("mousemove", onMouseMove)
      window.removeEventListener("mouseup", onMouseUp)
    }

    window.addEventListener("mousemove", onMouseMove)
    window.addEventListener("mouseup", onMouseUp)
  }

  const handleRestoreSession = (session: HistorySession) => {
    setActiveTab("chat")
    setWindowTitle(session.window_title || "Previous Session")
    setActiveTargetSnippet(session.selected_text || "")
    lastStateRef.current = {
      session_id: session.session_id,
      selected_text: session.selected_text,
      window_title: session.window_title,
      mode: session.mode,
      page_context: "",
      screenshot_b64: ""
    }
    setMessages([
      {
        id: (Date.now() + 1).toString(),
        sender: "ai",
        text: session.full_explanation
      }
    ])
  }

  const isAnalyzing = messages.some(
    (m) =>
      m.sender === "ai" &&
      (m.text === "*Understanding screen context...*" || m.text === "*Thinking...*")
  )

  if (messages.length === 0) {
    return <div className="fixed inset-0 pointer-events-none" />
  }

  return (
    <div className="w-full h-full p-2 flex flex-col font-sans select-none overflow-hidden relative">
      <div className="w-full h-full flex flex-col bg-[#16161a]/95 backdrop-blur-2xl rounded-2xl border border-white/[0.08] shadow-[0_20px_50px_rgba(0,0,0,0.6)] overflow-hidden pointer-events-auto relative">

        {/* Sleek Minimalist Window Titlebar (Draggable) */}
        <div
          onMouseDown={handleTitleMouseDown}
          className="h-10 px-3 flex items-center justify-between shrink-0 border-b border-white/[0.06] bg-[#1a1a1f]/80 cursor-grab active:cursor-grabbing"
        >
          {/* Minimalist Glance Brand & Active Window Indicator */}
          <div className="flex items-center gap-2 min-w-0">
            <div
              className={`w-5 h-5 rounded-md flex items-center justify-center transition-all duration-200 border ${isAnalyzing
                  ? "bg-indigo-500/20 border-indigo-500/40 text-indigo-300 shadow-[0_0_8px_rgba(99,102,241,0.25)]"
                  : "bg-white/[0.06] border-white/[0.1] text-zinc-400"
                }`}
            >
              <Sparkles className={`w-3 h-3 ${isAnalyzing ? "animate-pulse text-indigo-300" : "text-zinc-400"}`} />
            </div>
            <span className="text-[12px] font-medium text-zinc-300 truncate max-w-[210px]" title={windowTitle}>
              {windowTitle || "Glance"}
            </span>
          </div>

          {/* Standard Controls (Read Aloud, Settings, Minimize, Close) */}
          <div className="flex items-center gap-0.5">
            <button
              onClick={toggleGlobalTTS}
              className={`p-1.5 rounded-md text-zinc-400 hover:text-zinc-200 transition-colors ${isSpeaking ? "text-zinc-100 bg-white/[0.1]" : "hover:bg-white/[0.06]"
                }`}
              title={isSpeaking ? "Stop Voice Narration" : "Read Aloud"}
            >
              {isSpeaking ? <VolumeX className="w-3.5 h-3.5" /> : <Volume2 className="w-3.5 h-3.5 text-zinc-400" />}
            </button>

            <button
              onClick={() => wsRef.current?.send(JSON.stringify({ type: "open_settings" }))}
              className="p-1.5 rounded-md text-zinc-400 hover:text-zinc-200 hover:bg-white/[0.06] transition-colors"
              title="Settings"
            >
              <Settings className="w-3.5 h-3.5" />
            </button>

            <div className="w-[1px] h-3.5 bg-white/[0.1] mx-1" />

            {/* Standard Window Minimize & Close Buttons */}
            <button
              onClick={handleMinimize}
              className="p-1.5 rounded-md text-zinc-400 hover:text-zinc-100 hover:bg-white/[0.08] transition-colors"
              title="Minimize"
            >
              <Minus className="w-3.5 h-3.5" />
            </button>

            <button
              onClick={handleClose}
              className="p-1.5 rounded-md text-zinc-400 hover:text-red-400 hover:bg-red-500/[0.15] transition-colors"
              title="Close (Esc)"
            >
              <X className="w-3.5 h-3.5" />
            </button>
          </div>
        </div>

        {/* Minimal macOS Segmented Control */}
        <div className="px-3.5 py-2 flex items-center justify-between shrink-0 bg-[#141417]/60 border-b border-white/[0.05]">
          <div className="flex bg-[#222226] p-0.5 rounded-lg border border-white/[0.05]">
            <button
              onClick={() => setActiveTab("chat")}
              className={`text-[11px] font-medium px-3 py-1 rounded-md transition-all ${activeTab === "chat"
                  ? "bg-white/[0.12] text-zinc-100 shadow-sm"
                  : "text-zinc-400 hover:text-zinc-200"
                }`}
            >
              Answer
            </button>
            <button
              onClick={() => setActiveTab("context")}
              className={`text-[11px] font-medium px-3 py-1 rounded-md transition-all ${activeTab === "context"
                  ? "bg-white/[0.12] text-zinc-100 shadow-sm"
                  : "text-zinc-400 hover:text-zinc-200"
                }`}
            >
              Context
            </button>
            <button
              onClick={() => setActiveTab("history")}
              className={`text-[11px] font-medium px-3 py-1 rounded-md transition-all ${activeTab === "history"
                  ? "bg-white/[0.12] text-zinc-100 shadow-sm"
                  : "text-zinc-400 hover:text-zinc-200"
                }`}
            >
              History
            </button>
          </div>

          <div className="flex items-center gap-1.5 text-[10px] text-zinc-500 font-medium">
            <span className="w-1.5 h-1.5 rounded-full bg-emerald-400/80" />
            Ready
          </div>
        </div>

        {/* Scrollable Main Area */}
        <div className="flex-1 min-h-0 overflow-y-auto px-3.5 py-3 overflow-x-hidden" ref={scrollRef}>
          {activeTab === "chat" && (
            <div className="flex flex-col gap-2.5">
              {/* Waiting for Selection Prompt Banner */}
              {waitingForSelection && (
                <div className="bg-[#202024]/60 border border-dashed border-white/[0.12] rounded-xl p-4 flex flex-col items-center justify-center text-center gap-2 my-1">
                  <div className="w-8 h-8 rounded-full bg-white/[0.06] flex items-center justify-center">
                    <MousePointerClick className="w-4 h-4 text-zinc-300 animate-pulse" />
                  </div>
                  <div className="text-[12.5px] font-medium text-zinc-200">Select or highlight text</div>
                  <p className="text-[11px] text-zinc-400 max-w-[260px] leading-relaxed">
                    Highlight any paragraph, code snippet, or term on your screen. Glance will automatically analyze and explain it.
                  </p>
                </div>
              )}

              {/* Compact Target Snippet Pill */}
              {activeTargetSnippet && !activeTargetSnippet.startsWith("(No text highlighted") && (
                <div className="bg-[#202024]/70 border border-white/[0.06] px-3 py-2 rounded-lg flex items-center gap-2 shrink-0">
                  <span className="text-[9px] font-bold uppercase tracking-wider text-zinc-400 bg-white/[0.06] px-1.5 py-0.5 rounded shrink-0">
                    Target
                  </span>
                  <p className="text-[12px] text-zinc-300 font-mono truncate leading-normal">
                    {activeTargetSnippet}
                  </p>
                </div>
              )}

              {/* Explicit Separated Web Search Tool Call Badge */}
              {activeToolCall && (
                <div className="bg-[#202024]/90 border border-white/[0.08] px-3 py-2 rounded-xl flex items-center justify-between text-xs shadow-sm">
                  <div className="flex items-center gap-2 min-w-0">
                    <Globe className={`w-3.5 h-3.5 shrink-0 ${activeToolCall.status === "running" ? "text-amber-400 animate-spin" : "text-emerald-400"}`} />
                    <span className="text-zinc-300 font-medium shrink-0">
                      {activeToolCall.status === "running" ? "Searching web:" : "Web search:"}
                    </span>
                    <span className="text-zinc-400 font-mono text-[11px] truncate">
                      "{activeToolCall.query}"
                    </span>
                  </div>
                  <span className="text-[10px] text-zinc-400 shrink-0 ml-2 font-medium">
                    {activeToolCall.status === "running" ? "Searching..." : `✓ ${activeToolCall.results_count || 0} sources found`}
                  </span>
                </div>
              )}

              {messages.map((msg) => (
                <ChatBubble
                  key={msg.id}
                  sender={msg.sender}
                  text={msg.text}
                />
              ))}
            </div>
          )}

          {activeTab === "context" && (
            <div className="flex flex-col gap-3 text-zinc-300 text-[12px]">
              {lastStateRef.current ? (
                <>
                  <div className="bg-[#202024]/80 border border-white/[0.06] p-3 rounded-xl">
                    <span className="text-[10px] uppercase tracking-wider font-semibold text-zinc-400 block mb-1">Active Window</span>
                    <p className="font-medium text-zinc-100 text-[13px]">{lastStateRef.current.window_title || "Desktop"}</p>
                  </div>

                  {lastStateRef.current.selected_text && (
                    <div className="bg-[#202024]/80 border border-white/[0.06] p-3 rounded-xl">
                      <span className="text-[10px] uppercase tracking-wider font-semibold text-zinc-400 block mb-1">Target Snippet</span>
                      <pre className="whitespace-pre-wrap font-mono text-[11px] text-zinc-200 bg-black/30 p-2 rounded border border-white/[0.05]">
                        {lastStateRef.current.selected_text}
                      </pre>
                    </div>
                  )}

                  {lastStateRef.current.page_context && (
                    <div className="bg-[#202024]/80 border border-white/[0.06] p-3 rounded-xl">
                      <span className="text-[10px] uppercase tracking-wider font-semibold text-zinc-400 block mb-1">Screen Text (OCR)</span>
                      <div className="max-h-[140px] overflow-y-auto text-[11px] text-zinc-300 font-mono bg-black/30 p-2 rounded border border-white/[0.05] whitespace-pre-wrap">
                        {lastStateRef.current.page_context}
                      </div>
                    </div>
                  )}

                  {(lastStateRef.current.image || lastStateRef.current.screenshot_b64) && (
                    <div className="bg-[#202024]/80 border border-white/[0.06] p-3 rounded-xl">
                      <span className="text-[10px] uppercase tracking-wider font-semibold text-zinc-400 block mb-1.5">Screen Snapshot</span>
                      <div className="rounded-lg overflow-hidden border border-white/[0.06]">
                        <img
                          src={`data:image/jpeg;base64,${lastStateRef.current.image || lastStateRef.current.screenshot_b64}`}
                          alt="Captured Context"
                          className="w-full object-cover max-h-[180px]"
                        />
                      </div>
                    </div>
                  )}
                </>
              ) : (
                <div className="text-center py-12 text-zinc-500">
                  <p>No active screen context captured yet.</p>
                </div>
              )}
            </div>
          )}

          {activeTab === "history" && (
            <div className="flex flex-col gap-2">
              {/* Minimal Search Bar */}
              <div className="relative mb-1">
                <Search className="w-3.5 h-3.5 absolute left-3 top-1/2 -translate-y-1/2 text-zinc-500 pointer-events-none" />
                <input
                  type="text"
                  placeholder="Semantic search history..."
                  value={historySearchQuery}
                  onChange={(e) => setHistorySearchQuery(e.target.value)}
                  onKeyDown={(e) => e.key === "Enter" && fetchHistory(historySearchQuery)}
                  className="w-full bg-[#202024] border border-white/[0.08] focus:border-zinc-500 text-zinc-200 text-[12px] rounded-lg pl-8 pr-14 py-1.5 placeholder:text-zinc-500 focus:outline-none transition-colors"
                />
                <div className="absolute right-2 top-1/2 -translate-y-1/2 flex items-center gap-1">
                  {historySearchQuery && (
                    <button
                      onClick={() => {
                        setHistorySearchQuery("")
                        fetchHistory("")
                      }}
                      className="text-zinc-500 hover:text-zinc-300 text-xs px-1"
                      title="Clear"
                    >
                      ✕
                    </button>
                  )}
                  <button
                    onClick={() => fetchHistory(historySearchQuery)}
                    className="text-[10px] text-zinc-300 hover:text-white bg-white/[0.06] px-1.5 py-0.5 rounded border border-white/[0.08]"
                  >
                    Find
                  </button>
                </div>
              </div>

              {isLoadingHistory ? (
                <div className="text-center py-8 text-zinc-500 text-xs">Searching history...</div>
              ) : historySessions.length === 0 ? (
                <div className="text-center py-8 text-zinc-500 text-xs">
                  {historySearchQuery ? "No matching sessions found." : "No previous sessions saved yet."}
                </div>
              ) : (
                historySessions.map((session, idx) => (
                  <div
                    key={session.id || idx}
                    onClick={() => handleRestoreSession(session)}
                    className="bg-[#202024]/80 hover:bg-[#27272c] cursor-pointer border border-white/[0.06] hover:border-white/[0.12] p-2.5 rounded-xl transition-all group"
                  >
                    <div className="flex items-center justify-between mb-1">
                      <span className="text-[12px] font-medium text-zinc-200 group-hover:text-white transition-colors truncate max-w-[240px]">
                        {session.window_title || "Analysis"}
                      </span>
                      <span className="text-[10px] text-zinc-500 font-mono">
                        {session.created_at ? new Date(session.created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) : ""}
                      </span>
                    </div>
                    <p className="text-[11px] text-zinc-400 line-clamp-2 font-mono bg-black/20 p-1.5 rounded border border-white/[0.04] mb-1">
                      {session.selected_text}
                    </p>
                    <div className="flex items-center justify-between text-[10px] text-zinc-500">
                      <span className="capitalize">{session.classification || "General"}</span>
                      <span className="flex items-center gap-1 text-zinc-400 group-hover:text-zinc-200">
                        Restore <ExternalLink className="w-2.5 h-2.5" />
                      </span>
                    </div>
                  </div>
                ))
              )}
            </div>
          )}
        </div>

        {/* Footer Input */}
        <div className="p-3 border-t border-white/[0.06] bg-[#141417]/95 shrink-0">
          <div className="relative flex items-center">
            <input
              type="text"
              placeholder={activeTab === "chat" ? "Ask a follow-up question..." : "Switch to Answer tab to ask"}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && handleSend()}
              className="w-full bg-[#202024] border border-white/[0.08] focus:border-zinc-500 text-zinc-200 text-[12.5px] rounded-xl py-2 pl-3 pr-9 placeholder:text-zinc-500 focus:outline-none transition-colors"
              disabled={activeTab !== "chat"}
            />
            <button
              onClick={handleSend}
              disabled={activeTab !== "chat" || !input.trim()}
              className={`absolute right-1.5 p-1.5 rounded-lg transition-all ${activeTab === "chat" && input.trim()
                  ? "bg-zinc-200 text-zinc-900 shadow hover:bg-white"
                  : "bg-transparent text-zinc-600 cursor-not-allowed"
                }`}
            >
              <ArrowUp className="w-3.5 h-3.5" />
            </button>
          </div>

          <div className="flex items-center justify-between mt-1.5 px-0.5 text-[10px] text-zinc-500">
            <span>Drag titlebar to move · Drag corner to resize</span>
            <span>Enter ↵ to send</span>
          </div>
        </div>

        {/* Bottom-Right Corner Resize Grip Handle */}
        <div
          onMouseDown={handleResizeMouseDown}
          className="absolute bottom-0 right-0 w-4 h-4 cursor-se-resize flex items-center justify-center group z-50 select-none opacity-40 hover:opacity-100 transition-opacity"
          title="Drag to resize window"
        >
          <svg width="8" height="8" viewBox="0 0 8 8" className="text-zinc-400 group-hover:text-zinc-200">
            <line x1="8" y1="2" x2="2" y2="8" stroke="currentColor" strokeWidth="1.2" />
            <line x1="8" y1="5" x2="5" y2="8" stroke="currentColor" strokeWidth="1.2" />
          </svg>
        </div>

      </div>
    </div>
  )
}
