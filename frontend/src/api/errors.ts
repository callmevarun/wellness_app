import { ApiError } from './client'

// Turns any failed request into a list of lines for the screen.
// Django's field errors look like {"name": ["..."]}, others like {"detail": "..."}.
export function messagesFrom(error: Error): string[] {
  if (error instanceof ApiError && error.status === 400 && typeof error.data === 'object' && error.data) {
    const lines = Object.values(error.data as Record<string, unknown>).flat().map(String) // every field's messages
    if (lines.length > 0) return lines
  }
  return [error.message] // 409, rate limit, offline and so on
}