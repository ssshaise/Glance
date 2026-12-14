import { Copy, Volume2, Square, Check, Brain, ChevronDown, ChevronRight, Loader2, FileText } from "lucide-react"
import { useState } from "react"
import ReactMarkdown from "react-markdown"
import remarkMath from "remark-math"
import remarkGfm from "remark-gfm"
import rehypeKatex from "rehype-katex"
import "katex/dist/katex.min.css"
import { useGlanceStore, ThinkingState } from "../store/useGlanceStore"
import { playVoice, stopVoice } from "../lib/voicePlayer"

interface ChatBubbleProps {
  id?: string
  sender: "user" | "ai"
  text: string
  mode?: string
  thinking?: ThinkingState
  isGenerating?: boolean
  imageB64?: string
  attachmentName?: string
}

export function ChatBubble({ id = "ai_msg", sender, text, thinking, isGenerating, imageB64, attachmentName }: ChatBubbleProps) {
  const [copied, setCopied] = useState(false)
  const [showThinking, setShowThinking] = useState(false)
  const speakingMessageId = useGlanceStore((s) => s.speakingMessageId)
  const loadingVoiceMessageId = useGlanceStore((s) => s.loadingVoiceMessageId)

  const speaking = speakingMessageId === id
  const loadingVoice = loadingVoiceMessageId === id

  // Strip any legacy beacon tags if present
  const cleanText = text.replace(/\[POINT:\s*[\d\.]+%?,\s*[\d\.]+%?(?::\s*[^\]]+)?\]/gi, "").trim()

  const handleCopy = () => {
    navigator.clipboard.writeText(cleanText)
    setCopied(true)
    setTimeout(() => setCopied(false), 2000)
  }

  const handleSpeak = () => {
    if (speaking || loadingVoice) {
      stopVoice()
    } else {
      void playVoice(id, cleanText)
    }
  }

  if (sender === "user") {
    return (
      <div className="flex justify-end my-1">
        <div className="bg-zinc-900 text-zinc-50 dark:bg-white/[0.08] dark:text-zinc-100 border border-black/[0.08] dark:border-white/[0.08] rounded-xl rounded-tr-sm px-3.5 py-2 text-[12.5px] max-w-[85%] break-words select-text shadow-xs space-y-2">
          {imageB64 && (
            <img
              src={`data:image/jpeg;base64,${imageB64}`}
              alt={attachmentName || "Attached image"}
              className="max-h-44 rounded-lg border border-white/15 object-contain bg-black/20"
            />
          )}
          {attachmentName && !imageB64 && (
            <div className="inline-flex items-center gap-1.5 px-2 py-0.5 rounded-md bg-white/10 text-[11px] font-medium">
              <FileText className="w-3 h-3 shrink-0" />
              <span className="truncate max-w-[200px]">{attachmentName}</span>
            </div>
          )}
          {attachmentName && imageB64 && (
            <div className="flex items-center gap-1 text-[10.5px] opacity-80">
              <FileText className="w-3 h-3 shrink-0" />
              <span className="truncate max-w-[200px]">{attachmentName}</span>
            </div>
          )}
          {text && <div>{text}</div>}
        </div>
      </div>
    )
  }

  const durationLabel = thinking?.durationMs
    ? `${(thinking.durationMs / 1000).toFixed(1)}s`
    : undefined
  const isWaitingForFirstToken = Boolean(isGenerating && !cleanText)

  return (
    <div className="flex flex-col gap-2 my-1 max-w-full min-w-0">
      {/* Restrained Expandable Thinking & Planning Disclosure */}
      {thinking && (
        <div className="bg-white/80 dark:bg-[#18181b]/90 border border-black/[0.07] dark:border-white/[0.07] rounded-xl overflow-hidden">
          <button
            type="button"
            onClick={() => setShowThinking((v) => !v)}
            className="w-full flex items-center justify-between px-3 py-2 text-left text-[11.5px] text-zinc-600 hover:text-zinc-900 dark:text-zinc-400 dark:hover:text-zinc-200 hover:bg-black/[0.025] dark:hover:bg-white/[0.025] transition-colors cursor-pointer"
          >
            <div className="flex items-center gap-2 min-w-0">
              {isWaitingForFirstToken ? (
                <Loader2 className="w-3.5 h-3.5 text-zinc-600 dark:text-zinc-300 animate-spin shrink-0" />
              ) : (
                <Brain className="w-3.5 h-3.5 text-zinc-500 dark:text-zinc-400 shrink-0" />
              )}
              <span className={`font-medium truncate ${isWaitingForFirstToken ? "text-zinc-900 dark:text-zinc-200" : "text-zinc-700 dark:text-zinc-300"}`}>
                {isWaitingForFirstToken
                  ? thinking.status
                  : durationLabel
                    ? `Thought for ${durationLabel}`
                    : "Agent Thinking"}
              </span>
              {thinking.classification && (
                <span className="text-[9.5px] uppercase tracking-wider font-medium text-zinc-600 dark:text-zinc-400 bg-black/[0.04] dark:bg-white/[0.05] border border-black/[0.07] dark:border-white/[0.07] px-1.5 py-0.5 rounded">
                  {thinking.classification}
                </span>
              )}
            </div>
            <div className="flex items-center gap-1 text-[10.5px] text-zinc-400 dark:text-zinc-500 shrink-0 ml-2">
              <span>{showThinking ? "Hide" : "Details"}</span>
              {showThinking ? <ChevronDown className="w-3.5 h-3.5" /> : <ChevronRight className="w-3.5 h-3.5" />}
            </div>
          </button>

          {showThinking && (
            <div className="px-3 pb-2.5 pt-2 border-t border-black/[0.06] dark:border-white/[0.06] space-y-2 text-[11px] text-zinc-600 dark:text-zinc-400 bg-black/[0.02] dark:bg-black/25 select-text">
              {thinking.steps.length > 0 && (
                <div className="space-y-1">
                  <div className="text-[10px] font-medium uppercase tracking-wider text-zinc-400 dark:text-zinc-500">Trace</div>
                  <ul className="space-y-1">
                    {thinking.steps.map((step, i) => (
                      <li key={i} className="flex items-center gap-2 text-zinc-700 dark:text-zinc-300">
                        <span className="w-1 h-1 rounded-full bg-zinc-400 shrink-0" />
                        <span>{step}</span>
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              {thinking.plan && (
                <div className="space-y-1">
                  <div className="text-[10px] font-medium uppercase tracking-wider text-zinc-400 dark:text-zinc-500">Plan</div>
                  <p className="text-zinc-700 dark:text-zinc-300 leading-relaxed whitespace-pre-wrap">{thinking.plan}</p>
                </div>
              )}

              {thinking.searchQueries && thinking.searchQueries.length > 0 && (
                <div className="space-y-1">
                  <div className="text-[10px] font-medium uppercase tracking-wider text-zinc-400 dark:text-zinc-500">Search Queries</div>
                  <div className="flex flex-wrap gap-1">
                    {thinking.searchQueries.map((q, i) => (
                      <span key={i} className="px-2 py-0.5 rounded bg-black/[0.04] dark:bg-white/[0.04] border border-black/[0.07] dark:border-white/[0.07] text-zinc-700 dark:text-zinc-300 text-[10.5px]">
                        {q}
                      </span>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )}
        </div>
      )}

      {cleanText ? (
        <>
          <div className="bg-white/95 dark:bg-[#19191d]/95 border border-black/[0.08] dark:border-white/[0.07] rounded-xl p-3.5 text-[13px] leading-relaxed text-zinc-800 dark:text-zinc-200 shadow-xs dark:shadow-[inset_0_1px_0_rgba(255,255,255,0.03)] min-w-0 max-w-full select-text">
            <div className="prose prose-zinc dark:prose-invert prose-sm max-w-none break-words min-w-0
              prose-p:mb-2 prose-p:last:mb-0 prose-p:leading-relaxed
              prose-headings:text-zinc-900 dark:prose-headings:text-zinc-100 prose-headings:font-semibold prose-headings:mb-1.5 prose-headings:mt-3 prose-headings:first:mt-0
              prose-h3:text-[13.5px] prose-h4:text-[12.5px]
              prose-strong:text-zinc-900 dark:prose-strong:text-zinc-100 prose-strong:font-semibold
              prose-ul:my-2 prose-ul:pl-4 prose-li:my-1">
              <ReactMarkdown
                remarkPlugins={[remarkMath, remarkGfm]}
                rehypePlugins={[rehypeKatex]}
                components={{
                  pre: ({ children }) => (
                    <div className="relative my-2.5 rounded-lg bg-zinc-100 dark:bg-[#111114] border border-black/[0.08] dark:border-white/[0.08] max-w-full overflow-hidden">
                      <pre className="overflow-x-auto p-3 font-mono text-[11.5px] text-zinc-800 dark:text-zinc-200 leading-relaxed">
                        {children}
                      </pre>
                    </div>
                  ),
                  code: ({ className, children, ...props }: any) => {
                    const isInline = !className && typeof children === "string" && !children.includes("\n")
                    if (isInline) {
                      return (
                        <code className="bg-black/[0.05] dark:bg-white/[0.07] text-zinc-800 dark:text-zinc-200 px-1.5 py-0.5 rounded text-[12px] font-mono border border-black/[0.07] dark:border-white/[0.06] break-words" {...props}>
                          {children}
                        </code>
                      )
                    }
                    return <code className="font-mono text-[11.5px]" {...props}>{children}</code>
                  },
                  table: ({ children }) => (
                    <div className="my-2.5 max-w-full overflow-x-auto rounded-lg border border-black/[0.08] dark:border-white/[0.08]">
                      <table className="w-full text-left text-[12px] border-collapse bg-black/[0.02] dark:bg-black/25 min-w-[320px]">
                        {children}
                      </table>
                    </div>
                  ),
                  th: ({ children }) => (
                    <th className="border-b border-black/[0.08] dark:border-white/[0.1] bg-black/[0.04] dark:bg-white/[0.04] px-3 py-2 font-semibold text-zinc-800 dark:text-zinc-200 text-[11.5px]">
                      {children}
                    </th>
                  ),
                  td: ({ children }) => (
                    <td className="border-b border-black/[0.05] dark:border-white/[0.05] px-3 py-2 text-zinc-700 dark:text-zinc-300 text-[11.5px] leading-normal">
                      {children}
                    </td>
                  )
                }}
              >
                {cleanText}
              </ReactMarkdown>
            </div>
          </div>

          {/* Action Pills */}
          <div className="flex items-center gap-1.5 flex-wrap px-0.5">
            <button
              onClick={handleCopy}
              className="text-[11px] font-medium text-zinc-500 hover:text-zinc-900 dark:text-zinc-400 dark:hover:text-zinc-200 bg-black/[0.04] hover:bg-black/[0.08] dark:bg-white/[0.04] dark:hover:bg-white/[0.08] border border-black/[0.07] dark:border-white/[0.06] px-2.5 py-1 rounded-md flex items-center gap-1 transition-colors cursor-pointer"
              title="Copy explanation"
            >
              {copied ? <Check className="w-3 h-3 text-emerald-600 dark:text-emerald-400" /> : <Copy className="w-3 h-3" />}
              <span>{copied ? "Copied" : "Copy"}</span>
            </button>

            <button
              onClick={handleSpeak}
              className="text-[11px] font-medium text-zinc-500 hover:text-zinc-900 dark:text-zinc-400 dark:hover:text-zinc-200 bg-black/[0.04] hover:bg-black/[0.08] dark:bg-white/[0.04] dark:hover:bg-white/[0.08] border border-black/[0.07] dark:border-white/[0.06] px-2.5 py-1 rounded-md flex items-center gap-1 transition-colors cursor-pointer"
              title={loadingVoice ? "Cancel synthesis" : speaking ? "Stop narration" : "Read aloud"}
            >
              {loadingVoice ? (
                <Loader2 className="w-3 h-3 animate-spin" />
              ) : speaking ? (
                <Square className="w-3 h-3" />
              ) : (
                <Volume2 className="w-3 h-3" />
              )}
              <span>{loadingVoice ? "Preparing" : speaking ? "Stop" : "Read"}</span>
            </button>
          </div>
        </>
      ) : null}
    </div>
  )
}
