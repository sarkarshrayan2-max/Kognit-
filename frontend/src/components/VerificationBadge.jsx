import { useState } from 'react'
import { CheckCircle2, AlertCircle, ChevronDown, ChevronUp } from 'lucide-react'

export default function VerificationBadge({ verification, grounding }) {
  const [expanded, setExpanded] = useState(false)

  const hasGrounding = grounding && Number(grounding.total_sentences) > 0
  const pct = hasGrounding ? Math.round(Number(grounding.support_ratio || 0) * 100) : null

  if (!verification || verification.status !== 'verified') {
    if (!hasGrounding) return null
    return (
      <div className="mt-3">
        <span className="inline-flex items-center gap-1.5 px-2.5 py-1 text-[11.5px] font-medium rounded-full border border-stone-200 bg-stone-50 text-stone-600 tabular-nums">
          {pct}% grounded
        </span>
      </div>
    )
  }

  const issues = [
    ...(verification.unsupported_claims || []),
    ...(verification.missing_parts || []),
    ...(verification.has_contradiction ? ['Retrieved sources contain conflicting statements.'] : []),
  ]

  const isVerified =
    Boolean(verification.supported) &&
    !verification.has_contradiction &&
    (verification.missing_parts || []).length === 0

  const badgeCls = isVerified
    ? 'bg-emerald-50/80 border-emerald-200 text-emerald-800'
    : 'bg-amber-50/90 border-amber-200 text-amber-900'

  const Icon = isVerified ? CheckCircle2 : AlertCircle

  return (
    <div className="mt-3 animate-surface-in">
      <div className="flex flex-wrap items-center gap-2">
        <button
          type="button"
          onClick={() => issues.length > 0 && setExpanded((v) => !v)}
          className={`btn-press inline-flex items-center gap-1.5 px-2.5 py-1 text-[11.5px] font-medium rounded-full border tabular-nums ${badgeCls} ${
            issues.length > 0 ? 'cursor-pointer hover:brightness-[0.98]' : 'cursor-default'
          }`}
        >
          <Icon className="w-3.5 h-3.5 shrink-0" />
          <span>{isVerified ? 'Verified' : 'Needs Review'}</span>
          {pct !== null && (
            <>
              <span className="opacity-40">·</span>
              <span>{pct}% grounded</span>
            </>
          )}
          {verification.confidence && (
            <>
              <span className="opacity-40">·</span>
              <span className="capitalize">{verification.confidence} confidence</span>
            </>
          )}
          {issues.length > 0 &&
            (expanded ? (
              <ChevronUp className="w-3.5 h-3.5 ml-0.5 opacity-70" />
            ) : (
              <ChevronDown className="w-3.5 h-3.5 ml-0.5 opacity-70" />
            ))}
        </button>
      </div>

      {!isVerified && issues.length > 0 && (
        <div
          className={`mt-2 rounded-lg border border-amber-200/80 bg-amber-50/50 px-3 py-2 text-[12px] text-amber-900/90 ${
            expanded ? 'space-y-1.5' : ''
          }`}
        >
          {(expanded ? issues : issues.slice(0, 1)).map((issue, idx) => (
            <p key={idx} className="leading-relaxed">
              {issue}
            </p>
          ))}
        </div>
      )}
    </div>
  )
}
