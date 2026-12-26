import { useEffect } from 'react'
import PublicHeader from '../components/PublicHeader'
import ArchitectureDiagrams from '../components/ArchitectureDiagrams'

export default function ArchitecturePage() {
  useEffect(() => {
    document.title = 'KOGNIT — System Architecture'
  }, [])

  return (
    <div className="min-h-screen bg-black text-[#ededed] selection:bg-white/20 selection:text-white">
      <div className="noise-overlay" aria-hidden="true" />

      <PublicHeader />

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
