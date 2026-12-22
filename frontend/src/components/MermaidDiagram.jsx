import { useEffect, useId, useState } from 'react'
import mermaid from 'mermaid'

export default function MermaidDiagram({ code, streaming = false }) {
  const reactId = useId()
  const safeId = `kognit_mmd_${reactId.replace(/[^a-zA-Z0-9_-]/g, '')}`
  const [svg, setSvg] = useState('')
  const [error, setError] = useState(false)

  useEffect(() => {
    if (streaming || !code?.trim()) return
    let cancelled = false

    const isDark = document.documentElement.classList.contains('dark')
    mermaid.initialize({
      startOnLoad: false,
      theme: isDark ? 'dark' : 'neutral',
      securityLevel: 'strict',
      suppressErrorRendering: true,
      fontFamily: 'Inter, -apple-system, BlinkMacSystemFont, sans-serif',
    })

    mermaid
      .render(safeId, code.trim())
      .then(({ svg: renderedSvg }) => {
        if (!cancelled) {
          setSvg(renderedSvg)
          setError(false)
        }
      })
      .catch(() => {
        if (!cancelled) {
          setError(true)
          setSvg('')
        }
      })

    return () => {
      cancelled = true
    }
  }, [code, safeId, streaming])

  if (streaming || error || !svg) {
    return (
      <pre className="rounded-xl bg-stone-900 text-stone-100 p-3.5 overflow-x-auto text-[12.5px] font-mono">
        <code>{code}</code>
      </pre>
    )
  }

  return (
    <div
      className="my-3 rounded-xl border border-[var(--border)] bg-[var(--surface)] p-4 overflow-x-auto flex justify-center animate-surface-in"
      dangerouslySetInnerHTML={{ __html: svg }}
    />
  )
}
