import { Navigate, Route, Routes } from 'react-router-dom'
import StudentPage from './pages/StudentPage'
import AdminPage from './pages/AdminPage'
import NotFoundPage from './pages/NotFoundPage'
import UsersPage from './pages/admin/UsersPage'
import UserDetailsPage from './pages/admin/UserDetailsPage'
import ActivityPage from './pages/admin/ActivityPage'
import AnalyticsPage from './pages/admin/AnalyticsPage'
import QuotaSettingsPage from './pages/admin/QuotaSettingsPage'
import DocumentationPage from './pages/admin/DocumentationPage'

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<StudentPage />} />
      <Route path="/c/:sessionId" element={<StudentPage />} />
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
  )
}
