import { useState } from 'react'
import { FileText, Globe, ExternalLink, X, Eye } from 'lucide-react'
import { fileUrl, isSafeUrl } from '../lib/api'

function cleanFilename(name) {
  if (!name) return 'Course Document'
  return String(name).replace(/^[a-f0-9]{16}_/i, '').replace(/_/g, ' ')
}

export default function CitationChips({ citations, onPreviewPdf }) {
  const [selected, setSelected] = useState(null)

  if (!Array.isArray(citations) || citations.length === 0) return null

  return (
    <div className="mt-3.5">
      <div className="flex flex-wrap gap-1.5">
        {citations.map((cite, idx) => {
          const isWeb = cite.source_type === 'web'
          const rawHref = isWeb
            ? cite.url
            : cite.document_id
              ? `${fileUrl(cite.document_id)}${cite.page ? `#page=${cite.page}` : ''}`
              : ''
          const href = isSafeUrl(rawHref) ? rawHref : ''

          const isActive = selected === idx

          return (
            <button
              key={idx}
              type="button"
              onClick={() => setSelected(isActive ? null : idx)}
              className={`btn-press group inline-flex items-center gap-1.5 max-w-full px-2.5 py-1.5 rounded-lg border text-[12px] transition-colors ${
                isActive
                  ? 'border-teal-600/50 bg-teal-50/70 dark:bg-teal-950/40 text-teal-900 dark:text-teal-200'
                  : 'border-stone-200 dark:border-stone-700 bg-white dark:bg-stone-900 text-stone-700 dark:text-stone-200 hover:border-stone-300 dark:hover:border-stone-600 hover:bg-stone-50 dark:hover:bg-stone-800'
              }`}
            >
              <span className="inline-flex items-center justify-center w-4 h-4 rounded bg-stone-100 dark:bg-stone-800 text-stone-600 dark:text-stone-300 text-[10px] font-semibold tabular-nums shrink-0">
                {idx + 1}
              </span>
              {isWeb ? (
                <Globe className="w-3 h-3 text-amber-600 shrink-0" />
              ) : (
                <FileText className="w-3 h-3 text-teal-700 dark:text-teal-400 shrink-0" />
              )}
              <span className="truncate max-w-[190px] font-medium">
                {isWeb ? cite.source || 'Web Source' : cleanFilename(cite.source)}
              </span>
              <span className="text-[11px] text-stone-400 shrink-0 tabular-nums">
                {isWeb ? 'Web' : cite.page ? `p.${cite.page}` : ''}
              </span>
              {!isWeb && cite.document_id && onPreviewPdf ? (
                <span
                  role="button"
                  tabIndex={0}
                  onClick={(e) => {
                    e.stopPropagation()
                    onPreviewPdf(cite)
                  }}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter' || e.key === ' ') {
                      e.stopPropagation()
                      e.preventDefault()
                      onPreviewPdf(cite)
                    }
                  }}
                  className="ml-0.5 text-stone-400 hover:text-teal-700 dark:hover:text-teal-400"
                  title="Preview PDF side-by-side"
                >
                  <Eye className="w-3.5 h-3.5" />
                </span>
              ) : href ? (
                <a
                  href={href}
                  target="_blank"
                  rel="noopener noreferrer"
                  onClick={(e) => e.stopPropagation()}
                  className="ml-0.5 text-stone-400 hover:text-stone-700 dark:hover:text-stone-200"
                  title="Open source"
                >
                  <ExternalLink className="w-3 h-3" />
                </a>
              ) : null}
            </button>
          )
        })}
      </div>

      {selected !== null && citations[selected] && (
        <div className="mt-2 animate-surface-in rounded-xl border border-stone-200 dark:border-stone-700 bg-stone-50/80 dark:bg-stone-900 p-3 text-[12.5px] text-stone-700 dark:text-stone-200">
          <div className="flex items-start justify-between gap-3 mb-1.5">
            <div className="font-medium text-stone-900 dark:text-stone-100 truncate">
              [{selected + 1}] {citations[selected].source}
              {citations[selected].page && citations[selected].source_type !== 'web'
                ? ` · Page ${citations[selected].page}`
                : ''}
            </div>
            <div className="flex items-center gap-2 shrink-0">
              {citations[selected].source_type !== 'web' &&
                citations[selected].document_id &&
                onPreviewPdf && (
                  <button
                    type="button"
                    onClick={() => onPreviewPdf(citations[selected])}
                    className="btn-press inline-flex items-center gap-1 text-[11.5px] font-medium text-teal-700 dark:text-teal-400 hover:underline"
                  >
                    <Eye className="w-3 h-3" />
                    Preview PDF
                  </button>
                )}
              <button
                type="button"
                onClick={() => setSelected(null)}
                className="btn-press p-0.5 text-stone-400 hover:text-stone-700 dark:hover:text-stone-200"
                aria-label="Close excerpt"
              >
                <X className="w-3.5 h-3.5" />
              </button>
            </div>
          </div>
          <p className="text-stone-600 dark:text-stone-300 leading-relaxed whitespace-pre-wrap">
            {citations[selected].excerpt || 'No excerpt available.'}
          </p>
        </div>
      )}
    </div>
  )
}
