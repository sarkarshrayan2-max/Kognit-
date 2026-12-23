import { useState } from 'react'
import { Menu } from 'lucide-react'
import AdminTreeSidebar from './AdminTreeSidebar'

export default function AdminNav() {
  const [sidebarOpen, setSidebarOpen] = useState(false)

  return (
    <>
      <AdminTreeSidebar
        sidebarOpen={sidebarOpen}
        onClose={() => setSidebarOpen(false)}
      />
      <button
        type="button"
        onClick={() => setSidebarOpen(true)}
        className="lg:hidden fixed bottom-4 right-4 z-30 p-3 rounded-full bg-teal-700 text-white shadow-lg"
        aria-label="Open admin navigation"
      >
        <Menu className="w-5 h-5" />
      </button>
    </>
  )
}
