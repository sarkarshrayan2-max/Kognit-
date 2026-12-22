import { useState } from 'react'
import { Check, Copy } from 'lucide-react'
import RoutingBadge from './RoutingBadge'
import MathMarkdown from './MathMarkdown'
import CitationChips from './CitationChips'
import VerificationBadge from './VerificationBadge'

export default function ChatMessage({ message, onPreviewPdf }) {
  const [copied, setCopied] = useState(false)

  if (message.role === 'user') {
    return (
      <div className="flex justify-end mb-6 animate-surface-in">
        <div className="max-w-[78%] rounded-2xl rounded-br-md bg-stone-900 dark:bg-teal-700 text-stone-50 px-4 py-2.5 text-[14.5px] leading-relaxed shadow-sm whitespace-pre-wrap">
          {message.content}
        </div>
      </div>
    )
  }

  const meta = message.metadata || {}
  const decision = meta.crag_decision || meta.response_type
  const isStreaming = Boolean(message.streaming)

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(message.content || '')
      setCopied(true)
      setTimeout(() => setCopied(false), 1600)
    } catch {
      // Clipboard unavailable
    }
  }

  return (
    <div className="group flex items-start gap-3 mb-7 animate-surface-in">
      <div className="w-7 h-7 rounded-lg bg-teal-700 text-white flex items-center justify-center text-[12px] font-semibold shrink-0 mt-0.5 select-none">
        K
      </div>
      <div className="min-w-0 flex-1">
        <RoutingBadge decision={decision} standaloneQuery={meta.standalone_query} />

        {message.content ? (
          <MathMarkdown content={message.content} streaming={isStreaming} />
        ) : (
          <div className="flex items-center gap-1.5 py-2 text-[13px] text-stone-400">
            <span className="w-1.5 h-1.5 rounded-full bg-teal-600 animate-bounce [animation-delay:-0.2s]" />
            <span className="w-1.5 h-1.5 rounded-full bg-teal-600 animate-bounce [animation-delay:-0.1s]" />
            <span className="w-1.5 h-1.5 rounded-full bg-teal-600 animate-bounce" />
          </div>
        )}

        <CitationChips citations={meta.citations} onPreviewPdf={onPreviewPdf} />
        <VerificationBadge verification={meta.verification} grounding={meta.grounding} />

        {!isStreaming && message.content && (
          <div className="mt-2 opacity-0 group-hover:opacity-100 transition-opacity duration-150">
            <button
              type="button"
              onClick={handleCopy}
              className="btn-press inline-flex items-center gap-1 text-[11.5px] text-stone-400 hover:text-stone-700 py-0.5 px-1 rounded"
            >
              {copied ? <Check className="w-3 h-3 text-emerald-600" /> : <Copy className="w-3 h-3" />}
              <span>{copied ? 'Copied' : 'Copy answer'}</span>
            </button>
          </div>
        )}
      </div>
    </div>
  )
}
