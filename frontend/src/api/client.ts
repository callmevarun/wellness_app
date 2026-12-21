import { text } from '../strings'

// What goes wrong when the server answers with an error (or doesn't answer at all)
export class ApiError extends Error {
  status: number // the HTTP code, or 0 when the server couldn't be reached
  data: unknown // whatever the server sent back, for screens that need field errors

  constructor(status: number, message: string, data: unknown) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.data = data
  }
}

type Method = 'GET' | 'POST' | 'PATCH' | 'PUT' | 'DELETE'

interface Options {
  method?: Method
  body?: unknown
}

// Django keeps its CSRF token in a cookie called csrftoken. We read it fresh on every request,
// because Django swaps it for a new one when someone logs in.
function readCookie(name: string): string | null {
  const match = document.cookie.split('; ').find((part) => part.startsWith(`${name}=`))
  return match ? decodeURIComponent(match.slice(name.length + 1)) : null
}

// Asks Django to set the cookie, then reads it. Call this again right after a successful login.
export async function refreshCsrf(): Promise<string> {
  await fetch('/api/auth/csrf/', { credentials: 'same-origin' })
  return readCookie('csrftoken') ?? ''
}

async function csrfToken(): Promise<string> {
  return readCookie('csrftoken') ?? (await refreshCsrf())
}

// The server sends JSON, but an error page can arrive as plain HTML, so parsing must not crash.
function parse(raw: string): unknown {
  if (!raw) return null
  try {
    return JSON.parse(raw)
  } catch {
    return raw
  }
}

// Django REST framework puts its message under "detail".
function messageFrom(data: unknown): string {
  if (typeof data === 'object' && data !== null && 'detail' in data) {
    const detail = (data as { detail: unknown }).detail
    if (typeof detail === 'string') return detail
  }
  return text.genericError
}

// The one function every screen uses to talk to the backend.
export async function api<T = unknown>(path: string, { method = 'GET', body }: Options = {}): Promise<T> {
  const headers: Record<string, string> = { Accept: 'application/json' }
  if (body !== undefined) headers['Content-Type'] = 'application/json'

  let response: Response
  try {
    if (method !== 'GET') headers['X-CSRFToken'] = await csrfToken() // Django refuses writes without it. Inside the try: fetching the token can fail offline too
    response = await fetch(path, {
      method,
      headers,
      credentials: 'same-origin', // send the session cookie
      body: body === undefined ? undefined : JSON.stringify(body),
    })
  } catch {
    throw new ApiError(0, text.networkError, null) // offline, or the server is down
  }

  const data = parse(await response.text())
  if (!response.ok) throw new ApiError(response.status, messageFrom(data), data)
  return data as T
}