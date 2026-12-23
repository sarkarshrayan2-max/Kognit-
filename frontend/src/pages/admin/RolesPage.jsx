import AdminNav from '../../components/admin/AdminNav'

const MATRIX = [
  ['Manage Super Admins & Policies', 'Yes', 'No', 'No', 'No'],
  ['Manage Admins', 'Yes', 'No', 'No', 'No'],
  ['Manage Teachers & Students', 'Yes', 'Yes', 'No', 'No'],
  ['Suspend / Reactivate Accounts', 'Yes', 'Students & Teachers', 'No', 'No'],
  ['Upload Course PDFs', 'All courses', 'All courses', 'Assigned courses', 'No'],
  ['Import Attendance CSV', 'Yes', 'Yes', 'No', 'No'],
  ['View Student Activity', 'All', 'All', 'Assigned courses', 'Own only'],
  ['View Analytics', 'Institution', 'Institution', 'Assigned courses', 'No'],
  ['Use AI Assistant', 'Yes (quota)', 'Yes (quota)', 'Yes (quota)', 'Yes (quota)'],
]

export default function RolesPage() {
  return (
    <div className="min-h-screen flex bg-[var(--bg)] text-[var(--ink)]">
      <AdminNav />
      <main className="flex-1 min-w-0 overflow-y-auto p-4 sm:p-6 space-y-4">
        <h1 className="text-xl font-semibold">Roles & Permission Matrix</h1>
        <div className="overflow-x-auto rounded-xl border border-stone-200 dark:border-stone-800 bg-white dark:bg-stone-900">
          <table className="w-full text-left text-[13px]">
            <thead className="border-b border-stone-200 dark:border-stone-800 text-stone-500">
              <tr>
                <th className="p-3">Capability</th>
                <th className="p-3">super_admin</th>
                <th className="p-3">admin</th>
                <th className="p-3">teacher</th>
                <th className="p-3">student</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-stone-100 dark:divide-stone-800">
              {MATRIX.map((row) => (
                <tr key={row[0]}>
                  {row.map((cell, i) => (
                    <td key={i} className={`p-3 ${i === 0 ? 'font-medium' : 'text-stone-600 dark:text-stone-300'}`}>
                      {cell}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </main>
    </div>
  )
}
