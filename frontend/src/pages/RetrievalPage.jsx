import { useEffect } from 'react'
import { Link } from 'react-router-dom'

const GITHUB_URL = 'https://github.com/sarkarshrayan2-max/Kognit-'

const STAGES = [
  {
    step: '01',
    name: 'Query Condenser',
    detail: 'Rewrites follow-up questions using Redis session history and classifies intent before hitting Qdrant.',
    spec: 'LangGraph · Redis 7',
  },
  {
    step: '02',
    name: 'Dense Vector Search',
    detail: 'Semantic similarity over course chunks encoded with BGE-large embeddings (1024-dim cosine).',
    spec: 'BAAI/bge-large-en-v1.5',
  },
  {
    step: '03',
    name: 'Sparse Keyword Search',
    detail: 'Exact lexical matching for definitions, formulas, acronyms, and theorem names.',
    spec: 'Qdrant / BM25',
  },
  {
    step: '04',
    name: 'Reciprocal Rank Fusion',
    detail: 'Merges dense and sparse ranked lists into a unified top-20 candidate pool.',
    spec: 'Blended RRF (k=60, limit=20)',
  },
  {
    step: '05',
    name: 'Cross-Encoder Reranking',
    detail: 'Jointly scores each (query, chunk) pair to surface the highest-precision evidence pages first.',
    spec: 'BAAI/bge-reranker-large',
  },
  {
    step: '06',
    name: 'Answer Verification',
    detail: 'Checks document IDs, positive page numbers, URLs, and grounding ratio post-stream.',
    spec: 'AnswerVerifier',
  },
]

