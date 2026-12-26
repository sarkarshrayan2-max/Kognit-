import React, { Suspense } from 'react'
import { Navigate, Route, Routes, useParams } from 'react-router-dom'
import PageSkeleton from './components/PageSkeleton'

const LandingPage = React.lazy(() => import('./pages/LandingPage'))
const RetrievalPage = React.lazy(() => import('./pages/RetrievalPage'))
const ArchitecturePage = React.lazy(() => import('./pages/ArchitecturePage'))
const DocsPage = React.lazy(() => import('./pages/DocsPage'))
const StudentPage = React.lazy(() => import('./pages/StudentPage'))
const AdminPage = React.lazy(() => import('./pages/AdminPage'))
const NotFoundPage = React.lazy(() => import('./pages/NotFoundPage'))
const UsersPage = React.lazy(() => import('./pages/admin/UsersPage'))
const UserDetailsPage = React.lazy(() => import('./pages/admin/UserDetailsPage'))
const ActivityPage = React.lazy(() => import('./pages/admin/ActivityPage'))
const AnalyticsPage = React.lazy(() => import('./pages/admin/AnalyticsPage'))
const QuotaSettingsPage = React.lazy(() => import('./pages/admin/QuotaSettingsPage'))
const DocumentationPage = React.lazy(() => import('./pages/admin/DocumentationPage'))

function LegacyChatRedirect() {
  const { sessionId } = useParams()
  return <Navigate to={`/app/c/${encodeURIComponent(sessionId || '')}`} replace />
}

export default function App() {
  return (
    <Suspense fallback={<PageSkeleton />}>
      <Routes>
        <Route path="/" element={<LandingPage />} />
        <Route path="/retrieval" element={<RetrievalPage />} />
        <Route path="/architecture" element={<ArchitecturePage />} />
        <Route path="/docs" element={<DocsPage />} />
        <Route path="/app" element={<StudentPage />} />
        <Route path="/app/c/:sessionId" element={<StudentPage />} />
        <Route path="/c/:sessionId" element={<LegacyChatRedirect />} />
        <Route path="/admin" element={<AdminPage />} />
        <Route path="/admin/users" element={<UsersPage />} />
        <Route path="/admin/users/:userId" element={<UserDetailsPage />} />
        <Route path="/admin/roles" element={<Navigate to="/admin/docs" replace />} />
        <Route path="/admin/attendance" element={<Navigate to="/admin/docs" replace />} />
        <Route path="/admin/activity" element={<ActivityPage />} />
        <Route path="/admin/analytics" element={<AnalyticsPage />} />
        <Route path="/admin/quotas" element={<QuotaSettingsPage />} />
        <Route path="/admin/docs" element={<DocumentationPage />} />
        <Route path="/admin.html" element={<Navigate to="/admin" replace />} />
        <Route path="*" element={<NotFoundPage />} />
      </Routes>
    </Suspense>
  )
}
