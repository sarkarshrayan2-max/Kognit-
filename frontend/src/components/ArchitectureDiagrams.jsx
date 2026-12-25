import { useState } from 'react'

const TABS = [
  { id: 'chat', label: 'Chat Workflow' },
  { id: 'ingestion', label: 'Ingestion Workflow' },
  { id: 'auth', label: 'Authentication Flow' },
]

function Node({ title, sub, accent = false, tag }) {
  return (
    <div
      className={`rounded-xl border px-4 py-3 text-left min-w-[155px] ${
        accent
          ? 'border-white/30 bg-white/[0.08] shadow-[0_0_24px_-10px_rgba(255,255,255,0.28)]'
          : 'border-white/[0.11] bg-[#0a0a0a]'
      }`}
    >
      {tag && (
        <div className="font-mono text-[9.5px] uppercase tracking-[0.16em] text-zinc-500 mb-1">
          {tag}
        </div>
      )}
      <div className="text-[12.5px] font-medium text-[#f5f5f5] leading-snug">
        {title}
      </div>
      {sub && (
        <div className="font-mono text-[10.5px] text-zinc-400 mt-1 leading-snug">
          {sub}
        </div>
      )}
    </div>
  )
}

function Arrow({ label }) {
  return (
    <div className="flex flex-col items-center justify-center shrink-0 px-1 py-1 lg:py-0">
      {label && (
        <span className="font-mono text-[9.5px] text-zinc-500 mb-0.5 whitespace-nowrap">
          {label}
        </span>
      )}
      <span className="text-zinc-500 text-[14px] leading-none hidden lg:inline">→</span>
      <span className="text-zinc-500 text-[14px] leading-none lg:hidden">↓</span>
    </div>
  )
}

function Branch({ items }) {
  return (
    <div className="flex flex-col gap-2 border-l border-white/[0.12] pl-3">
      {items.map((item) => (
        <div
          key={item.title}
          className="rounded-lg border border-white/[0.09] bg-black/70 px-3 py-2"
        >
          <div className="font-mono text-[10.5px] text-zinc-200 font-medium">
            {item.title}
          </div>
          <div className="text-[11px] text-zinc-500 mt-0.5">{item.sub}</div>
        </div>
      ))}
    </div>
  )
}

