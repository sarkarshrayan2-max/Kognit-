import React from 'react'
import { useLocation } from 'react-router-dom'

function LandingSkeleton() {
  return (
    <div
      role="status"
      aria-label="Loading page"
      className="min-h-screen bg-black text-zinc-400 flex flex-col"
    >
      <span className="sr-only">Loading...</span>
      {/* Header skeleton */}
      <div className="h-16 border-b border-white/[0.06] px-5 sm:px-8 flex items-center justify-between max-w-7xl mx-auto w-full">
        <div className="flex items-center gap-2.5">
          <div className="w-5 h-5 rounded-md skeleton-obsidian" />
          <div className="h-3.5 w-16 rounded skeleton-obsidian" />
        </div>
        <div className="hidden md:flex items-center gap-6">
          <div className="h-3 w-16 rounded skeleton-obsidian" />
          <div className="h-3 w-20 rounded skeleton-obsidian" />
          <div className="h-3 w-16 rounded skeleton-obsidian" />
          <div className="h-3 w-12 rounded skeleton-obsidian" />
        </div>
        <div className="h-8 w-24 rounded-full skeleton-obsidian" />
      </div>

      {/* Hero skeleton */}
      <div className="flex-1 flex items-center max-w-7xl mx-auto px-5 sm:px-8 w-full py-12">
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-10 items-center w-full">
          <div className="lg:col-span-6 space-y-5">
            <div className="h-6 w-24 rounded-full skeleton-obsidian" />
            <div className="space-y-3">
              <div className="h-12 sm:h-16 w-4/5 rounded-lg skeleton-obsidian" />
              <div className="h-12 sm:h-16 w-3/5 rounded-lg skeleton-obsidian" />
            </div>
            <div className="space-y-2 pt-2">
              <div className="h-4 w-full max-w-md rounded skeleton-obsidian" />
              <div className="h-4 w-2/3 max-w-sm rounded skeleton-obsidian" />
            </div>
            <div className="flex items-center gap-4 pt-3">
              <div className="h-10 w-32 rounded-full skeleton-obsidian" />
              <div className="h-9 w-36 rounded-full skeleton-obsidian" />
            </div>
          </div>
          <div className="lg:col-span-6 flex items-center justify-center">
            <div className="w-64 h-64 sm:w-80 sm:h-80 rounded-3xl border border-white/[0.06] skeleton-obsidian" />
          </div>
        </div>
      </div>
    </div>
  )
}

function ChatSkeleton() {
  return (
    <div
      role="status"
      aria-label="Loading chat"
      className="h-screen flex bg-[var(--bg)] text-[var(--ink)]"
    >
      <span className="sr-only">Loading chat...</span>
      {/* Sidebar skeleton */}
      <aside className="hidden md:flex w-64 shrink-0 border-r border-[var(--border)] bg-[var(--surface)] flex-col p-4 gap-4">
        <div className="h-9 w-full rounded-lg skeleton" />
        <div className="space-y-2.5 pt-2">
          <div className="h-3 w-20 rounded skeleton" />
          <div className="h-8 w-full rounded-lg skeleton" />
          <div className="h-8 w-5/6 rounded-lg skeleton" />
          <div className="h-8 w-4/6 rounded-lg skeleton" />
          <div className="h-8 w-full rounded-lg skeleton" />
        </div>
        <div className="mt-auto pt-4 border-t border-[var(--border)] flex items-center gap-3">
          <div className="w-8 h-8 rounded-full skeleton" />
          <div className="space-y-1.5 flex-1">
            <div className="h-3 w-24 rounded skeleton" />
            <div className="h-2.5 w-16 rounded skeleton" />
          </div>
        </div>
      </aside>

      {/* Main chat area skeleton */}
      <main className="flex-1 flex flex-col min-w-0">
        <header className="h-14 border-b border-[var(--border)] px-4 sm:px-6 flex items-center justify-between">
          <div className="h-4 w-32 rounded skeleton" />
          <div className="flex items-center gap-2">
            <div className="h-8 w-20 rounded-lg skeleton" />
            <div className="h-8 w-8 rounded-lg skeleton" />
          </div>
        </header>

        <div className="flex-1 max-w-3xl w-full mx-auto px-4 sm:px-6 py-8 space-y-6">
          {/* User bubble placeholder */}
          <div className="flex justify-end">
            <div className="h-10 w-56 sm:w-72 rounded-2xl skeleton" />
          </div>
          {/* Assistant answer placeholder */}
          <div className="space-y-2.5 max-w-xl">
            <div className="h-3.5 w-full rounded skeleton" />
            <div className="h-3.5 w-11/12 rounded skeleton" />
            <div className="h-3.5 w-4/5 rounded skeleton" />
            <div className="h-3.5 w-2/3 rounded skeleton" />
            <div className="flex gap-2 pt-2">
              <div className="h-6 w-28 rounded-full skeleton" />
              <div className="h-6 w-24 rounded-full skeleton" />
            </div>
          </div>
        </div>

        {/* Composer skeleton */}
        <div className="border-t border-[var(--border)] px-4 sm:px-6 py-4">
          <div className="max-w-3xl mx-auto h-12 rounded-2xl skeleton" />
        </div>
      </main>
    </div>
  )
}

