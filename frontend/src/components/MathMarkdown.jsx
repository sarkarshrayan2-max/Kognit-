import { createContext, useContext } from 'react'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import remarkMath from 'remark-math'
import rehypeKatex from 'rehype-katex'
import MermaidDiagram from './MermaidDiagram'

const StreamingContext = createContext(false)

function MarkdownCode({ className, children, ...props }) {
  const streaming = useContext(StreamingContext)
  const match = /language-(\w+)/.exec(className || '')
  const raw = String(children).replace(/\n$/, '')
  if (match && match[1].toLowerCase() === 'mermaid') {
    return <MermaidDiagram code={raw} streaming={streaming} />
  }
  return (
    <code className={className} {...props}>
      {children}
    </code>
  )
}

const MARKDOWN_COMPONENTS = { code: MarkdownCode }

function normalizeMath(text) {
  if (!text) return ''
  return String(text)
    .replace(/\\\[([\s\S]*?)\\\]/g, (_, expr) => `\n$$\n${expr.trim()}\n$$\n`)
    .replace(/\\\(([\s\S]*?)\\\)/g, (_, expr) => `$${expr.trim()}$`)
}

export default function MathMarkdown({ content, streaming = false }) {
  const normalized = normalizeMath(content)

  return (
    <div className="prose-kognit">
      <StreamingContext.Provider value={streaming}>
        <ReactMarkdown
          remarkPlugins={[remarkGfm, remarkMath]}
          rehypePlugins={[rehypeKatex]}
          components={MARKDOWN_COMPONENTS}
        >
          {normalized}
        </ReactMarkdown>
      </StreamingContext.Provider>
      {streaming && <span className="streaming-caret" aria-hidden="true" />}
    </div>
  )
}