export default function ArchitectureDiagrams() {
  const [active, setActive] = useState('chat')

  return (
    <div className="space-y-6">
      {/* Diagram Tabs */}
      <div className="flex flex-wrap items-center gap-2">
        {TABS.map((t) => (
          <button
            key={t.id}
            type="button"
            aria-pressed={active === t.id}
            onClick={() => setActive(t.id)}
            className={`crag-pill font-mono text-[12px] px-4 py-2 rounded-full cursor-pointer ${
              active === t.id ? 'active text-white' : 'text-zinc-400'
            }`}
          >
            {t.label}
          </button>
        ))}
      </div>

      {/* GitDiagram-style Canvas */}
      <div className="rounded-2xl border border-white/[0.10] bg-[#050505] p-6 sm:p-8 overflow-x-auto">
        {active === 'chat' && (
          <div className="space-y-6 min-w-0 lg:min-w-[820px]">
            <div className="font-mono text-[11px] uppercase tracking-[0.18em] text-zinc-500">
              End-to-End Chat Request Flow (SSE Streaming)
            </div>

            {/* Row 1 */}
            <div className="flex flex-col lg:flex-row items-stretch lg:items-center gap-2">
              <Node tag="Client" title="Student Browser" sub="/app · React SPA" />
              <Arrow label="HTTPS" />
              <Node tag="Edge" title="Cloudflare Tunnel" sub="Zero open ports" />
              <Arrow label="/api/*" />
              <Node tag="Gateway" title="FastAPI + Nginx" sub="CSRF · Rate Limit" accent />
              <Arrow label="Session" />
              <Node tag="Cache" title="Redis 7" sub="History · Quotas" />
            </div>

            {/* Row 2 */}
            <div className="flex flex-col lg:flex-row items-stretch lg:items-center gap-2 lg:pl-8">
              <Node tag="Orchestrator" title="LangGraph Condenser" sub="Intent & rewrite" accent />
              <Arrow label="Hybrid" />
              <Node tag="Retrieval" title="Qdrant Search" sub="BGE-large + BM25" />
              <Arrow label="Top 20" />
              <Node tag="Ranking" title="RRF + Cross-Encoder" sub="bge-reranker-large" />
              <Arrow label="Grade" />
              <Branch
                items={[
                  { title: 'CORRECT', sub: 'Course PDFs only' },
                  { title: 'COURSE_AND_WEB', sub: 'PDFs + Tavily web' },
                  { title: 'OFF_TOPIC / SCOPE', sub: 'Decline cleanly' },
                ]}
              />
            </div>

            {/* Row 3 */}
            <div className="flex flex-col lg:flex-row items-stretch lg:items-center gap-2 lg:pl-8">
              <Node tag="LLM" title="Groq Inference" sub="qwen/qwen3.8-27b" accent />
              <Arrow label="Tokens" />
              <Node tag="Guardrail" title="AnswerVerifier" sub="IDs · Pages · Ratio" />
              <Arrow label="Persist" />
              <Node tag="Database" title="PostgreSQL 17" sub="Chat · Usage · Audit" />
              <Arrow label="SSE" />
              <Node tag="UI" title="Verified Badge" sub="Inline PDF preview" />
            </div>
          </div>
        )}

        {active === 'ingestion' && (
          <div className="space-y-6 min-w-0 lg:min-w-[820px]">
            <div className="font-mono text-[11px] uppercase tracking-[0.18em] text-zinc-500">
              Document Upload &amp; Indexing Pipeline
            </div>

            <div className="flex flex-col lg:flex-row items-stretch lg:items-center gap-2">
              <Node tag="Role Gate" title="Admin / Teacher" sub="Course-scoped RBAC" accent />
              <Arrow label="PDF" />
              <Node tag="Validation" title="Upload Guard" sub="25 MB · %PDF- · 500p" />
              <Arrow label="Store" />
              <Node tag="Disk" title="uploads/ Volume" sub="Persistent host bind" />
              <Arrow label="Parse" />
              <Node tag="Chunker v2" title="PyMuPDF + Tables" sub="Headings · Markdown" accent />
            </div>

            <div className="flex flex-col lg:flex-row items-stretch lg:items-center gap-2 lg:pl-8">
              <Node tag="Fallback" title="OCR Pipeline" sub="Tesseract / Vision LLM" />
              <Arrow label="Vectors" />
              <Branch
                items={[
                  { title: 'Dense Embedding', sub: 'BAAI/bge-large-en-v1.5' },
                  { title: 'Sparse Embedding', sub: 'Qdrant/bm25' },
                ]}
              />
              <Arrow label="Upsert" />
              <Node tag="Vector DB" title="Qdrant" sub="ecs_knowledge_base" accent />
              <Arrow label="Record" />
              <Node tag="Audit" title="PostgreSQL 17" sub="Metadata · Job status" />
            </div>
          </div>
        )}

        {active === 'auth' && (
          <div className="space-y-6 min-w-0 lg:min-w-[820px]">
            <div className="font-mono text-[11px] uppercase tracking-[0.18em] text-zinc-500">
              Authentication, RBAC &amp; Session Security Flow
            </div>

            <div className="flex flex-col lg:flex-row items-stretch lg:items-center gap-2">
              <Node tag="Entry" title="Login Form" sub="/app or /admin" />
              <Arrow label="POST" />
              <Node tag="Shield" title="Rate Limiter" sub="IP + Account (Redis)" />
              <Arrow label="Verify" />
              <Node tag="Identity" title="bcrypt + Status" sub="Active / Suspended" accent />
              <Arrow label="Optional" />
              <Node tag="Admin MFA" title="TOTP (Fernet)" sub="Replay-protected" />
            </div>

            <div className="flex flex-col lg:flex-row items-stretch lg:items-center gap-2 lg:pl-8">
              <Node tag="Session" title="HttpOnly JWT Cookie" sub="No localStorage tokens" accent />
              <Arrow label="Every Mut." />
              <Node tag="CSRF" title="Double-Submit Token" sub="X-CSRF-Token + Origin" />
              <Arrow label="Live DB" />
              <Branch
                items={[
                  { title: 'super_admin', sub: 'Full system control' },
                  { title: 'admin', sub: 'Users · Docs · Quotas' },
                  { title: 'teacher / student', sub: 'Scoped course access' },
                ]}
              />
              <Arrow label="Logout" />
              <Node tag="Revoke" title="Redis jti Blocklist" sub="Instant invalidation" />
            </div>
          </div>
        )}
      </div>
    </div>
  )
}