export default function RetrievalPage() {
  useEffect(() => {
    document.title = 'KOGNIT — Retrieval Pipeline & Evaluation'
  }, [])

  return (
    <div className="min-h-screen bg-black text-[#ededed] selection:bg-white/20 selection:text-white">
      <div className="noise-overlay" aria-hidden="true" />

      <header className="sticky top-0 z-40 border-b border-white/[0.06] bg-black/80 backdrop-blur-xl">
        <div className="max-w-7xl mx-auto px-5 sm:px-8 h-16 flex items-center justify-between">
          <Link to="/" className="flex items-center gap-2.5">
            <span className="w-5 h-5 rounded-md border border-white/20 bg-white/5 flex items-center justify-center text-[11px] font-semibold">
              K
            </span>
            <span className="font-semibold tracking-[0.14em] text-sm text-[#f5f5f5]">KOGNIT</span>
          </Link>
          <nav className="hidden md:flex items-center gap-7 text-[13px] text-zinc-400">
            <Link to="/retrieval" className="text-white font-medium">Retrieval</Link>
            <Link to="/architecture" className="hover:text-white transition-colors">Architecture</Link>
            <Link to="/docs" className="hover:text-white transition-colors">Docs</Link>
          </nav>
          <Link to="/app" className="btn-pill rounded-full px-4 py-1.5 text-[13px] font-medium text-[#f5f5f5]">
            Get started
          </Link>
        </div>
      </header>

      <main className="max-w-6xl mx-auto px-5 sm:px-8 py-16 sm:py-20 space-y-16">
        <section className="max-w-3xl space-y-4">
          <p className="font-mono text-[11.5px] uppercase tracking-[0.2em] text-zinc-500">
            Hybrid Retrieval Engine
          </p>
          <h1 className="font-serif text-4xl sm:text-6xl leading-[1.03] tracking-[-0.02em] text-[#f5f5f5] font-normal">
            Built for precision, verified on real coursework.
          </h1>
          <p className="text-[15.5px] text-zinc-400 leading-relaxed">
            KOGNIT combines dense semantic vectors with sparse BM25 lexical matching, Reciprocal Rank Fusion, and cross-encoder reranking — all running locally on CPU inside Docker.
          </p>
        </section>

        {/* Verified Evaluation Metrics */}
        <section className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 border border-white/[0.09] rounded-2xl overflow-hidden divide-y sm:divide-y-0 sm:divide-x divide-white/[0.08] bg-[#050505]">
          <div className="p-6">
            <div className="font-mono text-3xl font-medium text-[#f5f5f5]">100.0%</div>
            <div className="text-[13px] text-zinc-400 mt-1">Hit@3 Retrieval</div>
            <div className="font-mono text-[11px] text-zinc-600 mt-1">candidate_limit = 20</div>
          </div>
          <div className="p-6">
            <div className="font-mono text-3xl font-medium text-[#f5f5f5]">0.8333</div>
            <div className="text-[13px] text-zinc-400 mt-1">Mean Reciprocal Rank</div>
            <div className="font-mono text-[11px] text-zinc-600 mt-1">Blended final RRF</div>
          </div>
          <div className="p-6">
            <div className="font-mono text-3xl font-medium text-[#f5f5f5]">147 / 147</div>
            <div className="text-[13px] text-zinc-400 mt-1">Automated Tests Passing</div>
            <div className="font-mono text-[11px] text-zinc-600 mt-1">Unit · Security · E2E</div>
          </div>
          <div className="p-6">
            <div className="font-mono text-3xl font-medium text-[#f5f5f5]">0</div>
            <div className="text-[13px] text-zinc-400 mt-1">Failures on Baseline</div>
            <div className="font-mono text-[11px] text-zinc-600 mt-1">rag_eval_v1.jsonl</div>
          </div>
        </section>

        {/* Fast GitDiagram-style Retrieval Flow */}
        <section className="rounded-2xl border border-white/[0.1] bg-[#050505] p-6 sm:p-8 overflow-x-auto">
          <div className="font-mono text-[11px] uppercase tracking-[0.18em] text-zinc-500 mb-6">
            Retrieval Pipeline Diagram
          </div>
          <div className="flex flex-col lg:flex-row items-stretch lg:items-center gap-3 min-w-0 lg:min-w-[820px]">
            <div className="rounded-xl border border-white/[0.12] bg-[#0a0a0a] px-4 py-3 flex-1">
              <div className="font-mono text-[9.5px] uppercase tracking-[0.16em] text-zinc-500">Input</div>
              <div className="text-[13px] font-medium text-white mt-1">Student Query</div>
              <div className="font-mono text-[10.5px] text-zinc-400 mt-1">Condenser rewrite</div>
            </div>
            <span className="text-zinc-500 text-center hidden lg:inline">→</span>
            <div className="flex flex-col gap-2 flex-1">
              <div className="rounded-xl border border-white/[0.12] bg-[#0a0a0a] px-4 py-2.5">
                <div className="font-mono text-[10px] text-zinc-400">Dense</div>
                <div className="text-[12.5px] text-white">bge-large-en-v1.5</div>
              </div>
              <div className="rounded-xl border border-white/[0.12] bg-[#0a0a0a] px-4 py-2.5">
                <div className="font-mono text-[10px] text-zinc-400">Sparse</div>
                <div className="text-[12.5px] text-white">Qdrant / BM25</div>
              </div>
            </div>
            <span className="text-zinc-500 text-center hidden lg:inline">→</span>
            <div className="rounded-xl border border-white/30 bg-white/[0.08] px-4 py-3 flex-1">
              <div className="font-mono text-[9.5px] uppercase tracking-[0.16em] text-zinc-400">Fusion</div>
              <div className="text-[13px] font-medium text-white mt-1">Blended RRF</div>
              <div className="font-mono text-[10.5px] text-zinc-300 mt-1">k=60 · Top 20</div>
            </div>
            <span className="text-zinc-500 text-center hidden lg:inline">→</span>
            <div className="rounded-xl border border-white/30 bg-white/[0.08] px-4 py-3 flex-1">
              <div className="font-mono text-[9.5px] uppercase tracking-[0.16em] text-zinc-400">Rerank</div>
              <div className="text-[13px] font-medium text-white mt-1">Cross-Encoder</div>
              <div className="font-mono text-[10.5px] text-zinc-300 mt-1">bge-reranker-large</div>
            </div>
            <span className="text-zinc-500 text-center hidden lg:inline">→</span>
            <div className="rounded-xl border border-white/[0.12] bg-[#0a0a0a] px-4 py-3 flex-1">
              <div className="font-mono text-[9.5px] uppercase tracking-[0.16em] text-zinc-500">Output</div>
              <div className="text-[13px] font-medium text-white mt-1">Verified Answer</div>
              <div className="font-mono text-[10.5px] text-zinc-400 mt-1">Exact PDF page cites</div>
            </div>
          </div>
        </section>

        {/* Stage Breakdown */}
        <section className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
          {STAGES.map((stage) => (
            <div key={stage.step} className="bento-card rounded-2xl p-6 space-y-3">
              <div className="flex items-center justify-between">
                <span className="font-mono text-[11px] text-zinc-500">{stage.step}</span>
                <span className="font-mono text-[10.5px] text-zinc-400 px-2 py-0.5 rounded-full border border-white/10">
                  {stage.spec}
                </span>
              </div>
              <h2 className="text-[16px] font-medium text-[#f5f5f5]">{stage.name}</h2>
              <p className="text-[13.5px] text-zinc-400 leading-relaxed">{stage.detail}</p>
            </div>
          ))}
        </section>

        <section className="pt-4 flex flex-wrap items-center gap-4">
          <Link to="/architecture" className="btn-pill rounded-full px-5 py-2.5 text-[13.5px] font-medium text-[#f5f5f5]">
            View Architecture Flows →
          </Link>
          <a
            href={GITHUB_URL}
            target="_blank"
            rel="noopener noreferrer"
            className="px-5 py-2.5 rounded-full border border-white/15 text-[13.5px] text-zinc-300 hover:text-white transition-colors"
          >
            Inspect repo on GitHub
          </a>
        </section>
      </main>
    </div>
  )
}
