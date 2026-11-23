import { Copy, Volume2, Square, Check } from "lucide-react"
import { useState } from "react"
import ReactMarkdown from "react-markdown"
import remarkMath from "remark-math"
import remarkGfm from "remark-gfm"
import rehypeKatex from "rehype-katex"
import "katex/dist/katex.min.css"

interface ChatBubbleProps {
  sender: "user" | "ai"
  text: string
  mode?: string
}

export function ChatBubble({ sender, text }: ChatBubbleProps) {
  const [copied, setCopied] = useState(false)
  const [speaking, setSpeaking] = useState(false)

  // Strip any legacy beacon tags if present
  const cleanText = text.replace(/\[POINT:\s*[\d\.]+%?,\s*[\d\.]+%?(?::\s*[^\]]+)?\]/gi, "").trim()

  const handleCopy = () => {
    navigator.clipboard.writeText(cleanText)
    setCopied(true)
    setTimeout(() => setCopied(false), 2000)
  }

  const handleSpeak = () => {
    if (speaking) {
      fetch("http://127.0.0.1:8000/api/tts/stop", { method: "POST" }).catch(() => {})
      setSpeaking(false)
    } else {
      fetch("http://127.0.0.1:8000/api/tts/speak", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text: cleanText })
      }).catch(() => {})
      setSpeaking(true)
    }
  }

  if (sender === "user") {
    return (
      <div className="flex justify-end my-1">
        <div className="bg-[#2d2d32] border border-white/[0.08] rounded-xl rounded-tr-sm px-3.5 py-2 text-[13px] text-zinc-100 max-w-[85%] break-words shadow-sm">
          {text}
        </div>
      </div>
    )
  }

  // AI Response - Structured Output Card with GFM Tables & KaTeX Math
  return (
    <div className="flex flex-col gap-2 my-1 max-w-full min-w-0">
      <div className="bg-[#202024]/90 border border-white/[0.07] rounded-xl p-3.5 text-[13px] leading-relaxed text-zinc-200 shadow-sm min-w-0 max-w-full">
        <div className="prose prose-invert prose-sm max-w-none break-words min-w-0
          prose-p:mb-2 prose-p:last:mb-0 prose-p:leading-relaxed
          prose-headings:text-zinc-100 prose-headings:font-semibold prose-headings:mb-1.5 prose-headings:mt-3 prose-headings:first:mt-0
          prose-h3:text-[13.5px] prose-h4:text-[12.5px]
          prose-strong:text-zinc-100 prose-strong:font-semibold
          prose-ul:my-2 prose-ul:pl-4 prose-li:my-1">
          <ReactMarkdown
            remarkPlugins={[remarkMath, remarkGfm]}
            rehypePlugins={[rehypeKatex]}
            components={{
              pre: ({ children }) => (
                <div className="relative my-2.5 rounded-lg bg-[#141418] border border-white/[0.08] max-w-full overflow-hidden">
                  <pre className="overflow-x-auto p-3 font-mono text-[11.5px] text-zinc-200 leading-relaxed scrollbar-thin">
                    {children}
                  </pre>
                </div>
              ),
              code: ({ className, children, ...props }: any) => {
                const isInline = !className && typeof children === "string" && !children.includes("\n")
                if (isInline) {
                  return (
                    <code className="bg-white/[0.08] text-zinc-200 px-1.5 py-0.5 rounded text-[12px] font-mono border border-white/[0.06] break-words" {...props}>
                      {children}
                    </code>
                  )
                }
                return <code className="font-mono text-[11.5px]" {...props}>{children}</code>
              },
              table: ({ children }) => (
                <div className="my-2.5 max-w-full overflow-x-auto rounded-lg border border-white/[0.08] shadow-sm">
                  <table className="w-full text-left text-[12px] border-collapse bg-black/25 min-w-[320px]">
                    {children}
                  </table>
                </div>
              ),
              th: ({ children }) => (
                <th className="border-b border-white/[0.1] bg-white/[0.05] px-3 py-2 font-semibold text-zinc-200 text-[11.5px]">
                  {children}
                </th>
              ),
              td: ({ children }) => (
                <td className="border-b border-white/[0.05] px-3 py-2 text-zinc-300 text-[11.5px] leading-normal">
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
          className="text-[11px] font-medium text-zinc-400 hover:text-zinc-200 bg-white/[0.04] hover:bg-white/[0.08] border border-white/[0.06] px-2.5 py-1 rounded-md flex items-center gap-1 transition-colors"
          title="Copy explanation"
        >
          {copied ? <Check className="w-3 h-3 text-emerald-400" /> : <Copy className="w-3 h-3" />}
          <span>{copied ? "Copied" : "Copy"}</span>
        </button>

        <button
          onClick={handleSpeak}
          className="text-[11px] font-medium text-zinc-400 hover:text-zinc-200 bg-white/[0.04] hover:bg-white/[0.08] border border-white/[0.06] px-2.5 py-1 rounded-md flex items-center gap-1 transition-colors"
          title={speaking ? "Stop narration" : "Read aloud"}
        >
          {speaking ? <Square className="w-3 h-3" /> : <Volume2 className="w-3 h-3" />}
          <span>{speaking ? "Stop" : "Read"}</span>
        </button>
      </div>
    </div>
  )
}
