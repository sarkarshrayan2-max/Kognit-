import { useEffect } from 'react'
import { Link } from 'react-router-dom'
import ArchitectureDiagrams from '../components/ArchitectureDiagrams'

export default function ArchitecturePage() {
  useEffect(() => {
    document.title = 'KOGNIT — System Architecture'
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
            <Link to="/retrieval" className="hover:text-white transition-colors">Retrieval</Link>
            <Link to="/architecture" className="text-white font-medium">Architecture</Link>
            <Link to="/docs" className="hover:text-white transition-colors">Docs</Link>
          </nav>
          <Link to="/app" className="btn-pill rounded-full px-4 py-1.5 text-[13px] font-medium text-[#f5f5f5]">
            Get started
          </Link>
        </div>
      </header>

      <main className="max-w-7xl mx-auto px-5 sm:px-8 py-16 sm:py-20 space-y-12">
        <section className="max-w-3xl space-y-4">
          <p className="font-mono text-[11.5px] uppercase tracking-[0.2em] text-zinc-500">
            System Architecture
          </p>
          <h1 className="font-serif text-4xl sm:text-6xl leading-[1.03] tracking-[-0.02em] text-[#f5f5f5] font-normal">
            How KOGNIT works under the hood.
          </h1>
          <p className="text-[15.5px] text-zinc-400 leading-relaxed">
            Interactive GitDiagram-style workflows for chat streaming, PDF ingestion, and zero-trust authentication — rendered in pure HTML/CSS so every tab loads instantaneously.
          </p>
        </section>

        <ArchitectureDiagrams />
      </main>
    </div>
  )
}
