export const API_BASE = import.meta.env.VITE_API_BASE || 'http://localhost:8000'

const CSRF_COOKIE_NAME = 'kognit_csrf_token'
const STATE_CHANGING_METHODS = new Set(['POST', 'PUT', 'PATCH', 'DELETE'])

function readCookie(name) {
  if (typeof document === 'undefined') return ''
  const prefix = `${name}=`
  const parts = document.cookie.split(';')
  for (const part of parts) {
    const trimmed = part.trim()
    if (trimmed.startsWith(prefix)) {
      return decodeURIComponent(trimmed.slice(prefix.length))
    }
  }
  return ''
}

export function isSafeUrl(rawUrl) {
  if (!rawUrl || typeof rawUrl !== 'string') return false
  const trimmed = rawUrl.trim()
  if (trimmed.startsWith('/') && !trimmed.startsWith('//')) return true
  try {
    const parsed = new URL(trimmed, window.location.origin)
    return parsed.protocol === 'https:' || parsed.protocol === 'http:'
  } catch {
    return false
  }
}

export function getToken() {
  // Deprecated no-op: auth tokens live strictly in HttpOnly cookies.
  return null
}

export function setToken() {
  // Clean up any legacy tokens left from earlier versions.
  try {
    localStorage.removeItem('kognit_token')
    localStorage.removeItem('kognit_admin_token')
  } catch {
    // Ignore storage errors in restricted contexts.
  }
}

export async function apiFetch(path, options = {}, scope = 'student') {
  const headers = new Headers(options.headers || {})
  headers.set('X-Kognit-Scope', scope === 'admin' ? 'admin' : 'student')

  const method = (options.method || 'GET').toUpperCase()
  if (STATE_CHANGING_METHODS.has(method)) {
    const csrf = readCookie(CSRF_COOKIE_NAME)
    if (csrf) headers.set('X-CSRF-Token', csrf)
  }

  return fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
    credentials: 'include',
  })
}

export async function loginRequest(email, password, scope = 'student') {
  const res = await fetch(`${API_BASE}/auth/login`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    credentials: 'include',
    body: JSON.stringify({ email, password, scope }),
  })
  const data = await res.json().catch(() => ({}))
  if (!res.ok) throw new Error(data.detail || 'Invalid email or password.')
  // Clear any legacy localStorage tokens.
  setToken()
  return data
}

export async function registerRequest(name, email, password, invitationToken = '') {
  const body = { name, email, password }
  if (invitationToken) body.invitation_token = invitationToken
  const res = await fetch(`${API_BASE}/auth/register`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    credentials: 'include',
    body: JSON.stringify(body),
  })
  const data = await res.json().catch(() => ({}))
  if (!res.ok) throw new Error(data.detail || 'Registration failed.')
  return data
}

export async function confirmPasswordResetRequest(token, newPassword) {
  const res = await fetch(`${API_BASE}/auth/password-reset/confirm`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    credentials: 'include',
    body: JSON.stringify({ token, new_password: newPassword }),
  })
  const data = await res.json().catch(() => ({}))
  if (!res.ok) throw new Error(data.detail || 'Password reset failed.')
  return data
}

export async function logoutRequest(scope = 'student') {
  try {
    await apiFetch('/auth/logout', { method: 'POST' }, scope)
  } catch {
    // Proceed clearing local state even if backend unreachable.
  }
  setToken()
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
