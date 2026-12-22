export const API_BASE = import.meta.env.VITE_API_BASE || 'http://localhost:8000'

const STUDENT_TOKEN_KEY = 'kognit_token'
const ADMIN_TOKEN_KEY = 'kognit_admin_token'

export function getToken(scope = 'student') {
  return localStorage.getItem(scope === 'admin' ? ADMIN_TOKEN_KEY : STUDENT_TOKEN_KEY)
}

export function setToken(token, scope = 'student') {
  const key = scope === 'admin' ? ADMIN_TOKEN_KEY : STUDENT_TOKEN_KEY
  if (token) localStorage.setItem(key, token)
  else localStorage.removeItem(key)
}

export async function apiFetch(path, options = {}, scope = 'student') {
  const headers = new Headers(options.headers || {})
  const token = getToken(scope)
  if (token) headers.set('Authorization', `Bearer ${token}`)
  return fetch(`${API_BASE}${path}`, { ...options, headers })
}

export async function loginRequest(email, password) {
  const res = await fetch(`${API_BASE}/auth/login`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email, password }),
  })
  const data = await res.json().catch(() => ({}))
  if (!res.ok) throw new Error(data.detail || 'Invalid email or password.')
  return data
}

export async function registerRequest(name, email, password) {
  const res = await fetch(`${API_BASE}/auth/register`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ name, email, password }),
  })
  const data = await res.json().catch(() => ({}))
  if (!res.ok) throw new Error(data.detail || 'Registration failed.')
  return data
}

export async function streamChat({ payload, onEvent, signal }) {
  const res = await apiFetch(
    '/chat/stream',
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
      signal,
    },
    'student'
  )

  if (!res.ok) {
    const errData = await res.json().catch(() => ({}))
    throw new Error(errData.detail || `Request failed (${res.status})`)
  }

  const reader = res.body.getReader()
  const decoder = new TextDecoder('utf-8')
  let buffer = ''

  while (true) {
    const { done, value } = await reader.read()
    if (done) break

    buffer += decoder.decode(value, { stream: true })
    const blocks = buffer.split('\n\n')
    buffer = blocks.pop() || ''

    for (const block of blocks) {
      const trimmed = block.trim()
      if (!trimmed.startsWith('data:')) continue
      try {
        const jsonText = trimmed.replace(/^data:\s*/, '')
        onEvent(JSON.parse(jsonText))
      } catch {
        // Ignore malformed partial frame
      }
    }
  }
}

export function fileUrl(documentId) {
  return `${API_BASE}/documents/files/${encodeURIComponent(documentId)}`
}