function AdminSkeleton() {
  return (
    <div
      role="status"
      aria-label="Loading admin panel"
      className="h-screen flex bg-[var(--bg)] text-[var(--ink)]"
    >
      <span className="sr-only">Loading admin panel...</span>
      {/* Admin sidebar */}
      <aside className="hidden lg:flex w-64 shrink-0 border-r border-[var(--border)] bg-[var(--surface)] flex-col p-4 gap-3">
        <div className="h-6 w-28 rounded skeleton mb-2" />
        <div className="h-8 w-full rounded-lg skeleton" />
        <div className="h-8 w-full rounded-lg skeleton" />
        <div className="h-8 w-5/6 rounded-lg skeleton" />
        <div className="h-8 w-full rounded-lg skeleton" />
        <div className="h-8 w-4/5 rounded-lg skeleton" />
      </aside>

      {/* Main dashboard skeleton */}
      <main className="flex-1 p-5 sm:p-8 space-y-6 overflow-hidden">
        <div className="flex items-center justify-between gap-4">
          <div className="space-y-2">
            <div className="h-7 w-48 rounded-lg skeleton" />
            <div className="h-3.5 w-64 rounded skeleton" />
          </div>
          <div className="h-9 w-28 rounded-lg skeleton" />
        </div>

        {/* Stat cards */}
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {[0, 1, 2, 3].map((i) => (
            <div
              key={i}
              className="rounded-xl border border-[var(--border)] bg-[var(--surface)] p-4 space-y-3"
            >
              <div className="h-3 w-24 rounded skeleton" />
              <div className="h-7 w-16 rounded skeleton" />
              <div className="h-2.5 w-32 rounded skeleton" />
            </div>
          ))}
        </div>

        {/* Table skeleton */}
        <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)] p-5 space-y-3">
          <div className="h-4 w-40 rounded skeleton mb-4" />
          {[0, 1, 2, 3, 4].map((row) => (
            <div
              key={row}
              className="h-10 w-full rounded-lg skeleton"
            />
          ))}
        </div>
      </main>
    </div>
  )
}

function ContentSkeleton() {
  return (
    <div
      role="status"
      aria-label="Loading page"
      className="min-h-screen bg-[var(--bg)] text-[var(--ink)]"
    >
      <span className="sr-only">Loading...</span>
      {/* Top nav */}
      <header className="h-16 border-b border-[var(--border)] px-5 sm:px-8 flex items-center justify-between max-w-7xl mx-auto">
        <div className="h-4 w-20 rounded skeleton" />
        <div className="hidden sm:flex items-center gap-6">
          <div className="h-3 w-16 rounded skeleton" />
          <div className="h-3 w-20 rounded skeleton" />
          <div className="h-3 w-12 rounded skeleton" />
        </div>
        <div className="h-8 w-24 rounded-full skeleton" />
      </header>

      {/* Body */}
      <div className="max-w-5xl mx-auto px-5 sm:px-8 py-12 space-y-8">
        <div className="space-y-3 max-w-2xl">
          <div className="h-3 w-24 rounded skeleton" />
          <div className="h-10 w-3/4 rounded-lg skeleton" />
          <div className="h-4 w-full rounded skeleton" />
          <div className="h-4 w-2/3 rounded skeleton" />
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div className="h-40 rounded-2xl border border-[var(--border)] skeleton" />
          <div className="h-40 rounded-2xl border border-[var(--border)] skeleton" />
        </div>

        <div className="h-64 rounded-2xl border border-[var(--border)] skeleton" />
      </div>
    </div>
  )
}

export default function PageSkeleton({ variant }) {
  const { pathname } = useLocation()
  const resolved =
    variant ||
    (pathname === '/'
      ? 'landing'
      : pathname.startsWith('/admin')
      ? 'admin'
      : pathname === '/app' || pathname.startsWith('/app/') || pathname.startsWith('/c/')
      ? 'chat'
      : 'content')

  if (resolved === 'landing') return <LandingSkeleton />
  if (resolved === 'chat') return <ChatSkeleton />
  if (resolved === 'admin') return <AdminSkeleton />
  return <ContentSkeleton />
}
